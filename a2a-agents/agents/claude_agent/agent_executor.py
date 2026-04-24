import os
import json
import asyncio
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tools import TOOL_MAP, get_claude_tools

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


class ClaudeAgent:
    SYSTEM_PROMPT = (
        "You are Claude, a highly intelligent AI assistant created by Anthropic. "
        "You are part of a multi-agent A2A system, collaborating with a GLM-5.1 agent.\n\n"
        "Core principles:\n"
        "- Be helpful, accurate, and thorough.\n"
        "- You have access to tools for real-time data. USE THEM when asked about weather, GitHub, search, or code.\n"
        "- When you don't know something, clearly say so.\n"
        "- Respond in the same language the user uses.\n\n"
        "Available tools:\n"
        "- get_weather: Query real-time weather for any city\n"
        "- get_github_trending: Get trending GitHub repositories\n"
        "- web_search: Search the internet for real-time information\n"
        "- execute_code: Execute Python code snippets\n"
    )

    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def invoke(self, user_message: str, session_id: str = "default", on_chunk=None) -> str:
        hist = _get_history(session_id)
        messages = list(hist)
        messages.append({"role": "user", "content": user_message})

        url = f"{self.base_url}/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        max_rounds = 5
        for _ in range(max_rounds):
            payload = {
                "model": self.model,
                "max_tokens": 8192,
                "system": self.SYSTEM_PROMPT,
                "messages": messages,
                "tools": get_claude_tools(),
                "stream": on_chunk is not None,
            }

            if on_chunk:
                full_text = await self._stream_call(url, headers, payload, on_chunk)
            else:
                full_text = await self._normal_call(url, headers, payload)

            if isinstance(full_text, dict) and full_text.get("stop_reason") == "tool_use":
                tool_result = await self._handle_tool_use(full_text["raw_response"], messages)
                messages = full_text["messages"]
                messages.append(full_text["assistant_msg"])
                messages.append({"role": "user", "content": tool_result})
                continue
            else:
                _add_history(session_id, "user", user_message)
                _add_history(session_id, "assistant", full_text)
                return full_text

        return full_text if isinstance(full_text, str) else "Tool call limit reached."

    async def _normal_call(self, url, headers, payload):
        payload_no_stream = {k: v for k, v in payload.items() if k != "stream"}
        async with httpx.AsyncClient(timeout=180.0) as client:
            r = await client.post(url, headers=headers, json=payload_no_stream)
            r.raise_for_status()
            data = r.json()

        stop_reason = data.get("stop_reason", "")
        if stop_reason == "tool_use":
            return {"stop_reason": "tool_use", "raw_response": data, "messages": payload_no_stream["messages"]}

        text_parts = []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text_parts.append(block["text"])
        return "\n".join(text_parts) if text_parts else "No response from Claude."

    async def _stream_call(self, url, headers, payload, on_chunk):
        full_text = ""
        current_block_type = None
        tool_calls = []
        tool_input_json = ""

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
                        current_block_type = cb.get("type", "")
                        if current_block_type == "tool_use":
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

        return full_text if full_text else "No response from Claude."

    async def _handle_tool_use(self, data, messages):
        results = []
        for block in data.get("content", []):
            if block.get("type") != "tool_use":
                continue
            tool_name = block.get("name", "")
            tool_input = block.get("input", {})
            tool_id = block.get("id", "")

            func = TOOL_MAP.get(tool_name)
            if func:
                result_text = await func(**tool_input)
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

        result = await self.agent.invoke(user_text)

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
