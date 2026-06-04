import asyncio
import logging
import time
import threading
from typing import List, Dict, Optional

import httpx
from a2a.client import A2ACardResolver

from ..agent_config import AGENT_ID_KEYWORDS
from .models import AgentInfo, AgentSkill

logger = logging.getLogger("orchestrator.registry")

_DEFAULT_TIMEOUT = 10.0
_HEALTH_CHECK_INTERVAL = 30.0
_CARD_CACHE_TTL = 300.0


class AgentRegistry:
    _instance = None
    _instance_lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "AgentRegistry":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    @classmethod
    def reset(cls):
        with cls._instance_lock:
            if cls._instance is not None:
                cls._instance._shutdown = True
            cls._instance = None

    def __init__(self):
        self._agents: Dict[str, AgentInfo] = {}
        self._lock = threading.Lock()
        self._shutdown = False
        self._health_thread: Optional[threading.Thread] = None
        self._discovered_urls: List[str] = []
        # url -> headers（阶段 3 用于 Bearer Token 鉴权）
        self._auth_headers_by_url: Dict[str, Dict[str, str]] = {}

    def set_auth_headers(self, url: str, headers: Dict[str, str]) -> None:
        """为指定 URL 注册 Auth headers（用于 Bearer Token 鉴权）。"""
        with self._lock:
            if headers:
                self._auth_headers_by_url[url.rstrip("/")] = dict(headers)
            else:
                self._auth_headers_by_url.pop(url.rstrip("/"), None)

    def get_auth_headers(self, url: str) -> Dict[str, str]:
        """获取指定 URL 的 Auth headers。"""
        with self._lock:
            return dict(self._auth_headers_by_url.get(url.rstrip("/"), {}))

    async def register(self, url: str) -> Optional[AgentInfo]:
        try:
            auth_headers = self.get_auth_headers(url)
            async with httpx.AsyncClient(
                timeout=_DEFAULT_TIMEOUT,
                headers=auth_headers or None,
            ) as client:
                resolver = A2ACardResolver(httpx_client=client, base_url=url.rstrip("/"))
                card = await resolver.get_agent_card()

            info = self._parse_card(url.rstrip("/"), card)
            with self._lock:
                self._agents[info.agent_id] = info
                if url not in self._discovered_urls:
                    self._discovered_urls.append(url)
            logger.info(f"Agent registered: {info.name} ({info.agent_id}) @ {url}")
            return info
        except Exception as e:
            logger.warning(f"Failed to register agent at {url}: {e}")
            return None

    async def unregister(self, agent_id: str) -> bool:
        with self._lock:
            if agent_id in self._agents:
                info = self._agents.pop(agent_id)
                url = info.url
                if url in self._discovered_urls:
                    self._discovered_urls.remove(url)
                logger.info(f"Agent unregistered: {agent_id}")
                return True
        return False

    async def discover_all(self, urls: Optional[List[str]] = None) -> List[AgentInfo]:
        target_urls = urls or self._discovered_urls
        results = []
        for url in target_urls:
            info = await self.register(url)
            if info:
                results.append(info)
        return results

    def get(self, agent_id: str) -> Optional[AgentInfo]:
        with self._lock:
            return self._agents.get(agent_id)

    def get_all(self) -> List[AgentInfo]:
        with self._lock:
            return list(self._agents.values())

    def get_available(self) -> List[AgentInfo]:
        with self._lock:
            return [a for a in self._agents.values() if a.is_available]

    def get_by_skill_tags(self, tags: List[str]) -> List[AgentInfo]:
        results = []
        with self._lock:
            for agent in self._agents.values():
                if not agent.is_available:
                    continue
                agent_tags_lower = [t.lower() for t in agent.tags]
                match_count = sum(1 for t in tags if t.lower() in agent_tags_lower)
                if match_count > 0:
                    results.append((agent, match_count))
        results.sort(key=lambda x: x[1], reverse=True)
        return [r[0] for r in results]

    def get_by_capability(self, capability: str) -> List[AgentInfo]:
        results = []
        with self._lock:
            for agent in self._agents.values():
                if not agent.is_available:
                    continue
                for skill in agent.skills:
                    if capability.lower() in skill.name.lower() or capability.lower() in skill.description.lower():
                        results.append(agent)
                        break
                    if any(capability.lower() in t.lower() for t in skill.tags):
                        results.append(agent)
                        break
        return results

    async def health_check_all(self) -> Dict[str, bool]:
        results = {}
        agents = self.get_all()
        for agent in agents:
            ok = await self._check_one(agent.url)
            with self._lock:
                if agent.agent_id in self._agents:
                    self._agents[agent.agent_id].status = "available" if ok else "unavailable"
                    self._agents[agent.agent_id].last_health_check = time.time()
            results[agent.agent_id] = ok
        return results

    async def _check_one(self, url: str) -> bool:
        try:
            auth_headers = self.get_auth_headers(url)
            async with httpx.AsyncClient(
                timeout=5.0,
                headers=auth_headers or None,
            ) as client:
                resp = await client.get(f"{url}/.well-known/agent-card.json")
                return resp.status_code == 200
        except Exception:
            return False

    def start_health_monitor(self):
        if self._health_thread and self._health_thread.is_alive():
            return

        def _loop():
            while not self._shutdown:
                # M-1 fix: loop 创建/关闭成对，try/finally 保证异常时也释放
                loop = None
                try:
                    loop = asyncio.new_event_loop()
                    loop.run_until_complete(self.health_check_all())
                except Exception as e:
                    logger.error(f"Health check error: {e}")
                finally:
                    if loop is not None and not loop.is_closed():
                        loop.close()
                for _ in range(int(_HEALTH_CHECK_INTERVAL)):
                    if self._shutdown:
                        break
                    time.sleep(1)

        self._health_thread = threading.Thread(target=_loop, daemon=True, name="AgentHealthMonitor")
        self._health_thread.start()

    def shutdown(self):
        self._shutdown = True

    def _parse_card(self, url: str, card) -> AgentInfo:
        name = "Unknown"
        description = ""
        skills = []
        caps = {}
        tags = []

        if hasattr(card, "name"):
            name = card.name or "Unknown"
        if hasattr(card, "description"):
            description = card.description or ""

        if hasattr(card, "capabilities"):
            try:
                pb_caps = card.capabilities
                if hasattr(pb_caps, "streaming"):
                    caps["streaming"] = pb_caps.streaming
                if hasattr(pb_caps, "push_notifications"):
                    caps["pushNotifications"] = pb_caps.push_notifications
            except Exception:
                pass

        if hasattr(card, "skills"):
            try:
                for s in card.skills:
                    skill_tags = list(s.tags) if hasattr(s, "tags") else []
                    skill_examples = list(s.examples) if hasattr(s, "examples") else []
                    skills.append(AgentSkill(
                        skill_id=s.id if hasattr(s, "id") else "",
                        name=s.name if hasattr(s, "name") else "",
                        description=s.description if hasattr(s, "description") else "",
                        tags=skill_tags,
                        examples=skill_examples,
                    ))
                    tags.extend(skill_tags)
            except Exception:
                pass

        tags = list(set(tags))

        agent_id = ""
        if hasattr(card, "id") and card.id:
            agent_id = str(card.id)
        if not agent_id:
            agent_id = name.lower().replace(" ", "_").replace("-", "_")
            # 关键词从 agent_config 单一数据源派生
            for keyword in AGENT_ID_KEYWORDS:
                if keyword in agent_id:
                    agent_id = keyword
                    break

        return AgentInfo(
            agent_id=agent_id,
            name=name,
            url=url,
            description=description,
            skills=skills,
            capabilities=caps,
            tags=tags,
            status="available",
            last_health_check=time.time(),
            raw_card=None,
        )
