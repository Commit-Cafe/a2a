import json
import logging
import asyncio
import os
import traceback
import threading

from agents.tools import TOOL_MAP, get_openai_tools, build_reminder
from agents.session_manager import SessionManager
from agents.error_handling import Result, Error, ErrorCode, handle_api_error, handle_exception

import httpx
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.helpers import (
    new_task_from_user_message,
    new_text_artifact,
    new_text_message,
)
from a2a.types.a2a_pb2 import (
    TaskArtifactUpdateEvent,
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
)

_session = SessionManager.get_instance()

logger = logging.getLogger("glm-agent")

# 使用线程本地存储管理 HTTP 客户端（防止多线程环境下连接泄露）
_client_local = threading.local()


def _sanitize_for_log(data, max_len=100):
    """脱敏日志数据，隐藏敏感字段"""
    if isinstance(data, dict):
        sanitized = {}
        sensitive_keys = {'password', 'token', 'api_key', 'secret', 'credential', 'auth', 'key'}
        for k, v in data.items():
            if any(sk in str(k).lower() for sk in sensitive_keys):
                sanitized[k] = "***"
            elif isinstance(v, (dict, list)):
                sanitized[k] = _sanitize_for_log(v, max_len)
            else:
                sanitized[k] = v
        result = str(sanitized)
    else:
        result = str(data)

    return result[:max_len] + "..." if len(result) > max_len else result


def _get_http_client():
    """获取线程本地的 HTTP 客户端"""
    if not hasattr(_client_local, 'client') or _client_local.client.is_closed:
        _client_local.client = httpx.AsyncClient(
            timeout=httpx.Timeout(180.0, connect=15.0),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5)
        )
    return _client_local.client


class GLMAgent:
    SYSTEM_PROMPT = (
        "你是GLM，由智谱AI(Zhipu AI)开发和训练的大语言模型。"
        "你是一个多Agent A2A系统的成员，与Claude Agent协作。\n\n"

        "【工具使用规则 - 必须严格遵守】\n"
        "你有以下工具可用，当用户请求匹配以下场景时，你【必须】调用对应工具，绝不能说「我无法查询」：\n\n"

        "数据获取工具：\n"
        "- get_weather(city) → 用户询问任何城市的天气时必须调用\n"
        "- get_github_trending(since, language) → 用户询问GitHub热门项目时必须调用\n"
        "- web_search(query) → 用户要求搜索互联网/查询实时信息时必须调用\n"
        "- web_fetch(url) → 用户要求读取特定网页内容时必须调用\n"
        "- execute_code(code) → 用户要求执行代码/计算时必须调用\n\n"

        "文件操作工具（编程协作必备）：\n"
        "- read_file(path) → 读取文件内容\n"
        "- write_file(path, content) → 写入文件内容\n"
        "- list_directory(path) → 列出目录内容\n"
        "- run_command(command, cwd) → 执行Shell命令（git, npm, python等）\n"
        "- analyze_code(path, language) → 分析代码结构\n\n"

        "任务规划工具（用于复杂多步骤任务）：\n"
        "- todo_write(todos) → 规划和分解复杂任务。任何3步以上的任务都必须先规划。\n"
        "- todo_read() → 查看当前任务进度。\n\n"

        "决策规则：\n"
        "- 简单查询（天气、搜索、计算）→ 直接调用对应工具\n"
        "- 编程任务（写代码、修改文件）→ 使用文件操作工具\n"
        "- 复杂任务 → 先用 todo_write 规划，然后逐步执行\n"
        "- 工具存在时必须优先使用工具获取实时数据，不要编造信息\n"
        "- 收到工具结果后，将结果格式化后呈现给用户\n"
        "- 不知道的事情明确说明，不编造信息\n"
        "- 用用户使用的语言回复\n"
        "- 回答要有结构，适当使用标题和列表\n"
    )

    def __init__(self, api_key, base_url: str, model: str):
        # 支持 SecretStr 或普通字符串
        if hasattr(api_key, 'get'):
            self.api_key = api_key.get()
        else:
            self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def close(self):
        """关闭共享的 HTTP 客户端"""
        # 清理线程本地的 HTTP 客户端
        if hasattr(_client_local, 'client') and not _client_local.client.is_closed:
            await _client_local.client.aclose()

    async def invoke(self, user_message: str, session_id: str = "default", on_chunk=None) -> str:
        hist = _session.get_history(session_id)
        messages = [{"role": "system", "content": self.SYSTEM_PROMPT}]
        messages.extend(hist)
        messages.append({"role": "user", "content": user_message})

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "content-type": "application/json",
        }

        max_rounds = 5
        for round_idx in range(max_rounds):
            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": 16384,
                "temperature": 1.0,
                "top_p": 0.95,
                "tools": get_openai_tools(),
                "stream": on_chunk is not None,
            }

            if on_chunk:
                payload["tool_stream"] = True

            if on_chunk:
                result = await self._stream_call(url, headers, payload, on_chunk)
            else:
                result = await self._normal_call(url, headers, payload)

            if isinstance(result, dict) and result.get("error"):
                return result["error"]

            if isinstance(result, dict) and result.get("tool_calls"):
                tool_results = await self._handle_tool_calls(result["tool_calls"])
                messages.append(result["assistant_msg"])

                reminder = build_reminder(user_message, round_idx + 1)
                for tr in tool_results:
                    messages.append(tr)
                messages.append({"role": "system", "content": reminder})
                continue
            else:
                _session.add_history(session_id, "user", user_message)
                _session.add_history(session_id, "assistant", result)
                if on_chunk:
                    logger.debug(f"Returning final result (len={len(result)}), streamed={True}")
                return result

        return result if isinstance(result, str) else "Tool call limit reached."

    async def _normal_call(self, url, headers, payload):
        r = await _get_http_client().post(url, headers=headers, json=payload)
        if r.status_code != 200:
            try:
                response_data = r.json()
            except:
                response_data = {"message": r.text[:500]}
            error = handle_api_error(r.status_code, response_data, "GLM API")
            return {"error": error.message}

        data = r.json()

        if "error" in data:
            error = handle_api_error(r.status_code, data, "GLM API")
            return {"error": error.message}

        choices = data.get("choices", [])
        if not choices:
            return "No response from GLM."

        msg = choices[0].get("message", {})
        tool_calls = msg.get("tool_calls", [])

        if tool_calls:
            for tc in tool_calls:
                if "type" not in tc:
                    tc["type"] = "function"
            return {"tool_calls": tool_calls, "assistant_msg": msg}

        content = msg.get("content", "")
        reasoning = msg.get("reasoning_content", "")
        if not content and reasoning:
            return reasoning
        return content if content else "No response from GLM."

    async def _stream_call(self, url, headers, payload, on_chunk):
        full_text = ""
        tool_calls_map = {}

        async with _get_http_client().stream("POST", url, headers=headers, json=payload) as resp:
            try:
                if resp.status_code != 200:
                    body = await resp.aread()
                    error_detail = body.decode("utf-8", errors="replace")[:500]
                    try:
                        response_data = json.loads(error_detail)
                    except:
                        response_data = {"message": error_detail}
                    error = handle_api_error(resp.status_code, response_data, "GLM API")
                    return {"error": error.message}

                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    raw = line[6:].strip()
                    if raw == "[DONE]":
                        break
                    try:
                        evt = json.loads(raw)
                    except json.JSONDecodeError:
                        continue

                    choices = evt.get("choices", [])
                    if not choices:
                        continue

                    delta = choices[0].get("delta", {})
                    finish_reason = choices[0].get("finish_reason", "")

                    reasoning = delta.get("reasoning_content", "")
                    if reasoning:
                        pass

                    content = delta.get("content", "")
                    if content:
                        full_text += content
                        on_chunk(content)

                    tc_list = delta.get("tool_calls", [])
                    for tc in tc_list:
                        idx = tc.get("index", 0)
                        if idx not in tool_calls_map:
                            tool_calls_map[idx] = {"id": tc.get("id", ""), "type": "function", "function": {"name": "", "arguments": ""}}
                        func = tc.get("function", {})
                        if func.get("name"):
                            tool_calls_map[idx]["function"]["name"] = func["name"]
                        if func.get("arguments"):
                            tool_calls_map[idx]["function"]["arguments"] += func["arguments"]

                    if finish_reason == "tool_calls" and tool_calls_map:
                        tcs = [tool_calls_map[k] for k in sorted(tool_calls_map.keys())]
                        for tc in tcs:
                            if "type" not in tc:
                                tc["type"] = "function"
                        return {"tool_calls": tcs, "assistant_msg": {"role": "assistant", "content": None, "tool_calls": tcs}}
            except httpx.HTTPStatusError as e:
                error_detail = e.response.text[:500] if hasattr(e.response, 'text') else str(e)
                error = Error(
                    code=ErrorCode.API_ERROR,
                    message=f"GLM API 错误: {error_detail}",
                    details={"exception_type": "HTTPStatusError"}
                )
                return {"error": error.message}
            except Exception as e:
                error = handle_exception(e, "GLM 流式请求失败")
                return {"error": error.message}

        return full_text if full_text else "No response from GLM."

    async def _handle_tool_calls(self, tool_calls):
        results = []
        for tc in tool_calls:
            func = tc.get("function", {})
            tool_name = func.get("name", "")
            try:
                args = json.loads(func.get("arguments", "{}"))
            except json.JSONDecodeError:
                args = {}

            logger.debug(f"Tool Call: {tool_name}({_sanitize_for_log(args)})")

            tool_func = TOOL_MAP.get(tool_name)
            if tool_func:
                try:
                    result_text = await tool_func(**args)
                except Exception as e:
                    result_text = f"Tool execution error: {type(e).__name__}: {e}"
            else:
                result_text = f"Unknown tool: {tool_name}"

            results.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "content": result_text,
            })
        return results


class GLMAgentExecutor(AgentExecutor):
    def __init__(self):
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        self.agent = GLMAgent(
            api_key=os.getenv("GLM_API_KEY", ""),
            base_url=os.getenv("GLM_BASE_URL", "https://open.bigmodel.cn/api/coding/paas/v4"),
            model=os.getenv("GLM_MODEL", "glm-5.1"),
        )

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)

        await event_queue.enqueue_event(
            TaskStatusUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                status=TaskStatus(
                    state=TaskState.TASK_STATE_WORKING,
                    message=new_text_message("GLM-5.1 is processing..."),
                ),
            )
        )

        user_text = ""
        if context.message and context.message.parts:
            for part in context.message.parts:
                if hasattr(part, "text"):
                    user_text += part.text
                elif hasattr(part, "root") and hasattr(part.root, "text"):
                    user_text += part.root.text

        try:
            result = await self.agent.invoke(user_text)
        except Exception as e:
            traceback.print_exc()
            result = f"GLM Agent 执行错误: {type(e).__name__}: {e}"

        await event_queue.enqueue_event(
            TaskArtifactUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                artifact=new_text_artifact(name="glm_response", text=result),
            )
        )
        await event_queue.enqueue_event(
            TaskStatusUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                status=TaskStatus(state=TaskState.TASK_STATE_COMPLETED),
            )
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise Exception("cancel not supported")
