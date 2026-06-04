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
from agent_executor import MiniMaxAgentExecutor
from starlette.applications import Starlette

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

MINIMAX_AGENT_PORT = int(os.getenv("MINIMAX_AGENT_PORT", "10003"))

skills_list = [
    AgentSkill(
        id="minimax_analysis",
        name="Advanced Analysis",
        description="Perform deep analysis, architecture design, and cross-language documentation. Strong in systems thinking and risk assessment.",
        tags=["analysis", "architecture", "english", "planning", "risk"],
        examples=["分析这个系统的架构风险", "Design a scalable microservice"],
    ),
    AgentSkill(
        id="minimax_architecture",
        name="Architecture Design",
        description="Design software architecture, evaluate trade-offs, and produce comprehensive design documents.",
        tags=["architecture", "design", "planning", "system-design"],
        examples=["为这个需求设计系统架构", "评估两种架构方案的优劣"],
    ),
    AgentSkill(
        id="minimax_english",
        name="English Writing",
        description="High-quality English writing, translation, and cross-lingual communication. Strong in technical documentation.",
        tags=["english", "writing", "translation", "documentation"],
        examples=["Write a technical RFC", "Translate and polish this English document"],
    ),
    AgentSkill(
        id="minimax_planning",
        name="Strategic Planning",
        description="Long-term planning, roadmap design, and project decomposition for complex multi-step initiatives.",
        tags=["planning", "strategy", "roadmap", "decomposition"],
        examples=["规划一个 6 个月的研发路线图", "拆解这个大型项目"],
    ),
]

public_agent_card = AgentCard(
    name="MiniMax Agent",
    description="An intelligent agent powered by MiniMax-M3. Excels at advanced analysis, architecture design, English writing, and strategic planning. Best for high-level reasoning tasks and cross-language work.",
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
            url=f"http://127.0.0.1:{MINIMAX_AGENT_PORT}",
        )
    ],
    skills=skills_list,
)

request_handler = DefaultRequestHandler(
    agent_executor=MiniMaxAgentExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=public_agent_card,
)

routes = []
routes.extend(create_agent_card_routes(public_agent_card))
routes.extend(create_jsonrpc_routes(request_handler, "/"))

app = Starlette(routes=routes)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=MINIMAX_AGENT_PORT)
