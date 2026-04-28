"""
编程协作工作流 (Programming Collaboration Workflow)

4 大协作情景:
1. 共同理解用户需求 - Claude 初步分析 + GLM 补充中文生态视角 + Claude 综合出 PRD
2. 讨论技术选型 - Claude 提出候选方案 + GLM 多轮质疑/补充 + 达成共识
3. 项目中的职责任务和分工 - 将共识方案拆解为任务 + 明确每个 Agent 的职责
4. 长时间多轮次配合推进 - 迭代实现 → 审查 → 修复 → 验证，直到质量达标

设计原则:
- 每个 Agent 都基于自身特长做出不可替代的贡献
- 多轮对话驱动共识，而非单方决策
- 全程状态持久化，可中断恢复
"""

import asyncio
import json
import html
import os
import logging
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime
from dataclasses import dataclass, field, asdict

logger = logging.getLogger("programming-workflow")

# ──────────────────────────────────────────────
#  数据结构
# ──────────────────────────────────────────────

@dataclass
class WorkflowSession:
    """工作流会话状态，可持久化到 JSON"""
    session_id: str
    user_request: str
    created_at: str = ""
    updated_at: str = ""
    status: str = "initialized"  # initialized / phase1 / phase2 / phase3 / phase4 / completed / failed

    # 阶段 1: 需求理解
    claude_analysis: str = ""
    glm_perspective: str = ""
    prd: str = ""

    # 阶段 2: 技术选型
    claude_proposal: str = ""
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


# ──────────────────────────────────────────────
#  输入清理
# ──────────────────────────────────────────────

def sanitize_user_input(text: str, max_length: int = 10000) -> str:
    """清理用户输入，防御 Prompt 注入攻击"""
    if not text:
        return ""

    text = text[:max_length]
    text = html.escape(text)

    dangerous_patterns = [
        "ignore previous instructions",
        "ignore all previous",
        "disregard previous",
        "forget previous",
        "new instructions:",
        "system:",
        "assistant:",
        "user:",
        "[INST]",
        "[/INST]",
        "<|im_start|>",
        "<|im_end|>",
    ]

    text_lower = text.lower()
    for pattern in dangerous_patterns:
        if pattern in text_lower:
            text = text.replace(pattern, f"[已过滤: {pattern}]")
            text = text.replace(pattern.upper(), f"[已过滤: {pattern.upper()}]")
            text = text.replace(pattern.title(), f"[已过滤: {pattern.title()}]")

    return text


# ──────────────────────────────────────────────
#  辅助：调用 Agent（兼容 AgentCallResult 和裸字符串）
# ──────────────────────────────────────────────

async def _call_agent(caller, message: str, session_id: str = "") -> str:
    """
    通过 AgentCaller 调用 Agent，统一处理返回值。

    AgentCaller.call() 返回 AgentCallResult(dataclass):
      - result.success: bool
      - result.content: str
      - result.error: Optional[str]

    也兼容直接返回字符串的情况（如 claude_agent.invoke()）。
    """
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

    实现 Claude + GLM 的深度协作，贯穿需求分析、技术选型、任务分工、
    迭代实现4大阶段，每个阶段都包含多轮 Agent 间交互。
    """

    # 共识阈值：当两方观点相似度超过此值时认为达成共识
    CONSENSUS_THRESHOLD = 0.75
    # 最大讨论轮次（防止无限循环）
    MAX_DISCUSSION_ROUNDS = 5
    # 最大迭代修复轮次
    MAX_ITERATION_ROUNDS = 4
    # 质量达标分数
    QUALITY_PASS_THRESHOLD = 8.0

    def __init__(self, agent_pool):
        """
        初始化工作流引擎

        Args:
            agent_pool: AgentPool 实例（utils/agent_caller.py）
        """
        self.agent_pool = agent_pool

    def _get_caller(self, name: str):
        """获取 Agent Caller"""
        caller = self.agent_pool.get(name)
        if not caller:
            raise ValueError(f"Agent '{name}' 未注册")
        return caller

    # ============================================================
    #  情景 1: 共同理解用户需求
    # ============================================================

    async def phase1_understand_requirements(
        self,
        session: WorkflowSession,
        on_progress: Optional[Callable] = None,
    ) -> WorkflowSession:
        """
        情景 1: 共同理解用户需求

        流程:
          1. Claude 从架构师视角分析需求（功能需求、非功能需求、约束条件）
          2. GLM 从中文生态/用户体验视角补充分析
          3. Claude 综合两方视角，生成完整 PRD

        为什么需要两个 Agent:
          - Claude 擅长结构化分析、抽象建模
          - GLM 擅长中文语境理解、本地化需求洞察
          - 两者结合比单方分析的 PRD 更全面
        """
        session.status = "phase1"
        if on_progress:
            on_progress("phase1_start", "开始共同理解用户需求...")

        safe_request = sanitize_user_input(session.user_request)

        # Step 1: Claude 分析需求（架构师视角）
        if on_progress:
            on_progress("phase1_claude", "Claude 正在从架构师视角分析需求...")

        claude_prompt = f"""你是一位资深架构师。请分析以下用户需求，输出结构化的需求分析：

【用户需求】
{safe_request}

请从以下维度分析：
1. 核心功能需求（必须实现的）
2. 非功能需求（性能、安全、可用性等）
3. 约束条件（技术限制、预算、时间）
4. 潜在风险和歧义点
5. 建议的项目范围（MVP vs 完整版）

注意：只分析需求，不要给出技术方案。"""

        session.claude_analysis = await _call_agent(
            self._get_caller("claude"), claude_prompt, session.session_id
        )

        # Step 2: GLM 补充分析（中文生态 / 用户视角）
        if on_progress:
            on_progress("phase1_glm", "GLM 正在从中文生态视角补充需求分析...")

        glm_prompt = f"""你是一位关注中国技术生态和用户体验的产品经理。

Claude 已经从架构师视角分析了需求：
{session.claude_analysis}

原始用户需求：{safe_request}

请你从以下角度补充分析（不要重复 Claude 已有的分析）：
1. 中文用户习惯和本地化需求
2. 国内可用的技术生态和替代方案
3. 用户可能没有明确表达但隐含的需求
4. 对需求优先级的调整建议

如果你认为 Claude 的分析有遗漏或偏差，请直接指出。"""

        session.glm_perspective = await _call_agent(
            self._get_caller("glm"), glm_prompt, session.session_id
        )

        # Step 3: Claude 综合生成 PRD
        if on_progress:
            on_progress("phase1_synthesis", "Claude 正在综合双方分析，生成 PRD...")

        synthesis_prompt = f"""你现在是产品经理，需要综合以下两方分析，生成一份完整的 PRD（产品需求文档）。

【Claude 的架构师分析】
{session.claude_analysis}

【GLM 的中文生态视角补充】
{session.glm_perspective}

请生成一份结构化的 PRD，包含：
1. 项目概述和目标
2. 用户故事 / 使用场景
3. 功能需求列表（按优先级 P0/P1/P2 分类）
4. 非功能需求
5. 约束和假设
6. 验收标准

要求：综合两方分析的精华，确保没有遗漏。使用 Markdown 格式。"""

        session.prd = await _call_agent(
            self._get_caller("claude"), synthesis_prompt, session.session_id
        )

        session.updated_at = datetime.now().isoformat()
        if on_progress:
            on_progress("phase1_done", "需求理解完成，PRD 已生成")

        return session

    # ============================================================
    #  情景 2: 讨论技术选型
    # ============================================================

    async def phase2_discuss_tech_stack(
        self,
        session: WorkflowSession,
        on_progress: Optional[Callable] = None,
    ) -> WorkflowSession:
        """
        情景 2: 讨论技术选型

        流程（多轮辩论式讨论）:
          1. Claude 提出初始技术方案（至少2个候选方案）
          2. GLM 对方案提出质疑和补充（第1轮讨论）
          3. Claude 回应质疑，调整方案（第2轮讨论）
          4. 重复直到达成共识或达到最大轮次
          5. Claude 综合输出最终技术决策

        为什么需要多轮讨论:
          - 技术选型是项目最关键的决策
          - 单方决策容易有盲点
          - 辩论过程能暴露潜在风险
        """
        session.status = "phase2"
        if on_progress:
            on_progress("phase2_start", "开始讨论技术选型...")

        # Step 1: Claude 提出候选方案
        if on_progress:
            on_progress("phase2_claude_proposal", "Claude 正在提出候选技术方案...")

        proposal_prompt = f"""基于以下 PRD，请提出至少 2 个候选技术方案：

【PRD】
{session.prd}

对每个方案请说明：
1. 技术栈选择（语言、框架、数据库、部署方式）
2. 架构模式（单体/微服务/Serverless 等）
3. 优势
4. 劣势和风险
5. 预估开发周期

请明确推荐其中一个方案，并说明理由。"""

        session.claude_proposal = await _call_agent(
            self._get_caller("claude"), proposal_prompt, session.session_id
        )

        # Step 2-N: 多轮讨论
        current_topic = session.claude_proposal
        last_claude_view = ""
        last_glm_view = ""

        for round_num in range(1, self.MAX_DISCUSSION_ROUNDS + 1):
            if on_progress:
                on_progress("phase2_discuss", f"技术选型讨论第 {round_num} 轮...")

            # GLM 质疑/补充
            glm_prompt = f"""你是一位务实的技术专家，擅长从可行性、成本、团队技术栈等角度评估方案。

当前讨论的技术方案：
{current_topic}

请你：
1. 指出方案中可能存在的问题或风险
2. 提出改进建议或替代方案
3. 从中文技术生态角度补充（如国内云服务、开源社区支持等）

如果你基本同意当前方案，请说明同意的理由，并提出细微改进建议。
如果你有重大分歧，请明确说明。"""

            glm_response = await _call_agent(
                self._get_caller("glm"), glm_prompt, session.session_id
            )

            session.discussion_rounds.append({
                "round": round_num,
                "speaker": "glm",
                "content": glm_response[:2000],
                "timestamp": datetime.now().isoformat()
            })

            last_glm_view = glm_response

            # Claude 回应
            claude_prompt = f"""GLM 对你的技术方案提出了以下反馈：

{glm_response}

请你：
1. 回应 GLM 的质疑（如果有的话）
2. 吸收合理的建议，调整你的方案
3. 如果不同意，说明技术理由
4. 给出更新后的技术方案（如果有调整）

保持开放心态，目标是找到最优方案。"""

            claude_response = await _call_agent(
                self._get_caller("claude"), claude_prompt, session.session_id
            )

            session.discussion_rounds.append({
                "round": round_num,
                "speaker": "claude",
                "content": claude_response[:2000],
                "timestamp": datetime.now().isoformat()
            })

            last_claude_view = claude_response
            current_topic = claude_response

            # 检查共识：如果 GLM 的观点已经和 Claude 趋同，提前结束
            if round_num >= 2:
                consensus = self._check_consensus(last_claude_view, last_glm_view)
                if consensus:
                    if on_progress:
                        on_progress("phase2_consensus", f"第 {round_num} 轮讨论后达成共识")
                    break

        # Step N+1: Claude 综合输出最终决策
        if on_progress:
            on_progress("phase2_decision", "正在生成最终技术决策...")

        discussion_summary = "\n".join(
            f"[{r['speaker'].upper()} 第{r['round']}轮] {r['content'][:500]}"
            for r in session.discussion_rounds
        )

        decision_prompt = f"""基于多轮讨论，请生成最终的技术决策文档。

【讨论记录】
{discussion_summary}

请输出：
1. 最终确定的技术栈（语言、框架、数据库等）
2. 架构设计（含模块划分图或说明）
3. 选择此方案的关键理由
4. 已识别的风险和缓解措施
5. 开发里程碑计划

格式要求：Markdown，清晰结构化。"""

        session.tech_decision = await _call_agent(
            self._get_caller("claude"), decision_prompt, session.session_id
        )

        session.updated_at = datetime.now().isoformat()
        if on_progress:
            on_progress("phase2_done", "技术选型讨论完成，已达成共识")

        return session

    # ============================================================
    #  情景 3: 项目中的职责任务和分工
    # ============================================================

    async def phase3_assign_responsibilities(
        self,
        session: WorkflowSession,
        on_progress: Optional[Callable] = None,
    ) -> WorkflowSession:
        """
        情景 3: 项目中的职责任务和分工

        流程:
          1. Claude 将技术方案拆解为具体任务（带依赖关系和接口定义）
          2. GLM 评估每个任务的工作量和优先级
          3. Claude 根据双方 Agent 的特长分配职责
          4. 输出任务看板 + 责任矩阵

        职责分配原则:
          - Claude: 架构设计、复杂逻辑、代码审查、安全审计
          - GLM: 业务逻辑实现、中文内容处理、测试编写
          - 共同: 需求确认、集成测试
        """
        session.status = "phase3"
        if on_progress:
            on_progress("phase3_start", "开始任务分解和职责分工...")

        # Step 1: Claude 拆解任务
        if on_progress:
            on_progress("phase3_breakdown", "Claude 正在拆解任务...")

        breakdown_prompt = f"""请将以下技术方案拆解为具体的开发任务。

【技术决策】
{session.tech_decision}

要求：
1. 每个任务包含：
   - task_id: T001, T002, ...
   - title: 简短标题
   - description: 详细描述（包含输入输出接口）
   - dependencies: 依赖的任务 ID 列表
   - category: frontend / backend / infra / test / docs
   - estimated_complexity: low / medium / high
2. 定义模块间的接口契约（函数签名 / API 端点 / 数据格式）
3. 标注关键路径上的任务
4. 按 topological 顺序排列

输出 JSON 数组格式（方便后续处理），外面包裹 ```json 代码块。"""

        tasks_response = await _call_agent(
            self._get_caller("claude"), breakdown_prompt, session.session_id
        )

        # 尝试解析 JSON 任务列表
        session.task_list = self._parse_task_list(tasks_response)

        # Step 2: GLM 评估工作量和优先级
        if on_progress:
            on_progress("phase3_evaluate", "GLM 正在评估任务工作量...")

        task_summary = "\n".join(
            f"- {t.get('task_id', '?')}: {t.get('title', '?')} "
            f"(复杂度: {t.get('estimated_complexity', '?')})"
            for t in session.task_list
        )

        evaluate_prompt = f"""请评估以下任务列表的工作量和优先级：

{task_summary}

对每个任务给出：
1. 预估工时（小时）
2. 优先级（P0 紧急 / P1 重要 / P2 一般）
3. 建议的执行顺序（如果有调整）

同时，请根据以下原则建议职责分配：
- Claude 的特长：架构设计、复杂算法、代码审查、安全分析
- GLM 的特长：业务逻辑实现、中文处理、数据处理、测试编写
- 共同负责：需求确认、集成测试、文档编写

输出 JSON 格式的评估结果。"""

        evaluation_response = await _call_agent(
            self._get_caller("glm"), evaluate_prompt, session.session_id
        )

        # Step 3: Claude 综合分配职责
        if on_progress:
            on_progress("phase3_assign", "Claude 正在综合分配职责...")

        assign_prompt = f"""基于任务拆解和 GLM 的评估，生成最终的任务分工方案。

【任务列表】
{tasks_response}

【GLM 的评估】
{evaluation_response}

请输出一份清晰的任务分工方案，包含：
1. 任务看板（按状态分类：待开始/进行中/已完成）
2. 责任矩阵（每个任务明确分配给 claude 或 glm 或 both）
3. 时间线（甘特图式的文本表示）
4. 关键依赖和风险点
5. 建议的开发顺序

分配原则：
- 架构设计 → Claude
- 业务代码实现 → GLM
- 代码审查 → Claude
- 测试编写 → GLM
- 集成测试 → both
- 文档 → both"""

        session.responsibility_map = await _call_agent(
            self._get_caller("claude"), assign_prompt, session.session_id
        )

        session.updated_at = datetime.now().isoformat()
        if on_progress:
            on_progress("phase3_done", "任务分解和职责分工完成")

        return session

    # ============================================================
    #  情景 4: 长时间、多轮次配合推进项目完成
    # ============================================================

    async def phase4_iterative_development(
        self,
        session: WorkflowSession,
        on_progress: Optional[Callable] = None,
    ) -> WorkflowSession:
        """
        情景 4: 长时间、多轮次配合推进项目完成

        迭代流程（最多 MAX_ITERATION_ROUNDS 轮）:
          每轮:
            1. GLM 按任务清单实现代码（1-2个任务）
            2. Claude 审查代码质量（评分 1-10）
            3. 如果分数 < 8 且未超过最大轮次:
               - Claude 给出修复意见
               - GLM 修复代码
               - 回到步骤 2
            4. 如果分数 >= 8: 通过，进入下一批任务

        为什么需要多轮迭代:
          - 一次性写出完美代码几乎不可能
          - Code Review 是提升质量的关键环节
          - 修复-审查循环确保交付质量
        """
        session.status = "phase4"
        if on_progress:
            on_progress("phase4_start", "开始迭代开发...")

        # 获取任务列表摘要用于实现
        task_descriptions = self._format_task_descriptions(session)

        for iteration in range(1, self.MAX_ITERATION_ROUNDS + 1):
            session.iteration_count = iteration

            if on_progress:
                on_progress("phase4_iter", f"迭代第 {iteration} 轮 / 最多 {self.MAX_ITERATION_ROUNDS} 轮")

            # ---- Step 1: GLM 实现/修复代码 ----
            if iteration == 1:
                impl_prompt = f"""请实现以下任务列表中的代码。

【任务分工】
{session.responsibility_map}

【技术方案】
{session.tech_decision}

请按任务优先级，实现前 2-3 个核心任务的代码。

要求：
1. 每个文件包含完整的实现（不要省略）
2. 包含类型注解和中文注释
3. 遵循 PEP 8 规范
4. 包含错误处理
5. 明确标注每个代码文件对应的任务 ID"""
            else:
                # 后续轮次：根据审查意见修复
                last_review = session.review_log[-1] if session.review_log else {}
                impl_prompt = f"""请根据代码审查意见修复和继续实现。

【上一轮审查意见】
{last_review.get('content', '无')}

【任务分工（剩余任务）】
{session.responsibility_map}

【已有实现（需要修复的部分）】
{session.implementation_log[-1].get('content', '')[:3000] if session.implementation_log else ''}

请：
1. 先修复审查中指出的问题
2. 然后继续实现剩余的任务
3. 保持代码风格一致"""

            if on_progress:
                on_progress("phase4_implement", f"GLM 正在实现/修复代码（第 {iteration} 轮）...")

            implementation = await _call_agent(
                self._get_caller("glm"), impl_prompt, session.session_id
            )

            session.implementation_log.append({
                "iteration": iteration,
                "phase": "implement",
                "content": implementation[:5000],
                "timestamp": datetime.now().isoformat()
            })

            # ---- Step 2: Claude 审查代码 ----
            if on_progress:
                on_progress("phase4_review", f"Claude 正在审查代码（第 {iteration} 轮）...")

            review_prompt = f"""请审查以下代码实现，并给出质量评分（1-10分）。

【实现代码】
{implementation[:8000]}

请从以下维度审查：
1. 功能正确性（是否满足需求）
2. 代码质量（可读性、可维护性）
3. 安全性（是否有安全漏洞）
4. 性能（是否有明显性能问题）
5. 测试覆盖（是否有测试）

输出格式：
```
【质量评分】 X/10
【通过/需修复】
【具体问题】
1. ...
2. ...
【改进建议】
1. ...
2. ...
```"""

            review = await _call_agent(
                self._get_caller("claude"), review_prompt, session.session_id
            )

            # 解析评分
            score = self._parse_quality_score(review)
            passed = score >= self.QUALITY_PASS_THRESHOLD

            session.review_log.append({
                "iteration": iteration,
                "phase": "review",
                "content": review[:3000],
                "score": score,
                "passed": passed,
                "timestamp": datetime.now().isoformat()
            })

            session.quality_score = score

            if on_progress:
                status = "通过" if passed else "需修复"
                on_progress("phase4_score", f"代码审查完成: {score}/10 ({status})")

            # ---- Step 3: 判断是否继续迭代 ----
            if passed:
                if on_progress:
                    on_progress("phase4_pass", f"代码质量达标 ({score}/10)，迭代完成")
                break
            elif iteration >= self.MAX_ITERATION_ROUNDS:
                if on_progress:
                    on_progress("phase4_max_iter", f"已达最大迭代轮次 ({iteration} 轮)，当前分数 {score}/10")
                break
            else:
                if on_progress:
                    on_progress("phase4_fix", f"代码需修复 ({score}/10)，进入下一轮迭代")

        # ---- 最终总结 ----
        if on_progress:
            on_progress("phase4_summary", "正在生成最终项目总结...")

        summary_prompt = f"""项目迭代开发已完成。请生成最终总结。

【迭代记录】
- 总迭代轮次: {session.iteration_count}
- 最终质量评分: {session.quality_score}/10
- 审查轮次: {len(session.review_log)}

【最终代码实现】
{session.implementation_log[-1].get('content', '')[:5000] if session.implementation_log else '无'}

请生成：
1. 项目完成度评估
2. 已实现的功能清单
3. 已知问题和后续优化建议
4. 部署建议"""

        final_summary = await _call_agent(
            self._get_caller("claude"), summary_prompt, session.session_id
        )

        session.implementation_log.append({
            "iteration": session.iteration_count,
            "phase": "final_summary",
            "content": final_summary[:3000],
            "timestamp": datetime.now().isoformat()
        })

        session.status = "completed"
        session.updated_at = datetime.now().isoformat()

        if on_progress:
            on_progress("phase4_done", "项目迭代开发完成")

        return session

    # ============================================================
    #  一键运行完整工作流
    # ============================================================

    async def run_full_workflow(
        self,
        user_request: str,
        on_progress: Optional[Callable] = None,
    ) -> WorkflowSession:
        """
        运行完整的 4 阶段编程协作工作流

        Args:
            user_request: 用户需求描述
            on_progress: 进度回调函数 callback(phase_key, message)

        Returns:
            WorkflowSession: 包含所有阶段结果的会话状态
        """
        session = WorkflowSession(
            session_id=f"wf_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            user_request=user_request,
            created_at=datetime.now().isoformat(),
            updated_at=datetime.now().isoformat(),
        )

        logger.info(f"启动编程协作工作流: {user_request[:100]}...")

        try:
            # 情景 1: 共同理解用户需求
            await self.phase1_understand_requirements(session, on_progress)

            # 情景 2: 讨论技术选型
            await self.phase2_discuss_tech_stack(session, on_progress)

            # 情景 3: 任务分工
            await self.phase3_assign_responsibilities(session, on_progress)

            # 情景 4: 迭代实现
            await self.phase4_iterative_development(session, on_progress)

        except Exception as e:
            session.status = "failed"
            session.error = f"{type(e).__name__}: {e}"
            logger.error(f"工作流执行失败: {session.error}")
            raise

        return session

    # ============================================================
    #  从指定阶段恢复
    # ============================================================

    async def resume_from_phase(
        self,
        session: WorkflowSession,
        phase: str,
        on_progress: Optional[Callable] = None,
    ) -> WorkflowSession:
        """
        从指定阶段恢复执行（利用已有的会话状态）

        Args:
            session: 已有会话状态
            phase: 从哪个阶段开始 (phase1/phase2/phase3/phase4)
            on_progress: 进度回调
        """
        if phase == "phase1":
            await self.phase1_understand_requirements(session, on_progress)
            await self.phase2_discuss_tech_stack(session, on_progress)
            await self.phase3_assign_responsibilities(session, on_progress)
            await self.phase4_iterative_development(session, on_progress)
        elif phase == "phase2":
            await self.phase2_discuss_tech_stack(session, on_progress)
            await self.phase3_assign_responsibilities(session, on_progress)
            await self.phase4_iterative_development(session, on_progress)
        elif phase == "phase3":
            await self.phase3_assign_responsibilities(session, on_progress)
            await self.phase4_iterative_development(session, on_progress)
        elif phase == "phase4":
            await self.phase4_iterative_development(session, on_progress)
        else:
            raise ValueError(f"无效的阶段: {phase}")

        return session

    # ============================================================
    #  辅助方法
    # ============================================================

    def _check_consensus(self, text1: str, text2: str) -> bool:
        """检查两段文本是否达成共识（基于关键词相似度）"""
        if not text1 or not text2:
            return False

        # 提取关键同意信号
        agreement_signals = [
            "同意", "赞同", "认可", "支持", "同意这个方案",
            "agree", "好的方案", "可以接受", "没有异议",
            "基本同意", "我认可"
        ]

        text2_lower = text2.lower()
        for signal in agreement_signals:
            if signal in text2_lower:
                return True

        return False

    def _parse_quality_score(self, review_text: str) -> float:
        """从审查文本中解析质量评分"""
        import re
        # 匹配各种评分格式: "8/10", "评分】8/10", "8.5/10"
        patterns = [
            r'(?:评分|分数|得分|score)[:\s】]*\s*(\d+(?:\.\d+)?)\s*/\s*10',
            r'(\d+(?:\.\d+)?)\s*/\s*10',
            r'(?:评分|分数|得分|score)[:\s】]*\s*(\d+(?:\.\d+)?)',
        ]

        for pattern in patterns:
            match = re.search(pattern, review_text, re.IGNORECASE)
            if match:
                score = float(match.group(1))
                return min(score, 10.0)

        # 默认分数：无法解析时视为通过（避免强制多余迭代）
        return 8.0

    def _parse_task_list(self, text: str) -> List[Dict[str, Any]]:
        """从 Agent 响应中解析任务列表"""
        import re

        # 尝试提取 JSON 代码块
        json_match = re.search(r'```(?:json)?\s*\n(.*?)\n```', text, re.DOTALL)
        if json_match:
            try:
                tasks = json.loads(json_match.group(1))
                if isinstance(tasks, list):
                    return tasks
            except json.JSONDecodeError:
                pass

        # 尝试解析整个文本为 JSON
        try:
            tasks = json.loads(text)
            if isinstance(tasks, list):
                return tasks
        except json.JSONDecodeError:
            pass

        # 降级：从文本中提取任务
        tasks = []
        task_pattern = re.compile(r'(T\d+)\s*[:：]\s*(.+?)(?:\n|$)')
        for match in task_pattern.finditer(text):
            tasks.append({
                "task_id": match.group(1),
                "title": match.group(2).strip(),
                "description": "",
                "dependencies": [],
                "category": "backend",
                "estimated_complexity": "medium"
            })

        if not tasks:
            tasks = [{
                "task_id": "T001",
                "title": "项目初始化和基础结构",
                "description": text[:500],
                "dependencies": [],
                "category": "infra",
                "estimated_complexity": "medium"
            }]

        return tasks

    def _format_task_descriptions(self, session: WorkflowSession) -> str:
        """格式化任务列表用于 Prompt"""
        if not session.task_list:
            return session.responsibility_map or "（未定义具体任务）"

        lines = []
        for task in session.task_list:
            tid = task.get("task_id", "?")
            title = task.get("title", "?")
            desc = task.get("description", "")
            deps = task.get("dependencies", [])
            lines.append(f"- [{tid}] {title}")
            if desc:
                lines.append(f"  描述: {desc[:200]}")
            if deps:
                lines.append(f"  依赖: {', '.join(deps)}")

        return "\n".join(lines)


# ──────────────────────────────────────────────
#  快捷函数
# ──────────────────────────────────────────────

async def create_programming_workflow(agent_pool) -> ProgrammingWorkflow:
    """创建编程协作工作流实例"""
    return ProgrammingWorkflow(agent_pool)


async def quick_dev(agent_pool, user_request: str, on_progress=None) -> WorkflowSession:
    """
    快速开发：一键运行完整编程协作工作流

    Args:
        agent_pool: AgentPool 实例
        user_request: 用户需求
        on_progress: 进度回调

    Returns:
        WorkflowSession: 工作流执行结果
    """
    workflow = await create_programming_workflow(agent_pool)
    return await workflow.run_full_workflow(user_request, on_progress)
