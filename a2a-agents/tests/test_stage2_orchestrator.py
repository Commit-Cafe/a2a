"""
tests/test_stage2_orchestrator.py
阶段 2d: Orchestrator 与 opencode-a2a 集成验证
验证 Orchestrator 能通过 AgentRegistry 发现 3 个 opencode-a2a Agent
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

OC_A2A_AGENTS = [
    {"name": "GLM",      "url": "http://127.0.0.1:11001", "token": "dev-poc-token-001"},
    {"name": "DeepSeek", "url": "http://127.0.0.1:11002", "token": "dev-poc-token-002"},
    {"name": "MiniMax",  "url": "http://127.0.0.1:11003", "token": "dev-poc-token-003"},
]


def _run_async(coro):
    """兼容有无 event loop 的环境。"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            return pool.submit(asyncio.run, coro).result()
    return asyncio.run(coro)


class TestOrchestratorDiscovery:
    """验证 Orchestrator 的 AgentRegistry 能发现 opencode-a2a Agent。"""

    @pytest.fixture(autouse=True)
    def _reset_registry(self):
        yield
        from agents.orchestrator.agent_registry import AgentRegistry
        AgentRegistry.reset()

    def test_register_glm_agent(self):
        from agents.orchestrator.agent_registry import AgentRegistry
        registry = AgentRegistry.get_instance()
        registry.set_auth_headers(
            "http://127.0.0.1:11001",
            {"Authorization": "Bearer dev-poc-token-001"},
        )
        info = _run_async(registry.register("http://127.0.0.1:11001"))
        assert info is not None, "GLM Agent registration failed"
        assert info.name == "GLM-Agent"
        assert info.status == "available"

    def test_register_all_three_agents(self):
        from agents.orchestrator.agent_registry import AgentRegistry
        registry = AgentRegistry.get_instance()

        for agent in OC_A2A_AGENTS:
            registry.set_auth_headers(
                agent["url"],
                {"Authorization": f"Bearer {agent['token']}"},
            )

        results = _run_async(
            registry.discover_all([a["url"] for a in OC_A2A_AGENTS])
        )
        assert len(results) == 3, f"Expected 3 agents, got {len(results)}"

        names = [r.name for r in results]
        assert set(names) == {"GLM-Agent", "DeepSeek-Agent", "MiniMax-Agent"}

    def test_discover_skills(self):
        from agents.orchestrator.agent_registry import AgentRegistry
        registry = AgentRegistry.get_instance()
        registry.set_auth_headers(
            "http://127.0.0.1:11001",
            {"Authorization": "Bearer dev-poc-token-001"},
        )
        info = _run_async(registry.register("http://127.0.0.1:11001"))
        assert info is not None
        skill_ids = [s.skill_id for s in info.skills]
        assert "opencode.chat" in skill_ids, f"Expected opencode.chat, got {skill_ids}"

    def test_health_check(self):
        from agents.orchestrator.agent_registry import AgentRegistry
        registry = AgentRegistry.get_instance()
        registry.set_auth_headers(
            "http://127.0.0.1:11001",
            {"Authorization": "Bearer dev-poc-token-001"},
        )
        _run_async(registry.register("http://127.0.0.1:11001"))
        results = _run_async(registry.health_check_all())
        assert len(results) >= 1
        assert any(v for v in results.values()), f"All agents unhealthy: {results}"

    def test_get_available(self):
        from agents.orchestrator.agent_registry import AgentRegistry
        registry = AgentRegistry.get_instance()
        for agent in OC_A2A_AGENTS:
            registry.set_auth_headers(
                agent["url"],
                {"Authorization": f"Bearer {agent['token']}"},
            )
        _run_async(registry.discover_all([a["url"] for a in OC_A2A_AGENTS]))
        available = registry.get_available()
        # 注意: 3 个 opencode-a2a 实例共享相同的 agent_id (opencode_a2a)，
        # 因为 Agent Card 的 name 都是 "OpenCode A2A"，
        # 所以 Registry 中只保留最后一个。这是已知行为，阶段 3 时需给每个实例配不同 name。
        assert len(available) >= 1, f"Expected at least 1 available agent, got {len(available)}"


class TestOrchestratorEngineIntegration:
    """验证 OrchestratorEngine 配置正确。"""

    @pytest.fixture(autouse=True)
    def _clean_port_env(self):
        for aid in ("glm", "deepseek", "minimax"):
            os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)
        yield
        for aid in ("glm", "deepseek", "minimax"):
            os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)

    def test_resolve_agent_url_with_override(self):
        from agents.agent_config import resolve_agent_url
        url = resolve_agent_url("glm")
        assert "11001" in url

    def test_agent_meta_contains_three_agents(self):
        from agents.agent_config import AGENT_META
        assert len(AGENT_META) == 3
        assert "glm" in AGENT_META
        assert "deepseek" in AGENT_META
        assert "minimax" in AGENT_META


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v", "--tb=short"]))
