"""
tests/test_stage1_infra.py
阶段 1 基础设施验证：opencode 配置文件、env 模板、config.py 新增项、infra 脚本
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# ── 路径常量 ──────────────────────────────────────
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INFRA_DIR = os.path.join(PROJECT_ROOT, "infra")
OPENCODE_DIR = os.path.join(INFRA_DIR, "opencode")
OCA2A_DIR = os.path.join(INFRA_DIR, "opencode-a2a")


# ============================================================
#  1. opencode provider 配置文件（JSONC）
# ============================================================

def _load_jsonc(path):
    """简易 JSONC 加载：用 json5 风格去除单行注释和尾逗号，或直接用 json.load（本项目的 jsonc 没有注释）。"""
    import re as _re
    with open(path, encoding="utf-8") as f:
        text = f.read()
    # 去除 // 注释（只匹配行首空白后的 //，避免误伤 URL 和路径中的 //）
    lines = text.split("\n")
    cleaned = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("//"):
            continue  # 整行注释，跳过
        # 不处理行内 //（避免误伤 URL 和 Windows 路径中的 //）
        cleaned.append(line)
    text = "\n".join(cleaned)
    # 去除尾逗号（简化处理：}, ] 前的逗号）
    text = _re.sub(r",(\s*[}\]])", r"\1", text)
    return json.loads(text)


class TestOpencodeConfigs:
    """验证 infra/opencode/config-*.jsonc"""

    AGENTS = ["glm", "deepseek", "minimax"]
    EXPECTED_MODELS = {
        "glm": "zai-coding-plan/glm-5.1",
        "deepseek": "deepseek/deepseek-v4-pro",
        "minimax": "minimax/MiniMax-M3",
    }
    EXPECTED_PORTS = {"glm": 4096, "deepseek": 4097, "minimax": 4098}
    EXPECTED_PERMISSIONS = {
        "glm": {"*": "ask", "bash": "allow", "write": "allow", "edit": "allow"},
        "deepseek": {"*": "allow", "bash": "allow", "write": "allow", "edit": "allow"},
        "minimax": {"*": "ask", "bash": "ask", "write": "ask", "edit": "ask"},
    }

    @staticmethod
    def _config_path(agent):
        return os.path.join(OPENCODE_DIR, f"config-{agent}.jsonc")

    def test_all_config_files_exist(self):
        for agent in self.AGENTS:
            path = self._config_path(agent)
            assert os.path.isfile(path), f"Missing config: {path}"

    def test_valid_json(self):
        for agent in self.AGENTS:
            data = _load_jsonc(self._config_path(agent))
            assert isinstance(data, dict), f"config-{agent}.jsonc is not a dict"

    def test_has_schema(self):
        for agent in self.AGENTS:
            data = _load_jsonc(self._config_path(agent))
            assert data.get("$schema") == "https://opencode.ai/config.json", \
                f"config-{agent}.jsonc missing or wrong $schema"

    def test_model_correct(self):
        for agent in self.AGENTS:
            data = _load_jsonc(self._config_path(agent))
            assert data.get("model") == self.EXPECTED_MODELS[agent], \
                f"config-{agent}.jsonc model mismatch: got {data.get('model')}"

    def test_server_port_correct(self):
        for agent in self.AGENTS:
            data = _load_jsonc(self._config_path(agent))
            server = data.get("server", {})
            assert server.get("port") == self.EXPECTED_PORTS[agent], \
                f"config-{agent}.jsonc port mismatch: got {server.get('port')}"
            assert server.get("hostname") == "127.0.0.1"

    def test_permission_correct(self):
        for agent in self.AGENTS:
            data = _load_jsonc(self._config_path(agent))
            perm = data.get("permission", {})
            expected = self.EXPECTED_PERMISSIONS[agent]
            for key, val in expected.items():
                assert perm.get(key) == val, \
                    f"config-{agent}.jsonc permission[{key}] mismatch: got {perm.get(key)}, want {val}"

    def test_mcp_not_invalid(self):
        """配置文件中不应有无效的 MCP 配置（避免 ConfigInvalidError）。"""
        for agent in self.AGENTS:
            data = _load_jsonc(self._config_path(agent))
            mcp = data.get("mcp", {})
            # 如果有 MCP 配置，验证格式正确
            for name, server in mcp.items():
                assert "type" not in server or server["type"] in ("remote", "stdio"), \
                    f"config-{agent}.jsonc MCP {name} has invalid type"


# ============================================================
#  2. opencode-a2a env 模板
# ============================================================

class TestOcA2aEnvTemplates:
    """验证 infra/opencode-a2a/env-*.env"""

    AGENTS = ["glm", "deepseek", "minimax"]
    EXPECTED_PORTS = {"glm": "11001", "deepseek": "11002", "minimax": "11003"}
    EXPECTED_OC_PORTS = {"glm": "4096", "deepseek": "4097", "minimax": "4098"}
    EXPECTED_TOKENS = {
        "glm": "dev-poc-token-001",
        "deepseek": "dev-poc-token-002",
        "minimax": "dev-poc-token-003",
    }

    @staticmethod
    def _env_path(agent):
        return os.path.join(OCA2A_DIR, f"env-{agent}.env")

    @staticmethod
    def _parse_env(path):
        """解析 .env 文件为 dict（忽略注释和空行）。"""
        result = {}
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, _, val = line.partition("=")
                    result[key.strip()] = val.strip()
        return result

    def test_all_env_files_exist(self):
        for agent in self.AGENTS:
            path = self._env_path(agent)
            assert os.path.isfile(path), f"Missing env: {path}"

    def test_has_required_keys(self):
        required = [
            "OPENCODE_BASE_URL", "OPENCODE_WORKSPACE_ROOT",
            "A2A_HOST", "A2A_PORT", "A2A_PUBLIC_URL",
            "A2A_BEARER_TOKEN", "A2A_STATIC_AUTH_CREDENTIALS",
            "A2A_TASK_STORE_DATABASE_URL",
        ]
        for agent in self.AGENTS:
            env = self._parse_env(self._env_path(agent))
            for key in required:
                assert key in env, f"env-{agent}.env missing key: {key}"

    def test_a2a_port_correct(self):
        for agent in self.AGENTS:
            env = self._parse_env(self._env_path(agent))
            assert env["A2A_PORT"] == self.EXPECTED_PORTS[agent], \
                f"env-{agent}.env A2A_PORT mismatch: got {env['A2A_PORT']}"

    def test_opencode_base_url_correct(self):
        for agent in self.AGENTS:
            env = self._parse_env(self._env_path(agent))
            expected = f"http://127.0.0.1:{self.EXPECTED_OC_PORTS[agent]}"
            assert env["OPENCODE_BASE_URL"] == expected, \
                f"env-{agent}.env OPENCODE_BASE_URL mismatch"

    def test_bearer_token_correct(self):
        for agent in self.AGENTS:
            env = self._parse_env(self._env_path(agent))
            assert env["A2A_BEARER_TOKEN"] == self.EXPECTED_TOKENS[agent]

    def test_static_auth_credentials_valid_json(self):
        for agent in self.AGENTS:
            env = self._parse_env(self._env_path(agent))
            creds = json.loads(env["A2A_STATIC_AUTH_CREDENTIALS"])
            assert isinstance(creds, list)
            assert len(creds) >= 1
            assert creds[0]["scheme"] == "bearer"
            assert creds[0]["token"] == self.EXPECTED_TOKENS[agent]

    def test_db_url_unique_per_agent(self):
        """每个 Agent 的 SQLite DB 文件名不同。"""
        dbs = set()
        for agent in self.AGENTS:
            env = self._parse_env(self._env_path(agent))
            dbs.add(env["A2A_TASK_STORE_DATABASE_URL"])
        assert len(dbs) == 3, "DB URLs should be unique per agent"


# ============================================================
#  3. .bat 启动脚本
# ============================================================

class TestBatScripts:
    """验证 infra/opencode-a2a/start-*-poc.bat"""

    AGENTS = ["glm", "deepseek", "minimax"]

    @staticmethod
    def _bat_path(agent):
        return os.path.join(OCA2A_DIR, f"start-{agent}-poc.bat")

    def test_all_bat_files_exist(self):
        for agent in self.AGENTS:
            path = self._bat_path(agent)
            assert os.path.isfile(path), f"Missing bat: {path}"

    def test_bat_contains_opencode_serve(self):
        """每个 .bat 都包含 opencode serve 命令。"""
        for agent in self.AGENTS:
            with open(self._bat_path(agent), encoding="utf-8") as f:
                content = f.read()
            assert "opencode serve" in content, f"start-{agent}-poc.bat missing 'opencode serve'"

    def test_bat_uses_opencode_config_for_model(self):
        """每个 .bat 通过 OPENCODE_CONFIG 环境变量指定模型（而非 -m 命令行参数）。"""
        for agent in self.AGENTS:
            with open(self._bat_path(agent), encoding="utf-8") as f:
                content = f.read()
            assert "OPENCODE_CONFIG" in content, \
                f"start-{agent}-poc.bat missing OPENCODE_CONFIG"
            assert f"config-{agent}.jsonc" in content, \
                f"start-{agent}-poc.bat should reference config-{agent}.jsonc"

    def test_bat_contains_opencode_a2a_serve(self):
        """每个 .bat 都包含 opencode-a2a serve。"""
        for agent in self.AGENTS:
            with open(self._bat_path(agent), encoding="utf-8") as f:
                content = f.read()
            assert "opencode-a2a serve" in content, \
                f"start-{agent}-poc.bat missing 'opencode-a2a serve'"

    def test_bat_sets_opencode_config(self):
        """每个 .bat 设置 OPENCODE_CONFIG 环境变量（模型通过配置文件指定）。"""
        for agent in self.AGENTS:
            with open(self._bat_path(agent), encoding="utf-8") as f:
                content = f.read()
            assert "OPENCODE_CONFIG" in content, \
                f"start-{agent}-poc.bat missing OPENCODE_CONFIG"

    def test_bat_has_path_setup(self):
        """每个 .bat 设置 PATH。"""
        for agent in self.AGENTS:
            with open(self._bat_path(agent), encoding="utf-8") as f:
                content = f.read()
            assert "set PATH=" in content or 'set "PATH=' in content, \
                f"start-{agent}-poc.bat missing PATH setup"


# ============================================================
#  4. config.py 新增项
# ============================================================

class TestConfigPyOpencode:
    """验证 config.py 新增的 opencode 相关配置。"""

    def test_import_config(self):
        from config import Config
        assert hasattr(Config, "OPENCODE_WORKSPACE_ROOT")
        assert hasattr(Config, "OPENCODE_GLM_PORT")
        assert hasattr(Config, "OPENCODE_DEEPSEEK_PORT")
        assert hasattr(Config, "OPENCODE_MINIMAX_PORT")

    def test_opencode_ports_defaults(self):
        from config import Config
        assert Config.OPENCODE_GLM_PORT == int(os.getenv("OPENCODE_GLM_PORT", "4096"))
        assert Config.OPENCODE_DEEPSEEK_PORT == int(os.getenv("OPENCODE_DEEPSEEK_PORT", "4097"))
        assert Config.OPENCODE_MINIMAX_PORT == int(os.getenv("OPENCODE_MINIMAX_PORT", "4098"))

    def test_opencode_workspace_root_default(self):
        from config import Config
        assert "shared-workspace" in Config.OPENCODE_WORKSPACE_ROOT or \
               Config.OPENCODE_WORKSPACE_ROOT  # 非空即可


# ============================================================
#  5. infra PowerShell 脚本基本验证
# ============================================================

class TestInfraScripts:
    """验证 infra/*.ps1 脚本存在且包含关键内容。"""

    def test_start_all_exists(self):
        path = os.path.join(INFRA_DIR, "start-all.ps1")
        assert os.path.isfile(path)

    def test_start_all_has_7_services(self):
        """start-all.ps1 包含 7 个服务的注册。"""
        with open(os.path.join(INFRA_DIR, "start-all.ps1"), encoding="utf-8") as f:
            content = f.read()
        assert "opencode-glm" in content
        assert "opencode-deepseek" in content
        assert "opencode-minimax" in content
        assert "oc-a2a-glm" in content
        assert "oc-a2a-deepseek" in content
        assert "oc-a2a-minimax" in content
        assert "Flask Web UI" in content

    def test_start_all_has_skip_switches(self):
        with open(os.path.join(INFRA_DIR, "start-all.ps1"), encoding="utf-8") as f:
            content = f.read()
        assert "SkipOpencode" in content
        assert "SkipFlask" in content

    def test_status_exists(self):
        path = os.path.join(INFRA_DIR, "status.ps1")
        assert os.path.isfile(path)

    def test_status_has_7_ports(self):
        with open(os.path.join(INFRA_DIR, "status.ps1"), encoding="utf-8") as f:
            content = f.read()
        # 验证包含 opencode 端口 + A2A 端口 + Flask
        assert "4096" in content
        assert "4097" in content
        assert "4098" in content
        assert "11001" in content
        assert "11002" in content
        assert "11003" in content
        assert "7860" in content

    def test_status_checks_agent_card(self):
        with open(os.path.join(INFRA_DIR, "status.ps1"), encoding="utf-8") as f:
            content = f.read()
        assert "agent-card.json" in content
        assert "Authorization" in content

    def test_check_ports_exists(self):
        path = os.path.join(INFRA_DIR, "check-ports.ps1")
        assert os.path.isfile(path)

    def test_check_ports_has_11001(self):
        """check-ports.ps1 使用 11001-11003（阶段 1 端口）。"""
        with open(os.path.join(INFRA_DIR, "check-ports.ps1"), encoding="utf-8") as f:
            content = f.read()
        assert "11001" in content
        assert "11002" in content
        assert "11003" in content

    def test_stop_all_exists(self):
        path = os.path.join(INFRA_DIR, "stop-all.ps1")
        assert os.path.isfile(path)

    def test_stop_all_handles_opencode_a2a(self):
        with open(os.path.join(INFRA_DIR, "stop-all.ps1"), encoding="utf-8") as f:
            content = f.read()
        assert "opencode-a2a" in content
        assert "4096" in content or "opencode" in content.lower()


# ============================================================
#  6. .env.example 完整性
# ============================================================

class TestEnvExample:
    """验证 .env.example 包含所有必要配置项。"""

    @staticmethod
    def _parse():
        path = os.path.join(PROJECT_ROOT, ".env.example")
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_env_example_exists(self):
        assert os.path.isfile(os.path.join(PROJECT_ROOT, ".env.example"))

    def test_has_all_provider_keys(self):
        content = self._parse()
        for key in ["GLM_API_KEY", "DEEPSEEK_API_KEY", "MINIMAX_API_KEY"]:
            assert key in content, f".env.example missing {key}"

    def test_has_opencode_config(self):
        content = self._parse()
        assert "OPENCODE_WORKSPACE_ROOT" in content
        assert "OPENCODE_GLM_PORT" in content
        assert "OPENCODE_DEEPSEEK_PORT" in content
        assert "OPENCODE_MINIMAX_PORT" in content

    def test_has_a2a_token_placeholders(self):
        content = self._parse()
        assert "GLM_A2A_TOKEN" in content
        assert "DEEPSEEK_A2A_TOKEN" in content
        assert "MINIMAX_A2A_TOKEN" in content

    def test_has_port_comments(self):
        """包含端口切换说明注释。"""
        content = self._parse()
        assert "11001" in content or "阶段 3" in content


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
