"""
chat.py — 命令行直连 Agent

阶段 -1 改造：
- 移除 Claude Agent（已迁移到 DeepSeek）
- 3 槽位：DeepSeek / GLM / MiniMax
- Agent URL 从 agent_config 单一数据源派生
- 端口支持环境变量覆盖
"""

import asyncio
import os
import sys

from agents import proto_compat  # noqa: F401

import httpx
from dotenv import load_dotenv

from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

from agents.agent_config import (
    AGENT_DISPLAY_NAMES,
    AGENT_META,
    get_env_port,
    resolve_agent_url,
)

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


def _build_agents() -> dict:
    """从 agent_config 动态构建 AGENTS 字典。"""
    return {
        aid: {
            "url": resolve_agent_url(aid),
            "name": f"{AGENT_DISPLAY_NAMES.get(aid, aid)} Agent",
        }
        for aid in AGENT_META
    }


AGENTS = _build_agents()

HTTP_TIMEOUT = 300.0


async def chat_with_agent(agent_key: str):
    agent = AGENTS[agent_key]
    print(f"\n{'='*50}")
    print(f"  Chatting with {agent['name']}")
    print(f"  Type 'quit' to exit, 'switch' to change agent")
    print(f"{'='*50}\n")

    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as httpx_client:
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=agent["url"])
        card = await resolver.get_agent_card()
        config = ClientConfig(streaming=False, httpx_client=httpx_client)
        client = await create_client(agent=card, client_config=config)

        history = []
        while True:
            try:
                user_input = input(f"\n[{agent['name']}] You > ").strip()
            except (KeyboardInterrupt, EOFError):
                break

            if not user_input:
                continue
            if user_input.lower() == "quit":
                break
            if user_input.lower() == "switch":
                await client.close()
                return "switch"

            history.append({"role": "user", "content": user_input})
            full_prompt = "\n".join(f"{h['role']}: {h['content']}" for h in history)

            print(f"[{agent['name']}] Thinking...", end="", flush=True)
            try:
                msg = new_text_message(full_prompt, role=Role.ROLE_USER)
                req = SendMessageRequest(message=msg)

                # F-2 fix: 改用结构化字段提取，去掉字符串匹配/重复发送
                from agents.shared import extract_text_from_chunk as _extract_text

                result_text = ""
                async for chunk in client.send_message(req):
                    text = _extract_text(chunk)
                    if text:
                        result_text = text

                if not result_text:
                    result_text = "(无响应)"

                print(f"\r[{agent['name']}] > {result_text[:2000]}")
                history.append({"role": "assistant", "content": result_text[:2000]})
            except Exception as e:
                print(f"\r[{agent['name']}] Error: {e}")

        await client.close()
        return "quit"


async def main():
    agent_order = list(AGENTS.keys())

    if len(sys.argv) > 1 and sys.argv[1] in AGENTS:
        agent_key = sys.argv[1]
    else:
        print("A2A Agent Direct Chat")
        print("Usage: python chat.py [" + "|".join(agent_order) + "]")
        print("\nSelect agent:")
        for i, aid in enumerate(agent_order, 1):
            print(f"  {i}. {AGENT_DISPLAY_NAMES.get(aid, aid)}")
        choice = input("\nChoice (" + "/".join(str(i) for i in range(1, len(agent_order) + 1)) + "): ").strip()
        try:
            idx = int(choice) - 1
            agent_key = agent_order[idx]
        except (ValueError, IndexError):
            agent_key = agent_order[0]

    while True:
        result = await chat_with_agent(agent_key)
        if result == "quit":
            print("\nGoodbye!")
            break
        elif result == "switch":
            current_idx = agent_order.index(agent_key) if agent_key in agent_order else 0
            next_idx = (current_idx + 1) % len(agent_order)
            agent_key = agent_order[next_idx]


if __name__ == "__main__":
    asyncio.run(main())
