import json
import logging
import re
import asyncio
import os
import traceback
import threading

from agents.tools import TOOL_MAP, get_claude_tools, build_reminder
from agents.session_manager import SessionManager
from agents.skill_loader import get_skill_loader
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
_native_tools_cache = {}

logger = logging.getLogger("claude-agent")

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


def _build_prompt_tools_description():
    lines = [
        "You have access to the following tools. When you need to use a tool, output EXACTLY in this format:",
        "",
        "<tool_call]",
        '{"name": "tool_name", "arguments": {"param": "value"}}',
        "[/tool_call>",
        "",
        "IMPORTANT RULES:",
        "- When user asks about weather → You MUST use <tool_call] with get_weather. NEVER say you cannot.",
        "- When user asks about GitHub → You MUST use <tool_call] with get_github_trending.",
        "- When user asks to search → You MUST use <tool_call] with web_search.",
        "- When user asks to read a URL → You MUST use <tool_call] with web_fetch.",
        "- When user asks to calculate → You MUST use <tool_call] with execute_code.",
        "- For complex tasks → You MUST use <tool_call] with todo_write first to plan.",
        "- NEVER say you don't have access to tools. You DO have access.",
        "- After receiving tool results, format them nicely for the user.",
        "- Respond in the same language the user uses.",
        "",
        "Available tools:",
    ]
    from agents.tools import TOOL_DEFINITIONS
    for t in TOOL_DEFINITIONS:
        params_desc = ", ".join(
            f'"{p_name}": {p_info.get("description", "")}'
            for p_name, p_info in t["parameters"].get("properties", {}).items()
        )
        req = ", ".join(t["parameters"].get("required", []))
        lines.append(f'- {t["name"]}({params_desc}) — {t["description"]}')
        if req:
            lines.append(f'  Required: {req}')
    return "\n".join(lines)


TOOL_CALL_PATTERN = re.compile(
    r'<tool_call]\s*(\{.*?\})\s*\[/tool_call>',
    re.DOTALL
)


def _extract_tool_calls(text):
    matches = TOOL_CALL_PATTERN.findall(text)
    results = []
    for m in matches:
        try:
            parsed = json.loads(m)
            if isinstance(parsed, dict) and parsed.get("name"):
                results.append(parsed)
        except json.JSONDecodeError:
            pass
    return results


class ClaudeAgent:
    @staticmethod
    def _build_native_system_prompt() -> str:
        """构建包含 skills 索引的 System Prompt"""
        skill_loader = get_skill_loader()
        skills_index = skill_loader.build_skills_index_prompt()

        base_prompt = (
            "You are Claude, a highly intelligent AI assistant created by Anthropic. "
            "You are part of a multi-agent A2A system, collaborating with a GLM-5.1 agent.\n\n"

            "【CRITICAL TOOL USAGE RULES - MUST FOLLOW】\n"
            "You have access to tools for real-time data and task management. You MUST use them:\n\n"

            "Data Retrieval Tools:\n"
            "- get_weather(city) → When user asks about weather for ANY city/location. NEVER say you cannot check weather.\n"
            "- get_github_trending(since, language) → When user asks about GitHub trending repos.\n"
            "- web_search(query) → When user asks to search the internet or check real-time info.\n"
            "- web_fetch(url) → When user asks to read content from a specific URL.\n"
            "- execute_code(code) → When user asks to execute/calculate Python code.\n\n"

            "File Operation Tools (Essential for Programming Collaboration):\n"
            "- read_file(path) → Read file contents\n"
            "- write_file(path, content) → Write file contents\n"
            "- list_directory(path) → List directory contents\n"
            "- run_command(command, cwd) → Execute shell commands (git, npm, python, etc.)\n"
            "- analyze_code(path, language) → Analyze code structure\n\n"

            "Task Planning Tools (for complex multi-step tasks):\n"
            "- todo_write(todos) → Plan and break down complex tasks into steps. Use for ANY task with 3+ steps.\n"
            "- todo_read() → Check current task progress.\n\n"

            "Decision Rules:\n"
            "- For simple queries (weather, search, calculation) → Call the appropriate tool directly.\n"
            "- For programming tasks (write code, modify files) → Use file operation tools.\n"
            "- For complex tasks → First use todo_write to plan, then execute step by step.\n"
            "- DO NOT respond with plain text when a tool call is appropriate. Call the tool FIRST.\n"
            "- After receiving tool results, format them nicely for the user.\n"
            "- NEVER claim you cannot do something if a tool exists for it.\n\n"

            "Communication Style:\n"
            "- Be helpful, accurate, and thorough.\n"
            "- When you truly don't know something (and no tool is available), clearly say so.\n"
            "- Respond in the same language the user uses.\n"
            "- Structure your responses with clear headings and bullet points when appropriate.\n"
        )

        if skills_index:
            return f"{base_prompt}\n\n{skills_index}"
        return base_prompt

    NATIVE_SYSTEM_PROMPT = _build_native_system_prompt.__func__()

    PROMPT_SYSTEM_PROMPT = (
        "You are Claude, a highly intelligent AI assistant created by Anthropic. "
        "You are part of a multi-agent A2A system, collaborating with a GLM-5.1 agent.\n\n"
        + _build_prompt_tools_description()
    )

    def __init__(self, api_key, base_url: str, model: str):
        # 支持 SecretStr 或普通字符串
        if hasattr(api_key, 'get'):
            self.api_key = api_key.get()
        else:
            self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._use_native_tools = None

    async def close(self):
        """关闭共享的 HTTP 客户端"""
        # 清理线程本地的 HTTP 客户端
        if hasattr(_client_local, 'client') and not _client_local.client.is_closed:
            await _client_local.client.aclose()

    async def _detect_native_tools(self):
        cache_key = f"{self.base_url}:{self.model}"
        if cache_key in _native_tools_cache:
            self._use_native_tools = _native_tools_cache[cache_key]
            return self._use_native_tools

        logger.info(f"Detecting native tools support for {cache_key}...")
        url = f"{self.base_url}/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": self.model,
            "max_tokens": 256,
            "system": "Reply with just the word 'hello'.",
            "messages": [{"role": "user", "content": "say hello"}],
            "tools": [{"name": "test_tool", "description": "A test tool", "parameters": {"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}}],
        }

        try:
            r = await _get_http_client().post(url, headers=headers, json=payload)
            if r.status_code == 200:
                data = r.json()
                has_tool_use = any(
                    b.get("type") == "tool_use" for b in data.get("content", [])
                )
                stop_reason = data.get("stop_reason", "")
                if has_tool_use or stop_reason == "tool_use":
                    self._use_native_tools = True
                    logger.info("Native tools: SUPPORTED")
                else:
                    self._use_native_tools = False
                    logger.info(f"Native tools: NOT SUPPORTED (stop_reason={stop_reason}, using prompt-based fallback)")
            else:
                self._use_native_tools = False
                logger.warning(f"Native tools: API returned {r.status_code}, using prompt-based fallback")
        except Exception as e:
            self._use_native_tools = False
            logger.warning(f"Native tools: detection failed ({e}), using prompt-based fallback")

        _native_tools_cache[cache_key] = self._use_native_tools
        return self._use_native_tools

    async def invoke(self, user_message: str, session_id: str = "default", on_chunk=None) -> str:
        if self._use_native_tools is None:
            await self._detect_native_tools()

        if self._use_native_tools:
            return await self._invoke_native(user_message, session_id, on_chunk)
        else:
            return await self._invoke_prompt_based(user_message, session_id, on_chunk)

    async def _invoke_native(self, user_message: str, session_id: str, on_chunk=None) -> str:
        hist = _session.get_history(session_id)
        messages = list(hist)
        messages.append({"role": "user", "content": user_message})

        url = f"{self.base_url}/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        max_rounds = 5
        for round_idx in range(max_rounds):
            payload = {
                "model": self.model,
                "max_tokens": 16384,
                "system": self.NATIVE_SYSTEM_PROMPT,
                "messages": messages,
                "tools": get_claude_tools(),
                "tool_choice": "auto",
                "stream": on_chunk is not None,
            }

            if on_chunk:
                full_text = await self._stream_call(url, headers, payload, on_chunk)
            else:
                full_text = await self._normal_call(url, headers, payload)

            if isinstance(full_text, dict) and full_text.get("error"):
                return full_text["error"]

            if isinstance(full_text, dict) and full_text.get("stop_reason") == "tool_use":
                tool_result = await self._handle_tool_use(full_text["raw_response"], messages)
                messages = full_text["messages"]
                messages.append(full_text["assistant_msg"])

                reminder = build_reminder(user_message, round_idx + 1)
                reminder_content = tool_result + [{"type": "text", "text": reminder}]
                messages.append({"role": "user", "content": reminder_content})
                continue
            else:
                _session.add_history(session_id, "user", user_message)
                _session.add_history(session_id, "assistant", full_text)
                return full_text

        return full_text if isinstance(full_text, str) else "Tool call limit reached."

    async def _invoke_prompt_based(self, user_message: str, session_id: str, on_chunk=None) -> str:
        hist = _session.get_history(session_id)
        messages = list(hist)
        messages.append({"role": "user", "content": user_message})

        url = f"{self.base_url}/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        max_rounds = 5
        for round_idx in range(max_rounds):
            payload = {
                "model": self.model,
                "max_tokens": 16384,
                "system": self.PROMPT_SYSTEM_PROMPT,
                "messages": messages,
                "stream": on_chunk is not None,
            }

            if on_chunk:
                full_text = await self._stream_call(url, headers, payload, on_chunk)
            else:
                full_text = await self._normal_call(url, headers, payload)

            if isinstance(full_text, dict) and full_text.get("error"):
                return full_text["error"]

            if isinstance(full_text, str):
                tool_calls = _extract_tool_calls(full_text)
                if tool_calls:
                    clean_text = TOOL_CALL_PATTERN.sub("", full_text).strip()
                    messages.append({"role": "assistant", "content": clean_text or full_text})

                    for tc in tool_calls:
                        tool_name = tc.get("name", "")
                        tool_args = tc.get("arguments", {})
                        logger.debug(f"Prompt Tool Call: {tool_name}({_sanitize_for_log(tool_args)})")

                        func = TOOL_MAP.get(tool_name)
                        if func:
                            try:
                                result_text = await func(**tool_args)
                            except Exception as e:
                                result_text = f"Tool execution error: {type(e).__name__}: {e}"
                        else:
                            result_text = f"Unknown tool: {tool_name}"

                        reminder = build_reminder(user_message, round_idx + 1)
                        messages.append({
                            "role": "user",
                            "content": f"[Tool Result for {tool_name}]\n{result_text}\n\n{reminder}"
                        })

                    continue
                else:
                    _session.add_history(session_id, "user", user_message)
                    _session.add_history(session_id, "assistant", full_text)
                    return full_text
            else:
                _session.add_history(session_id, "user", user_message)
                _session.add_history(session_id, "assistant", str(full_text))
                return str(full_text)

        return full_text if isinstance(full_text, str) else "Tool call limit reached."

    async def _normal_call(self, url, headers, payload):
        payload_no_stream = {k: v for k, v in payload.items() if k != "stream"}
        r = await _shared_client.post(url, headers=headers, json=payload_no_stream)
        if r.status_code != 200:
            try:
                response_data = r.json()
            except:
                response_data = {"message": r.text[:500]}
            error = handle_api_error(r.status_code, response_data, "Claude API")
            return Result.err(error).to_dict()

        data = r.json()

        if "error" in data:
            error = handle_api_error(r.status_code, data, "Claude API")
            return Result.err(error).to_dict()

        stop_reason = data.get("stop_reason", "")

        if stop_reason == "tool_use":
            assistant_content = data.get("content", [])
            assistant_msg = {"role": "assistant", "content": assistant_content}
            return {
                "stop_reason": "tool_use",
                "raw_response": data,
                "messages": payload_no_stream["messages"],
                "assistant_msg": assistant_msg,
            }

        text_parts = []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text_parts.append(block["text"])
        return "\n".join(text_parts) if text_parts else "No response from Claude."

    async def _stream_call(self, url, headers, payload, on_chunk):
        full_text = ""
        tool_calls = []
        tool_input_json = ""

        async with _get_http_client().stream("POST", url, headers=headers, json=payload) as resp:
            try:
                if resp.status_code != 200:
                    body = await resp.aread()
                    error_detail = body.decode("utf-8", errors="replace")[:500]
                    try:
                        response_data = json.loads(error_detail)
                    except:
                        response_data = {"message": error_detail}
                    error = handle_api_error(resp.status_code, response_data, "Claude API")
                    return Result.err(error).to_dict()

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

                    evt_type = evt.get("type", "")

                    if evt_type == "content_block_delta":
                        delta = evt.get("delta", {})
                        if delta.get("type") == "text_delta":
                            chunk = delta.get("text", "")
                            full_text += chunk
                            on_chunk(chunk)
                        elif delta.get("type") == "input_json_delta":
                            tool_input_json += delta.get("partial_json", "")

                    elif evt_type == "content_block_start":
                        cb = evt.get("content_block", {})
                        if cb.get("type") == "tool_use":
                            tool_calls.append({
                                "id": cb.get("id", ""),
                                "name": cb.get("name", ""),
                                "input": "",
                            })

                    elif evt_type == "message_stop":
                        msg = evt.get("message", evt)
                        stop_reason = msg.get("stop_reason", "")
                        if stop_reason == "tool_use" and tool_calls:
                            for tc in tool_calls:
                                if tool_input_json:
                                    try:
                                        tc["input"] = json.loads(tool_input_json)
                                    except json.JSONDecodeError:
                                        tc["input"] = {}
                            data = {
                                "stop_reason": "tool_use",
                                "content": [{"type": "tool_use", "id": tc["id"], "name": tc["name"], "input": tc["input"]} for tc in tool_calls],
                            }
                            return {"stop_reason": "tool_use", "raw_response": data, "messages": payload["messages"]}

            except httpx.HTTPStatusError as e:
                error_detail = e.response.text[:500] if hasattr(e.response, 'text') else str(e)
                error = Error(
                    code=ErrorCode.API_ERROR,
                    message=f"Claude API 错误: {error_detail}",
                    details={"exception_type": "HTTPStatusError"}
                )
                return Result.err(error).to_dict()
            except Exception as e:
                error = handle_exception(e, "Claude 流式请求失败")
                return Result.err(error).to_dict()

        return full_text if full_text else "No response from Claude."

    async def _handle_tool_use(self, data, messages):
        results = []
        for block in data.get("content", []):
            if block.get("type") != "tool_use":
                continue
            tool_name = block.get("name", "")
            tool_input = block.get("input", {})
            tool_id = block.get("id", "")

            logger.debug(f"Tool Call: {tool_name}({_sanitize_for_log(tool_input)})")

            func = TOOL_MAP.get(tool_name)
            if func:
                try:
                    result_text = await func(**tool_input)
                except Exception as e:
                    result_text = f"Tool execution error: {type(e).__name__}: {e}"
            else:
                result_text = f"Unknown tool: {tool_name}"

            results.append({
                "type": "tool_result",
                "tool_use_id": tool_id,
                "content": result_text,
            })

        return results


class ClaudeAgentExecutor(AgentExecutor):
    def __init__(self):
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        self.agent = ClaudeAgent(
            api_key=os.getenv("CLAUDE_API_KEY", ""),
            base_url=os.getenv("CLAUDE_BASE_URL", "https://cc-vibe.com"),
            model=os.getenv("CLAUDE_MODEL", "claude-opus-4-6"),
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
                    message=new_text_message("Claude is processing..."),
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
            result = f"Claude Agent 执行错误: {type(e).__name__}: {e}"

        await event_queue.enqueue_event(
            TaskArtifactUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                artifact=new_text_artifact(name="claude_response", text=result),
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
