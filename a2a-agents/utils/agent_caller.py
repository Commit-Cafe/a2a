# -*- coding: utf-8 -*-
"""
Agent 调用工具模块
提供错误处理、重试机制、流式输出、Auth header 支持等功能
"""

import asyncio
import re
import time
from typing import Optional, Callable, AsyncGenerator, Dict, List, Any
from dataclasses import dataclass
from enum import Enum

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest


class AgentStatus(Enum):
    """Agent 状态枚举"""
    AVAILABLE = "available"
    BUSY = "busy"
    UNAVAILABLE = "unavailable"
    ERROR = "error"


@dataclass
class AgentCallResult:
    """Agent 调用结果"""
    success: bool
    content: str
    error: Optional[str] = None
    retry_count: int = 0
    elapsed_time: float = 0.0


class AgentCaller:
    """Agent 调用器，支持错误处理、重试、流式输出、Auth header"""

    _CARD_CACHE_TTL = 300.0  # Agent Card 缓存有效期（秒）

    def __init__(
        self,
        base_url: str,
        timeout: float = 300.0,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        headers: Optional[Dict[str, str]] = None,
    ):
        """
        初始化 Agent 调用器

        Args:
            base_url: Agent 的基础 URL
            timeout: 超时时间（秒）
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
            headers: HTTP 请求头（如 Bearer Token），透传到所有 A2A 调用
        """
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.headers = dict(headers) if headers else {}
        self._status = AgentStatus.AVAILABLE
        self._card_cache = None
        self._card_cache_time = 0.0

    def _build_client(self, timeout: Optional[float] = None) -> httpx.AsyncClient:
        """构建带 Auth header 的 httpx 客户端。"""
        return httpx.AsyncClient(
            timeout=timeout if timeout is not None else self.timeout,
            headers=self.headers or None,
        )

    async def check_health(self) -> bool:
        """
        检查 Agent 健康状态
        """
        try:
            async with self._build_client(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/.well-known/agent-card.json")
                return response.status_code == 200
        except Exception:
            return False

    async def _get_card(self, client: httpx.AsyncClient):
        """获取 Agent Card（带缓存）"""
        now = time.time()
        if self._card_cache is not None and (now - self._card_cache_time) < self._CARD_CACHE_TTL:
            return self._card_cache
        resolver = A2ACardResolver(httpx_client=client, base_url=self.base_url)
        card = await resolver.get_agent_card()
        self._card_cache = card
        self._card_cache_time = now
        return card

    def invalidate_card_cache(self) -> None:
        """N-6 fix: 手动失效 Agent Card 缓存。

        在 A2A Server 重启/迁移场景下，调用方（orchestrator / health check）可主动
        让下一次调用重新拉取 Agent Card，避免前 5 分钟继续使用旧 Card。
        """
        self._card_cache = None
        self._card_cache_time = 0.0

    async def call(
        self,
        message: str,
        streaming: bool = False,
        on_chunk: Optional[Callable[[str], None]] = None
    ) -> AgentCallResult:
        """
        调用 Agent（带重试机制）

        Args:
            message: 发送给 Agent 的消息
            streaming: 是否使用流式输出
            on_chunk: 流式输出时的回调函数

        Returns:
            AgentCallResult: 调用结果
        """
        start_time = time.time()
        last_error = None

        for attempt in range(self.max_retries):
            try:
                if streaming:
                    result = await self._call_streaming(message, on_chunk)
                else:
                    result = await self._call_non_streaming(message)

                elapsed = time.time() - start_time
                return AgentCallResult(
                    success=True,
                    content=result,
                    retry_count=attempt,
                    elapsed_time=elapsed
                )

            except httpx.TimeoutException:
                last_error = f"超时错误：Agent 响应时间超过 {self.timeout} 秒"
                self._status = AgentStatus.BUSY

            except httpx.ConnectError:
                last_error = f"连接错误：无法连接到 Agent ({self.base_url})"
                self._status = AgentStatus.UNAVAILABLE

            except httpx.HTTPStatusError as e:
                last_error = f"HTTP 错误：{e.response.status_code} - {e.response.text[:100]}"
                self._status = AgentStatus.ERROR

            except Exception as e:
                last_error = f"未知错误：{type(e).__name__} - {str(e)[:200]}"
                self._status = AgentStatus.ERROR

            # 如果不是最后一次尝试，等待后重试
            if attempt < self.max_retries - 1:
                await asyncio.sleep(self.retry_delay * (attempt + 1))  # 指数退避

        # 所有重试都失败
        elapsed = time.time() - start_time
        return AgentCallResult(
            success=False,
            content="",
            error=last_error,
            retry_count=self.max_retries,
            elapsed_time=elapsed
        )

    async def _call_non_streaming(self, message: str) -> str:
        """非流式调用"""
        async with self._build_client() as client:
            card = await self._get_card(client)

            a2a_client = await create_client(
                agent=card,
                client_config=ClientConfig(streaming=False, httpx_client=client)
            )

            result = ""
            async for chunk in a2a_client.send_message(
                SendMessageRequest(message=new_text_message(message, role=Role.ROLE_USER))
            ):
                text = self._extract_text_from_chunk(chunk)
                if text:
                    result = text

            await a2a_client.close()
            return result or "No response from agent."

    async def _call_streaming(
        self,
        message: str,
        on_chunk: Optional[Callable[[str], None]] = None
    ) -> str:
        """流式调用"""
        async with self._build_client() as client:
            card = await self._get_card(client)

            a2a_client = await create_client(
                agent=card,
                client_config=ClientConfig(streaming=True, httpx_client=client)
            )

            full_result = ""
            async for chunk in a2a_client.send_message(
                SendMessageRequest(message=new_text_message(message, role=Role.ROLE_USER))
            ):
                text = self._extract_text_from_chunk(chunk)
                if text:
                    full_result = text
                    if on_chunk:
                        on_chunk(text)

            await a2a_client.close()
            return full_result or "No response from agent."

    @staticmethod
    def _extract_text_from_chunk(chunk) -> str:
        from agents.shared import extract_text as _extract
        return _extract(chunk)

    @property
    def status(self) -> AgentStatus:
        """获取 Agent 状态"""
        return self._status

    def reset_status(self):
        """重置 Agent 状态"""
        self._status = AgentStatus.AVAILABLE


class AgentPool:
    """Agent 连接池管理器"""

    def __init__(self):
        self.agents: Dict[str, AgentCaller] = {}

    def register(
        self,
        name: str,
        base_url: str,
        headers: Optional[Dict[str, str]] = None,
        **kwargs: Any,
    ) -> None:
        """
        注册 Agent。

        Args:
            name: Agent ID
            base_url: A2A 服务 URL
            headers: HTTP 请求头（Bearer Token 等），透传给 AgentCaller
            **kwargs: 透传给 AgentCaller 的其它参数（timeout/max_retries 等）
        """
        self.agents[name] = AgentCaller(base_url, headers=headers, **kwargs)

    def get(self, name: str) -> Optional[AgentCaller]:
        """获取 Agent 调用器"""
        return self.agents.get(name)

    def all_names(self) -> list:
        """获取所有已注册 Agent 的 ID 列表。"""
        return list(self.agents.keys())

    async def check_all_health(self) -> Dict[str, bool]:
        """检查所有 Agent 的健康状态"""
        results: Dict[str, bool] = {}
        for name, caller in self.agents.items():
            results[name] = await caller.check_health()
        return results

    def get_healthy(self) -> List[str]:
        """返回状态为 AVAILABLE 的 Agent ID 列表（用于降级场景）。"""
        return [
            name for name, caller in self.agents.items()
            if caller.status == AgentStatus.AVAILABLE
        ]

    def get_any_available(self, exclude: Optional[List[str]] = None) -> Optional[str]:
        """获取任意一个可用的 Agent ID（排除指定 Agent）。

        用于 Agent 不可用时的 fallback 选择。
        """
        exclude = exclude or []
        for name, caller in self.agents.items():
            if name not in exclude and caller.status == AgentStatus.AVAILABLE:
                return name
        return None
