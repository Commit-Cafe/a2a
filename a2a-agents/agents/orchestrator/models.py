import time
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any


@dataclass
class AgentSkill:
    skill_id: str
    name: str
    description: str
    tags: List[str] = field(default_factory=list)
    examples: List[str] = field(default_factory=list)


@dataclass
class AgentInfo:
    agent_id: str
    name: str
    url: str
    description: str
    skills: List[AgentSkill] = field(default_factory=list)
    capabilities: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    status: str = "available"
    last_health_check: float = 0.0
    raw_card: Optional[Dict] = None

    @property
    def supports_streaming(self) -> bool:
        return self.capabilities.get("streaming", False)

    @property
    def is_available(self) -> bool:
        return self.status == "available"


@dataclass
class SubTask:
    task_id: str
    description: str
    assigned_agent: Optional[str] = None
    depends_on: List[str] = field(default_factory=list)
    priority: int = 0
    status: str = "pending"
    result: Optional[str] = None


@dataclass
class TaskPlan:
    plan_id: str
    task_type: str
    complexity: str
    user_message: str
    required_skills: List[str] = field(default_factory=list)
    suggested_agents: List[str] = field(default_factory=list)
    sub_tasks: List[SubTask] = field(default_factory=list)
    execution_strategy: str = "sequential"
    confidence: float = 0.0
    reasoning: str = ""


@dataclass
class TaskResult:
    task_id: str
    agent_id: str
    success: bool
    content: str
    error: Optional[str] = None
    elapsed_time: float = 0.0


@dataclass
class WorkflowResult:
    plan_id: str
    success: bool
    results: List[TaskResult] = field(default_factory=list)
    summary: str = ""
    total_elapsed: float = 0.0


@dataclass
class NegotiationConfig:
    max_rounds: int = 5
    topic: str = ""
    participants: List[str] = field(default_factory=list)
    summary_agent: Optional[str] = None


@dataclass
class NegotiationResult:
    session_id: str
    rounds: List[Dict[str, str]] = field(default_factory=list)
    summary: str = ""
    consensus_reached: bool = False
