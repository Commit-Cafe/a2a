import sys
import os
import asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "agents"))
import proto_compat

import httpx
from dotenv import load_dotenv
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


async def debug_call(base_url, message, label):
    async with httpx.AsyncClient(timeout=300.0) as httpx_client:
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=base_url)
        card = await resolver.get_agent_card()
        config = ClientConfig(streaming=False, httpx_client=httpx_client)
        client = await create_client(agent=card, client_config=config)

        msg = new_text_message(message, role=Role.ROLE_USER)
        req = SendMessageRequest(message=msg)

        print(f"\n{'='*50}")
        print(f"[{label}] Sending: {message[:50]}...")
        print(f"{'='*50}")

        async for chunk in client.send_message(req):
            chunk_str = str(chunk)
            print(f"\n--- RAW CHUNK (first 1500 chars) ---")
            print(chunk_str[:1500])
            print(f"--- END CHUNK ---")

        await client.close()


async def main():
    topic = "AI是否应该拥有法律人格？"
    print("Step 1: Claude analysis")
    await debug_call(
        "http://127.0.0.1:10000",
        f"请用3-4句话简要分析以下话题，给出你的观点：{topic}",
        "Claude"
    )

    print("\n\nStep 2: GLM perspective")
    await debug_call(
        "http://127.0.0.1:10001",
        f"请从中国/亚洲的角度分析：{topic}",
        "GLM"
    )


asyncio.run(main())
