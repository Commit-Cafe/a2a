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

skills_list = [
    AgentSkill(
        id="glm_chinese",
        name="Chinese Language Expert",
        description="Expert in Chinese language understanding, content generation, translation, and knowledge Q&A. Best for Chinese-language tasks and local market insights.",
        tags=["chinese", "generation", "translation", "knowledge", "qa"],
        examples=["帮我写一篇关于AI的文章", "翻译这段英文到中文"],
    ),
    AgentSkill(
        id="glm_content",
        name="Content Generation",
        description="Generate articles, reports, marketing copy, and creative content with high quality. Strong at structured writing and data-driven narratives.",
        tags=["generation", "writing", "content", "creative"],
        examples=["写一个产品推广文案", "生成一份市场分析报告"],
    ),
    AgentSkill(
        id="glm_knowledge",
        name="Knowledge Q&A",
        description="Answer knowledge questions across domains with accuracy. Particularly strong in Chinese internet ecosystem, domestic technology landscape, and regional insights.",
        tags=["knowledge", "qa", "chinese", "ecosystem"],
        examples=["分析一下国内AI行业的现状", "介绍中国新能源发展"],
    ),
    AgentSkill(
        id="glm_discussion",
        name="Multi-perspective Discussion",
        description="Provide alternative perspectives in discussions, challenge assumptions from Chinese market/ecosystem viewpoint, and contribute unique angles to collaborative analysis.",
        tags=["discussion", "perspective", "chinese-ecosystem", "debate"],
        examples=["从中文生态角度补充分析", "对技术方案提出质疑"],
    ),
]

public_agent_card = AgentCard(
    name="GLM-5.1 Agent",
    description="An intelligent agent powered by Zhipu GLM-5.1. Excels at Chinese language understanding, content generation, knowledge Q&A, and providing Chinese ecosystem perspectives. Best for Chinese-language tasks and domestic market insights.",
    version="2.0.0",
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
    skills=skills_list,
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
