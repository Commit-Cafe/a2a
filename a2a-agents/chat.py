import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "agents"))
import proto_compat  # noqa: F401

import httpx
from dotenv import load_dotenv

from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

AGENTS = {
    "claude": {
        "url": f"http://127.0.0.1:{os.getenv('CLAUDE_AGENT_PORT', '10000')}",
        "name": "Claude Agent",
    },
    "glm": {
        "url": f"http://127.0.0.1:{os.getenv('GLM_AGENT_PORT', '10001')}",
        "name": "GLM-5.1 Agent",
    },
}


async def chat_with_agent(agent_key: str):
    agent = AGENTS[agent_key]
    print(f"\n{'='*50}")
    print(f"  Chatting with {agent['name']}")
    print(f"  Type 'quit' to exit, 'switch' to change agent")
    print(f"{'='*50}\n")

    async with httpx.AsyncClient(timeout=300.0) as httpx_client:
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

                result_text = ""
                async for chunk in client.send_message(req):
                    chunk_str = str(chunk)
                    if "text:" in chunk_str and "claude_response" in chunk_str or "glm_response" in chunk_str:
                        lines = chunk_str.split('\n')
                        for line in lines:
                            line = line.strip()
                            if line.startswith("text:"):
                                result_text = line[5:].strip().strip('"')

                if not result_text:
                    for chunk_str in [str(chunk) async for chunk in client.send_message(req)]:
                        pass

                print(f"\r[{agent['name']}] > {result_text[:2000]}")
                history.append({"role": "assistant", "content": result_text[:2000]})
            except Exception as e:
                print(f"\r[{agent['name']}] Error: {e}")

        await client.close()
        return "quit"


async def main():
    if len(sys.argv) > 1 and sys.argv[1] in AGENTS:
        agent_key = sys.argv[1]
    else:
        print("A2A Agent Direct Chat")
        print("Usage: python chat.py [claude|glm]")
        print("\nSelect agent:")
        print("  1. Claude")
        print("  2. GLM-5.1")
        choice = input("\nChoice (1/2): ").strip()
        agent_key = "claude" if choice == "1" else "glm"

    while True:
        result = await chat_with_agent(agent_key)
        if result == "quit":
            print("\nGoodbye!")
            break
        elif result == "switch":
            agent_key = "glm" if agent_key == "claude" else "claude"


if __name__ == "__main__":
    asyncio.run(main())
