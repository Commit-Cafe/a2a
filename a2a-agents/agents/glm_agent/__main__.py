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
from agent_executor import GLMAgentExecutor
from starlette.applications import Starlette

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

GLM_AGENT_PORT = int(os.getenv("GLM_AGENT_PORT", "10001"))

skill = AgentSkill(
    id="glm_chat",
    name="GLM-5.1 Chat",
    description="Conversational AI powered by Zhipu GLM-5.1. Excels at Chinese language tasks, knowledge Q&A, content generation, and data analysis.",
    tags=["chat", "chinese", "knowledge", "generation"],
    examples=["帮我分析一下这个数据", "写一篇关于AI的文章", "翻译这段话"],
)

public_agent_card = AgentCard(
    name="GLM-5.1 Agent",
    description="An intelligent agent powered by Zhipu GLM-5.1. Excels at Chinese language understanding, knowledge Q&A, and content generation.",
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
            url=f"http://127.0.0.1:{GLM_AGENT_PORT}",
        )
    ],
    skills=[skill],
)

request_handler = DefaultRequestHandler(
    agent_executor=GLMAgentExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=public_agent_card,
)

routes = []
routes.extend(create_agent_card_routes(public_agent_card))
routes.extend(create_jsonrpc_routes(request_handler, "/"))

app = Starlette(routes=routes)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=GLM_AGENT_PORT)
