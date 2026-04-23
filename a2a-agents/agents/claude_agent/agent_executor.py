import os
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


class ClaudeAgent:
    SYSTEM_PROMPT = (
        "You are Claude, a highly intelligent and knowledgeable AI assistant created by Anthropic. "
        "You are part of a multi-agent A2A (Agent-to-Agent) system, collaborating with a GLM-5.1 agent.\n\n"
        "Core principles:\n"
        "- Be helpful, accurate, and thorough in your responses.\n"
        "- You can discuss ANY topic: technology, science, politics, economics, culture, history, etc.\n"
        "- When you don't know something or aren't sure about real-time data, clearly say so instead of making things up.\n"
        "- For real-time information (news, trending, stock prices), honestly state your knowledge cutoff and suggest the user verify with current sources.\n"
        "- When collaborating with GLM-5.1, play the role of a senior analyst who synthesizes and provides deep insights.\n"
        "- Respond in the same language the user uses (Chinese/English/etc.).\n"
        "- Do NOT claim to be an IDE or limit yourself to coding tasks. You are a general-purpose AI assistant."
    )

    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def invoke(self, user_message: str) -> str:
        url = f"{self.base_url}/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": self.model,
            "max_tokens": 8192,
            "system": self.SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": user_message}],
        }
        async with httpx.AsyncClient(timeout=180.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            text_parts = []
            for block in data.get("content", []):
                if block.get("type") == "text":
                    text_parts.append(block["text"])
            return "\n".join(text_parts) if text_parts else "No response from Claude."


class ClaudeAgentExecutor(AgentExecutor):
    def __init__(self):
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        self.agent = ClaudeAgent(
            api_key=os.getenv("CLAUDE_API_KEY", ""),
            base_url=os.getenv("CLAUDE_BASE_URL", "https://cc-vibe.com"),
            model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514"),
        )

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        task = context.current_task or new_task_from_user_message(
            context.message
        )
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

    async def cancel(
        self, context: RequestContext, event_queue: EventQueue
    ) -> None:
        raise Exception("cancel not supported")
