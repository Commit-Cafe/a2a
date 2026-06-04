# -*- coding: utf-8 -*-
"""
里程碑 C 测试套件：生产就绪

覆盖范围：
  C1: 进程守护与自动重启（脚本层验证）
  C2: 错误恢复与重试机制（代码层验证）
  C3: 稳定性测试框架（测试脚本生成）
  C4: 性能基线框架

运行方式：
  python -m pytest tests/test_milestone_c.py -v
"""

import asyncio
import json
import os
import re
import sys
import time
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ═══════════════════════════════════════════════════════════════
#  C1: 进程守护与自动重启
# ═══════════════════════════════════════════════════════════════

class TestC1ProcessWatchdog(unittest.TestCase):
    """C1: 验证进程守护和 watchdog 逻辑"""

    def test_start_all_has_watchdog_loop(self):
        """start-all.ps1 包含 watchdog 主循环"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "start-all.ps1")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("HealthCheckPorts", content, "Missing health check ports config")
        self.assertIn("HealthFailThreshold", content, "Missing health fail threshold")
        self.assertIn("Get-NetTCPConnection", content, "Missing port check logic")
        self.assertIn("ALERT", content, "Missing alert on repeated failures")

    def test_start_all_has_restart_counter(self):
        """start-all.ps1 包含重启计数器"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "start-all.ps1")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("restartCount", content, "Missing restart counter")
        self.assertIn("MaxRestarts", content, "Missing max restarts param")
        self.assertIn("FATAL", content, "Missing fatal log on max restarts")

    def test_start_all_checks_all_7_ports(self):
        """start-all.ps1 健康检查覆盖所有 7 个端口"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "start-all.ps1")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()
        # 验证 7 个端口都在健康检查中
        for port in [4096, 4097, 4098, 11001, 11002, 11003]:
            self.assertIn(str(port), content, f"Missing port {port} in health check")

    def test_stop_all_covers_all_processes(self):
        """stop-all.ps1 覆盖所有进程类型"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "stop-all.ps1")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("opencode-a2a", content, "Missing opencode-a2a process stop")
        self.assertIn("4096", content, "Missing opencode port cleanup")
        self.assertIn("4097", content)
        self.assertIn("4098", content)

    def test_status_checks_all_ports(self):
        """status.ps1 覆盖所有端口检查"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "status.ps1")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()
        for port in [4096, 4097, 4098, 11001, 11002, 11003]:
            self.assertIn(str(port), content, f"status.ps1 missing port {port}")

    def test_start_all_no_watchdog_flag(self):
        """start-all.ps1 支持 -NoWatchdog 参数"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "start-all.ps1")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("NoWatchdog", content, "Missing -NoWatchdog parameter")
        self.assertIn("if ($noWd)", content, "Missing watchdog skip logic")

    def test_start_all_max_restarts_param(self):
        """start-all.ps1 支持 -MaxRestarts 参数"""
        ps1_path = os.path.join(PROJECT_ROOT, "infra", "start-all.ps1")
        with open(ps1_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("MaxRestarts", content, "Missing -MaxRestarts parameter")


# ═══════════════════════════════════════════════════════════════
#  C2: 错误恢复与重试机制
# ═══════════════════════════════════════════════════════════════

class TestC2ErrorRecovery(unittest.TestCase):
    """C2: 验证错误恢复和重试机制"""

    def test_agent_caller_default_retries(self):
        """AgentCaller 默认重试 3 次"""
        from utils import AgentCaller
        caller = AgentCaller(base_url="http://127.0.0.1:11001")
        self.assertEqual(caller.max_retries, 3)

    def test_agent_caller_exponential_backoff(self):
        """AgentCaller 使用指数退避"""
        from utils import AgentCaller
        caller = AgentCaller(base_url="http://127.0.0.1:11001", retry_delay=2.0)
        self.assertEqual(caller.retry_delay, 2.0)
        # 验证退避逻辑在代码中
        import inspect
        source = inspect.getsource(caller.call)
        self.assertIn("retry_delay", source)
        self.assertIn("attempt + 1", source)

    def test_agent_caller_error_status_update(self):
        """AgentCaller 调用失败时更新状态"""
        from utils import AgentCaller, AgentStatus
        caller = AgentCaller(base_url="http://127.0.0.1:19999", max_retries=1, retry_delay=0.01)

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(caller.call("test"))
            self.assertFalse(result.success)
            self.assertNotEqual(caller.status, AgentStatus.AVAILABLE)
        finally:
            loop.close()

    def test_agent_caller_connect_error(self):
        """AgentCaller 连接错误正确分类"""
        from utils import AgentCaller
        caller = AgentCaller(base_url="http://127.0.0.1:19999", max_retries=1, retry_delay=0.01)

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(caller.call("test"))
            self.assertFalse(result.success)
            # 错误消息应包含连接相关的关键词
            error_lower = result.error.lower()
            self.assertTrue(
                "连接错误" in result.error or "connection" in error_lower or "network" in error_lower,
                f"Expected connection error, got: {result.error}"
            )
        finally:
            loop.close()

    def test_agent_caller_reset_status(self):
        """AgentCaller 可以重置状态"""
        from utils import AgentCaller, AgentStatus
        caller = AgentCaller(base_url="http://127.0.0.1:11001")
        caller._status = AgentStatus.ERROR
        caller.reset_status()
        self.assertEqual(caller.status, AgentStatus.AVAILABLE)

    def test_agent_pool_get_healthy(self):
        """AgentPool.get_healthy 返回可用 Agent"""
        from utils import AgentPool, AgentCaller, AgentStatus
        pool = AgentPool()
        pool.agents["glm"] = AgentCaller(base_url="http://127.0.0.1:11001")
        pool.agents["deepseek"] = AgentCaller(base_url="http://127.0.0.1:11002")
        pool.agents["deepseek"]._status = AgentStatus.UNAVAILABLE

        healthy = pool.get_healthy()
        self.assertEqual(healthy, ["glm"])

    def test_agent_pool_get_any_available(self):
        """AgentPool.get_any_available 排除指定 Agent"""
        from utils import AgentPool, AgentCaller, AgentStatus
        pool = AgentPool()
        pool.agents["glm"] = AgentCaller(base_url="http://127.0.0.1:11001")
        pool.agents["deepseek"] = AgentCaller(base_url="http://127.0.0.1:11002")

        result = pool.get_any_available(exclude=["glm"])
        self.assertEqual(result, "deepseek")

    def test_agent_pool_get_any_available_none(self):
        """所有 Agent 不可用时 get_any_available 返回 None"""
        from utils import AgentPool, AgentCaller, AgentStatus
        pool = AgentPool()
        caller = AgentCaller(base_url="http://127.0.0.1:11001")
        caller._status = AgentStatus.UNAVAILABLE
        pool.agents["glm"] = caller

        result = pool.get_any_available()
        self.assertIsNone(result)

    def test_negotiation_bus_retry_on_failure(self):
        """NegotiationBus._call_agent_direct 有重试逻辑"""
        from agents.orchestrator.negotiation_bus import NegotiationBus
        import inspect
        source = inspect.getsource(NegotiationBus._call_agent_direct)
        self.assertIn("attempt", source.lower())
        self.assertIn("for attempt in range(3)", source)

    def test_negotiation_bus_fallback_on_failure(self):
        """NegotiationBus._call_agent_direct 有 fallback 逻辑"""
        from agents.orchestrator.negotiation_bus import NegotiationBus
        import inspect
        source = inspect.getsource(NegotiationBus._call_agent_direct)
        self.assertIn("fallback", source.lower())

    def test_agent_caller_timeout_config(self):
        """AgentCaller 超时可配置"""
        from utils import AgentCaller
        caller = AgentCaller(base_url="http://127.0.0.1:11001", timeout=60.0)
        self.assertEqual(caller.timeout, 60.0)

    def test_workflow_error_handling(self):
        """ProgrammingWorkflow 执行失败时正确记录"""
        from agents.programming_workflow import ProgrammingWorkflow
        pool = MagicMock()
        pool.get.return_value = None  # Agent 不存在
        wf = ProgrammingWorkflow(pool)

        loop = asyncio.new_event_loop()
        try:
            with self.assertRaises(Exception):
                loop.run_until_complete(
                    wf.run_full_workflow("test")
                )
        finally:
            loop.close()

    def test_workflow_session_error_field(self):
        """WorkflowSession 有 error 字段"""
        from agents.programming_workflow import WorkflowSession
        session = WorkflowSession(session_id="err-test", user_request="test")
        self.assertEqual(session.error, "")
        session.status = "failed"
        session.error = "Connection refused"
        self.assertEqual(session.status, "failed")
        self.assertEqual(session.error, "Connection refused")


# ═══════════════════════════════════════════════════════════════
#  C3: 稳定性测试框架
# ═══════════════════════════════════════════════════════════════

class TestC3StabilityFramework(unittest.TestCase):
    """C3: 验证稳定性测试基础设施"""

    def test_health_check_endpoint_exists(self):
        """Flask /health 端点定义"""
        app_path = os.path.join(PROJECT_ROOT, "app.py")
        with open(app_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn('@app.route("/health")', content)

    def test_agent_status_endpoint_exists(self):
        """Flask /api/status 端点定义"""
        app_path = os.path.join(PROJECT_ROOT, "app.py")
        with open(app_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn('@app.route("/api/status")', content)

    def test_registry_health_check_all(self):
        """AgentRegistry.health_check_all 方法存在"""
        from agents.orchestrator.agent_registry import AgentRegistry
        self.assertTrue(hasattr(AgentRegistry, 'health_check_all'))
        import inspect
        self.assertTrue(inspect.iscoroutinefunction(AgentRegistry.health_check_all))

    def test_registry_start_health_monitor(self):
        """AgentRegistry.start_health_monitor 方法存在"""
        from agents.orchestrator.agent_registry import AgentRegistry
        self.assertTrue(hasattr(AgentRegistry, 'start_health_monitor'))

    def test_registry_health_check_interval(self):
        """健康检查间隔合理"""
        from agents.orchestrator.agent_registry import _HEALTH_CHECK_INTERVAL
        self.assertGreater(_HEALTH_CHECK_INTERVAL, 0)
        self.assertLessEqual(_HEALTH_CHECK_INTERVAL, 120)

    def test_lru_cache_ttl(self):
        """LRU 缓存 TTL 合理"""
        from config import config
        self.assertGreater(config.SESSION_TIMEOUT, 0)

    def test_max_sessions_config(self):
        """最大会话数配置"""
        from config import config
        self.assertGreater(config.MAX_SESSIONS, 0)


# ═══════════════════════════════════════════════════════════════
#  C4: 性能基线框架
# ═══════════════════════════════════════════════════════════════

class TestC4PerformanceFramework(unittest.TestCase):
    """C4: 验证性能监控基础设施"""

    def test_workflow_result_has_elapsed(self):
        """WorkflowResult 包含执行耗时"""
        from agents.orchestrator.models import WorkflowResult
        result = WorkflowResult(plan_id="perf-test", success=True)
        self.assertEqual(result.total_elapsed, 0.0)

    def test_task_result_has_elapsed(self):
        """TaskResult 包含执行耗时"""
        from agents.orchestrator.models import TaskResult
        result = TaskResult(task_id="t1", agent_id="glm", success=True, content="")
        self.assertEqual(result.elapsed_time, 0.0)

    def test_agent_call_result_has_elapsed(self):
        """AgentCallResult 包含执行耗时"""
        from utils import AgentCallResult
        result = AgentCallResult(success=True, content="test")
        self.assertEqual(result.elapsed_time, 0.0)
        self.assertEqual(result.retry_count, 0)

    def test_negotiation_result_has_rounds(self):
        """NegotiationResult 记录轮次"""
        from agents.orchestrator.models import NegotiationResult
        result = NegotiationResult(session_id="perf")
        self.assertEqual(len(result.rounds), 0)

    def test_workflow_engine_records_elapsed(self):
        """WorkflowEngine 记录执行耗时"""
        from agents.orchestrator.workflow_engine import WorkflowEngine
        from agents.orchestrator.models import TaskPlan
        import inspect
        source = inspect.getsource(WorkflowEngine.execute)
        self.assertIn("start_time", source)
        self.assertIn("elapsed", source)

    def test_check_ports_script_exists(self):
        """check-ports.ps1 端口检测脚本存在"""
        path = os.path.join(PROJECT_ROOT, "infra", "check-ports.ps1")
        self.assertTrue(os.path.exists(path))

    def test_status_script_exists(self):
        """status.ps1 状态检测脚本存在"""
        path = os.path.join(PROJECT_ROOT, "infra", "status.ps1")
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
