"""
tests/test_stage4_5_integration.py
阶段 4+5 集成测试：
  - 阶段 4：claude_agent 已删除、tools.py 已删除、skill_loader 已删除、
    agent_executor 不再引用工具
  - 阶段 5：编程工作流适配 opencode、端到端集成
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AGENTS_DIR = os.path.join(PROJECT_ROOT, "agents")


# ============================================================
#  阶段 4：清理验证
# ============================================================

class TestClaudeAgentRemoved:
    """验证 claude_agent 目录已删除。"""

    def test_claude_agent_dir_not_exist(self):
        path = os.path.join(AGENTS_DIR, "claude_agent")
        assert not os.path.isdir(path), "claude_agent directory should be removed"

    def test_no_claude_agent_imports(self):
        """没有任何 Python 文件引用 claude_agent。"""
        for root, dirs, files in os.walk(PROJECT_ROOT):
            dirs[:] = [d for d in dirs if d not in ("venv", "__pycache__", ".git", "node_modules")]
            for f in files:
                if f.endswith(".py"):
                    path = os.path.join(root, f)
                    # 跳过测试文件（自身 docstring 中可能包含 claude_agent 字样）
                    if "test_stage" in f:
                        continue
                    with open(path, encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    assert "claude_agent" not in content, \
                        f"{path} still references claude_agent"


class TestToolsRemoved:
    """验证自研 12 工具已删除。"""

    def test_tools_py_not_exist(self):
        path = os.path.join(AGENTS_DIR, "tools.py")
        assert not os.path.isfile(path), "tools.py should be removed"

    def test_skill_loader_not_exist(self):
        path = os.path.join(AGENTS_DIR, "skill_loader.py")
        assert not os.path.isfile(path), "skill_loader.py should be removed"

    def test_no_tools_imports(self):
        """没有任何 Python 文件引用 agents.tools。"""
        for root, dirs, files in os.walk(PROJECT_ROOT):
            dirs[:] = [d for d in dirs if d not in ("venv", "__pycache__", ".git", "node_modules")]
            for f in files:
                if f.endswith(".py"):
                    path = os.path.join(root, f)
                    # 跳过测试文件自身
                    if "test_stage" in f:
                        continue
                    with open(path, encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    assert "from agents.tools" not in content and \
                           "from agents import tools" not in content, \
                        f"{path} still references agents.tools"

    def test_no_skill_loader_imports(self):
        """没有任何 Python 文件引用 skill_loader。"""
        for root, dirs, files in os.walk(PROJECT_ROOT):
            dirs[:] = [d for d in dirs if d not in ("venv", "__pycache__", ".git", "node_modules")]
            for f in files:
                if f.endswith(".py"):
                    path = os.path.join(root, f)
                    if "test_stage" in f:
                        continue
                    with open(path, encoding="utf-8", errors="ignore") as fh:
                        content = fh.read()
                    assert "skill_loader" not in content, \
                        f"{path} still references skill_loader"


class TestAgentExecutorsSimplified:
    """验证 agent_executor 不再包含工具调用逻辑。"""

    AGENTS = ["glm_agent", "deepseek_agent", "minimax_agent"]

    def test_no_tool_calls_in_invoke(self):
        for agent in self.AGENTS:
            path = os.path.join(AGENTS_DIR, agent, "agent_executor.py")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            assert "TOOL_MAP" not in content, f"{agent} still references TOOL_MAP"
            assert "get_openai_tools" not in content, f"{agent} still references get_openai_tools"
            assert "build_reminder" not in content, f"{agent} still references build_reminder"
            assert "_handle_tool_calls" not in content, f"{agent} still has _handle_tool_calls"

    def test_no_tool_loop(self):
        """invoke 方法不再有工具调用循环。"""
        for agent in self.AGENTS:
            path = os.path.join(AGENTS_DIR, agent, "agent_executor.py")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            assert "max_rounds" not in content, \
                f"{agent} still has tool call loop (max_rounds)"

    def test_system_prompt_no_tool_rules(self):
        """SYSTEM_PROMPT 不再包含工具使用规则。"""
        for agent in self.AGENTS:
            path = os.path.join(AGENTS_DIR, agent, "agent_executor.py")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            assert "get_weather" not in content, f"{agent} SYSTEM_PROMPT still has get_weather"
            assert "read_file" not in content or "read_file" not in content.split("SYSTEM_PROMPT")[1].split(")")[0] if "SYSTEM_PROMPT" in content else True, \
                f"{agent} SYSTEM_PROMPT still has read_file"
            assert "web_search" not in content.split("SYSTEM_PROMPT")[1].split(")")[0] if "SYSTEM_PROMPT" in content else True, \
                f"{agent} SYSTEM_PROMPT still has web_search"

    def test_compiles(self):
        """所有 agent_executor.py 编译通过。"""
        for agent in self.AGENTS:
            path = os.path.join(AGENTS_DIR, agent, "agent_executor.py")
            with open(path, encoding="utf-8") as f:
                compile(f.read(), path, "exec")


class TestRunPyCleaned:
    """验证 run.py 不再引用 Claude。"""

    def test_run_py_no_claude(self):
        path = os.path.join(PROJECT_ROOT, "run.py")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "claude" not in content.lower(), "run.py still references Claude"

    def test_run_py_compiles(self):
        path = os.path.join(PROJECT_ROOT, "run.py")
        with open(path, encoding="utf-8") as f:
            compile(f.read(), path, "exec")


class TestAppPyCleaned:
    """验证 app.py 不再引用 tools.py。"""

    def test_app_py_no_tools_import(self):
        path = os.path.join(PROJECT_ROOT, "app.py")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "from agents.tools" not in content, "app.py still imports agents.tools"
        assert "from agents import tools" not in content, "app.py still imports tools"

    def test_app_py_compiles(self):
        path = os.path.join(PROJECT_ROOT, "app.py")
        with open(path, encoding="utf-8") as f:
            compile(f.read(), path, "exec")


# ============================================================
#  阶段 5：编程工作流 + 端到端集成
# ============================================================

class TestProgrammingWorkflowAdapted:
    """验证编程工作流已适配 opencode 架构。"""

    def test_workflow_file_exists(self):
        path = os.path.join(AGENTS_DIR, "programming_workflow.py")
        assert os.path.isfile(path), "programming_workflow.py should exist"

    def test_workflow_uses_agent_config(self):
        """工作流应通过 agent_config 解耦，不直接引用 tools。"""
        path = os.path.join(AGENTS_DIR, "programming_workflow.py")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "from agents.agent_config" in content or "agent_config" in content, \
            "programming_workflow should reference agent_config"
        assert "from agents.tools" not in content, \
            "programming_workflow should not reference agents.tools"

    def test_workflow_no_direct_tool_calls(self):
        path = os.path.join(AGENTS_DIR, "programming_workflow.py")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        assert "TOOL_MAP" not in content, "workflow should not use TOOL_MAP"


class TestAgentConfigIsSSOT:
    """验证 agent_config.py 是唯一的 Agent 元数据来源。"""

    def test_three_agents(self):
        from agents.agent_config import AGENT_META, VALID_AGENTS
        assert set(VALID_AGENTS) == {"glm", "deepseek", "minimax"}

    def test_ports_correct(self):
        from agents.agent_config import AGENT_META
        assert AGENT_META["glm"]["port_a2a"] == "11001"
        assert AGENT_META["deepseek"]["port_a2a"] == "11002"
        assert AGENT_META["minimax"]["port_a2a"] == "11003"

    def test_no_claude_in_meta(self):
        from agents.agent_config import AGENT_META
        assert "claude" not in AGENT_META

    def test_build_auth_header_exists(self):
        from agents.agent_config import build_auth_header
        assert callable(build_auth_header)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v", "--tb=short"]))
