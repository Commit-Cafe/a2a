"""
tests/test_agent_config.py
阶段 -1 验证：agents/agent_config.py 单一数据源
"""
import os
import sys

# 添加项目根目录到 sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agents.agent_config import (
    AGENT_META,
    VALID_AGENTS,
    DEFAULT_ENABLED,
    AGENT_DISPLAY_NAMES,
    DELEGATION_MAP,
    AGENT_ID_KEYWORDS,
    AGENT_CSS_CLASSES,
    AGENT_COLORS,
    AGENT_AVATAR_INITIALS,
    PROGRAMMING_WORKFLOW_ROLES,
    COLLAB_DEFAULT_PARTICIPANTS,
    get_env_port,
    build_auth_header,
    resolve_agent_url,
    to_meta_payload,
    is_known_agent,
)


def test_agent_meta_has_required_fields():
    """所有 Agent 元数据包含必需字段。"""
    required = ["display_name", "provider", "port_a2a", "port_opencode", "role", "color", "css_class"]
    for aid, meta in AGENT_META.items():
        for field_name in required:
            assert field_name in meta, f"Agent {aid} missing field {field_name}"
            assert meta[field_name], f"Agent {aid} field {field_name} is empty"


def test_claude_removed():
    """Claude Agent 已完全移除（用户决策）。"""
    assert "claude" not in AGENT_META
    assert "claude" not in VALID_AGENTS
    assert "claude" not in AGENT_ID_KEYWORDS


def test_three_agents_present():
    """3 槽位：GLM / DeepSeek / MiniMax。"""
    assert set(VALID_AGENTS) == {"glm", "deepseek", "minimax"}


def test_valid_agents_match_meta_keys():
    """VALID_AGENTS 与 AGENT_META 的键一致。"""
    assert set(VALID_AGENTS) == set(AGENT_META.keys())


def test_default_enabled_covers_all():
    """DEFAULT_ENABLED 覆盖所有 Agent。"""
    for aid in AGENT_META:
        assert aid in DEFAULT_ENABLED
        assert DEFAULT_ENABLED[aid] is True


def test_delegation_map_symmetric_full():
    """委派关系：全连接（任意两 Agent 互可委派）。"""
    for aid, targets in DELEGATION_MAP.items():
        assert aid in AGENT_META
        for t in targets:
            assert t in AGENT_META
            assert t != aid
        # 不包含自己
        assert aid not in targets


def test_agent_id_keywords_derived_from_meta():
    """关键词从 agent_config 单一数据源派生。"""
    assert set(AGENT_ID_KEYWORDS) == set(AGENT_META.keys())


def test_display_names_complete():
    """所有 Agent 都有 display_name。"""
    for aid in AGENT_META:
        assert aid in AGENT_DISPLAY_NAMES
        assert AGENT_DISPLAY_NAMES[aid]


def test_css_classes_complete():
    """所有 Agent 都有 css_class。"""
    for aid in AGENT_META:
        assert aid in AGENT_CSS_CLASSES
        assert AGENT_CSS_CLASSES[aid].startswith("dot-")


def test_workflow_roles_valid():
    """编程工作流角色映射的 Agent ID 都有效。"""
    for role, aid in PROGRAMMING_WORKFLOW_ROLES.items():
        assert aid in AGENT_META, f"Role {role} -> {aid} not in AGENT_META"


def test_collab_participants_valid():
    """默认协商参与者都是有效 Agent。"""
    for aid in COLLAB_DEFAULT_PARTICIPANTS:
        assert aid in AGENT_META


def test_get_env_port_uses_default():
    """get_env_port 在环境变量缺失时使用默认值。"""
    for aid in AGENT_META:
        expected = AGENT_META[aid]["port_a2a"]
        # 清除可能存在的环境变量
        os.environ.pop(f"{aid.upper()}_AGENT_PORT", None)
        assert get_env_port(aid) == expected


def test_get_env_port_overrides():
    """get_env_port 在环境变量存在时使用覆盖值。"""
    os.environ["GLM_AGENT_PORT"] = "99999"
    try:
        assert get_env_port("glm") == "99999"
    finally:
        del os.environ["GLM_AGENT_PORT"]


def test_build_auth_header_empty_without_token():
    """无 Token 时 build_auth_header 返回空 dict。"""
    os.environ.pop("GLM_A2A_TOKEN", None)
    assert build_auth_header("glm") == {}


def test_build_auth_header_with_token():
    """有 Token 时 build_auth_header 返回 Bearer header。"""
    os.environ["GLM_A2A_TOKEN"] = "test-token-123"
    try:
        headers = build_auth_header("glm")
        assert headers == {"Authorization": "Bearer test-token-123"}
    finally:
        del os.environ["GLM_A2A_TOKEN"]


def test_resolve_agent_url_format():
    """resolve_agent_url 返回正确格式的 URL。"""
    url = resolve_agent_url("glm")
    assert url.startswith("http://127.0.0.1:")
    assert AGENT_META["glm"]["port_a2a"] in url


def test_is_known_agent():
    """is_known_agent 对有效/无效 Agent ID 正确判断。"""
    assert is_known_agent("glm")
    assert is_known_agent("deepseek")
    assert is_known_agent("minimax")
    assert not is_known_agent("claude")
    assert not is_known_agent("unknown-agent")
    assert not is_known_agent("")


def test_to_meta_payload():
    """to_meta_payload 返回前端可用的精简元数据。"""
    payload = to_meta_payload()
    assert "agents" in payload
    for aid, info in payload["agents"].items():
        assert "display_name" in info
        assert "role" in info
        assert "color" in info
        assert "css_class" in info
        assert "avatar_initial" in info
        assert "enabled" in info
        assert info["enabled"] is True


def test_to_meta_payload_respects_enabled_map():
    """to_meta_payload 尊重 enabled_map。"""
    enabled = {"glm": True, "deepseek": False, "minimax": True}
    payload = to_meta_payload(enabled)
    assert payload["agents"]["glm"]["enabled"] is True
    assert payload["agents"]["deepseek"]["enabled"] is False
    assert payload["agents"]["minimax"]["enabled"] is True


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))
