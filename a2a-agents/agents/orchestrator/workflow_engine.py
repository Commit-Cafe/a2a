import asyncio
import logging
import re
import time
import uuid
from typing import Callable, Dict, List, Optional

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

from .models import (
    AgentInfo, TaskPlan, TaskResult, SubTask, WorkflowResult,
    NegotiationConfig, NegotiationResult,
)
from .agent_registry import AgentRegistry
from .skill_matcher import SkillMatcher

logger = logging.getLogger("orchestrator.workflow_engine")

# 阶段 -1: 兜底 Agent 改为配置驱动的"glm"
from ..agent_config import VALID_AGENTS as _VALID_AGENTS
_FALLBACK_AGENT = _VALID_AGENTS[0]  # "glm"


class WorkflowEngine:
    def __init__(self):
        self._registry = AgentRegistry.get_instance()
        self._matcher = SkillMatcher()

    async def execute(
        self,
        plan: TaskPlan,
        on_progress: Optional[Callable] = None,
    ) -> WorkflowResult:
        start_time = time.time()
        results: List[TaskResult] = []

        try:
            strategy = plan.execution_strategy

            if strategy == "direct":
                results = await self._execute_direct(plan, on_progress)
            elif strategy == "sequential":
                results = await self._execute_sequential(plan, on_progress)
            elif strategy == "parallel":
                results = await self._execute_parallel(plan, on_progress)
            elif strategy == "discuss":
                results = await self._execute_discuss(plan, on_progress)
            elif strategy == "workflow":
                results = await self._execute_workflow(plan, on_progress)
            else:
                results = await self._execute_direct(plan, on_progress)

        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            results.append(TaskResult(
                task_id="error", agent_id="orchestrator",
                success=False, content="", error=str(e),
            ))

        elapsed = time.time() - start_time
        summary = self._build_summary(plan, results)

        return WorkflowResult(
            plan_id=plan.plan_id,
            success=all(r.success for r in results),
            results=results,
            summary=summary,
            total_elapsed=elapsed,
        )

    async def _execute_direct(
        self, plan: TaskPlan, on_progress: Optional[Callable]
    ) -> List[TaskResult]:
        from ..agent_config import VALID_AGENTS
        agent_id = plan.suggested_agents[0] if plan.suggested_agents else VALID_AGENTS[0]
        if on_progress:
            on_progress({"phase": "routing", "agent": agent_id, "message": f"选择 {agent_id} 执行任务"})

        result = await self._call_agent(agent_id, plan.user_message, on_progress)
        return [result]

    async def _execute_sequential(
        self, plan: TaskPlan, on_progress: Optional[Callable]
    ) -> List[TaskResult]:
        results = []
        completed: Dict[str, str] = {}

        for sub_task in plan.sub_tasks:
            deps_met = all(d in completed for d in sub_task.depends_on)
            if not deps_met:
                results.append(TaskResult(
                    task_id=sub_task.task_id, agent_id="orchestrator",
                    success=False, content="", error=f"Dependencies not met: {sub_task.depends_on}",
                ))
                continue

            context_parts = []
            for dep_id in sub_task.depends_on:
                if dep_id in completed:
                    context_parts.append(f"[前序任务结果]: {completed[dep_id][:500]}")
            context = "\n\n".join(context_parts)

            prompt = sub_task.description
            if context:
                prompt = f"{context}\n\n当前任务: {sub_task.description}"

            agent_id = sub_task.assigned_agent or (plan.suggested_agents[0] if plan.suggested_agents else _FALLBACK_AGENT)

            if on_progress:
                on_progress({
                    "phase": "sub_task_start",
                    "sub_task": sub_task.description[:100],
                    "agent": agent_id,
                })

            result = await self._call_agent(agent_id, prompt, on_progress)
            result.task_id = sub_task.task_id
            results.append(result)

            if result.success:
                completed[sub_task.task_id] = result.content
                sub_task.status = "completed"
                sub_task.result = result.content
            else:
                sub_task.status = "failed"

        return results

    async def _execute_parallel(
        self, plan: TaskPlan, on_progress: Optional[Callable]
    ) -> List[TaskResult]:
        tasks_no_deps = [st for st in plan.sub_tasks if not st.depends_on]
        tasks_with_deps = [st for st in plan.sub_tasks if st.depends_on]

        results = []

        if tasks_no_deps:
            if on_progress:
                on_progress({
                    "phase": "parallel_start",
                    "count": len(tasks_no_deps),
                    "message": f"并行执行 {len(tasks_no_deps)} 个独立子任务",
                })

            coros = []
            for st in tasks_no_deps:
                agent_id = st.assigned_agent or (plan.suggested_agents[0] if plan.suggested_agents else _FALLBACK_AGENT)
                coros.append(self._call_agent(agent_id, st.description, on_progress))

            parallel_results = await asyncio.gather(*coros, return_exceptions=True)

            completed = {}
            for i, r in enumerate(parallel_results):
                if isinstance(r, Exception):
                    r = TaskResult(
                        task_id=tasks_no_deps[i].task_id, agent_id="orchestrator",
                        success=False, content="", error=str(r),
                    )
                r.task_id = tasks_no_deps[i].task_id
                results.append(r)
                if r.success:
                    completed[tasks_no_deps[i].task_id] = r.content
                    tasks_no_deps[i].status = "completed"

        if tasks_with_deps:
            seq_results = await self._execute_sequential(
                TaskPlan(
                    plan_id=plan.plan_id, task_type=plan.task_type,
                    complexity=plan.complexity, user_message=plan.user_message,
                    required_skills=plan.required_skills,
                    suggested_agents=plan.suggested_agents,
                    sub_tasks=tasks_with_deps,
                    execution_strategy="sequential",
                ),
                on_progress,
            )
            results.extend(seq_results)

        return results

    async def _execute_discuss(
        self, plan: TaskPlan, on_progress: Optional[Callable]
    ) -> List[TaskResult]:
        agents = [a for a in plan.suggested_agents if self._registry.get(a) and self._registry.get(a).is_available]
        if len(agents) < 2:
            agents = [a.agent_id for a in self._registry.get_available()[:3]]

        if len(agents) < 2:
            return await self._execute_direct(plan, on_progress)

        max_rounds = 4
        agent_names = {}
        for aid in agents:
            info = self._registry.get(aid)
            agent_names[aid] = info.name if info else aid

        last_responses: Dict[str, str] = {}
        results = []

        for round_num in range(max_rounds):
            for i, agent_id in enumerate(agents):
                other_idx = (i + 1) % len(agents)
                other_id = agents[other_idx]
                other_name = agent_names.get(other_id, other_id)

                if round_num == 0 and i == 0:
                    prompt = f"请用3-4句话分析以下话题：{plan.user_message}"
                else:
                    all_others = [f"{agent_names.get(aid, aid)}说：{last_responses.get(aid, '（等待发言）')}" for j, aid in enumerate(agents) if j != i]
                    others_text = "\n".join(all_others)
                    is_final = (round_num == max_rounds - 1) and (i == len(agents) - 1)
                    if is_final:
                        prompt = (
                            f"关于「{plan.user_message}」的讨论：\n{others_text}\n\n"
                            f"这是最后一轮发言，请总结陈词。"
                        )
                    else:
                        prompt = (
                            f"关于「{plan.user_message}」的讨论：\n{others_text}\n\n"
                            f"请继续讨论，补充新角度或反驳。"
                        )

                if on_progress:
                    on_progress({
                        "phase": "discuss_round",
                        "round": round_num + 1,
                        "agent": agent_id,
                        "message": f"Round {round_num + 1} - {agent_names.get(agent_id, agent_id)}",
                    })

                result = await self._call_agent(agent_id, prompt)
                results.append(result)
                last_responses[agent_id] = result.content

        return results

    async def _execute_workflow(
        self, plan: TaskPlan, on_progress: Optional[Callable]
    ) -> List[TaskResult]:
        results = []

        phases = [
            ("phase1_understand", "需求理解与分析", plan.suggested_agents[0] if plan.suggested_agents else _FALLBACK_AGENT),
            ("phase2_design", "技术方案设计", plan.suggested_agents[0] if plan.suggested_agents else _FALLBACK_AGENT),
            ("phase3_implement", "编码实现", plan.suggested_agents[-1] if len(plan.suggested_agents) > 1 else "deepseek"),
            ("phase4_review", "审查与总结", plan.suggested_agents[0] if plan.suggested_agents else _FALLBACK_AGENT),
        ]

        prev_result = ""
        for phase_id, phase_name, agent_id in phases:
            if on_progress:
                on_progress({
                    "phase": "workflow_phase",
                    "phase_id": phase_id,
                    "message": f"📋 {phase_name}",
                    "agent": agent_id,
                })

            prompt = f"用户需求: {plan.user_message}\n\n"
            if prev_result:
                prompt += f"前一阶段产出:\n{prev_result[:2000]}\n\n"

            if phase_id == "phase1_understand":
                prompt += "请作为架构师分析需求，输出结构化的需求分析文档。"
            elif phase_id == "phase2_design":
                prompt += "请基于需求分析，设计技术方案，包括架构、技术选型、模块划分。"
            elif phase_id == "phase3_implement":
                prompt += "请基于技术方案，编写核心代码实现。"
            elif phase_id == "phase4_review":
                prompt += "请审查以上所有产出，给出评价、改进建议和最终总结。"

            result = await self._call_agent(agent_id, prompt, on_progress)
            result.task_id = phase_id
            results.append(result)

            if result.success:
                prev_result = result.content
            else:
                prev_result += f"\n\n[错误: {result.error}]"

        return results

    async def _call_agent(
        self,
        agent_id: str,
        message: str,
        on_progress: Optional[Callable] = None,
        _max_retries: int = 2,
        _tried_agents: Optional[List[str]] = None,
    ) -> TaskResult:
        if _tried_agents is None:
            _tried_agents = []
        _tried_agents = list(_tried_agents) + [agent_id]
        info = self._registry.get(agent_id)
        if not info or not info.is_available:
            fallback = self._registry.get_available()
            if fallback:
                agent_id = fallback[0].agent_id
                info = fallback[0]
                if on_progress:
                    on_progress({"phase": "routing", "agent": agent_id, "message": f"降级到 {info.name}"})
            else:
                return TaskResult(
                    task_id="call", agent_id=agent_id,
                    success=False, content="", error=f"Agent '{agent_id}' not found and no fallback",
                )

        start = time.time()
        last_error = None

        # F-3 fix: 透传 Auth headers（Bearer Token），阶段 3 鉴权必需
        # M-2 fix: 使用 shared client 复用连接池
        auth_headers = self._registry.get_auth_headers(info.url)
        from agents.shared import get_shared_client
        client = get_shared_client(timeout=300.0, headers=auth_headers)

        for attempt in range(_max_retries + 1):
            try:
                resolver = A2ACardResolver(httpx_client=client, base_url=info.url)
                card = await resolver.get_agent_card()

                a2a_client = await create_client(
                    agent=card,
                    client_config=ClientConfig(streaming=False, httpx_client=client),
                )

                msg = new_text_message(message, role=Role.ROLE_USER)
                req = SendMessageRequest(message=msg)

                full_text = ""
                async for chunk in a2a_client.send_message(req):
                    text = self._extract_text(chunk)
                    if text:
                        full_text = text

                await a2a_client.close()

                elapsed = time.time() - start
                return TaskResult(
                    task_id="call", agent_id=agent_id,
                    success=True, content=full_text or "No response",
                    elapsed_time=elapsed,
                )
            except Exception as e:
                last_error = e
                elapsed = time.time() - start
                logger.warning(f"Agent call attempt {attempt+1}/{_max_retries+1} failed [{agent_id}]: {e}")

                if attempt < _max_retries:
                    await asyncio.sleep(1.0 * (attempt + 1))
                    continue

        logger.error(f"Agent call failed after {_max_retries+1} attempts [{agent_id}]: {last_error}")

        fallback_agents = [a for a in self._registry.get_available() if a.agent_id not in _tried_agents]
        if fallback_agents:
            fb = fallback_agents[0]
            if on_progress:
                on_progress({"phase": "routing", "agent": fb.agent_id, "message": f"{info.name} 不可用，降级到 {fb.name}"})
            return await self._call_agent(fb.agent_id, message, on_progress, _max_retries=1, _tried_agents=_tried_agents)

        return TaskResult(
            task_id="call", agent_id=agent_id,
            success=False, content="", error=str(last_error),
            elapsed_time=elapsed,
        )

    @staticmethod
    def _extract_text(chunk) -> str:
        from agents.shared import extract_text as _extract
        return _extract(chunk)

    def _build_summary(self, plan: TaskPlan, results: List[TaskResult]) -> str:
        success_count = sum(1 for r in results if r.success)
        total = len(results)
        agents_used = list(set(r.agent_id for r in results if r.success))

        parts = [
            f"任务类型: {plan.task_type}",
            f"执行策略: {plan.execution_strategy}",
            f"成功: {success_count}/{total}",
            f"参与Agent: {', '.join(agents_used)}",
            f"耗时: {sum(r.elapsed_time for r in results):.1f}s",
        ]
        if plan.reasoning:
            parts.insert(0, f"分析: {plan.reasoning}")
        return " | ".join(parts)
