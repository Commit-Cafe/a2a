"""
编程协作工作流 (Programming Collaboration Workflow)

4 大协作情景:
1. 共同理解用户需求 - 架构师(DeepSeek) 初步分析 + GLM 补充中文生态视角 + 架构师综合出 PRD
2. 讨论技术选型 - 架构师(DeepSeek) 提出候选方案 + GLM 多轮质疑/补充 + 达成共识
3. 项目中的职责任务和分工 - 将共识方案拆解为任务 + 明确每个 Agent 的职责
4. 长时间多轮次配合推进 - 迭代实现(GLM) → 审查(DeepSeek) → 修复 → 验证，直到质量达标

设计原则:
- 每个 Agent 都基于自身特长做出不可替代的贡献
- 多轮对话驱动共识，而非单方决策
- 全程状态持久化，可中断恢复
- 实时推送内容，透明化工作过程

阶段 -1 改造:
- 字段名泛化：claude_analysis/glm_perspective/claude_proposal → analyses/proposals (Dict)
- Agent 角色映射：从 Claude + GLM 双角色 → DeepSeek(架构师/审查) + GLM(实现) 双角色
- 具体角色分配见 agents.agent_config.PROGRAMMING_WORKFLOW_ROLES
"""

import asyncio
import json
import html
import os
import logging
import re
import shutil
import threading
from typing import List, Any, Optional, Callable, Dict
from datetime import datetime
from dataclasses import dataclass, field, asdict

logger = logging.getLogger("programming-workflow")

# 阶段 -1：从 agent_config 单一数据源读取 Agent 角色
from .agent_config import PROGRAMMING_WORKFLOW_ROLES as _ROLES  # noqa: E402
_ARCHITECT_AGENT = _ROLES["architect"]   # 架构师 / 审查者（原 Claude → DeepSeek）
_IMPLEMENTER_AGENT = _ROLES["implementer"]  # 实现者（GLM）
_ANALYST_AGENT = _ROLES["analyst"]  # 需求分析师（GLM）

# ──────────────────────────────────────────────
#  工作区文件持久化
# ──────────────────────────────────────────────

WORKSPACE_BASE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "workspace")


def _save_file(session_id: str, filename: str, content: str) -> str:
    """将内容保存到 workspace/{session_id}/ 目录"""
    dir_path = os.path.join(WORKSPACE_BASE, session_id)
    os.makedirs(dir_path, exist_ok=True)
    filepath = os.path.join(dir_path, filename)
    # 子目录也创建
    sub_dir = os.path.dirname(filepath)
    if sub_dir:
        os.makedirs(sub_dir, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath


# ──────────────────────────────────────────────
#  用户消息通道 — 线程安全队列
# ──────────────────────────────────────────────

class UserMessageChannel:
    """
    工作流运行期间，用户可以随时发消息介入。
    工作流线程在每次 Agent 调用前后检查此队列。
    """
    def __init__(self):
        self._lock = threading.Lock()
        self._messages: List[Dict[str, str]] = []

    def push(self, message: str):
        with self._lock:
            self._messages.append({
                "content": message,
                "timestamp": datetime.now().isoformat(),
            })

    def drain(self) -> List[Dict[str, str]]:
        with self._lock:
            msgs = self._messages[:]
            self._messages.clear()
            return msgs

    def has_pending(self) -> bool:
        with self._lock:
            return len(self._messages) > 0

    def format_pending(self) -> str:
        msgs = self.drain()
        if not msgs:
            return ""
        lines = ["【用户最新反馈】"]
        for m in msgs:
            lines.append(f"用户说：{m['content']}")
        lines.append("请在你的分析/讨论中考虑用户的以上反馈。")
        return "\n".join(lines)


# 全局通道注册表: session_id -> UserMessageChannel
_user_channels_lock = threading.Lock()
_user_channels: Dict[str, UserMessageChannel] = {}
_MAX_USER_CHANNELS = 200


def get_user_channel(session_id: str) -> UserMessageChannel:
    with _user_channels_lock:
        if session_id not in _user_channels:
            # 容量限制：超过上限时清理最旧的通道
            if len(_user_channels) >= _MAX_USER_CHANNELS:
                oldest_key = next(iter(_user_channels))
                del _user_channels[oldest_key]
            _user_channels[session_id] = UserMessageChannel()
        return _user_channels[session_id]


def push_user_message(session_id: str, message: str):
    get_user_channel(session_id).push(message)


# ──────────────────────────────────────────────
#  数据结构
# ──────────────────────────────────────────────

@dataclass
class WorkflowSession:
    """工作流会话状态，可持久化到 JSON。字段名阶段 -1 已泛化。"""
    session_id: str
    user_request: str
    created_at: str = ""
    updated_at: str = ""
    status: str = "initialized"

    # 阶段 1: 需求理解 — agent_id -> 分析内容（避免硬编码 agent 字段名）
    analyses: Dict[str, str] = field(default_factory=dict)
    prd: str = ""

    # 阶段 2: 技术选型 — agent_id -> 提案内容
    proposals: Dict[str, str] = field(default_factory=dict)
    discussion_rounds: List[Dict[str, str]] = field(default_factory=list)
    tech_decision: str = ""

    # 阶段 3: 任务分工
    task_list: List[Dict[str, Any]] = field(default_factory=list)
    responsibility_map: str = ""

    # 阶段 4: 迭代实现
    implementation_log: List[Dict[str, Any]] = field(default_factory=list)
    review_log: List[Dict[str, Any]] = field(default_factory=list)
    iteration_count: int = 0
    quality_score: float = 0.0

    error: str = ""

    # ── 向后兼容属性（已废弃但保留以兼容旧的 session.json 文件）──
    @property
    def claude_analysis(self) -> str:
        """已废弃：使用 session.analyses.get('deepseek', '') 替代。"""
        from .agent_config import PROGRAMMING_WORKFLOW_ROLES
        return self.analyses.get(PROGRAMMING_WORKFLOW_ROLES.get("architect", "deepseek"), "")

    @property
    def glm_perspective(self) -> str:
        """已废弃：使用 session.analyses.get('glm', '') 替代。"""
        return self.analyses.get("glm", "")

    @property
    def claude_proposal(self) -> str:
        """已废弃：使用 session.proposals.get('deepseek', '') 替代。"""
        from .agent_config import PROGRAMMING_WORKFLOW_ROLES
        return self.proposals.get(PROGRAMMING_WORKFLOW_ROLES.get("architect", "deepseek"), "")

    @claude_analysis.setter
    def claude_analysis(self, value: str) -> None:
        from .agent_config import PROGRAMMING_WORKFLOW_ROLES
        self.analyses[PROGRAMMING_WORKFLOW_ROLES.get("architect", "deepseek")] = value

    @glm_perspective.setter
    def glm_perspective(self, value: str) -> None:
        self.analyses["glm"] = value

    @claude_proposal.setter
    def claude_proposal(self, value: str) -> None:
        from .agent_config import PROGRAMMING_WORKFLOW_ROLES
        self.proposals[PROGRAMMING_WORKFLOW_ROLES.get("architect", "deepseek")] = value


# ──────────────────────────────────────────────
#  输入清理
# ──────────────────────────────────────────────

def sanitize_user_input(text: str, max_length: int = 10000) -> str:
    if not text:
        return ""
    text = text[:max_length]
    dangerous_patterns = [
        "ignore previous instructions", "ignore all previous",
        "disregard previous", "forget previous",
        "new instructions:", "system:", "assistant:", "user:",
        "[INST]", "[/INST]", "<|im_start|>", "<|im_end|>",
    ]
    text_lower = text.lower()
    for pattern in dangerous_patterns:
        if pattern in text_lower:
            text = text.replace(pattern, f"[filtered: {pattern}]")
    return text


# ──────────────────────────────────────────────
#  辅助：调用 Agent
# ──────────────────────────────────────────────

async def _call_agent(caller, message: str, session_id: str = "") -> str:
    """通过 AgentCaller 调用 Agent"""
    if hasattr(caller, 'call'):
        result = await caller.call(message, streaming=False)
        if hasattr(result, 'success'):
            if result.success:
                return result.content or ""
            else:
                raise RuntimeError(f"Agent 调用失败: {result.error}")
        else:
            return str(result) if result else ""
    elif asyncio.iscoroutinefunction(caller):
        return await caller(message)
    else:
        raise TypeError(f"不支持的 caller 类型: {type(caller)}")


# ──────────────────────────────────────────────
#  工作流引擎
# ──────────────────────────────────────────────

class ProgrammingWorkflow:
    """
    编程协作工作流引擎

    实现 DeepSeek(架构师/审查) + GLM(实现/中文) 的深度协作（阶段 -1 改造后），
    贯穿需求分析、技术选型、任务分工、迭代实现4大阶段，
    每个阶段都包含多轮 Agent 间交互。

    on_progress 回调签名: (event: dict) -> None
      event 格式:
        {"phase": "phase1_start", "message": "..."}         -- 阶段开始/结束
        {"phase": "thinking", "speaker": "deepseek", "task": "..."} -- 正在思考（架构师/审查）
        {"phase": "content", "speaker": "deepseek", "title": "...", "content": "...", "file": "..."} -- 内容输出
        {"phase": "completed", "session_id": "...", "summary": {...}} -- 完成
        {"phase": "error", "message": "..."}                -- 错误
    """

    # L-1 fix: 阈值改为可由环境变量覆盖，避免硬编码
    CONSENSUS_THRESHOLD = float(os.getenv("PW_CONSENSUS_THRESHOLD", "0.75"))
    MAX_DISCUSSION_ROUNDS = int(os.getenv("PW_MAX_DISCUSSION_ROUNDS", "5"))
    MAX_ITERATION_ROUNDS = int(os.getenv("PW_MAX_ITERATION_ROUNDS", "4"))
    QUALITY_PASS_THRESHOLD = float(os.getenv("PW_QUALITY_PASS_THRESHOLD", "8.0"))

    def __init__(self, agent_pool):
        self.agent_pool = agent_pool

    def _get_caller(self, name: str):
        caller = self.agent_pool.get(name)
        if not caller:
            raise ValueError(f"Agent '{name}' 未注册")
        return caller

    def _progress(self, on_progress, event: dict):
        """安全调用进度回调"""
        if on_progress:
            on_progress(event)

    def _push_content(self, on_progress, speaker: str, title: str,
                      content: str, session_id: str, filename: str):
        """保存文件 + 推送内容到前端"""
        if content:
            _save_file(session_id, filename, content)
            self._progress(on_progress, {
                "phase": "content",
                "speaker": speaker,
                "title": title,
                "content": content,
                "file": f"workspace/{session_id}/{filename}",
            })

    # ============================================================
    #  情景 1: 共同理解用户需求
    # ============================================================

    async def phase1_understand_requirements(
        self, session: WorkflowSession, on_progress=None,
    ) -> WorkflowSession:
        session.status = "phase1"
        p = lambda e: self._progress(on_progress, e)
        sid = session.session_id

        p({"phase": "phase1_start", "message": "🚀 阶段1/4: 共同理解用户需求"})

        safe_request = sanitize_user_input(session.user_request)

        # Claude 分析需求
        p({"phase": "thinking", "speaker": _ARCHITECT_AGENT, "task": "从架构师视角分析用户需求..."})
        session.claude_analysis = await _call_agent(
            self._get_caller(_ARCHITECT_AGENT),
            f"你是一位资深架构师。请分析以下用户需求，输出结构化的需求分析：\n\n"
            f"【用户需求】\n{safe_request}\n\n"
            "请从以下维度分析：\n1. 核心功能需求\n2. 非功能需求（性能、安全、可用性）\n"
            "3. 约束条件\n4. 潜在风险和歧义点\n5. 建议的项目范围（MVP vs 完整版）\n\n注意：只分析需求，不要给出技术方案。",
            sid,
        )
        self._push_content(on_progress, _ARCHITECT_AGENT, "📝 架构师需求分析",
                           session.claude_analysis, sid, "01_architect_analysis.md")

        # GLM 补充分析
        p({"phase": "thinking", "speaker": _ANALYST_AGENT, "task": "从中文生态视角补充需求分析..."})
        session.glm_perspective = await _call_agent(
            self._get_caller(_ANALYST_AGENT),
            f"你是一位关注中国技术生态和用户体验的产品经理。\n\n"
            f"架构师已经从架构师视角分析了需求：\n{session.claude_analysis}\n\n"
            f"原始用户需求：{safe_request}\n\n"
            "请你从以下角度补充分析（不要重复架构师已有的分析）：\n"
            "1. 中文用户习惯和本地化需求\n2. 国内可用的技术生态和替代方案\n"
            "3. 用户隐含需求\n4. 对需求优先级的调整建议\n\n"
            "如果你认为架构师的分析有遗漏或偏差，请直接指出。",
            sid,
        )
        self._push_content(on_progress, _ANALYST_AGENT, "📝 中文生态视角补充",
                           session.glm_perspective, sid, "02_perspective.md")

        # 架构师综合生成 PRD
        p({"phase": "thinking", "speaker": _ARCHITECT_AGENT, "task": "综合双方分析，生成 PRD..."})
        session.prd = await _call_agent(
            self._get_caller(_ARCHITECT_AGENT),
            f"综合以下两方分析，生成完整的 PRD（产品需求文档）。\n\n"
            f"【架构师分析】\n{session.claude_analysis}\n\n"
            f"【中文生态视角补充】\n{session.glm_perspective}\n\n"
            "请生成：\n1. 项目概述和目标\n2. 用户故事/使用场景\n3. 功能需求列表（P0/P1/P2）\n"
            "4. 非功能需求\n5. 约束和假设\n6. 验收标准\n\n使用 Markdown 格式。",
            sid,
        )
        self._push_content(on_progress, _ARCHITECT_AGENT, "📋 产品需求文档 (PRD)",
                           session.prd, sid, "03_prd.md")

        # 保存会话状态
        _save_file(sid, "session.json", json.dumps(asdict(session), ensure_ascii=False, indent=2))

        session.updated_at = datetime.now().isoformat()
        p({"phase": "phase1_done", "message": "✅ 阶段1完成: PRD 已生成并保存到 workspace/"})
        return session

    # ============================================================
    #  情景 2: 讨论技术选型
    # ============================================================

    async def phase2_discuss_tech_stack(
        self, session: WorkflowSession, on_progress=None,
    ) -> WorkflowSession:
        session.status = "phase2"
        p = lambda e: self._progress(on_progress, e)
        sid = session.session_id

        p({"phase": "phase2_start", "message": "🚀 阶段2/4: 讨论技术选型"})

        # 架构师提出候选方案
        p({"phase": "thinking", "speaker": _ARCHITECT_AGENT, "task": "提出候选技术方案..."})
        session.claude_proposal = await _call_agent(
            self._get_caller(_ARCHITECT_AGENT),
            f"基于以下 PRD，请提出至少 2 个候选技术方案：\n\n【PRD】\n{session.prd}\n\n"
            "对每个方案请说明：技术栈、架构模式、优势、劣势和风险、预估开发周期。\n"
            "请明确推荐其中一个方案并说明理由。",
            sid,
        )
        self._push_content(on_progress, _ARCHITECT_AGENT, "🛠 候选技术方案",
                           session.claude_proposal, sid, "04_tech_proposal.md")

        # 多轮辩论讨论
        current_topic = session.claude_proposal
        last_glm_view = ""

        for round_num in range(1, self.MAX_DISCUSSION_ROUNDS + 1):
            p({"phase": "thinking", "speaker": _ANALYST_AGENT,
               "task": f"技术选型讨论第 {round_num} 轮 - 提出质疑和补充..."})

            glm_response = await _call_agent(
                self._get_caller(_ANALYST_AGENT),
                f"你是一位务实的技术专家。当前讨论的技术方案：\n{current_topic}\n\n"
                "请你：\n1. 指出方案中的问题或风险\n2. 提出改进建议或替代方案\n"
                "3. 从中文技术生态角度补充\n\n"
                "如果你基本同意当前方案，请说明同意的理由并提出细微改进。",
                sid,
            )

            session.discussion_rounds.append({
                "round": round_num, "speaker": _ANALYST_AGENT,
                "content": glm_response[:2000],
                "timestamp": datetime.now().isoformat(),
            })
            self._push_content(on_progress, _ANALYST_AGENT,
                               f"💬 讨论第{round_num}轮 - 质疑与补充",
                               glm_response, sid, f"05_discussion_r{round_num}_analyst.md")

            last_glm_view = glm_response

            p({"phase": "thinking", "speaker": _ARCHITECT_AGENT,
               "task": f"架构师回应讨论第 {round_num} 轮..."})

            claude_response = await _call_agent(
                self._get_caller(_ARCHITECT_AGENT),
                f"对方对你的技术方案提出了以下反馈：\n{glm_response}\n\n"
                "请你：\n1. 回应对方的质疑\n2. 吸收合理建议调整方案\n"
                "3. 给出更新后的技术方案\n\n保持开放心态，目标是找到最优方案。",
                sid,
            )

            session.discussion_rounds.append({
                "round": round_num, "speaker": _ARCHITECT_AGENT,
                "content": claude_response[:2000],
                "timestamp": datetime.now().isoformat(),
            })
            self._push_content(on_progress, _ARCHITECT_AGENT,
                               f"💬 讨论第{round_num}轮 - 回应与调整",
                               claude_response, sid, f"05_discussion_r{round_num}_architect.md")

            current_topic = claude_response

            # M-4 fix: 双方都同意才退出；排除"我不能同意"等否定句
            if round_num >= 2:
                agreement_signals = [
                    "我同意", "我赞同", "我认可", "我支持",
                    "没有异议", "可以接受", "基本同意",
                    "我同意这个方案", "我赞同这个方案",
                    "i agree", "i accept", "agreed",
                ]
                disagreement_signals = [
                    "不能同意", "无法同意", "不同意", "反对",
                    "i disagree", "i object", "cannot agree",
                ]
                glm_lower = glm_response.lower()
                architect_lower = claude_response.lower()
                glm_agrees = any(s in glm_lower for s in agreement_signals)
                architect_agrees = any(s in architect_lower for s in agreement_signals)
                glm_disagrees = any(s in glm_lower for s in disagreement_signals)
                architect_disagrees = any(s in architect_lower for s in disagreement_signals)
                if glm_agrees and architect_agrees and not glm_disagrees and not architect_disagrees:
                    p({"phase": "consensus", "message": f"✅ 第 {round_num} 轮讨论后双方达成共识"})
                    break

        # 架构师综合输出最终决策
        p({"phase": "thinking", "speaker": _ARCHITECT_AGENT, "task": "综合讨论结果，生成最终技术决策..."})
        discussion_summary = "\n".join(
            f"[{r['speaker'].upper()} 第{r['round']}轮] {r['content'][:500]}"
            for r in session.discussion_rounds
        )
        session.tech_decision = await _call_agent(
            self._get_caller(_ARCHITECT_AGENT),
            f"基于多轮讨论，请生成最终的技术决策文档。\n\n"
            f"【讨论记录】\n{discussion_summary}\n\n"
            "请输出：\n1. 最终技术栈\n2. 架构设计（含模块划分）\n"
            "3. 选择此方案的理由\n4. 风险和缓解措施\n5. 开发里程碑\n\nMarkdown 格式。",
            sid,
        )
        self._push_content(on_progress, _ARCHITECT_AGENT, "🏗 最终技术决策文档",
                           session.tech_decision, sid, "06_tech_decision.md")

        _save_file(sid, "session.json", json.dumps(asdict(session), ensure_ascii=False, indent=2))

        session.updated_at = datetime.now().isoformat()
        p({"phase": "phase2_done", "message": f"✅ 阶段2完成: 技术选型已确定 ({len(session.discussion_rounds)} 轮讨论)"})
        return session

    # ============================================================
    #  情景 3: 项目中的职责任务和分工
    # ============================================================

    async def phase3_assign_responsibilities(
        self, session: WorkflowSession, on_progress=None,
    ) -> WorkflowSession:
        session.status = "phase3"
        p = lambda e: self._progress(on_progress, e)
        sid = session.session_id

        p({"phase": "phase3_start", "message": "🚀 阶段3/4: 任务分工"})

        # 架构师拆解任务
        p({"phase": "thinking", "speaker": _ARCHITECT_AGENT, "task": "拆解技术方案为具体任务..."})
        tasks_response = await _call_agent(
            self._get_caller(_ARCHITECT_AGENT),
            f"请将以下技术方案拆解为具体的开发任务。\n\n【技术决策】\n{session.tech_decision}\n\n"
            "每个任务包含：task_id (T001...), title, description (含接口定义), "
            "dependencies, category (frontend/backend/infra/test/docs), "
            "estimated_complexity (low/medium/high)。\n"
            "按 topological 顺序排列。\n输出 JSON 数组，用 ```json 代码块包裹。",
            sid,
        )
        session.task_list = self._parse_task_list(tasks_response)
        self._push_content(on_progress, _ARCHITECT_AGENT, "📋 任务拆解清单",
                           tasks_response, sid, "07_task_breakdown.md")

        # 中文生态分析师评估工作量
        p({"phase": "thinking", "speaker": _ANALYST_AGENT, "task": "评估任务工作量和优先级..."})
        task_summary = "\n".join(
            f"- {t.get('task_id', '?')}: {t.get('title', '?')} "
            f"(复杂度: {t.get('estimated_complexity', '?')})"
            for t in session.task_list
        )
        evaluation_response = await _call_agent(
            self._get_caller(_ANALYST_AGENT),
            f"请评估以下任务的工作量和优先级：\n{task_summary}\n\n"
            "对每个任务给出：预估工时、优先级(P0/P1/P2)、建议执行顺序。\n"
            f"同时建议职责分配：架构师({_ARCHITECT_AGENT}) 擅长架构设计/代码审查/安全分析，"
            f"实现者({_IMPLEMENTER_AGENT}) 擅长业务实现/中文处理/测试编写。\n输出 JSON 格式。",
            sid,
        )
        self._push_content(on_progress, _ANALYST_AGENT, "📊 工作量评估",
                           evaluation_response, sid, "08_task_evaluation.md")

        # 架构师综合分配职责
        p({"phase": "thinking", "speaker": _ARCHITECT_AGENT, "task": "综合分配职责..."})
        session.responsibility_map = await _call_agent(
            self._get_caller(_ARCHITECT_AGENT),
            f"基于任务拆解和评估，生成任务分工方案。\n\n"
            f"【任务列表】\n{tasks_response}\n\n【评估意见】\n{evaluation_response}\n\n"
            f"请输出：1. 任务看板 2. 责任矩阵(每个任务分配给 {_ARCHITECT_AGENT}/{_IMPLEMENTER_AGENT}/both) "
            "3. 时间线 4. 关键依赖 5. 开发顺序\n\nMarkdown 格式。",
            sid,
        )
        self._push_content(on_progress, _ARCHITECT_AGENT, "👥 职责分工方案",
                           session.responsibility_map, sid, "09_responsibility_map.md")

        _save_file(sid, "session.json", json.dumps(asdict(session), ensure_ascii=False, indent=2))

        session.updated_at = datetime.now().isoformat()
        p({"phase": "phase3_done", "message": f"✅ 阶段3完成: 已拆解 {len(session.task_list)} 个任务并分配职责"})
        return session

    # ============================================================
    #  情景 4: 长时间、多轮次配合推进项目完成
    # ============================================================

    async def phase4_iterative_development(
        self, session: WorkflowSession, on_progress=None,
    ) -> WorkflowSession:
        session.status = "phase4"
        p = lambda e: self._progress(on_progress, e)
        sid = session.session_id

        p({"phase": "phase4_start", "message": "🚀 阶段4/4: 迭代开发 (实现→审查→修复循环)"})

        task_descriptions = self._format_task_descriptions(session)

        for iteration in range(1, self.MAX_ITERATION_ROUNDS + 1):
            session.iteration_count = iteration

            p({"phase": "iteration_start", "iteration": iteration,
               "message": f"📦 迭代第 {iteration}/{self.MAX_ITERATION_ROUNDS} 轮"})

            # GLM 实现/修复代码
            if iteration == 1:
                impl_prompt = (
                    f"请实现以下任务的代码。\n\n"
                    f"【任务分工】\n{session.responsibility_map}\n\n"
                    f"【技术方案】\n{session.tech_decision}\n\n"
                    "请按任务优先级实现前 2-3 个核心任务。\n"
                    "要求：完整实现、类型注解、中文注释、PEP 8、错误处理。\n"
                    "每个代码文件标注对应的任务 ID。"
                )
            else:
                last_review = session.review_log[-1] if session.review_log else {}
                impl_prompt = (
                    f"请根据代码审查意见修复和继续实现。\n\n"
                    f"【上一轮审查意见】\n{last_review.get('content', '无')}\n\n"
                    f"【任务分工】\n{session.responsibility_map}\n\n"
                    "请：1. 先修复审查中的问题 2. 继续实现剩余任务 3. 保持代码风格一致"
                )

            p({"phase": "thinking", "speaker": _IMPLEMENTER_AGENT,
               "task": f"实现者正在实现/修复代码（第 {iteration} 轮）..."})
            implementation = await _call_agent(
                self._get_caller(_IMPLEMENTER_AGENT), impl_prompt, sid,
            )

            session.implementation_log.append({
                "iteration": iteration, "phase": "implement",
                "content": implementation[:5000],
                "timestamp": datetime.now().isoformat(),
            })
            self._push_content(on_progress, _IMPLEMENTER_AGENT,
                               f"💻 代码实现（第{iteration}轮）",
                               implementation, sid, f"10_impl_iteration_{iteration}.md")

            # 架构师审查代码
            p({"phase": "thinking", "speaker": _ARCHITECT_AGENT,
               "task": f"审查者正在审查代码（第 {iteration} 轮）..."})
            review = await _call_agent(
                self._get_caller(_ARCHITECT_AGENT),
                f"请审查以下代码实现，给出质量评分（1-10分）。\n\n"
                f"【实现代码】\n{implementation[:8000]}\n\n"
                "审查维度：功能正确性、代码质量、安全性、性能、测试覆盖。\n\n"
                "输出格式：\n【质量评分】 X/10\n【通过/需修复】\n【具体问题】\n【改进建议】",
                sid,
            )

            score = self._parse_quality_score(review)
            if score is None:
                score = 5.0
                logger.warning("质量评分解析失败，默认使用 5.0")
            passed = score >= self.QUALITY_PASS_THRESHOLD

            session.review_log.append({
                "iteration": iteration, "phase": "review",
                "content": review[:3000], "score": score, "passed": passed,
                "timestamp": datetime.now().isoformat(),
            })
            session.quality_score = score

            status_text = "通过" if passed else "需修复"
            self._push_content(on_progress, _ARCHITECT_AGENT,
                               f"🔍 代码审查（第{iteration}轮）- {score}/10 {status_text}",
                               review, sid, f"10_review_iteration_{iteration}.md")

            p({"phase": "review_result", "iteration": iteration,
               "score": score, "passed": passed,
               "message": f"📊 代码审查完成: {score}/10 ({status_text})"})

            if passed:
                p({"phase": "quality_pass", "message": f"✅ 代码质量达标 ({score}/10)，迭代完成"})
                break
            elif iteration >= self.MAX_ITERATION_ROUNDS:
                p({"phase": "max_iter", "message": f"⚠ 已达最大迭代轮次 ({iteration} 轮)，当前分数 {score}/10"})
                break
            else:
                p({"phase": "need_fix", "message": f"🔄 代码需修复 ({score}/10)，进入下一轮迭代..."})

        # 最终总结
        p({"phase": "thinking", "speaker": _ARCHITECT_AGENT, "task": "生成最终项目总结..."})
        final_summary = await _call_agent(
            self._get_caller(_ARCHITECT_AGENT),
            f"项目迭代开发已完成。请生成最终总结。\n\n"
            f"总迭代轮次: {session.iteration_count}\n"
            f"最终质量评分: {session.quality_score}/10\n\n"
            f"【最终代码】\n{session.implementation_log[-1].get('content', '')[:5000] if session.implementation_log else ''}\n\n"
            "请生成：1. 项目完成度评估 2. 已实现功能清单 3. 已知问题和后续优化建议 4. 部署建议",
            sid,
        )
        self._push_content(on_progress, _ARCHITECT_AGENT, "📄 最终项目总结",
                           final_summary, sid, "11_final_summary.md")

        session.status = "completed"
        session.updated_at = datetime.now().isoformat()

        # 保存最终会话状态
        _save_file(sid, "session.json", json.dumps(asdict(session), ensure_ascii=False, indent=2))

        p({"phase": "phase4_done",
           "message": f"🎉 全部工作流完成! 迭代 {session.iteration_count} 轮, 质量分 {session.quality_score}/10"})
        return session

    # ============================================================
    #  一键运行完整工作流
    # ============================================================

    async def run_full_workflow(
        self, user_request: str, on_progress=None,
    ) -> WorkflowSession:
        session = WorkflowSession(
            session_id=f"wf_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            user_request=user_request,
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
        )
        logger.info(f"启动编程协作工作流: {user_request[:100]}...")

        try:
            await self.phase1_understand_requirements(session, on_progress)
            await self.phase2_discuss_tech_stack(session, on_progress)
            await self.phase3_assign_responsibilities(session, on_progress)
            await self.phase4_iterative_development(session, on_progress)
            # 收集 Agent 实际创建的产物文件
            self._collect_products(session, on_progress)
        except Exception as e:
            session.status = "failed"
            session.error = f"{type(e).__name__}: {e}"
            logger.error(f"工作流执行失败: {session.error}")
            raise

        return session

    # ============================================================
    #  从指定阶段恢复
    # ============================================================

    async def resume_from_phase(self, session: WorkflowSession, phase: str, on_progress=None):
        phases = {
            "phase1": [self.phase1_understand_requirements,
                       self.phase2_discuss_tech_stack,
                       self.phase3_assign_responsibilities,
                       self.phase4_iterative_development],
            "phase2": [self.phase2_discuss_tech_stack,
                       self.phase3_assign_responsibilities,
                       self.phase4_iterative_development],
            "phase3": [self.phase3_assign_responsibilities,
                       self.phase4_iterative_development],
            "phase4": [self.phase4_iterative_development],
        }
        for method in phases.get(phase, []):
            await method(session, on_progress)
        return session

    # ============================================================
    #  辅助方法
    # ============================================================

    def _parse_quality_score(self, review_text: str) -> float | None:
        patterns = [
            r'(?:评分|分数|得分|score)[:\s】]*\s*(\d+(?:\.\d+)?)\s*/\s*10',
            r'(\d+(?:\.\d+)?)\s*/\s*10',
            r'(?:评分|分数|得分|score)[:\s】]*\s*(\d+(?:\.\d+)?)',
        ]
        for pattern in patterns:
            match = re.search(pattern, review_text, re.IGNORECASE)
            if match:
                return min(float(match.group(1)), 10.0)
        logger.warning(f"无法解析质量评分，原始文本: {review_text[:200]}")
        return None

    def _parse_task_list(self, text: str) -> List[Dict[str, Any]]:
        json_match = re.search(r'```(?:json)?\s*\n(.*?)\n```', text, re.DOTALL)
        if json_match:
            try:
                tasks = json.loads(json_match.group(1))
                if isinstance(tasks, list):
                    return tasks
            except json.JSONDecodeError:
                pass
        try:
            tasks = json.loads(text)
            if isinstance(tasks, list):
                return tasks
        except json.JSONDecodeError:
            pass
        tasks = []
        for match in re.finditer(r'(T\d+)\s*[:：]\s*(.+?)(?:\n|$)', text):
            tasks.append({
                "task_id": match.group(1), "title": match.group(2).strip(),
                "description": "", "dependencies": [],
                "category": "backend", "estimated_complexity": "medium",
            })
        if not tasks:
            logger.warning(f"无法解析任务列表，原始文本: {text[:200]}")
        return tasks

    def _format_task_descriptions(self, session: WorkflowSession) -> str:
        if not session.task_list:
            return session.responsibility_map or "（未定义具体任务）"
        lines = []
        for task in session.task_list:
            lines.append(f"- [{task.get('task_id', '?')}] {task.get('title', '?')}")
            desc = task.get("description", "")
            if desc:
                lines.append(f"  描述: {desc[:200]}")
            deps = task.get("dependencies", [])
            if deps:
                lines.append(f"  依赖: {', '.join(deps)}")
        return "\n".join(lines)

    # ============================================================
    #  产物收集：扫描 Agent 的 projects/ 目录
    # ============================================================

    def _collect_products(self, session: WorkflowSession, on_progress=None):
        """
        工作流完成后，扫描各 Agent 的 projects/ 目录，
        将产物文件复制到 workspace/{session_id}/products/ 中。

        Agent 通过内部 write_file 工具创建的文件在各自的
        projects/ 目录下，工作流引擎通过 A2A 只获取文本回复，
        无法直接知道 Agent 创建了哪些文件。此方法弥补这个断点。
        """
        p = lambda e: self._progress(on_progress, e)
        sid = session.session_id
        agents_dir = os.path.dirname(os.path.abspath(__file__))
        products_dest = os.path.join(WORKSPACE_BASE, sid, "products")

        # Agent projects 目录列表（阶段 -1: Claude 已移除）
        agent_projects = [
            ("glm", os.path.join(agents_dir, "glm_agent", "projects")),
            ("deepseek", os.path.join(agents_dir, "deepseek_agent", "projects")),
            ("minimax", os.path.join(agents_dir, "minimax_agent", "projects")),
        ]

        collected = []
        for agent_name, proj_dir in agent_projects:
            if not os.path.isdir(proj_dir):
                # F-4 fix: 不再静默失败，至少记一条 debug 便于排查
                logger.debug(
                    f"工作流 {sid}: Agent {agent_name} projects 目录不存在: {proj_dir}（代码产物可能在对话文本中）"
                )
                continue

            for root, dirs, files in os.walk(proj_dir):
                # 跳过 README.md（Agent 生成的项目列表文件，非实际产物）
                for fname in files:
                    if fname == "README.md":
                        continue
                    src = os.path.join(root, fname)
                    # 计算相对路径保持目录结构
                    rel = os.path.relpath(src, proj_dir)
                    dst = os.path.join(products_dest, agent_name, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(src, dst)
                    size = os.path.getsize(src)
                    collected.append({
                        "agent": agent_name,
                        "path": rel,
                        "size": size,
                        "workspace_path": f"workspace/{sid}/products/{agent_name}/{rel}",
                    })

        if collected:
            # 保存产物清单
            manifest = {
                "session_id": sid,
                "collected_at": datetime.now().isoformat(),
                "total_files": len(collected),
                "files": collected,
            }
            _save_file(sid, "products/manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

            # 推送产物事件到前端
            file_list = "\n".join(
                f"  {f['agent']}/{f['path']} — {_fmt_size(f['size'])}"
                for f in collected
            )
            p({
                "phase": "products_collected",
                "message": f"📁 收集到 {len(collected)} 个产物文件:\n{file_list}",
                "files": collected,
            })
            logger.info(f"工作流 {sid}: 收集到 {len(collected)} 个产物文件")
        else:
            p({
                "phase": "products_collected",
                "message": "📁 未发现 Agent 创建的产物文件（代码可能在对话文本中）",
                "files": [],
            })

        return collected


def _fmt_size(size: int) -> str:
    """格式化文件大小"""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    else:
        return f"{size / (1024 * 1024):.1f} MB"
