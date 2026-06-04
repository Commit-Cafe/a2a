"""
Host Client — 演示客户端

阶段 -1 改造：
- 移除 Claude Agent 相关 scene（scene1 中改为 DeepSeek 委派给 GLM）
- 所有 Agent URL 从 agent_config 单一数据源派生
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
from a2a.types.a2a_pb2 import (
    Role,
    SendMessageRequest,
)

from agents.agent_config import (
    AGENT_DISPLAY_NAMES,
    get_env_port,
    resolve_agent_url,
)

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

GLM_AGENT_URL = resolve_agent_url("glm")
DEEPSEEK_AGENT_URL = resolve_agent_url("deepseek")
MINIMAX_AGENT_URL = resolve_agent_url("minimax")
GLM_DISPLAY = AGENT_DISPLAY_NAMES.get("glm", "GLM-5.1")
DEEPSEEK_DISPLAY = AGENT_DISPLAY_NAMES.get("deepseek", "DeepSeek")
MINIMAX_DISPLAY = AGENT_DISPLAY_NAMES.get("minimax", "MiniMax")

HTTP_TIMEOUT = 300.0


async def send_to_agent(base_url: str, text: str, streaming: bool = False):
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as httpx_client:
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=base_url,
        )

        agent_card = await resolver.get_agent_card()
        print(f"\n--- Connected to: {agent_card.name} ---")

        config = ClientConfig(streaming=streaming, httpx_client=httpx_client)
        client = await create_client(agent=agent_card, client_config=config)

        message = new_text_message(text, role=Role.ROLE_USER)
        request = SendMessageRequest(message=message)

        print(f"\n[User] {text}")
        print("[Agent] ", end="", flush=True)

        responses = []
        async for chunk in client.send_message(request):
            print(chunk)
            responses.append(chunk)

        await client.close()
        return responses


async def scene1_task_delegation():
    print("\n" + "=" * 60)
    print(f"Scene 1: Task Delegation ({DEEPSEEK_DISPLAY} delegates to {GLM_DISPLAY})")
    print("=" * 60)

    print("\n--- Step 1: Ask DeepSeek to plan and delegate ---")
    await send_to_agent(
        DEEPSEEK_AGENT_URL,
        f"请你作为项目经理，将以下任务拆解并委派给 {GLM_DISPLAY} Agent 执行："
        "分析一下人工智能在2025年的三大重要突破。"
        f"请先给出你的任务分析，然后告诉我你会委派什么子任务给 {GLM_DISPLAY}。",
    )

    print(f"\n--- Step 2: Send the delegated task to {GLM_DISPLAY} ---")
    await send_to_agent(
        GLM_AGENT_URL,
        "请分析人工智能在2025年的三大重要突破，"
        "要求每项突破包含：名称、关键技术、影响领域和未来展望。",
    )

    print(f"\n--- Step 3: Ask {DEEPSEEK_DISPLAY} to summarize ---")
    await send_to_agent(
        DEEPSEEK_AGENT_URL,
        f"{GLM_DISPLAY} Agent 已经完成了分析任务。"
        "现在请你作为项目经理，对分析结果进行总结和评价，"
        "并给出下一步建议。",
    )


async def scene2_multi_turn_dialogue():
    print("\n" + "=" * 60)
    print("Scene 2: Multi-turn Dialogue Collaboration")
    print("=" * 60)

    topic = "量子计算与AI的结合"
    print(f"\nTopic: {topic}")

    print(f"\n--- Round 1: {DEEPSEEK_DISPLAY} introduces the topic ---")
    await send_to_agent(
        DEEPSEEK_AGENT_URL,
        f"请用2-3句话简要介绍'{topic}'这个话题，抛砖引玉。",
    )

    print(f"\n--- Round 2: {GLM_DISPLAY} responds and adds perspective ---")
    await send_to_agent(
        GLM_AGENT_URL,
        f"{DEEPSEEK_DISPLAY} 刚才介绍了'{topic}'这个话题。请你从中国科研的角度，"
        f"补充2-3个具体的进展或观点。",
    )

    print(f"\n--- Round 3: {DEEPSEEK_DISPLAY} synthesizes ---")
    await send_to_agent(
        DEEPSEEK_AGENT_URL,
        f"现在请你综合前面的讨论，对'{topic}'做一个简短的总结，"
        f"包括挑战和机遇两个方面。",
    )


async def scene3_info_summary():
    print("\n" + "=" * 60)
    print("Scene 3: Information Retrieval + Summary")
    print("=" * 60)

    print(f"\n--- Step 1: {GLM_DISPLAY} generates detailed content ---")
    await send_to_agent(
        GLM_AGENT_URL,
        "请详细列出2024-2025年中国在AI领域的5项重大政策或举措，"
        "每项包含：政策名称、发布时间、核心内容和预期影响。",
    )

    print(f"\n--- Step 2: {DEEPSEEK_DISPLAY} summarizes and provides analysis ---")
    await send_to_agent(
        DEEPSEEK_AGENT_URL,
        f"{GLM_DISPLAY} Agent 提供了中国AI政策的详细信息。"
        "请你用简洁的表格形式总结这些政策，"
        "并从国际竞争的角度分析这些政策的战略意义。",
    )


async def interactive_mode():
    print("\n" + "=" * 60)
    print("Interactive Mode: Chat with Agents")
    print("=" * 60)
    print("Commands:")
    print(f"  /deepseek <message>  - Chat with {DEEPSEEK_DISPLAY} Agent")
    print(f"  /glm <message>      - Chat with {GLM_DISPLAY} Agent")
    print(f"  /minimax <message>  - Chat with {MINIMAX_DISPLAY} Agent")
    print("  /scene1             - Run Scene 1: Task Delegation")
    print("  /scene2             - Run Scene 2: Multi-turn Dialogue")
    print("  /scene3             - Run Scene 3: Info Summary")
    print("  /quit               - Exit")

    while True:
        try:
            user_input = input("\n> ").strip()
            if not user_input:
                continue

            if user_input == "/quit":
                print("Goodbye!")
                break
            elif user_input == "/scene1":
                await scene1_task_delegation()
            elif user_input == "/scene2":
                await scene2_multi_turn_dialogue()
            elif user_input == "/scene3":
                await scene3_info_summary()
            elif user_input.startswith("/deepseek "):
                msg = user_input[9:]
                await send_to_agent(DEEPSEEK_AGENT_URL, msg)
            elif user_input.startswith("/glm "):
                msg = user_input[5:]
                await send_to_agent(GLM_AGENT_URL, msg)
            elif user_input.startswith("/minimax "):
                msg = user_input[8:]
                await send_to_agent(MINIMAX_AGENT_URL, msg)
            else:
                print(f"Unknown command. Use /deepseek, /glm, /minimax, /scene1-3, or /quit")

        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {e}")


async def main():
    scene = sys.argv[1] if len(sys.argv) > 1 else "interactive"

    if scene == "scene1":
        await scene1_task_delegation()
    elif scene == "scene2":
        await scene2_multi_turn_dialogue()
    elif scene == "scene3":
        await scene3_info_summary()
    elif scene == "interactive":
        await interactive_mode()
    else:
        print("Usage: python host_client.py [scene1|scene2|scene3|interactive]")
        print("  scene1      - Task Delegation demo")
        print("  scene2      - Multi-turn Dialogue demo")
        print("  scene3      - Info Retrieval + Summary demo")
        print("  interactive - Interactive mode (default)")


if __name__ == "__main__":
    asyncio.run(main())
