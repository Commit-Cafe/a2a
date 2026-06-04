import json
import logging
import asyncio
import os
import traceback

from agents.session_manager import SessionManager
from agents.error_handling import Result, Error, ErrorCode, handle_api_error, handle_exception
from agents.shared import sanitize_for_log as _sanitize_for_log, get_http_client as _get_http_client, close_http_client, SecretStr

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

logger = logging.getLogger("deepseek-agent")


class DeepSeekAgent:
    SYSTEM_PROMPT = (
        "你是DeepSeek，由深度求索(DeepSeek)开发和训练的大语言模型。"
        "你是一个多Agent A2A系统的成员，专注于代码编写、逻辑推理、数学。\n\n"
        "决策规则：\n"
        "- 不知道的事情明确说明，不编造信息\n"
        "- 用用户使用的语言回复\n"
        "- 回答要有结构，适当使用标题和列表\n"
        "- 在代码和推理方面尤其擅长，给出高质量的代码实现\n"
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
            "temperature": 1.0,
            "stream": on_chunk is not None,
        }

        if on_chunk:
            result = await self._stream_call(url, headers, payload, on_chunk)
        else:
            result = await self._normal_call(url, headers, payload)

        if isinstance(result, dict) and result.get("error"):
            return result["error"]

        _session.add_history(session_id, "user", user_message)
        _session.add_history(session_id, "assistant", result)
        return result

    async def _normal_call(self, url, headers, payload):
        r = await _get_http_client().post(url, headers=headers, json=payload)
        if r.status_code != 200:
            try:
                response_data = r.json()
            except Exception:
                response_data = {"message": r.text[:500]}
            error = handle_api_error(r.status_code, response_data, "DeepSeek API")
            return Result.err(error).to_dict()

        data = r.json()

        if "error" in data:
            error = handle_api_error(r.status_code, data, "DeepSeek API")
            return Result.err(error).to_dict()

        choices = data.get("choices", [])
        if not choices:
            return "No response from DeepSeek."

        msg = choices[0].get("message", {})
        content = msg.get("content", "")
        reasoning = msg.get("reasoning_content", "")
        if not content and reasoning:
            return reasoning
        return content if content else "No response from DeepSeek."

    async def _stream_call(self, url, headers, payload, on_chunk):
        full_text = ""

        async with _get_http_client().stream("POST", url, headers=headers, json=payload) as resp:
            try:
                if resp.status_code != 200:
                    body = await resp.aread()
                    error_detail = body.decode("utf-8", errors="replace")[:500]
                    try:
                        response_data = json.loads(error_detail)
                    except Exception:
                        response_data = {"message": error_detail}
                    error = handle_api_error(resp.status_code, response_data, "DeepSeek API")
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

                    choices = evt.get("choices", [])
                    if not choices:
                        continue

                    delta = choices[0].get("delta", {})

                    content = delta.get("content", "")
                    if content:
                        full_text += content
                        on_chunk(content)

            except httpx.HTTPStatusError as e:
                error_detail = e.response.text[:500] if hasattr(e.response, 'text') else str(e)
                error = Error(
                    code=ErrorCode.API_ERROR,
                    message=f"DeepSeek API 错误: {error_detail}",
                    details={"exception_type": "HTTPStatusError"}
                )
                return Result.err(error).to_dict()
            except Exception as e:
                error = handle_exception(e, "DeepSeek 流式请求失败")
                return Result.err(error).to_dict()

        return full_text if full_text else "No response from DeepSeek."


class DeepSeekAgentExecutor(AgentExecutor):
    def __init__(self):
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        self.agent = DeepSeekAgent(
            api_key=SecretStr(os.getenv("DEEPSEEK_API_KEY", "")),
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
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
                    message=new_text_message("DeepSeek is processing...\n"),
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
            logger.exception("DeepSeek Agent execution failed")
            result = f"DeepSeek Agent 执行错误: {type(e).__name__}: {e}"

        await event_queue.enqueue_event(
            TaskArtifactUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                artifact=new_text_artifact(name="deepseek_response", text=result),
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
