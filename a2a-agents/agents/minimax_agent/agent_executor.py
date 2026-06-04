"""
MiniMax Agent Executor

阶段 -1: 提供与 GLM/DeepSeek 同构的 A2A Server 接入点。
使用 OpenAI 兼容协议（/chat/completions），便于后续切换到 opencode 底座。

环境变量：
    MINIMAX_API_KEY         — API Key
    MINIMAX_BASE_URL        — Base URL（默认 MiniMax 官方）
    MINIMAX_MODEL           — 模型 ID（默认 MiniMax-M3）
    MINIMAX_AGENT_PORT      — A2A 端口（默认 10003）
"""

import json
import logging
import asyncio
import os
import traceback

from agents.session_manager import SessionManager
from agents.error_handling import Result, Error, ErrorCode, handle_api_error, handle_exception
from agents.shared import (
    get_http_client as _get_http_client,
    close_http_client,
    SecretStr,
)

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

logger = logging.getLogger("minimax-agent")


class MiniMaxAgent:
    SYSTEM_PROMPT = (
        "你是 MiniMax（MiniMax-M3），由 MiniMax 训练的大语言模型。"
        "你是一个多 Agent A2A 系统的成员，专注于创意写作和多语言支持。\n\n"
        "决策规则：\n"
        "- 不知道的事情明确说明，不编造信息\n"
        "- 用用户使用的语言回复\n"
        "- 回答要有结构，适当使用标题和列表\n"
        "- 在创意写作和多语言场景尤其擅长\n"
    )

    def __init__(self, api_key, base_url: str, model: str):
        if hasattr(api_key, 'get'):
            self.api_key = api_key.get()
        else:
            self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def close(self):
        await close_http_client()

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

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 16384,
            "stream": on_chunk is not None,
        }

        try:
            if on_chunk:
                result = await self._stream_call(url, headers, payload, on_chunk)
            else:
                result = await self._normal_call(url, headers, payload)
        except Exception as e:
            logger.error(f"MiniMax API 调用失败: {type(e).__name__}: {e}")
            return f"MiniMax Agent 执行错误: {type(e).__name__}: {e}"

        if isinstance(result, dict) and result.get("error"):
            return result["error"]

        _session.add_history(session_id, "user", user_message)
        _session.add_history(session_id, "assistant", str(result))
        return str(result)

    async def _normal_call(self, url, headers, payload):
        payload_no_stream = {k: v for k, v in payload.items() if k != "stream"}
        r = await _get_http_client().post(url, headers=headers, json=payload_no_stream)
        if r.status_code != 200:
            try:
                response_data = r.json()
            except Exception:
                response_data = {"message": r.text[:500]}
            return Result.err(handle_api_error(r.status_code, response_data, "MiniMax API")).to_dict()
        data = r.json()
        if "error" in data:
            return Result.err(handle_api_error(r.status_code, data, "MiniMax API")).to_dict()
        text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return text or "No response from MiniMax."

    async def _stream_call(self, url, headers, payload, on_chunk):
        full_text = ""
        async with _get_http_client().stream("POST", url, headers=headers, json=payload) as resp:
            if resp.status_code != 200:
                body = await resp.aread()
                error_detail = body.decode("utf-8", errors="replace")[:500]
                try:
                    response_data = json.loads(error_detail)
                except Exception:
                    response_data = {"message": error_detail}
                return Result.err(handle_api_error(resp.status_code, response_data, "MiniMax API")).to_dict()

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
                delta = evt.get("choices", [{}])[0].get("delta", {})
                chunk = delta.get("content", "")
                if chunk:
                    full_text += chunk
                    on_chunk(chunk)
        return full_text or "No response from MiniMax."


class MiniMaxAgentExecutor(AgentExecutor):
    def __init__(self):
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        self.agent = MiniMaxAgent(
            api_key=SecretStr(os.getenv("MINIMAX_API_KEY", "")),
            base_url=os.getenv("MINIMAX_BASE_URL", "https://api.minimax.chat/v1"),
            model=os.getenv("MINIMAX_MODEL", "MiniMax-M3"),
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
                    message=new_text_message("MiniMax is processing...\n"),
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
            # M-7 fix: 走 logger 而非 stderr，便于日志系统统一收集
            logger.exception("MiniMax Agent execution failed")
            result = f"MiniMax Agent 执行错误: {type(e).__name__}: {e}"

        await event_queue.enqueue_event(
            TaskArtifactUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                artifact=new_text_artifact(name="minimax_response", text=result),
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
        raise NotImplementedError("cancel not supported")
