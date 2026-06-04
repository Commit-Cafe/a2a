# -*- coding: utf-8 -*-
"""
新增协作场景模块
提供更多预设的 Agent 协作场景

阶段 -1 改造：
- 原设计 Claude（架构/审查/正方）+ GLM（实现/反方/翻译）双角色
- 改为 DeepSeek（架构/审查/正方）+ GLM（实现/反方/翻译）双角色
- MiniMax 暂不参与预置场景，留作扩展位
- 场景函数签名去硬编码（保留 call_agent 入口，由调用方注入 agent 列表）
"""

from typing import Callable, AsyncGenerator, List, Optional

from agents.agent_config import AGENT_DISPLAY_NAMES, AGENT_META


# 阶段 -1 角色常量
ARCHITECT_AGENT = "deepseek"   # 架构 / 审查 / 正方（原 Claude）
IMPLEMENTER_AGENT = "glm"      # 实现 / 中文 / 反方
DISPLAY_DEEPSEEK = AGENT_DISPLAY_NAMES.get(ARCHITECT_AGENT, "DeepSeek")
DISPLAY_GLM = AGENT_DISPLAY_NAMES.get(IMPLEMENTER_AGENT, "GLM-5.1")


class ScenarioManager:
    """场景管理器"""

    def __init__(self, call_agent_func: Callable):
        """
        初始化场景管理器

        Args:
            call_agent_func: Agent 调用函数
        """
        self.call_agent = call_agent_func

    # ──────────────────────────────────────────────
    #  9 个预置协作场景
    # ──────────────────────────────────────────────

    async def scene_code_review(self, code: str) -> AsyncGenerator[str, None]:
        """场景4：代码审查。DeepSeek 审查 → GLM 优化建议 → DeepSeek 总结。"""
        yield "sys", "🔍 场景4：代码审查"
        yield "user", f"请审查以下代码：\n```\n{code[:500]}...\n```"

        yield "sys", f"Step 1: {DISPLAY_DEEPSEEK} 正在审查代码..."
        review = await self.call_agent(
            ARCHITECT_AGENT,
            f"请审查以下代码，指出潜在问题（安全性、性能、可读性）：\n\n```\n{code}\n```",
        )
        yield ARCHITECT_AGENT, review

        yield "sys", f"Step 2: {DISPLAY_GLM} 正在提供优化建议..."
        suggestions = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"{DISPLAY_DEEPSEEK} 对代码的审查意见：\n{review}\n\n请你提供具体的优化建议和改进代码示例。",
        )
        yield IMPLEMENTER_AGENT, suggestions

        yield "sys", f"Step 3: {DISPLAY_DEEPSEEK} 正在整理最终报告..."
        summary = await self.call_agent(
            ARCHITECT_AGENT,
            f"代码审查总结：\n审查意见：{review}\n优化建议：{suggestions}\n\n请整理为结构化的代码审查报告。",
        )
        yield ARCHITECT_AGENT, summary
        yield "sys", "✅ 代码审查完成！"

    async def scene_translation(self, text: str, target_lang: str) -> AsyncGenerator[str, None]:
        """场景5：翻译与润色。GLM 翻译 → DeepSeek 润色 → GLM 校对。"""
        yield "sys", f"🌐 场景5：翻译与润色（目标语言：{target_lang}）"
        yield "user", f"请翻译：{text[:200]}..."

        yield "sys", f"Step 1: {DISPLAY_GLM} 正在翻译..."
        translation = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"请将以下文本翻译为{target_lang}，保持原意和语气：\n\n{text}",
        )
        yield IMPLEMENTER_AGENT, translation

        yield "sys", f"Step 2: {DISPLAY_DEEPSEEK} 正在润色..."
        polished = await self.call_agent(
            ARCHITECT_AGENT,
            f"请润色以下{target_lang}翻译，使其更地道、流畅：\n\n{translation}",
        )
        yield ARCHITECT_AGENT, polished

        yield "sys", f"Step 3: {DISPLAY_GLM} 正在校对..."
        final = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"原文：{text}\n\n润色后的翻译：{polished}\n\n请校对翻译准确性，如有问题请指出并给出最终版本。",
        )
        yield IMPLEMENTER_AGENT, final
        yield "sys", "✅ 翻译完成！"

    async def scene_brainstorm(self, topic: str) -> AsyncGenerator[str, None]:
        """场景6：头脑风暴。DeepSeek 提出 3 想法 → GLM 提出 3 想法 → DeepSeek 综合评估。"""
        yield "sys", f"💡 场景6：头脑风暴 - {topic}"
        yield "user", f"主题：{topic}"

        yield "sys", f"Round 1: {DISPLAY_DEEPSEEK} 提出创意..."
        deepseek_ideas = await self.call_agent(
            ARCHITECT_AGENT,
            f"针对「{topic}」进行头脑风暴，提出3个创新想法，每个想法包含：核心概念、实现方式、预期效果。",
        )
        yield ARCHITECT_AGENT, deepseek_ideas

        yield "sys", f"Round 2: {DISPLAY_GLM} 提出创意..."
        glm_ideas = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"{DISPLAY_DEEPSEEK} 对「{topic}」提出了以下想法：\n{deepseek_ideas}\n\n请你从不同角度提出3个新的创意想法。",
        )
        yield IMPLEMENTER_AGENT, glm_ideas

        yield "sys", f"Round 3: {DISPLAY_DEEPSEEK} 综合评估..."
        evaluation = await self.call_agent(
            ARCHITECT_AGENT,
            f"头脑风暴主题：{topic}\n\n{DISPLAY_DEEPSEEK}的想法：{deepseek_ideas}\n\n{DISPLAY_GLM}的想法：{glm_ideas}\n\n请评估所有想法的可行性、创新性、影响力，并推荐最佳方案。",
        )
        yield ARCHITECT_AGENT, evaluation
        yield "sys", "✅ 头脑风暴完成！"

    async def scene_debate(self, topic: str) -> AsyncGenerator[str, None]:
        """场景7：辩论对抗。DeepSeek 正方 ↔ GLM 反方。"""
        yield "sys", f"⚔️ 场景7：辩论对抗 - {topic}"
        yield "user", f"辩题：{topic}"

        yield "sys", f"Round 1: {DISPLAY_DEEPSEEK}（正方）立论..."
        arg1 = await self.call_agent(
            ARCHITECT_AGENT,
            f"辩题：{topic}\n\n你是正方，请提出3个支持论点，每个论点包含论据和例证。",
        )
        yield ARCHITECT_AGENT, f"【正方立论】\n{arg1}"

        yield "sys", f"Round 2: {DISPLAY_GLM}（反方）立论..."
        arg2 = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"辩题：{topic}\n\n正方观点：{arg1}\n\n你是反方，请提出3个反对论点，并反驳正方观点。",
        )
        yield IMPLEMENTER_AGENT, f"【反方立论】\n{arg2}"

        yield "sys", f"Round 3: {DISPLAY_DEEPSEEK}（正方）反驳..."
        arg3 = await self.call_agent(
            ARCHITECT_AGENT,
            f"反方观点：{arg2}\n\n请针对反方论点进行反驳，并补充正方论据。",
        )
        yield ARCHITECT_AGENT, f"【正方反驳】\n{arg3}"

        yield "sys", f"Round 4: {DISPLAY_GLM}（反方）反驳..."
        arg4 = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"正方反驳：{arg3}\n\n请针对正方的反驳进行回应，并强化反方立场。",
        )
        yield IMPLEMENTER_AGENT, f"【反方反驳】\n{arg4}"

        yield "sys", f"Round 5: {DISPLAY_DEEPSEEK} 中立总结..."
        summary = await self.call_agent(
            ARCHITECT_AGENT,
            f"辩题：{topic}\n\n正方论点：{arg1}\n{arg3}\n\n反方论点：{arg2}\n{arg4}\n\n请以中立视角总结双方观点，分析各自优劣，给出平衡的结论。",
        )
        yield ARCHITECT_AGENT, f"【中立总结】\n{summary}"
        yield "sys", "✅ 辩论结束！"

    async def scene_story_creation(self, theme: str) -> AsyncGenerator[str, None]:
        """场景8：故事接龙。DeepSeek 开头 → GLM 发展 → DeepSeek 高潮 → GLM 结局。"""
        yield "sys", f"📖 场景8：故事接龙 - {theme}"
        yield "user", f"主题：{theme}"

        yield "sys", f"Part 1: {DISPLAY_DEEPSEEK} 创作开头..."
        opening = await self.call_agent(
            ARCHITECT_AGENT,
            f"请以「{theme}」为主题，创作一个故事的开头（200字左右），设定人物、场景、冲突。",
        )
        yield ARCHITECT_AGENT, f"【开头】\n{opening}"

        yield "sys", f"Part 2: {DISPLAY_GLM} 发展剧情..."
        development = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"故事开头：{opening}\n\n请继续发展剧情（200字左右），推进冲突，增加悬念。",
        )
        yield IMPLEMENTER_AGENT, f"【发展】\n{development}"

        yield "sys", f"Part 3: {DISPLAY_DEEPSEEK} 创作高潮..."
        climax = await self.call_agent(
            ARCHITECT_AGENT,
            f"故事前文：\n开头：{opening}\n发展：{development}\n\n请创作高潮部分（200字左右），冲突达到顶点。",
        )
        yield ARCHITECT_AGENT, f"【高潮】\n{climax}"

        yield "sys", f"Part 4: {DISPLAY_GLM} 创作结局..."
        ending = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"故事前文：\n{opening}\n{development}\n{climax}\n\n请创作结局（200字左右），解决冲突，给出圆满或开放式结尾。",
        )
        yield IMPLEMENTER_AGENT, f"【结局】\n{ending}"

        yield "sys", "✅ 故事创作完成！"
        full_story = f"【完整故事】\n\n{opening}\n\n{development}\n\n{climax}\n\n{ending}"
        yield ARCHITECT_AGENT, full_story

    async def scene_problem_solving(self, problem: str) -> AsyncGenerator[str, None]:
        """场景9：问题解决。DeepSeek 分析 → GLM 方案 → DeepSeek 评估 → GLM 优化。"""
        yield "sys", f"🔧 场景9：问题解决"
        yield "user", f"问题：{problem}"

        yield "sys", f"Step 1: {DISPLAY_DEEPSEEK} 分析问题..."
        analysis = await self.call_agent(
            ARCHITECT_AGENT,
            f"请分析以下问题：\n{problem}\n\n包括：问题本质、影响因素、约束条件、成功标准。",
        )
        yield ARCHITECT_AGENT, analysis

        yield "sys", f"Step 2: {DISPLAY_GLM} 提供解决方案..."
        solutions = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"问题分析：{analysis}\n\n请提供3个解决方案，每个方案包含：实施步骤、所需资源、预期效果、风险评估。",
        )
        yield IMPLEMENTER_AGENT, solutions

        yield "sys", f"Step 3: {DISPLAY_DEEPSEEK} 评估方案..."
        evaluation = await self.call_agent(
            ARCHITECT_AGENT,
            f"问题：{problem}\n\n解决方案：{solutions}\n\n请评估各方案的可行性、成本、风险，推荐最佳方案。",
        )
        yield ARCHITECT_AGENT, evaluation

        yield "sys", f"Step 4: {DISPLAY_GLM} 优化最佳方案..."
        optimized = await self.call_agent(
            IMPLEMENTER_AGENT,
            f"推荐方案：{evaluation}\n\n请优化该方案，提供详细的实施计划和应急预案。",
        )
        yield IMPLEMENTER_AGENT, optimized
        yield "sys", "✅ 问题解决方案完成！"

    def get_all_scenarios(self):
        """获取所有场景列表。"""
        return [
            {"id": "scene1", "name": "任务委派", "description": "DeepSeek 分析任务 → GLM 执行 → DeepSeek 总结", "icon": "📋"},
            {"id": "scene2", "name": "多轮对话", "description": "DeepSeek 引入 → GLM 补充 → DeepSeek 综合", "icon": "💬"},
            {"id": "scene3", "name": "信息检索+总结", "description": "GLM 生成详细内容 → DeepSeek 分析总结", "icon": "📊"},
            {"id": "scene4", "name": "代码审查", "description": "DeepSeek 审查 → GLM 优化建议 → DeepSeek 报告", "icon": "🔍"},
            {"id": "scene5", "name": "翻译与润色", "description": "GLM 翻译 → DeepSeek 润色 → GLM 校对", "icon": "🌐"},
            {"id": "scene6", "name": "头脑风暴", "description": "双 Agent 提出创意 → DeepSeek 评估", "icon": "💡"},
            {"id": "scene7", "name": "辩论对抗", "description": f"{DISPLAY_DEEPSEEK} 正方 ⚔️ {DISPLAY_GLM} 反方 → 多轮辩论", "icon": "⚔️"},
            {"id": "scene8", "name": "故事接龙", "description": "双 Agent 接力创作完整故事", "icon": "📖"},
            {"id": "scene9", "name": "问题解决", "description": "分析 → 方案 → 评估 → 优化", "icon": "🔧"},
        ]
