import logging
import threading
from typing import Callable, Dict, List, Optional

from ..agent_config import (
    AGENT_META,
    build_auth_header,
    resolve_agent_url,
)
from .agent_registry import AgentRegistry
from .task_analyzer import TaskAnalyzer
from .workflow_engine import WorkflowEngine
from .negotiation_bus import NegotiationBus
from .models import TaskPlan, WorkflowResult, SubTask

logger = logging.getLogger("orchestrator.engine")


def _default_agent_urls() -> List[str]:
    """
    从 agent_config 动态生成默认 Agent URL 列表。

    端口优先级：环境变量 {AGENT_ID}_AGENT_PORT > AGENT_META 默认值。
    阶段 -1 默认 11001-11003；阶段 3 通过环境变量覆盖。
    """
    return [resolve_agent_url(aid) for aid in AGENT_META.keys()]


DEFAULT_AGENT_URLS: List[str] = _default_agent_urls()


class OrchestratorEngine:
    _instance = None
    _instance_lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "OrchestratorEngine":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    @classmethod
    def reset(cls):
        with cls._instance_lock:
            cls._instance = None

    def __init__(self):
        self._registry = AgentRegistry.get_instance()
        self._analyzer = TaskAnalyzer()
        self._engine = WorkflowEngine()
        self._negotiation = NegotiationBus.get_instance()
        self._initialized = False

    async def initialize(self, agent_urls: Optional[List[str]] = None):
        # 端口由 resolve_agent_url 自身根据环境变量解析，这里无需再做 override
        resolved_urls: List[str] = list(agent_urls) if agent_urls else list(DEFAULT_AGENT_URLS)

        # 注册 Auth headers（Bearer Token，阶段 -1 通常为空，阶段 3 自动填充）
        for aid in AGENT_META.keys():
            url = resolve_agent_url(aid)
            headers = build_auth_header(aid)
            if headers:
                self._registry.set_auth_headers(url, headers)

        discovered = await self._registry.discover_all(resolved_urls)
        self._registry.start_health_monitor()
        self._initialized = True
        logger.info(
            f"OrchestratorEngine initialized with {len(discovered)} agents "
            f"(urls={resolved_urls}, auth_headers={sum(1 for v in self._registry._auth_headers_by_url.values() if v)})"
        )

    async def orchestrate(
        self,
        user_message: str,
        session_id: str = "default",
        preferred_agent: Optional[str] = None,
        mode: str = "auto",
        on_progress: Optional[Callable] = None,
    ) -> WorkflowResult:
        if not self._initialized:
            await self.initialize()

        agents = self._registry.get_available()
        if not agents:
            return WorkflowResult(
                plan_id="error", success=False,
                summary="No agents available",
            )

        if on_progress:
            on_progress({"phase": "analyzing", "message": "正在分析任务..."})

        plan = await self._analyzer.analyze(user_message, agents)

        available_ids = [a.agent_id for a in agents]
        plan.suggested_agents = [a for a in plan.suggested_agents if a in available_ids]
        plan.sub_tasks = [
            SubTask(
                task_id=st.task_id, description=st.description,
                assigned_agent=st.assigned_agent if st.assigned_agent in available_ids else None,
                depends_on=st.depends_on, priority=st.priority,
            )
            for st in plan.sub_tasks
        ]
        if not plan.suggested_agents and agents:
            plan.suggested_agents = [agents[0].agent_id]

        if preferred_agent and preferred_agent in available_ids:
            if not plan.suggested_agents or plan.suggested_agents[0] != preferred_agent:
                plan.suggested_agents = [preferred_agent] + [
                    a for a in plan.suggested_agents if a != preferred_agent
                ]
                plan.execution_strategy = "direct"
                plan.task_type = "chat"

        if on_progress:
            on_progress({
                "phase": "plan",
                "plan": {
                    "task_type": plan.task_type,
                    "complexity": plan.complexity,
                    "suggested_agents": plan.suggested_agents,
                    "execution_strategy": plan.execution_strategy,
                    "confidence": plan.confidence,
                    "reasoning": plan.reasoning,
                    "sub_task_count": len(plan.sub_tasks),
                },
            })

        result = await self._engine.execute(plan, on_progress)

        if on_progress:
            on_progress({
                "phase": "completed",
                "plan_id": result.plan_id,
                "success": result.success,
                "summary": result.summary,
            })

        return result

    async def negotiate(
        self,
        topic: str,
        participants: Optional[List[str]] = None,
        max_rounds: int = 5,
        on_progress: Optional[Callable] = None,
    ):
        from .models import NegotiationConfig

        if not participants:
            available = self._registry.get_available()
            participants = [a.agent_id for a in available[:2]]

        config = NegotiationConfig(
            max_rounds=max_rounds,
            topic=topic,
            participants=participants,
        )
        return await self._negotiation.start_negotiation(config, on_progress)

    def get_registry(self) -> AgentRegistry:
        return self._registry

    def get_agents_info(self) -> List[Dict]:
        agents = self._registry.get_all()
        return [
            {
                "agent_id": a.agent_id,
                "name": a.name,
                "url": a.url,
                "description": a.description,
                "tags": a.tags,
                "status": a.status,
                "skills": [
                    {"id": s.skill_id, "name": s.name, "description": s.description, "tags": s.tags}
                    for s in a.skills
                ],
            }
            for a in agents
        ]

    async def health_check(self) -> Dict[str, bool]:
        return await self._registry.health_check_all()
