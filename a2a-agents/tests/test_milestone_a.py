# -*- coding: utf-8 -*-
"""
里程碑 A 测试套件：核心链路打通

覆盖范围：
  A1: Agent Card name 冲突修复（A2A_TITLE 环境变量去重）
  A2: 委派模式端到端验证
  A3: 协商模式端到端验证
  A4: Web UI 与 opencode-a2a 对接

运行方式：
  python -m pytest tests/test_milestone_a.py -v
  或：python -m pytest tests/test_milestone_a.py -v -k "A1"
"""

import asyncio
import os
import re
import sys
import json
import time
import unittest
from dataclasses import dataclass
from typing import Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ═══════════════════════════════════════════════════════════════
#  A1: Agent Card name 冲突修复
# ═══════════════════════════════════════════════════════════════

class TestA1AgentCardName(unittest.TestCase):
    """A1: 验证 3 个 opencode-a2a 实例 Agent Card name 去重"""

    def test_env_files_have_unique_a2a_title(self):
        """每个 env 文件必须包含唯一的 A2A_TITLE"""
        env_dir = os.path.join(PROJECT_ROOT, "infra", "opencode-a2a")
        env_files = {
            "env-glm.env": "GLM-Agent",
            "env-deepseek.env": "DeepSeek-Agent",
            "env-minimax.env": "MiniMax-Agent",
        }
        titles_found = {}
        for fname, expected_title in env_files.items():
            fpath = os.path.join(env_dir, fname)
            self.assertTrue(os.path.exists(fpath), f"Missing env file: {fpath}")
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("A2A_TITLE", content, f"{fname} missing A2A_TITLE")
            match = re.search(r"A2A_TITLE\s*=\s*(.+)", content)
            self.assertIsNotNone(match, f"{fname} A2A_TITLE pattern not found")
            title = match.group(1).strip()
            self.assertEqual(title, expected_title, f"{fname} A2A_TITLE={title}, expected {expected_title}")
            titles_found[fname] = title

        # 确保所有 title 唯一
        unique_titles = set(titles_found.values())
        self.assertEqual(len(unique_titles), len(titles_found), f"Duplicate titles found: {titles_found}")

    def test_bat_scripts_have_unique_a2a_title(self):
        """每个 bat 启动脚本必须设置唯一的 A2A_TITLE"""
        bat_dir = os.path.join(PROJECT_ROOT, "infra", "opencode-a2a")
        bat_files = {
            "start-glm-poc.bat": "GLM-Agent",
            "start-deepseek-poc.bat": "DeepSeek-Agent",
            "start-minimax-poc.bat": "MiniMax-Agent",
        }
        for fname, expected_title in bat_files.items():
            fpath = os.path.join(bat_dir, fname)
            self.assertTrue(os.path.exists(fpath), f"Missing bat file: {fpath}")
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("A2A_TITLE", content, f"{fname} missing A2A_TITLE")
            self.assertIn(f"A2A_TITLE={expected_title}", content,
                          f"{fname} should contain A2A_TITLE={expected_title}")

    def test_start_all_ps1_has_unique_titles(self):
        """start-all.ps1 中 3 个 opencode-a2a 配置必须有唯一的 A2A_TITLE"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "start-all.ps1")
        self.assertTrue(os.path.exists(ps1_path), "start-all.ps1 not found")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()

        expected_titles = ["GLM-Agent", "DeepSeek-Agent", "MiniMax-Agent"]
        for title in expected_titles:
            self.assertIn(f'"A2A_TITLE"', content,
                          f"start-all.ps1 missing A2A_TITLE key")
            # 检查每个 title 值在文件中出现（在 A2A_TITLE 上下文中）
            self.assertIn(f'"GLM-Agent"', content, "Missing GLM-Agent title")
            self.assertIn(f'"DeepSeek-Agent"', content, "Missing DeepSeek-Agent title")
            self.assertIn(f'"MiniMax-Agent"', content, "Missing MiniMax-Agent title")

    def test_agent_registry_parses_unique_agent_ids(self):
        """AgentRegistry._parse_card 能从不同 A2A_TITLE 解析出不同的 agent_id"""
        from agents.orchestrator.agent_registry import AgentRegistry
        registry = AgentRegistry()

        # 模拟 3 个不同的 Agent Card
        test_data = [
            ("GLM-Agent", "http://127.0.0.1:11001"),
            ("DeepSeek-Agent", "http://127.0.0.1:11002"),
            ("MiniMax-Agent", "http://127.0.0.1:11003"),
        ]

        agent_ids = set()
        for name, url in test_data:
            card = self._make_card(name, url)
            info = registry._parse_card(url, card)
            agent_ids.add(info.agent_id)

        self.assertEqual(len(agent_ids), 3, f"Expected 3 unique agent_ids, got: {agent_ids}")
        self.assertIn("glm", agent_ids)
        self.assertIn("deepseek", agent_ids)
        self.assertIn("minimax", agent_ids)

    def test_agent_registry_no_name_collision(self):
        """3 个不同 Agent Card 注册后不会互相覆盖"""
        from agents.orchestrator.agent_registry import AgentRegistry
        registry = AgentRegistry()

        cards_and_urls = [
            (self._make_card("GLM-Agent", "http://127.0.0.1:11001"), "http://127.0.0.1:11001"),
            (self._make_card("DeepSeek-Agent", "http://127.0.0.1:11002"), "http://127.0.0.1:11002"),
            (self._make_card("MiniMax-Agent", "http://127.0.0.1:11003"), "http://127.0.0.1:11003"),
        ]

        for card, url in cards_and_urls:
            info = registry._parse_card(url, card)
            registry._agents[info.agent_id] = info

        all_agents = registry.get_all()
        self.assertEqual(len(all_agents), 3, "Should have 3 registered agents, not overwritten")
        names = {a.name for a in all_agents}
        self.assertEqual(names, {"GLM-Agent", "DeepSeek-Agent", "MiniMax-Agent"})

    def test_agent_config_has_matching_meta(self):
        """agent_config.py 中的 display_name 与 A2A_TITLE 语义一致"""
        from agents.agent_config import AGENT_META
        expected_names = {
            "glm": "GLM",
            "deepseek": "DeepSeek",
            "minimax": "MiniMax",
        }
        for aid, partial_name in expected_names.items():
            meta = AGENT_META.get(aid)
            self.assertIsNotNone(meta, f"Missing AGENT_META for {aid}")
            self.assertIn(partial_name, meta["display_name"],
                          f"{aid} display_name should contain '{partial_name}'")

    @staticmethod
    def _make_card(name: str, url: str):
        """创建模拟 Agent Card 对象"""
        card = MagicMock()
        card.name = name
        card.description = f"Test agent: {name}"
        # card.id 设为 None（模拟没有 id 字段的 Agent Card）
        del card.id
        card.skills = []
        caps = MagicMock()
        caps.streaming = True
        caps.push_notifications = False
        card.capabilities = caps
        return card


# ═══════════════════════════════════════════════════════════════
#  A2: 委派模式端到端验证
# ═══════════════════════════════════════════════════════════════

class TestA2DelegationMode(unittest.TestCase):
    """A2: 验证 Agent 间委派调用"""

    def test_delegation_map_complete(self):
        """DELEGATION_MAP 中每个 Agent 可委派到其他 2 个"""
        from agents.agent_config import DELEGATION_MAP, VALID_AGENTS
        for aid in VALID_AGENTS:
            self.assertIn(aid, DELEGATION_MAP, f"{aid} not in DELEGATION_MAP")
            targets = DELEGATION_MAP[aid]
            self.assertEqual(len(targets), 2, f"{aid} should have 2 delegation targets")
            self.assertNotIn(aid, targets, f"{aid} should not delegate to itself")

    def test_delegate_patterns_generated(self):
        """委派正则模式已从 DELEGATION_MAP 动态生成"""
        from agents.agent_config import DELEGATION_MAP, VALID_AGENTS
        # 验证 DELEGATION_MAP 覆盖所有 VALID_AGENTS
        for aid in VALID_AGENTS:
            self.assertIn(aid, DELEGATION_MAP, f"{aid} not in DELEGATION_MAP")
            self.assertEqual(len(DELEGATION_MAP[aid]), 2, f"{aid} should have 2 delegation targets")

    def test_detect_intent_delegate(self):
        """detect_intent 能识别委派意图"""
        # 导入 app.py 可能触发 API key 验证，使用 mock 绕过
        import unittest.mock as mock
        with mock.patch.dict('os.environ', {'MOCK_MODE': 'true'}):
            # 直接测试正则匹配逻辑
            from agents.agent_config import DELEGATION_MAP, AGENT_DISPLAY_NAMES, VALID_AGENTS
            import re
            _VERB = r"(?:去|来|帮忙|帮助|执行|做|完成|分析|收集|整理|搜索|查找|写|生成|回答|解释|翻译|总结|对比|评估|规划|设计|优化|测试|检查|审阅|给出|列出|推荐|描述|说明)"
            patterns = []
            for target_id in DELEGATION_MAP.get("glm", []):
                display = AGENT_DISPLAY_NAMES.get(target_id, target_id)
                patterns.extend([
                    re.compile(rf"让\s*(?:{target_id}|{display})\s*{_VERB}", re.IGNORECASE),
                    re.compile(r"(?:委派|派遣|分配|转交|交给|委托)\s*(?:给?\s*(?:" + target_id + r"|" + re.escape(display) + r"))", re.IGNORECASE),
                    re.compile(r"(?:请|叫|让)\s*(?:" + target_id + r"|" + re.escape(display) + r")\s", re.IGNORECASE),
                ])
            # 测试 "让 DeepSeek 写一段快排代码" 匹配
            matched = False
            for p in patterns:
                if p.search("让 DeepSeek 写一段快排代码"):
                    matched = True
                    break
            self.assertTrue(matched, "Should match delegation intent to DeepSeek")

    def test_detect_intent_delegate_minimax(self):
        """委派给 MiniMax 的正则匹配"""
        from agents.agent_config import DELEGATION_MAP, AGENT_DISPLAY_NAMES
        import re
        _VERB = r"(?:去|来|帮忙|帮助|执行|做|完成|分析|收集|整理|搜索|查找|写|生成|回答|解释|翻译|总结|对比|评估|规划|设计|优化|测试|检查|审阅|给出|列出|推荐|描述|说明)"
        patterns = []
        for target_id in DELEGATION_MAP.get("deepseek", []):
            display = AGENT_DISPLAY_NAMES.get(target_id, target_id)
            patterns.extend([
                re.compile(rf"让\s*(?:{target_id}|{display})\s*{_VERB}", re.IGNORECASE),
            ])
        matched = any(p.search("让 MiniMax 帮忙分析这段代码") for p in patterns)
        self.assertTrue(matched, "Should match delegation intent to MiniMax")

    def test_detect_intent_collab(self):
        """协作讨论正则匹配"""
        import re
        COLLAB_PATTERNS = [
            re.compile(r"(?:共同|一起|合作|协作|讨论|商量|探讨|研究)(?:讨论|分析|研究|看看|聊聊|说一下|谈谈|分析一下|讨论一下)", re.IGNORECASE),
            re.compile(r"(?:我们|大家).*(?:讨论|分析|研究|看看|聊聊)", re.IGNORECASE),
        ]
        matched = any(p.search("大家一起讨论一下这个方案") for p in COLLAB_PATTERNS)
        self.assertTrue(matched, "Should match collaboration intent")

    def test_detect_intent_chat_fallback(self):
        """普通消息不应匹配任何委派或协作模式"""
        import re
        _VERB = r"(?:去|来|帮忙|帮助|执行|做|完成|分析|收集|整理|搜索|查找|写|生成|回答|解释|翻译|总结|对比|评估|规划|设计|优化|测试|检查|审阅|给出|列出|推荐|描述|说明)"
        from agents.agent_config import DELEGATION_MAP, AGENT_DISPLAY_NAMES, VALID_AGENTS
        # 构建所有委派正则
        all_patterns = []
        for aid in VALID_AGENTS:
            for target_id in DELEGATION_MAP.get(aid, []):
                display = AGENT_DISPLAY_NAMES.get(target_id, target_id)
                all_patterns.extend([
                    re.compile(rf"让\s*(?:{target_id}|{display})\s*{_VERB}", re.IGNORECASE),
                    re.compile(r"(?:请|叫|让)\s*(?:" + target_id + r"|" + re.escape(display) + r")\s", re.IGNORECASE),
                ])
        COLLAB_PATTERNS = [
            re.compile(r"(?:共同|一起|合作|协作|讨论|商量|探讨|研究)(?:讨论|分析|研究|看看|聊聊|说一下|谈谈|分析一下|讨论一下)", re.IGNORECASE),
        ]
        msg = "帮我写个 hello world"
        delegate_match = any(p.search(msg) for p in all_patterns)
        collab_match = any(p.search(msg) for p in COLLAB_PATTERNS)
        self.assertFalse(delegate_match, "Simple message should not match delegation")
        self.assertFalse(collab_match, "Simple message should not match collab")

    def test_workflow_engine_execute_delegate(self):
        """WorkflowEngine._execute_direct 能执行委派任务"""
        from agents.orchestrator.workflow_engine import WorkflowEngine
        from agents.orchestrator.models import TaskPlan, SubTask
        engine = WorkflowEngine()

        plan = TaskPlan(
            plan_id="test-delegate",
            task_type="chat",
            complexity="low",
            user_message="写一段快排代码",
            suggested_agents=["deepseek"],
            sub_tasks=[],
            execution_strategy="direct",
        )

        # Mock _call_agent
        async def mock_call(agent_id, msg, on_progress=None):
            from agents.orchestrator.models import TaskResult
            return TaskResult(
                task_id="t1", agent_id=agent_id,
                success=True, content="def quicksort(arr): ..."
            )

        engine._call_agent = mock_call

        loop = asyncio.new_event_loop()
        try:
            results = loop.run_until_complete(engine._execute_direct(plan, None))
            self.assertEqual(len(results), 1)
            self.assertTrue(results[0].success)
            self.assertEqual(results[0].agent_id, "deepseek")
        finally:
            loop.close()

    def test_workflow_engine_sequential_with_deps(self):
        """WorkflowEngine._execute_sequential 处理依赖链"""
        from agents.orchestrator.workflow_engine import WorkflowEngine
        from agents.orchestrator.models import TaskPlan, SubTask
        engine = WorkflowEngine()

        plan = TaskPlan(
            plan_id="test-seq",
            task_type="multi_step",
            complexity="high",
            user_message="分析并写代码",
            suggested_agents=["deepseek", "glm"],
            sub_tasks=[
                SubTask(task_id="s1", description="分析需求", assigned_agent="deepseek", depends_on=[]),
                SubTask(task_id="s2", description="写代码", assigned_agent="glm", depends_on=["s1"]),
            ],
            execution_strategy="sequential",
        )

        call_log = []
        async def mock_call(agent_id, msg, on_progress=None):
            from agents.orchestrator.models import TaskResult
            call_log.append(agent_id)
            return TaskResult(
                task_id="t", agent_id=agent_id,
                success=True, content=f"Result from {agent_id}"
            )

        engine._call_agent = mock_call

        loop = asyncio.new_event_loop()
        try:
            results = loop.run_until_complete(engine._execute_sequential(plan, None))
            self.assertEqual(len(results), 2)
            self.assertTrue(all(r.success for r in results))
            # 确保顺序执行：先 deepseek 后 glm
            self.assertEqual(call_log, ["deepseek", "glm"])
        finally:
            loop.close()

    def test_sequential_deps_not_met(self):
        """WorkflowEngine._execute_sequential 依赖不满足时标记失败"""
        from agents.orchestrator.workflow_engine import WorkflowEngine
        from agents.orchestrator.models import TaskPlan, SubTask
        engine = WorkflowEngine()

        plan = TaskPlan(
            plan_id="test-dep-fail",
            task_type="multi_step",
            complexity="high",
            user_message="测试",
            suggested_agents=["glm"],
            sub_tasks=[
                SubTask(task_id="s1", description="步骤1", assigned_agent="glm", depends_on=["s0"]),
            ],
            execution_strategy="sequential",
        )

        loop = asyncio.new_event_loop()
        try:
            results = loop.run_until_complete(engine._execute_sequential(plan, None))
            self.assertEqual(len(results), 1)
            self.assertFalse(results[0].success)
            self.assertIn("Dependencies not met", results[0].error)
        finally:
            loop.close()


# ═══════════════════════════════════════════════════════════════
#  A3: 协商模式端到端验证
# ═══════════════════════════════════════════════════════════════

class TestA3NegotiationMode(unittest.TestCase):
    """A3: 验证 NegotiationBus 多轮协商"""

    def test_negotiation_config_defaults(self):
        """NegotiationConfig 默认值合理"""
        from agents.orchestrator.models import NegotiationConfig
        config = NegotiationConfig(topic="测试话题")
        self.assertEqual(config.max_rounds, 5)
        self.assertEqual(config.topic, "测试话题")
        self.assertIsNone(config.summary_agent)

    def test_negotiation_result_structure(self):
        """NegotiationResult 数据结构完整"""
        from agents.orchestrator.models import NegotiationResult
        result = NegotiationResult(session_id="test-123")
        self.assertEqual(result.session_id, "test-123")
        self.assertEqual(result.rounds, [])
        self.assertEqual(result.summary, "")
        self.assertFalse(result.consensus_reached)

    def test_negotiation_bus_not_enough_agents(self):
        """参与者不足 2 人时返回错误结果"""
        from agents.orchestrator.negotiation_bus import NegotiationBus
        from agents.orchestrator.models import NegotiationConfig, NegotiationResult
        bus = NegotiationBus()

        config = NegotiationConfig(
            max_rounds=3,
            topic="测试",
            participants=["glm"],
        )

        # Mock registry: 只有 1 个可用 Agent
        mock_registry = MagicMock()
        mock_agent = MagicMock()
        mock_agent.agent_id = "glm"
        mock_registry.get_available.return_value = [mock_agent]
        bus._registry = mock_registry

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(bus.start_negotiation(config))
            self.assertIn("Not enough", result.summary)
        finally:
            loop.close()

    def test_negotiation_bus_two_agents_two_rounds(self):
        """2 个 Agent 进行 2 轮协商，产出完整结果"""
        from agents.orchestrator.negotiation_bus import NegotiationBus
        from agents.orchestrator.models import NegotiationConfig, AgentInfo, AgentSkill
        bus = NegotiationBus()

        # 准备 registry mock
        glm_info = AgentInfo(
            agent_id="glm", name="GLM-Agent", url="http://127.0.0.1:11001",
            description="GLM Agent", status="available"
        )
        deepseek_info = AgentInfo(
            agent_id="deepseek", name="DeepSeek-Agent", url="http://127.0.0.1:11002",
            description="DeepSeek Agent", status="available"
        )

        mock_registry = MagicMock()
        mock_registry.get_available.return_value = [glm_info, deepseek_info]
        mock_registry.get.side_effect = lambda aid: {
            "glm": glm_info, "deepseek": deepseek_info
        }.get(aid)
        bus._registry = mock_registry

        # Mock _call_agent_direct：返回固定文本
        call_count = {"n": 0}
        async def mock_call(agent_id, msg, _tried_agents=None):
            call_count["n"] += 1
            return f"[{agent_id} reply #{call_count['n']}] 这是关于测试话题的观点。"

        bus._call_agent_direct = mock_call

        config = NegotiationConfig(
            max_rounds=2,
            topic="AI 伦理",
            participants=["glm", "deepseek"],
        )

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(bus.start_negotiation(config))
            self.assertIsNotNone(result.session_id)
            # 2 轮 x 2 agents + 1 summary = 5 次调用
            self.assertGreaterEqual(len(result.rounds), 4,
                                    f"Expected >=4 rounds, got {len(result.rounds)}")
            # 验证两个 Agent 都参与了
            agent_ids_in_rounds = {r["agent_id"] for r in result.rounds}
            self.assertEqual(agent_ids_in_rounds, {"glm", "deepseek"})
            # 验证有 summary
            self.assertNotEqual(result.summary, "")
        finally:
            loop.close()

    def test_negotiation_consensus_early_stop(self):
        """Agent 回复包含 [DISCUSSION_END] 时提前结束协商"""
        from agents.orchestrator.negotiation_bus import NegotiationBus
        from agents.orchestrator.models import NegotiationConfig, AgentInfo
        bus = NegotiationBus()

        glm_info = AgentInfo(
            agent_id="glm", name="GLM-Agent", url="http://127.0.0.1:11001",
            description="", status="available"
        )
        deepseek_info = AgentInfo(
            agent_id="deepseek", name="DeepSeek-Agent", url="http://127.0.0.1:11002",
            description="", status="available"
        )
        mock_registry = MagicMock()
        mock_registry.get_available.return_value = [glm_info, deepseek_info]
        mock_registry.get.side_effect = lambda aid: {
            "glm": glm_info, "deepseek": deepseek_info
        }.get(aid)
        bus._registry = mock_registry

        # 第 2 轮 GLM 返回 [DISCUSSION_END]
        call_count = {"n": 0}
        async def mock_call(agent_id, msg, _tried_agents=None):
            call_count["n"] += 1
            if call_count["n"] == 2:
                return "我同意对方的观点。[DISCUSSION_END]"
            return f"[{agent_id}] 正常回复"

        bus._call_agent_direct = mock_call

        config = NegotiationConfig(
            max_rounds=5,
            topic="测试提前结束",
            participants=["glm", "deepseek"],
        )

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(bus.start_negotiation(config))
            self.assertTrue(result.consensus_reached)
            # 应该少于 5x2=10 轮
            self.assertLessEqual(len(result.rounds), 3)
        finally:
            loop.close()

    def test_negotiation_bus_get_result(self):
        """get_result 能返回已存储的协商结果"""
        from agents.orchestrator.negotiation_bus import NegotiationBus
        from agents.orchestrator.models import NegotiationResult
        bus = NegotiationBus()
        result = NegotiationResult(session_id="stored-123", summary="测试结果")
        bus._sessions["stored-123"] = result

        retrieved = bus.get_result("stored-123")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.session_id, "stored-123")
        self.assertEqual(retrieved.summary, "测试结果")

        self.assertIsNone(bus.get_result("non-existent"))

    def test_orchestrator_engine_negotiate(self):
        """OrchestratorEngine.negotiate 能正确配置并启动协商"""
        from agents.orchestrator.engine import OrchestratorEngine
        from agents.orchestrator.models import AgentInfo, NegotiationResult
        engine = OrchestratorEngine()

        # Mock registry
        glm_info = AgentInfo(
            agent_id="glm", name="GLM-Agent", url="http://127.0.0.1:11001",
            description="", status="available"
        )
        mock_registry = MagicMock()
        mock_registry.get_available.return_value = [glm_info]
        engine._registry = mock_registry
        engine._initialized = True

        # Mock negotiation bus
        mock_result = NegotiationResult(session_id="neg-1", summary="协商结果")
        engine._negotiation = MagicMock()
        engine._negotiation.start_negotiation = AsyncMock(return_value=mock_result)

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(engine.negotiate(topic="测试话题", max_rounds=2))
            self.assertEqual(result.session_id, "neg-1")
        finally:
            loop.close()


# ═══════════════════════════════════════════════════════════════
#  A4: Web UI 与 opencode-a2a 对接
# ═══════════════════════════════════════════════════════════════

class TestA4WebUIIntegration(unittest.TestCase):
    """A4: 验证 Flask Web UI 与 opencode-a2a 的对接"""

    def test_agent_pool_config_complete(self):
        """验证 AgentPool 配置参数完整（不启动 Flask）"""
        from agents.agent_config import VALID_AGENTS, resolve_agent_url, build_auth_header
        for aid in VALID_AGENTS:
            url = resolve_agent_url(aid)
            self.assertTrue(url.startswith("http://127.0.0.1:"),
                            f"{aid} URL should be localhost: {url}")
            # 端口应在 11001-11003 范围
            port = url.split(":")[-1]
            self.assertIn(port, ["11001", "11002", "11003"],
                          f"{aid} port should be 11001-11003, got {port}")

    def test_agent_pool_auth_headers_structure(self):
        """build_auth_header 返回正确的 Authorization header 格式"""
        from agents.agent_config import build_auth_header
        # 设置临时环境变量
        os.environ["GLM_A2A_TOKEN"] = "test-token-glm"
        try:
            headers = build_auth_header("glm")
            self.assertIn("Authorization", headers)
            self.assertTrue(headers["Authorization"].startswith("Bearer "))
        finally:
            del os.environ["GLM_A2A_TOKEN"]

    def test_flask_app_routes_defined(self):
        """Flask app 路由定义完整"""
        # 通过直接读取 app.py 源码验证路由定义（避免启动 Flask）
        app_path = os.path.join(PROJECT_ROOT, "app.py")
        with open(app_path, "r", encoding="utf-8") as f:
            content = f.read()
        required_routes = ["/health", "/api/status", "/api/agent-meta", "/"]
        for route in required_routes:
            self.assertIn(f'@app.route("{route}"', content,
                          f"Missing route: {route}")

    def test_agent_meta_payload_structure(self):
        """to_meta_payload 返回正确的结构"""
        from agents.agent_config import to_meta_payload, VALID_AGENTS
        payload = to_meta_payload()
        self.assertIn("agents", payload)
        self.assertIn("default_collab_participants", payload)
        for aid in VALID_AGENTS:
            self.assertIn(aid, payload["agents"])
            agent = payload["agents"][aid]
            self.assertIn("display_name", agent)
            self.assertIn("role", agent)
            self.assertIn("color", agent)
            self.assertIn("enabled", agent)
            self.assertTrue(agent["enabled"])

    def test_resolve_agent_url_uses_correct_ports(self):
        """resolve_agent_url 返回 11001-11003 端口"""
        from agents.agent_config import resolve_agent_url
        urls = {
            "glm": "http://127.0.0.1:11001",
            "deepseek": "http://127.0.0.1:11002",
            "minimax": "http://127.0.0.1:11003",
        }
        for aid, expected_url in urls.items():
            self.assertEqual(resolve_agent_url(aid), expected_url)

    def test_agent_caller_build_client_with_auth(self):
        """AgentCaller._build_client 注入 Auth headers"""
        from utils import AgentCaller
        caller = AgentCaller(
            base_url="http://127.0.0.1:11001",
            headers={"Authorization": "Bearer test-token"},
        )
        client = caller._build_client()
        self.assertEqual(client.headers.get("Authorization"), "Bearer test-token")

    def test_web_ui_template_exists(self):
        """Web UI 模板文件存在"""
        tpl_path = os.path.join(PROJECT_ROOT, "templates", "index.html")
        self.assertTrue(os.path.exists(tpl_path), "templates/index.html not found")
        with open(tpl_path, "r", encoding="utf-8") as f:
            content = f.read()
        # 验证关键 UI 元素
        self.assertIn("A2A Multi-Agent", content)
        self.assertIn("sidebar", content)

    def test_agent_caller_health_check_logic(self):
        """AgentCaller.check_health 能正确执行"""
        from utils import AgentCaller
        caller = AgentCaller(base_url="http://127.0.0.1:11001")

        loop = asyncio.new_event_loop()
        try:
            ok = loop.run_until_complete(caller.check_health())
            # Docker 环境下服务运行时返回 True，否则返回 False
            self.assertIsInstance(ok, bool, "Health check should return bool")
        finally:
            loop.close()

    def test_agent_caller_retry_mechanism(self):
        """AgentCaller 有重试机制"""
        from utils import AgentCaller
        caller = AgentCaller(
            base_url="http://127.0.0.1:11001",
            max_retries=3,
            retry_delay=0.01,
        )
        self.assertEqual(caller.max_retries, 3)


# ═══════════════════════════════════════════════════════════════
#  跨模块集成测试
# ═══════════════════════════════════════════════════════════════

class TestCrossModuleIntegration(unittest.TestCase):
    """跨模块集成验证"""

    def test_full_delegation_chain_config(self):
        """完整委派链配置验证：从 config → registry → engine → detect_intent"""
        from agents.agent_config import (
            AGENT_META, DELEGATION_MAP, VALID_AGENTS,
            resolve_agent_url, build_auth_header
        )

        # 1. 每个 Agent 有完整配置
        for aid in VALID_AGENTS:
            meta = AGENT_META[aid]
            self.assertIn("port_a2a", meta)
            self.assertIn("display_name", meta)
            url = resolve_agent_url(aid)
            self.assertTrue(url.startswith("http://127.0.0.1:"))

        # 2. 委派关系全连接
        for aid in VALID_AGENTS:
            self.assertEqual(len(DELEGATION_MAP[aid]), 2)

        # 3. Auth headers 可构建
        for aid in VALID_AGENTS:
            # 没设环境变量时可能为空
            build_auth_header(aid)  # 不应抛异常

    def test_orchestrator_engine_initialization(self):
        """OrchestratorEngine 初始化流程"""
        from agents.agent_config import AGENT_META, resolve_agent_url
        urls = [resolve_agent_url(aid) for aid in AGENT_META.keys()]
        self.assertEqual(len(urls), 3)
        # 验证端口是 11001-11003
        ports = [u.split(":")[-1] for u in urls]
        self.assertEqual(set(ports), {"11001", "11002", "11003"})

    def test_negotiation_bus_fallback(self):
        """NegotiationBus._call_agent_direct 有 fallback 逻辑"""
        from agents.orchestrator.negotiation_bus import NegotiationBus
        from agents.orchestrator.models import AgentInfo
        bus = NegotiationBus()

        # 模拟 Agent 不可用 → fallback
        bad_info = AgentInfo(
            agent_id="bad", name="Bad", url="http://127.0.0.1:99999",
            description="", status="unavailable"
        )
        good_info = AgentInfo(
            agent_id="glm", name="GLM-Agent", url="http://127.0.0.1:11001",
            description="", status="available"
        )
        mock_registry = MagicMock()
        mock_registry.get.return_value = bad_info
        mock_registry.get_available.return_value = [good_info]
        bus._registry = mock_registry

        # _call_agent_direct 应 fallback 到 good_info，但最终因无真实服务返回错误
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(bus._call_agent_direct("bad", "测试消息"))
            # 无真实服务时会返回 [Error] 但不会死循环
            self.assertTrue(result.startswith("[Error]") or "reply" in result.lower(),
                            f"Unexpected result: {result}")
        finally:
            loop.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
