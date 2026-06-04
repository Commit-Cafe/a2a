"""
统一配置管理模块

阶段 1 改造：
- 新增 MINIMAX_API_KEY
- 移除 CLAUDE_API_KEY（用户决策 Claude 移除）
- 保留 validate_api_keys 至少需要 1 个 Key
- 新增 opencode 相关配置（OPENCODE_* 环境变量）
"""

import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


class Config:
    """应用配置类"""

    API_TIMEOUT: float = float(os.getenv("API_TIMEOUT", "180.0"))
    API_CONNECT_TIMEOUT: float = float(os.getenv("API_CONNECT_TIMEOUT", "15.0"))

    HTTP_TIMEOUT: float = float(os.getenv("HTTP_TIMEOUT", "15.0"))
    HTTP_FETCH_TIMEOUT: float = float(os.getenv("HTTP_FETCH_TIMEOUT", "10.0"))

    EVENT_LOOP_TIMEOUT: float = float(os.getenv("EVENT_LOOP_TIMEOUT", "180.0"))
    SHUTDOWN_TIMEOUT: float = float(os.getenv("SHUTDOWN_TIMEOUT", "5.0"))

    SESSION_CLEANUP_INTERVAL: int = int(os.getenv("SESSION_CLEANUP_INTERVAL", "300"))
    SESSION_MAX_AGE: int = int(os.getenv("SESSION_MAX_AGE", "3600"))

    MAX_SESSIONS: int = int(os.getenv("MAX_SESSIONS", "1000"))
    SESSION_TIMEOUT: int = int(os.getenv("SESSION_TIMEOUT", "600"))

    MOCK_MODE: bool = os.getenv("MOCK_MODE", "").lower() in ("true", "1", "yes")

    # Provider API Keys
    GLM_API_KEY: Optional[str] = os.getenv("GLM_API_KEY")
    DEEPSEEK_API_KEY: Optional[str] = os.getenv("DEEPSEEK_API_KEY")
    MINIMAX_API_KEY: Optional[str] = os.getenv("MINIMAX_API_KEY")

    # A2A 端口（与 agents.agent_config 同步，阶段 3 时改为 11001-11003）
    GLM_AGENT_PORT: str = os.getenv("GLM_AGENT_PORT", "10001")
    DEEPSEEK_AGENT_PORT: str = os.getenv("DEEPSEEK_AGENT_PORT", "10002")
    MINIMAX_AGENT_PORT: str = os.getenv("MINIMAX_AGENT_PORT", "10003")

    # A2A 鉴权（Bearer Token，阶段 3 启用）
    GLM_A2A_TOKEN: Optional[str] = os.getenv("GLM_A2A_TOKEN")
    DEEPSEEK_A2A_TOKEN: Optional[str] = os.getenv("DEEPSEEK_A2A_TOKEN")
    MINIMAX_A2A_TOKEN: Optional[str] = os.getenv("MINIMAX_A2A_TOKEN")

    WEB_UI_PORT: int = int(os.getenv("WEB_UI_PORT", "7860"))

    # opencode 相关配置（阶段 1+ 使用）
    OPENCODE_WORKSPACE_ROOT: str = os.getenv(
        "OPENCODE_WORKSPACE_ROOT", "D:\\trae_Dproject3\\shared-workspace"
    )
    OPENCODE_GLM_PORT: int = int(os.getenv("OPENCODE_GLM_PORT", "4096"))
    OPENCODE_DEEPSEEK_PORT: int = int(os.getenv("OPENCODE_DEEPSEEK_PORT", "4097"))
    OPENCODE_MINIMAX_PORT: int = int(os.getenv("OPENCODE_MINIMAX_PORT", "4098"))

    OPENCODE_CONFIG_GLM: Optional[str] = os.getenv("OPENCODE_CONFIG_GLM")
    OPENCODE_CONFIG_DEEPSEEK: Optional[str] = os.getenv("OPENCODE_CONFIG_DEEPSEEK")
    OPENCODE_CONFIG_MINIMAX: Optional[str] = os.getenv("OPENCODE_CONFIG_MINIMAX")

    @staticmethod
    def _is_placeholder(value: Optional[str]) -> bool:
        """检测 .env.example 中常见的占位符值（user 复制后忘记替换）"""
        if not value:
            return True
        v = value.strip()
        if not v:
            return True
        placeholders = {
            "your_glm_api_key_here",
            "your_deepseek_api_key_here",
            "your_minimax_api_key_here",
            "your_xxx_key_here",
            "your_api_key_here",
        }
        return v.lower() in placeholders

    @staticmethod
    def validate_api_keys() -> tuple[bool, str]:
        config_inst = Config
        if config_inst.MOCK_MODE:
            return True, ""

        available = []
        missing = []
        if not config_inst._is_placeholder(config_inst.GLM_API_KEY):
            available.append("GLM_API_KEY")
        else:
            missing.append("GLM_API_KEY")
        if not config_inst._is_placeholder(config_inst.DEEPSEEK_API_KEY):
            available.append("DEEPSEEK_API_KEY")
        else:
            missing.append("DEEPSEEK_API_KEY")
        if not config_inst._is_placeholder(config_inst.MINIMAX_API_KEY):
            available.append("MINIMAX_API_KEY")
        else:
            missing.append("MINIMAX_API_KEY")

        if not available:
            hint = (
                "至少需要一个 Agent 的 API Key "
                "(GLM_API_KEY / DEEPSEEK_API_KEY / MINIMAX_API_KEY)。"
            )
            if missing:
                hint += f" 缺失或为占位符: {', '.join(missing)}。"
            hint += " 编辑 .env 或设置 MOCK_MODE=true 跳过。"
            return False, hint
        return True, ""


config = Config()
