"""
统一配置管理模块
"""
import os
from typing import Optional


class Config:
    """应用配置类"""

    # API 超时配置（秒）
    API_TIMEOUT: float = float(os.getenv("API_TIMEOUT", "180.0"))
    API_CONNECT_TIMEOUT: float = float(os.getenv("API_CONNECT_TIMEOUT", "15.0"))

    # HTTP 客户端超时配置
    HTTP_TIMEOUT: float = float(os.getenv("HTTP_TIMEOUT", "15.0"))
    HTTP_FETCH_TIMEOUT: float = float(os.getenv("HTTP_FETCH_TIMEOUT", "10.0"))

    # 事件循环超时配置
    EVENT_LOOP_TIMEOUT: float = float(os.getenv("EVENT_LOOP_TIMEOUT", "180.0"))
    SHUTDOWN_TIMEOUT: float = float(os.getenv("SHUTDOWN_TIMEOUT", "5.0"))

    # Session 清理配置
    SESSION_CLEANUP_INTERVAL: int = int(os.getenv("SESSION_CLEANUP_INTERVAL", "300"))  # 5分钟
    SESSION_MAX_AGE: int = int(os.getenv("SESSION_MAX_AGE", "3600"))  # 1小时

    # LRU 缓存配置
    MAX_SESSIONS: int = int(os.getenv("MAX_SESSIONS", "1000"))
    SESSION_TIMEOUT: int = int(os.getenv("SESSION_TIMEOUT", "600"))  # 10分钟

    # Mock 模式
    MOCK_MODE: bool = os.getenv("MOCK_MODE", "").lower() in ("true", "1", "yes")

    # API Keys
    ANTHROPIC_API_KEY: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    GLM_API_KEY: Optional[str] = os.getenv("GLM_API_KEY")

    # 服务端口
    WEB_PORT: int = int(os.getenv("WEB_PORT", "10000"))

    @classmethod
    def validate_api_keys(cls) -> tuple[bool, str]:
        """验证必要的 API Keys 是否已配置"""
        if cls.MOCK_MODE:
            return True, ""

        missing = []
        if not cls.ANTHROPIC_API_KEY:
            missing.append("ANTHROPIC_API_KEY")
        if not cls.GLM_API_KEY:
            missing.append("GLM_API_KEY")

        if missing:
            return False, f"缺少必要的环境变量: {', '.join(missing)}"
        return True, ""


# 全局配置实例
config = Config()
