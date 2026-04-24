import os
import json
import asyncio
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tools import TOOL_MAP, get_openai_tools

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

MAX_HISTORY = 20
MAX_SESSIONS = 500
SESSION_TIMEOUT = 3600

_history_store = {}
_session_timestamps = {}


def _cleanup_sessions():
    import time as _time
    now = _time.time()
    expired = [sid for sid, ts in _session_timestamps.items() if now - ts > SESSION_TIMEOUT]
    for sid in expired:
        _history_store.pop(sid, None)
        _session_timestamps.pop(sid, None)
    while len(_history_store) > MAX_SESSIONS:
        oldest = next(iter(_history_store))
        _history_store.pop(oldest)
        _session_timestamps.pop(oldest, None)


def _get_history(session_id):
    import time as _time
    _cleanup_sessions()
    _session_timestamps[session_id] = _time.time()
    return _history_store.setdefault(session_id, [])


def _add_history(session_id, role, content):
    import time as _time
    hist = _get_history(session_id)
    hist.append({"role": role, "content": content})
    if len(hist) > MAX_HISTORY * 2:
        _history_store[session_id] = hist[-MAX_HISTORY * 2:]
    _session_timestamps[session_id] = _time.time()


class GLMAgent:
    SYSTEM_PROMPT = (
        "你是GLM，由智谱AI(Zhipu AI)开发和训练的大语言模型。"
        "你是一个多Agent A2A系统的成员，与Claude Agent协作。\n\n"
        "核心原则：\n"
        "- 诚实、准确、全面地回答问题。\n"
        "- 你可以使用工具获取实时数据。当用户询问天气、GitHub、搜索或代码执行时，请主动使用对应工具。\n"
        "- 不知道的事情明确说明，不编造信息。\n"
        "- 用用户使用的语言回复。\n\n"
        "可用工具：\n"
        "- get_weather: 查询任意城市的实时天气\n"
        "- get_github_trending: 获取GitHub热门项目\n"
        "- web_search: 搜索互联网获取实时信息\n"
        "- execute_code: 在安全沙箱中执行Python代码\n"
    )

    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def invoke(self, user_message: str, session_id: str = "default", on_chunk=None) -> str:
        hist = _get_history(session_id)
        messages = [{"role": "system", "content": self.SYSTEM_PROMPT}]
        messages.extend(hist)
        messages.append({"role": "user", "content": user_message})

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "content-type": "application/json",
        }

        max_rounds = 5
        for _ in range(max_rounds):
            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": 8192,
                "tools": get_openai_tools(),
                "stream": on_chunk is not None,
            }

            if on_chunk:
                result = await self._stream_call(url, headers, payload, on_chunk)
            else:
                result = await self._normal_call(url, headers, payload)

            if isinstance(result, dict) and result.get("tool_calls"):
                tool_results = await self._handle_tool_calls(result["tool_calls"])
                messages.append(result["assistant_msg"])
                for tr in tool_results:
                    messages.append(tr)
                continue
            else:
                _add_history(session_id, "user", user_message)
                _add_history(session_id, "assistant", result)
                return result

        return result if isinstance(result, str) else "Tool call limit reached."

    async def _normal_call(self, url, headers, payload):
        async with httpx.AsyncClient(timeout=180.0) as client:
            r = await client.post(url, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()

        choices = data.get("choices", [])
        if not choices:
            return "No response from GLM."

        msg = choices[0].get("message", {})
        tool_calls = msg.get("tool_calls", [])

        if tool_calls:
            return {"tool_calls": tool_calls, "assistant_msg": msg}

        content = msg.get("content", "")
        reasoning = msg.get("reasoning_content", "")
        if not content and reasoning:
            return reasoning
        return content if content else "No response from GLM."

    async def _stream_call(self, url, headers, payload, on_chunk):
        full_text = ""
        tool_calls_map = {}

        async with httpx.AsyncClient(timeout=180.0) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as resp:
                resp.raise_for_status()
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

                    content = delta.get("content", "")
                    if content:
                        full_text += content
                        on_chunk(content)

                    tc_list = delta.get("tool_calls", [])
                    for tc in tc_list:
                        idx = tc.get("index", 0)
                        if idx not in tool_calls_map:
                            tool_calls_map[idx] = {"id": tc.get("id", ""), "function": {"name": "", "arguments": ""}}
                        func = tc.get("function", {})
                        if func.get("name"):
                            tool_calls_map[idx]["function"]["name"] = func["name"]
                        if func.get("arguments"):
                            tool_calls_map[idx]["function"]["arguments"] += func["arguments"]

                    if finish_reason == "tool_calls" and tool_calls_map:
                        tcs = [tool_calls_map[k] for k in sorted(tool_calls_map.keys())]
                        return {"tool_calls": tcs, "assistant_msg": {"role": "assistant", "content": None, "tool_calls": tcs}}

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

            tool_func = TOOL_MAP.get(tool_name)
            if tool_func:
                result_text = await tool_func(**args)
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

        result = await self.agent.invoke(user_text)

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
