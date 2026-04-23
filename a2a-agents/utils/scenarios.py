# -*- coding: utf-8 -*-
"""
新增协作场景模块
提供更多预设的 Agent 协作场景
"""

from typing import Callable, AsyncGenerator


class ScenarioManager:
    """场景管理器"""

    def __init__(self, call_agent_func: Callable):
        """
        初始化场景管理器

        Args:
            call_agent_func: Agent 调用函数
        """
        self.call_agent = call_agent_func

    async def scene_code_review(self, code: str) -> AsyncGenerator[str, None]:
        """
        场景4：代码审查
        Claude 审查代码 → GLM 提供优化建议 → Claude 总结

        Args:
            code: 要审查的代码

        Yields:
            str: 场景执行过程的 HTML 输出
        """
        yield "sys", "🔍 场景4：代码审查"
        yield "user", f"请审查以下代码：\n```\n{code[:500]}...\n```"

        # Step 1: Claude 审查代码
        yield "sys", "Step 1: Claude 正在审查代码..."
        claude_review = await self.call_agent(
            "claude",
            f"请审查以下代码，指出潜在问题（安全性、性能、可读性）：\n\n```\n{code}\n```"
        )
        yield "claude", claude_review

        # Step 2: GLM 提供优化建议
        yield "sys", "Step 2: GLM-5.1 正在提供优化建议..."
        glm_suggestions = await self.call_agent(
            "glm",
            f"Claude 对代码的审查意见：\n{claude_review}\n\n请你提供具体的优化建议和改进代码示例。"
        )
        yield "glm", glm_suggestions

        # Step 3: Claude 总结
        yield "sys", "Step 3: Claude 正在整理最终报告..."
        summary = await self.call_agent(
            "claude",
            f"代码审查总结：\n审查意见：{claude_review}\n优化建议：{glm_suggestions}\n\n请整理为结构化的代码审查报告。"
        )
        yield "claude", summary
        yield "sys", "✅ 代码审查完成！"

    async def scene_translation(self, text: str, target_lang: str) -> AsyncGenerator[str, None]:
        """
        场景5：翻译与润色
        GLM 翻译 → Claude 润色 → GLM 校对

        Args:
            text: 要翻译的文本
            target_lang: 目标语言

        Yields:
            str: 场景执行过程的 HTML 输出
        """
        yield "sys", f"🌐 场景5：翻译与润色（目标语言：{target_lang}）"
        yield "user", f"请翻译：{text[:200]}..."

        # Step 1: GLM 翻译
        yield "sys", "Step 1: GLM-5.1 正在翻译..."
        translation = await self.call_agent(
            "glm",
            f"请将以下文本翻译为{target_lang}，保持原意和语气：\n\n{text}"
        )
        yield "glm", translation

        # Step 2: Claude 润色
        yield "sys", "Step 2: Claude 正在润色..."
        polished = await self.call_agent(
            "claude",
            f"请润色以下{target_lang}翻译，使其更地道、流畅：\n\n{translation}"
        )
        yield "claude", polished

        # Step 3: GLM 校对
        yield "sys", "Step 3: GLM-5.1 正在校对..."
        final = await self.call_agent(
            "glm",
            f"原文：{text}\n\n润色后的翻译：{polished}\n\n请校对翻译准确性，如有问题请指出并给出最终版本。"
        )
        yield "glm", final
        yield "sys", "✅ 翻译完成！"

    async def scene_brainstorm(self, topic: str) -> AsyncGenerator[str, None]:
        """
        场景6：头脑风暴
        Claude 提出3个想法 → GLM 提出3个想法 → Claude 综合评估

        Args:
            topic: 头脑风暴的主题

        Yields:
            str: 场景执行过程的 HTML 输出
        """
        yield "sys", f"💡 场景6：头脑风暴 - {topic}"
        yield "user", f"主题：{topic}"

        # Round 1: Claude 提出想法
        yield "sys", "Round 1: Claude 提出创意..."
        claude_ideas = await self.call_agent(
            "claude",
            f"针对「{topic}」进行头脑风暴，提出3个创新想法，每个想法包含：核心概念、实现方式、预期效果。"
        )
        yield "claude", claude_ideas

        # Round 2: GLM 提出想法
        yield "sys", "Round 2: GLM-5.1 提出创意..."
        glm_ideas = await self.call_agent(
            "glm",
            f"Claude 对「{topic}」提出了以下想法：\n{claude_ideas}\n\n请你从不同角度提出3个新的创意想法。"
        )
        yield "glm", glm_ideas

        # Round 3: Claude 评估
        yield "sys", "Round 3: Claude 综合评估..."
        evaluation = await self.call_agent(
            "claude",
            f"头脑风暴主题：{topic}\n\nClaude的想法：{claude_ideas}\n\nGLM的想法：{glm_ideas}\n\n请评估所有想法的可行性、创新性、影响力，并推荐最佳方案。"
        )
        yield "claude", evaluation
        yield "sys", "✅ 头脑风暴完成！"

    async def scene_debate(self, topic: str) -> AsyncGenerator[str, None]:
        """
        场景7：辩论对抗
        Claude 正方 → GLM 反方 → Claude 反驳 → GLM 反驳 → Claude 总结

        Args:
            topic: 辩论主题

        Yields:
            str: 场景执行过程的 HTML 输出
        """
        yield "sys", f"⚔️ 场景7：辩论对抗 - {topic}"
        yield "user", f"辩题：{topic}"

        # Round 1: Claude 正方立论
        yield "sys", "Round 1: Claude（正方）立论..."
        claude_arg1 = await self.call_agent(
            "claude",
            f"辩题：{topic}\n\n你是正方，请提出3个支持论点，每个论点包含论据和例证。"
        )
        yield "claude", f"【正方立论】\n{claude_arg1}"

        # Round 2: GLM 反方立论
        yield "sys", "Round 2: GLM-5.1（反方）立论..."
        glm_arg1 = await self.call_agent(
            "glm",
            f"辩题：{topic}\n\n正方观点：{claude_arg1}\n\n你是反方，请提出3个反对论点，并反驳正方观点。"
        )
        yield "glm", f"【反方立论】\n{glm_arg1}"

        # Round 3: Claude 反驳
        yield "sys", "Round 3: Claude（正方）反驳..."
        claude_arg2 = await self.call_agent(
            "claude",
            f"反方观点：{glm_arg1}\n\n请针对反方论点进行反驳，并补充正方论据。"
        )
        yield "claude", f"【正方反驳】\n{claude_arg2}"

        # Round 4: GLM 反驳
        yield "sys", "Round 4: GLM-5.1（反方）反驳..."
        glm_arg2 = await self.call_agent(
            "glm",
            f"正方反驳：{claude_arg2}\n\n请针对正方的反驳进行回应，并强化反方立场。"
        )
        yield "glm", f"【反方反驳】\n{glm_arg2}"

        # Round 5: Claude 总结
        yield "sys", "Round 5: Claude 中立总结..."
        summary = await self.call_agent(
            "claude",
            f"辩题：{topic}\n\n正方论点：{claude_arg1}\n{claude_arg2}\n\n反方论点：{glm_arg1}\n{glm_arg2}\n\n请以中立视角总结双方观点，分析各自优劣，给出平衡的结论。"
        )
        yield "claude", f"【中立总结】\n{summary}"
        yield "sys", "✅ 辩论结束！"

    async def scene_story_creation(self, theme: str) -> AsyncGenerator[str, None]:
        """
        场景8：故事接龙
        Claude 开头 → GLM 发展 → Claude 高潮 → GLM 结局

        Args:
            theme: 故事主题

        Yields:
            str: 场景执行过程的 HTML 输出
        """
        yield "sys", f"📖 场景8：故事接龙 - {theme}"
        yield "user", f"主题：{theme}"

        # Part 1: Claude 开头
        yield "sys", "Part 1: Claude 创作开头..."
        opening = await self.call_agent(
            "claude",
            f"请以「{theme}」为主题，创作一个故事的开头（200字左右），设定人物、场景、冲突。"
        )
        yield "claude", f"【开头】\n{opening}"

        # Part 2: GLM 发展
        yield "sys", "Part 2: GLM-5.1 发展剧情..."
        development = await self.call_agent(
            "glm",
            f"故事开头：{opening}\n\n请继续发展剧情（200字左右），推进冲突，增加悬念。"
        )
        yield "glm", f"【发展】\n{development}"

        # Part 3: Claude 高潮
        yield "sys", "Part 3: Claude 创作高潮..."
        climax = await self.call_agent(
            "claude",
            f"故事前文：\n开头：{opening}\n发展：{development}\n\n请创作高潮部分（200字左右），冲突达到顶点。"
        )
        yield "claude", f"【高潮】\n{climax}"

        # Part 4: GLM 结局
        yield "sys", "Part 4: GLM-5.1 创作结局..."
        ending = await self.call_agent(
            "glm",
            f"故事前文：\n{opening}\n{development}\n{climax}\n\n请创作结局（200字左右），解决冲突，给出圆满或开放式结尾。"
        )
        yield "glm", f"【结局】\n{ending}"

        # 完整故事
        yield "sys", "✅ 故事创作完成！"
        full_story = f"【完整故事】\n\n{opening}\n\n{development}\n\n{climax}\n\n{ending}"
        yield "claude", full_story

    async def scene_problem_solving(self, problem: str) -> AsyncGenerator[str, None]:
        """
        场景9：问题解决
        Claude 分析问题 → GLM 提供方案 → Claude 评估方案 → GLM 优化方案

        Args:
            problem: 要解决的问题

        Yields:
            str: 场景执行过程的 HTML 输出
        """
        yield "sys", f"🔧 场景9：问题解决"
        yield "user", f"问题：{problem}"

        # Step 1: Claude 分析问题
        yield "sys", "Step 1: Claude 分析问题..."
        analysis = await self.call_agent(
            "claude",
            f"请分析以下问题：\n{problem}\n\n包括：问题本质、影响因素、约束条件、成功标准。"
        )
        yield "claude", analysis

        # Step 2: GLM 提供方案
        yield "sys", "Step 2: GLM-5.1 提供解决方案..."
        solutions = await self.call_agent(
            "glm",
            f"问题分析：{analysis}\n\n请提供3个解决方案，每个方案包含：实施步骤、所需资源、预期效果、风险评估。"
        )
        yield "glm", solutions

        # Step 3: Claude 评估方案
        yield "sys", "Step 3: Claude 评估方案..."
        evaluation = await self.call_agent(
            "claude",
            f"问题：{problem}\n\n解决方案：{solutions}\n\n请评估各方案的可行性、成本、风险，推荐最佳方案。"
        )
        yield "claude", evaluation

        # Step 4: GLM 优化方案
        yield "sys", "Step 4: GLM-5.1 优化最佳方案..."
        optimized = await self.call_agent(
            "glm",
            f"推荐方案：{evaluation}\n\n请优化该方案，提供详细的实施计划和应急预案。"
        )
        yield "glm", optimized
        yield "sys", "✅ 问题解决方案完成！"

    def get_all_scenarios(self):
        """获取所有场景列表"""
        return [
            {
                "id": "scene1",
                "name": "任务委派",
                "description": "Claude 分析任务 → GLM 执行 → Claude 总结",
                "icon": "📋"
            },
            {
                "id": "scene2",
                "name": "多轮对话",
                "description": "Claude 引入 → GLM 补充 → Claude 综合",
                "icon": "💬"
            },
            {
                "id": "scene3",
                "name": "信息检索+总结",
                "description": "GLM 生成详细内容 → Claude 分析总结",
                "icon": "📊"
            },
            {
                "id": "scene4",
                "name": "代码审查",
                "description": "Claude 审查 → GLM 优化建议 → Claude 报告",
                "icon": "🔍"
            },
            {
                "id": "scene5",
                "name": "翻译与润色",
                "description": "GLM 翻译 → Claude 润色 → GLM 校对",
                "icon": "🌐"
            },
            {
                "id": "scene6",
                "name": "头脑风暴",
                "description": "双 Agent 提出创意 → Claude 评估",
                "icon": "💡"
            },
            {
                "id": "scene7",
                "name": "辩论对抗",
                "description": "Claude 正方 ⚔️ GLM 反方 → 多轮辩论",
                "icon": "⚔️"
            },
            {
                "id": "scene8",
                "name": "故事接龙",
                "description": "双 Agent 接力创作完整故事",
                "icon": "📖"
            },
            {
                "id": "scene9",
                "name": "问题解决",
                "description": "分析 → 方案 → 评估 → 优化",
                "icon": "🔧"
            }
        ]
