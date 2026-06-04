# -*- coding: utf-8 -*-
"""
Orchestrator package — 阶段 -1 单一导出入口

Re-exports the public API of the orchestrator sub-package so that
downstream code can write::

    from agents.orchestrator import OrchestratorEngine, AgentRegistry, TaskPlan
"""

from .agent_registry import AgentRegistry
from .engine import OrchestratorEngine
from .models import (
    AgentInfo,
    AgentSkill,
    NegotiationConfig,
    NegotiationResult,
    SubTask,
    TaskPlan,
    TaskResult,
    WorkflowResult,
)
from .negotiation_bus import NegotiationBus
from .skill_matcher import SkillMatcher
from .task_analyzer import TaskAnalyzer
from .workflow_engine import WorkflowEngine

__all__ = [
    "AgentInfo",
    "AgentRegistry",
    "AgentSkill",
    "NegotiationBus",
    "NegotiationConfig",
    "NegotiationResult",
    "OrchestratorEngine",
    "SkillMatcher",
    "SubTask",
    "TaskAnalyzer",
    "TaskPlan",
    "TaskResult",
    "WorkflowEngine",
    "WorkflowResult",
]
