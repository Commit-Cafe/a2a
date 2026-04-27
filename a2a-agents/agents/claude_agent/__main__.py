import os
import sys

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import uvicorn

from agents import proto_compat  # noqa: F401

from dotenv import load_dotenv

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import (
    create_agent_card_routes,
    create_jsonrpc_routes,
)
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
)
from agent_executor import ClaudeAgentExecutor
from starlette.applications import Starlette

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

CLAUDE_AGENT_PORT = int(os.getenv("CLAUDE_AGENT_PORT", "10000"))

skill = AgentSkill(
    id="claude_chat",
    name="Claude Chat",
    description="General-purpose conversational AI powered by Claude. Capable of complex reasoning, task delegation, analysis, and multi-turn dialogue.",
    tags=["chat", "reasoning", "analysis", "delegation"],
    examples=["Analyze this problem", "Help me plan a project", "Summarize this document"],
)

public_agent_card = AgentCard(
    name="Claude Agent",
    description="An intelligent agent powered by Claude via Anthropic API. Excels at reasoning, analysis, task planning and delegation.",
    version="1.0.0",
    default_input_modes=["text/plain"],
    default_output_modes=["text/plain"],
    capabilities=AgentCapabilities(
        streaming=True,
        extended_agent_card=False,
    ),
    supported_interfaces=[
        AgentInterface(
            protocol_binding="JSONRPC",
            url=f"http://127.0.0.1:{CLAUDE_AGENT_PORT}",
        )
    ],
    skills=[skill],
)

request_handler = DefaultRequestHandler(
    agent_executor=ClaudeAgentExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=public_agent_card,
)

routes = []
routes.extend(create_agent_card_routes(public_agent_card))
routes.extend(create_jsonrpc_routes(request_handler, "/"))

app = Starlette(routes=routes)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=CLAUDE_AGENT_PORT)
