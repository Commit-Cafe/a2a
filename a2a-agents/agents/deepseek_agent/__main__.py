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
from agent_executor import DeepSeekAgentExecutor
from starlette.applications import Starlette

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

DEEPSEEK_AGENT_PORT = int(os.getenv("DEEPSEEK_AGENT_PORT", "10002"))

skills_list = [
    AgentSkill(
        id="deepseek_coding",
        name="Code Generation & Analysis",
        description="Write, debug, analyze, and optimize code across multiple programming languages. Best for implementation tasks, algorithm design, and code review.",
        tags=["coding", "debugging", "algorithms", "implementation", "technical"],
        examples=["Write a quicksort algorithm in Python", "Debug this function and fix the error", "Optimize this code for performance"],
    ),
    AgentSkill(
        id="deepseek_reasoning",
        name="Logical Reasoning",
        description="Step-by-step logical reasoning, mathematical problem solving, and formal analysis. Strong at structured thinking and proof-based arguments.",
        tags=["reasoning", "math", "logic", "analysis", "technical"],
        examples=["Solve this optimization problem", "Prove this algorithm's time complexity", "Analyze the logical consistency of this argument"],
    ),
    AgentSkill(
        id="deepseek_technical",
        name="Technical Problem Solving",
        description="Solve technical problems including system design, data structures, API design, and DevOps tasks. Provides practical, implementation-ready solutions.",
        tags=["technical", "system-design", "api", "devops", "architecture"],
        examples=["Design a REST API for this use case", "Set up a CI/CD pipeline", "Choose the right data structure for this scenario"],
    ),
    AgentSkill(
        id="deepseek_execution",
        name="Code Execution & Testing",
        description="Execute code in sandbox, run tests, validate outputs, and iterate on implementations until quality standards are met.",
        tags=["execution", "testing", "validation", "iteration"],
        examples=["Run this code and show the output", "Write unit tests for this function", "Validate this implementation against requirements"],
    ),
]

public_agent_card = AgentCard(
    name="DeepSeek Agent",
    description="An intelligent agent powered by DeepSeek. Excels at coding, logical reasoning, mathematical analysis, and technical problem-solving. Best for implementation tasks, algorithm design, and technical challenges.",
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
            url=f"http://127.0.0.1:{DEEPSEEK_AGENT_PORT}",
        )
    ],
    skills=skills_list,
)

request_handler = DefaultRequestHandler(
    agent_executor=DeepSeekAgentExecutor(),
    task_store=InMemoryTaskStore(),
    agent_card=public_agent_card,
)

routes = []
routes.extend(create_agent_card_routes(public_agent_card))
routes.extend(create_jsonrpc_routes(request_handler, "/"))

app = Starlette(routes=routes)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=DEEPSEEK_AGENT_PORT)
