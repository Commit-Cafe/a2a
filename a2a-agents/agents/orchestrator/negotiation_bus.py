import asyncio
import logging
import re
import threading
import time
import uuid
from typing import Callable, Dict, List, Optional

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

from .models import NegotiationConfig, NegotiationResult
from .agent_registry import AgentRegistry

logger = logging.getLogger("orchestrator.negotiation_bus")


class NegotiationBus:
    _instance = None
    _instance_lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "NegotiationBus":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def __init__(self):
        self._registry = AgentRegistry.get_instance()
        self._sessions: Dict[str, NegotiationResult] = {}

    async def start_negotiation(
        self,
        config: NegotiationConfig,
        on_progress: Optional[Callable] = None,
    ) -> NegotiationResult:
        session_id = str(uuid.uuid4())[:8]
        result = NegotiationResult(session_id=session_id)
        participants = config.participants

        if len(participants) < 2:
            available = [a.agent_id for a in self._registry.get_available()]
            if len(available) >= 2:
                participants = available[:2]
            else:
                result.summary = "Not enough agents for negotiation"
                self._sessions[session_id] = result
                return result

        agent_names = {}
        for aid in participants:
            info = self._registry.get(aid)
            agent_names[aid] = info.name if info else aid

        last_responses: Dict[str, str] = {}

        for round_num in range(config.max_rounds):
            for i, agent_id in enumerate(participants):
                other_idx = 1 - i if len(participants) == 2 else (i + 1) % len(participants)
                other_id = participants[other_idx]
                other_name = agent_names.get(other_id, other_id)

                if round_num == 0 and i == 0:
                    prompt = f"请用3-4句话分析以下话题：{config.topic}"
                else:
                    other_resp = last_responses.get(other_id, "")
                    is_final = (
                        round_num == config.max_rounds - 1
                        and i == len(participants) - 1
                    )
                    if is_final:
                        prompt = (
                            f"关于「{config.topic}」的讨论：\n"
                            f"{other_name}说：{other_resp}\n\n"
                            f"这是最后一轮，请总结陈词。"
                        )
                    else:
                        prompt = (
                            f"关于「{config.topic}」的讨论：\n"
                            f"{other_name}说：{other_resp}\n\n"
                            f"请继续讨论，补充新角度或反驳。"
                        )

                if on_progress:
                    on_progress({
                        "phase": "negotiation_round",
                        "session_id": session_id,
                        "round": round_num + 1,
                        "agent": agent_id,
                        "message": f"Round {round_num + 1} - {agent_names.get(agent_id)}",
                    })

                response = await self._call_agent_direct(agent_id, prompt)
                last_responses[agent_id] = response

                result.rounds.append({
                    "round": str(round_num + 1),
                    "agent_id": agent_id,
                    "agent_name": agent_names.get(agent_id, agent_id),
                    "content": response,
                })

                if "[DISCUSSION_END]" in response:
                    result.consensus_reached = True
                    break

            if result.consensus_reached:
                break

        summary_agent = config.summary_agent or participants[0]
        all_points = "\n\n".join(
            f"{r['agent_name']}:\n{r['content']}"
            for r in result.rounds
        )
        summary_prompt = (
            f"以下是关于「{config.topic}」的讨论记录：\n\n{all_points}\n\n"
            f"请总结讨论要点，列出共识和分歧。"
        )
        result.summary = await self._call_agent_direct(summary_agent, summary_prompt)

        self._sessions[session_id] = result
        return result

    def get_result(self, session_id: str) -> Optional[NegotiationResult]:
        return self._sessions.get(session_id)

    async def _call_agent_direct(self, agent_id: str, message: str, _tried_agents: Optional[List[str]] = None) -> str:
        if _tried_agents is None:
            _tried_agents = []
        _tried_agents = list(_tried_agents) + [agent_id]

        info = self._registry.get(agent_id)
        if not info or not info.is_available:
            fallback = self._registry.get_available()
            if fallback:
                agent_id = fallback[0].agent_id
                info = fallback[0]
            else:
                return f"[Error] Agent '{agent_id}' not found and no fallback"

        last_error = None
        # F-3 fix: 透传 Auth headers（Bearer Token），阶段 3 鉴权必需
        # M-2 fix: 使用 shared client 复用连接池
        auth_headers = self._registry.get_auth_headers(info.url)
        from agents.shared import get_shared_client
        client = get_shared_client(timeout=300.0, headers=auth_headers)
        for attempt in range(3):
            try:
                resolver = A2ACardResolver(httpx_client=client, base_url=info.url)
                card = await resolver.get_agent_card()
                a2a_client = await create_client(
                    agent=card,
                    client_config=ClientConfig(streaming=False, httpx_client=client),
                )
                msg = new_text_message(message, role=Role.ROLE_USER)
                req = SendMessageRequest(message=msg)

                full_text = ""
                async for chunk in a2a_client.send_message(req):
                    text = self._extract_text_from_chunk(chunk)
                    if text:
                        full_text = text

                await a2a_client.close()
                return full_text or "No response"
            except Exception as e:
                last_error = e
                logger.warning(f"Direct call attempt {attempt+1}/3 to {agent_id} failed: {e}")
                await asyncio.sleep(1.0 * (attempt + 1))

        fallback_agents = [a for a in self._registry.get_available() if a.agent_id not in _tried_agents]
        if fallback_agents:
            return await self._call_agent_direct(fallback_agents[0].agent_id, message, _tried_agents=_tried_agents)

        return f"[Error] {last_error}"

    @staticmethod
    def _extract_text_from_chunk(chunk) -> str:
        from agents.shared import extract_text as _extract
        return _extract(chunk)
