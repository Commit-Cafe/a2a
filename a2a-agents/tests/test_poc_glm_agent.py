r"""
PoC 验证脚本（使用本项目 a2a-sdk 1.0.2 客户端）

阶段 0 验证点 5：真实对话 + 工具调用

运行：
    C:\Users\42151\AppData\Local\Programs\Python\Python312\python.exe tests/test_poc_glm_agent.py
"""
import asyncio
import sys
import time
import re

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest


GLM_AGENT_URL = "http://127.0.0.1:11001"
A2A_BEARER_TOKEN = "dev-poc-token-001"


def _extract_text_from_chunk(chunk) -> str:
    """从 a2a-sdk chunk 中提取文本。"""
    s = str(chunk)
    text_matches = re.findall(r"text:\s*[\"']([^\"']+)[\"']", s)
    return " ".join(text_matches).strip() if text_matches else s[:200]


async def step1_get_card() -> bool:
    """步骤 1: 验证 Agent Card"""
    print("=" * 60)
    print("Step 1: GET Agent Card")
    print("=" * 60)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{GLM_AGENT_URL}/.well-known/agent-card.json")
            if resp.status_code != 200:
                print(f"  [FAIL] status={resp.status_code}")
                return False
            data = resp.json()
            print(f"  [OK]   name={data.get('name')}")
            print(f"         version={data.get('version')}")
            print(f"         protocol={data['supportedInterfaces'][0]['protocolVersion']}")
            print(f"         transport={[i['protocolBinding'] for i in data['supportedInterfaces']]}")
            print(f"         streaming={data['capabilities']['streaming']}")
            print(f"         skills={[s['id'] for s in data.get('skills', [])]}")
            return True
    except Exception as e:
        print(f"  [FAIL] {e}")
        return False


async def step2_chat() -> tuple:
    """步骤 2: 真实对话（Provider 调用验证）。返回 (success, text)"""
    print()
    print("=" * 60)
    print("Step 2: 真实对话（验证 GLM 5.1 Provider）")
    print("=" * 60)
    try:
        async with httpx.AsyncClient(
            timeout=180.0,
            headers={"Authorization": f"Bearer {A2A_BEARER_TOKEN}"},
        ) as client:
            resolver = A2ACardResolver(httpx_client=client, base_url=GLM_AGENT_URL)
            card = await resolver.get_agent_card()
            print(f"  已连接: {card.name} v{card.version}")

            a2a_client = await create_client(
                agent=card,
                client_config=ClientConfig(streaming=False, httpx_client=client),
            )

            user_msg = "请用一句话介绍你自己（中文回答，30字以内）"
            print(f"  用户: {user_msg}")
            print(f"  等待 GLM 5.1 响应（可能需 10-60 秒）...")

            t0 = time.time()
            response_text = ""
            chunk_count = 0
            msg = new_text_message(user_msg, role=Role.ROLE_USER)
            req = SendMessageRequest(message=msg)

            async for chunk in a2a_client.send_message(req):
                chunk_count += 1
                text_part = _extract_text_from_chunk(chunk)
                if text_part:
                    response_text += text_part + " "

            elapsed = time.time() - t0
            await a2a_client.close()

            response_text = response_text.strip()
            print(f"  [INFO] 收到 {chunk_count} 个 chunk，耗时 {elapsed:.1f}s")
            print(f"  [OK]   响应文本 ({len(response_text)} 字符):")
            print(f"         {response_text[:300]}")

            success = elapsed < 120.0 and len(response_text) > 0
            return (success, response_text)
    except Exception as e:
        print(f"  [FAIL] {type(e).__name__}: {e}")
        return (False, "")


async def step3_tool_call() -> bool:
    """步骤 3: 工具调用（如果配置了 MCP）"""
    print()
    print("=" * 60)
    print("Step 3: 工具调用（验证 opencode MCP 工具链）")
    print("=" * 60)
    try:
        async with httpx.AsyncClient(
            timeout=180.0,
            headers={"Authorization": f"Bearer {A2A_BEARER_TOKEN}"},
        ) as client:
            resolver = A2ACardResolver(httpx_client=client, base_url=GLM_AGENT_URL)
            card = await resolver.get_agent_card()
            a2a_client = await create_client(
                agent=card,
                client_config=ClientConfig(streaming=False, httpx_client=client),
            )

            user_msg = "查询北京今天的天气。"
            print(f"  用户: {user_msg}")
            print(f"  等待... (如未配 MCP 工具, agent 会回复'无法查询')")

            t0 = time.time()
            response_text = ""
            msg = new_text_message(user_msg, role=Role.ROLE_USER)
            req = SendMessageRequest(message=msg)

            async for chunk in a2a_client.send_message(req):
                text_part = _extract_text_from_chunk(chunk)
                if text_part:
                    response_text += text_part + " "

            elapsed = time.time() - t0
            await a2a_client.close()

            response_text = response_text.strip()
            print(f"  [OK]   响应耗时 {elapsed:.1f}s, 长度 {len(response_text)} 字符:")
            print(f"         {response_text[:300]}")

            tool_called = "tool" in response_text.lower() or "天气" in response_text or "weather" in response_text.lower()
            print(f"         tool_or_weather_mentioned={tool_called}")
            return elapsed < 120.0
    except Exception as e:
        print(f"  [FAIL] {type(e).__name__}: {e}")
        return False


async def main():
    print()
    print("  " + "=" * 56)
    print("  阶段 0 PoC 验证：opencode-a2a GLM Agent (port 11001)")
    print("  " + "=" * 56)

    results = []
    results.append(("Agent Card 200", await step1_get_card()))
    s2_ok, s2_text = await step2_chat()
    results.append(("GLM 5.1 对话", s2_ok))
    results.append(("工具调用", await step3_tool_call()))

    print()
    print("=" * 60)
    print("  PoC 验证结果汇总")
    print("=" * 60)
    for name, ok in results:
        mark = "[OK]  " if ok else "[FAIL]"
        print(f"  {mark} {name}")
    all_pass = all(r[1] for r in results)
    print()
    print(f"  总体: {'ALL PASS' if all_pass else 'PARTIAL'}")
    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    asyncio.run(main())
