"""
tests/test_stage3_switch.py
阶段 3 验证：端口切换 11001-11003 + Bearer Token 注入 + 4 种编排模式
运行前提：3 个 opencode serve + 3 个 opencode-a2a serve 已启动
"""
import json
import os
import sys
import socket

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest


# ============================================================
#  1. 端口切换验证
# ============================================================

class TestPortSwitch:
    """验证 agent_config.py 端口已切换到 11001-11003。"""

    @pytest.fixture(autouse=True)
    def _clean_port_env(self):
        """确保每个测试前清理端口环境变量。"""
        for aid in ("glm", "deepseek", "minimax"):
            os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)
        yield
        for aid in ("glm", "deepseek", "minimax"):
            os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)

    def test_glm_port_is_11001(self):
        from agents.agent_config import AGENT_META
        assert AGENT_META["glm"]["port_a2a"] == "11001"

    def test_deepseek_port_is_11002(self):
        from agents.agent_config import AGENT_META
        assert AGENT_META["deepseek"]["port_a2a"] == "11002"

    def test_minimax_port_is_11003(self):
        from agents.agent_config import AGENT_META
        assert AGENT_META["minimax"]["port_a2a"] == "11003"

    def test_resolve_url_uses_new_ports(self):
        from agents.agent_config import resolve_agent_url, AGENT_META
        for aid, meta in AGENT_META.items():
            url = resolve_agent_url(aid)
            port = meta["port_a2a"]
            assert f":{port}" in url, f"{aid} URL should contain :{port}, got {url}"

    def test_no_old_ports_in_config(self):
        """确认没有残留的 10001-10003 端口。"""
        from agents.agent_config import AGENT_META
        old_ports = {"10001", "10002", "10003"}
        for aid, meta in AGENT_META.items():
            assert meta["port_a2a"] not in old_ports, \
                f"{aid} still using old port {meta['port_a2a']}"


# ============================================================
#  2. Bearer Token 注入验证
# ============================================================

class TestBearerTokenInjection:
    """验证 Bearer Token 通过环境变量注入。"""

    def test_build_auth_header_with_token(self):
        from agents.agent_config import build_auth_header
        os.environ["GLM_A2A_TOKEN"] = "test-token-glm"
        try:
            headers = build_auth_header("glm")
            assert headers == {"Authorization": "Bearer test-token-glm"}
        finally:
            os.environ.pop("GLM_A2A_TOKEN", None)

    def test_build_auth_header_without_token(self):
        from agents.agent_config import build_auth_header
        os.environ.pop("GLM_A2A_TOKEN", None)
        headers = build_auth_header("glm")
        assert headers == {}

    def test_all_agents_token_injection(self):
        from agents.agent_config import build_auth_header, VALID_AGENTS
        tokens = {aid: f"test-token-{aid}" for aid in VALID_AGENTS}
        for aid, token in tokens.items():
            os.environ[f"{aid.upper()}_A2A_TOKEN"] = token
        try:
            for aid in VALID_AGENTS:
                headers = build_auth_header(aid)
                assert headers["Authorization"] == f"Bearer test-token-{aid}", \
                    f"{aid} token mismatch"
        finally:
            for aid in VALID_AGENTS:
                os.environ.pop(f"{aid.upper()}_A2A_TOKEN", None)

    def test_agent_pool_registers_with_headers(self):
        """验证 AgentPool 注册时注入了 Bearer Token headers。"""
        from agents.agent_config import build_auth_header, VALID_AGENTS, resolve_agent_url
        from utils.agent_caller import AgentPool

        pool = AgentPool()
        for aid in VALID_AGENTS:
            os.environ[f"{aid.upper()}_A2A_TOKEN"] = f"token-{aid}"
        try:
            for aid in VALID_AGENTS:
                pool.register(
                    aid,
                    resolve_agent_url(aid),
                    headers=build_auth_header(aid),
                )
            # 验证 headers 被正确注入
            for aid in VALID_AGENTS:
                caller = pool.get(aid)
                assert caller is not None, f"{aid} not in pool"
                assert caller.headers.get("Authorization") == f"Bearer token-{aid}", \
                    f"{aid} pool headers mismatch: {caller.headers}"
        finally:
            for aid in VALID_AGENTS:
                os.environ.pop(f"{aid.upper()}_A2A_TOKEN", None)


# ============================================================
#  3. Engine 端口解析验证
# ============================================================

class TestEnginePortResolution:
    """验证 OrchestratorEngine 的端口解析逻辑。"""

    @pytest.fixture(autouse=True)
    def _clean_port_env(self):
        """确保每个测试前清理端口环境变量。"""
        for aid in ("glm", "deepseek", "minimax"):
            os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)
        yield
        for aid in ("glm", "deepseek", "minimax"):
            os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)

    def test_default_urls_use_11000_ports(self):
        from agents.orchestrator.engine import _default_agent_urls
        urls = _default_agent_urls()
        assert len(urls) == 3
        for url in urls:
            assert any(f":{p}" in url for p in ["11001", "11002", "11003"]), \
                f"URL should use 11000 ports: {url}"

    def test_port_overrides_empty_when_no_env(self):
        """环境变量与默认值一致时，无覆盖。"""
        from agents.orchestrator.engine import _port_overrides
        # 清除所有端口环境变量
        for aid in ("glm", "deepseek", "minimax"):
            os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)
        overrides = _port_overrides()
        assert len(overrides) == 0, f"Should be empty, got {overrides}"

    def test_port_overrides_with_env(self):
        """环境变量覆盖端口时，有映射。"""
        from agents.orchestrator.engine import _port_overrides
        os.environ["GLM_AGENT_PORT"] = "99999"
        try:
            overrides = _port_overrides()
            assert "11001" in overrides
            assert overrides["11001"] == "99999"
        finally:
            os.environ.pop("GLM_AGENT_PORT", None)


# ============================================================
#  4. 端到端：Agent Card + 真实对话（需服务运行）
# ============================================================

def _check_port(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(2)
    try:
        sock.connect(("127.0.0.1", port))
        sock.close()
        return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


def _services_running():
    """检查 opencode-a2a 服务是否运行。"""
    return all(_check_port(p) for p in [11001, 11002, 11003])


@pytest.mark.skipif(not _services_running(), reason="opencode-a2a services not running")
class TestEndToEndWithToken:
    """端到端验证（带 Bearer Token）。"""

    def test_agent_card_with_token(self):
        import requests
        resp = requests.get(
            "http://127.0.0.1:11001/.well-known/agent-card.json",
            headers={"Authorization": "Bearer dev-poc-token-001"},
            timeout=5,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("name") == "GLM-Agent"

    def test_real_conversation_with_token(self):
        import requests
        resp = requests.post(
            "http://127.0.0.1:11001",
            json={
                "jsonrpc": "2.0",
                "id": "stage3-001",
                "method": "send_message",
                "params": {
                    "message": {
                        "role": "user",
                        "parts": [{"type": "text", "text": "请说'阶段3测试通过'"}],
                    }
                },
            },
            headers={
                "Authorization": "Bearer dev-poc-token-001",
                "Content-Type": "application/json",
            },
            timeout=120,
        )
        assert resp.status_code in (200, 202)


# ============================================================
#  5. Orchestrator 编排模式验证（需服务运行）
# ============================================================

def _run_async(coro):
    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            return pool.submit(asyncio.run, coro).result()
    return asyncio.run(coro)


@pytest.mark.skipif(not _services_running(), reason="opencode-a2a services not running")
class TestOrchestratorModes:
    """验证 Orchestrator 的 4 种编排模式。"""

    @pytest.fixture(autouse=True)
    def _reset(self):
        yield
        from agents.orchestrator.agent_registry import AgentRegistry
        AgentRegistry.reset()

    def _setup_registry(self):
        from agents.orchestrator.agent_registry import AgentRegistry
        from agents.agent_config import AGENT_META, build_auth_header, resolve_agent_url
        registry = AgentRegistry.get_instance()
        for aid in AGENT_META:
            url = resolve_agent_url(aid)
            token = f"dev-poc-token-{list(AGENT_META.keys()).index(aid) + 1:03d}"
            registry.set_auth_headers(url, {"Authorization": f"Bearer {token}"})

    def test_direct_mode_discover(self):
        """直发模式：Orchestrator 发现 Agent 并获取信息。"""
        from agents.orchestrator.agent_registry import AgentRegistry
        from agents.agent_config import resolve_agent_url, AGENT_META
        self._setup_registry()
        registry = AgentRegistry.get_instance()
        urls = [resolve_agent_url(aid) for aid in AGENT_META]
        results = _run_async(registry.discover_all(urls))
        assert len(results) >= 1, "Should discover at least 1 agent"

    def test_delegate_mode_health_check(self):
        """委派模式：健康检查所有 Agent。"""
        from agents.orchestrator.agent_registry import AgentRegistry
        from agents.agent_config import resolve_agent_url, AGENT_META
        self._setup_registry()
        registry = AgentRegistry.get_instance()
        urls = [resolve_agent_url(aid) for aid in AGENT_META]
        _run_async(registry.discover_all(urls))
        health = _run_async(registry.health_check_all())
        assert len(health) >= 1
        assert any(v for v in health.values()), f"All agents unhealthy: {health}"

    def test_discuss_mode_multi_agent(self):
        """讨论模式：验证 NegotiationBus 能初始化多 Agent 讨论。"""
        from agents.orchestrator.agent_registry import AgentRegistry
        from agents.orchestrator.negotiation_bus import NegotiationBus
        from agents.agent_config import resolve_agent_url, AGENT_META
        from agents.orchestrator.models import NegotiationConfig
        self._setup_registry()
        registry = AgentRegistry.get_instance()
        urls = [resolve_agent_url(aid) for aid in AGENT_META]
        _run_async(registry.discover_all(urls))

        bus = NegotiationBus.get_instance()
        config = NegotiationConfig(
            max_rounds=1,
            topic="test topic",
            participants=list(AGENT_META.keys())[:2],
        )
        result = _run_async(bus.start_negotiation(config))
        assert result is not None
        assert result.session_id is not None

    def test_workflow_mode_skills(self):
        """工作流模式：验证 Agent 的 skills 可用于工作流匹配。"""
        from agents.orchestrator.agent_registry import AgentRegistry
        from agents.agent_config import resolve_agent_url, AGENT_META
        self._setup_registry()
        registry = AgentRegistry.get_instance()
        urls = [resolve_agent_url(aid) for aid in AGENT_META]
        _run_async(registry.discover_all(urls))

        agents = registry.get_available()
        assert len(agents) >= 1
        for agent in agents:
            skill_ids = [s.skill_id for s in agent.skills]
            assert "opencode.chat" in skill_ids, \
                f"Agent {agent.name} missing opencode.chat skill"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v", "--tb=short"]))
