# -*- coding: utf-8 -*-
"""
Agent 调用工具模块
提供错误处理、重试机制、流式输出等功能
"""

import asyncio
import time
from typing import Optional, Callable, AsyncGenerator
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
    """Agent 调用器，支持错误处理、重试、流式输出"""

    def __init__(
        self,
        base_url: str,
        timeout: float = 300.0,
        max_retries: int = 3,
        retry_delay: float = 2.0
    ):
        """
        初始化 Agent 调用器

        Args:
            base_url: Agent 的基础 URL
            timeout: 超时时间（秒）
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
        """
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._status = AgentStatus.AVAILABLE

    async def check_health(self) -> bool:
        """
        检查 Agent 健康状态

        Returns:
            bool: Agent 是否可用
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/.well-known/agent-card.json")
                return response.status_code == 200
        except Exception:
            return False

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

            except httpx.TimeoutException as e:
                last_error = f"超时错误：Agent 响应时间超过 {self.timeout} 秒"
                self._status = AgentStatus.BUSY

            except httpx.ConnectError as e:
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
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resolver = A2ACardResolver(httpx_client=client, base_url=self.base_url)
            card = await resolver.get_agent_card()

            a2a_client = await create_client(
                agent=card,
                client_config=ClientConfig(streaming=False, httpx_client=client)
            )

            result = ""
            async for chunk in a2a_client.send_message(
                SendMessageRequest(message=new_text_message(message, role=Role.ROLE_USER))
            ):
                text = self._extract_text(str(chunk))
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
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resolver = A2ACardResolver(httpx_client=client, base_url=self.base_url)
            card = await resolver.get_agent_card()

            a2a_client = await create_client(
                agent=card,
                client_config=ClientConfig(streaming=True, httpx_client=client)
            )

            full_result = ""
            async for chunk in a2a_client.send_message(
                SendMessageRequest(message=new_text_message(message, role=Role.ROLE_USER))
            ):
                text = self._extract_text(str(chunk))
                if text:
                    full_result = text
                    if on_chunk:
                        on_chunk(text)

            await a2a_client.close()
            return full_result or "No response from agent."

    def _extract_text(self, chunk_str: str) -> str:
        """从 chunk 中提取文本"""
        import re

        # 尝试匹配 text 字段
        m = re.search(r'text:\s*"((?:[^"\\]|\\.)*?)"', chunk_str, re.DOTALL)
        if m:
            text = m.group(1)
            text = text.replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"')
            return text

        # 备用匹配
        m2 = re.search(r'text:\s*"(.*)"', chunk_str, re.DOTALL)
        if m2:
            text = m2.group(1)
            text = text.replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"')
            return text

        return ""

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
        self.agents = {}

    def register(self, name: str, base_url: str, **kwargs):
        """注册 Agent"""
        self.agents[name] = AgentCaller(base_url, **kwargs)

    def get(self, name: str) -> Optional[AgentCaller]:
        """获取 Agent 调用器"""
        return self.agents.get(name)

    async def check_all_health(self) -> dict[str, bool]:
        """检查所有 Agent 的健康状态"""
        results = {}
        for name, caller in self.agents.items():
            results[name] = await caller.check_health()
        return results
