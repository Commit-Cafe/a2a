# -*- coding: utf-8 -*-
"""
功能测试脚本
测试所有新增功能是否正常工作
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "agents"))
import proto_compat  # noqa: F401

from utils import AgentCaller, AgentPool, HistoryManager


async def test_agent_caller():
    """测试 Agent 调用器"""
    print("\n" + "=" * 60)
    print("测试 1: Agent 调用器（错误处理和重试）")
    print("=" * 60)

    caller = AgentCaller(
        base_url="http://127.0.0.1:10000",
        timeout=300.0,
        max_retries=3
    )

    # 测试健康检查
    print("\n[1.1] 测试健康检查...")
    is_healthy = await caller.check_health()
    print(f"✅ Claude Agent 健康状态: {is_healthy}")

    # 测试正常调用
    print("\n[1.2] 测试正常调用...")
    result = await caller.call("你好，请用一句话介绍你自己")

    if result.success:
        print(f"✅ 调用成功")
        print(f"   响应: {result.content[:100]}...")
        print(f"   耗时: {result.elapsed_time:.2f}秒")
        print(f"   重试次数: {result.retry_count}")
    else:
        print(f"❌ 调用失败: {result.error}")

    # 测试错误处理（连接不存在的 Agent）
    print("\n[1.3] 测试错误处理...")
    bad_caller = AgentCaller(
        base_url="http://127.0.0.1:99999",
        timeout=5.0,
        max_retries=2
    )

    result = await bad_caller.call("测试")
    if not result.success:
        print(f"✅ 错误处理正常")
        print(f"   错误信息: {result.error[:100]}...")
        print(f"   重试次数: {result.retry_count}")
    else:
        print(f"❌ 错误处理异常")


async def test_agent_pool():
    """测试 Agent 连接池"""
    print("\n" + "=" * 60)
    print("测试 2: Agent 连接池")
    print("=" * 60)

    pool = AgentPool()
    pool.register("claude", "http://127.0.0.1:10000", timeout=300.0)
    pool.register("glm", "http://127.0.0.1:10001", timeout=300.0)

    # 测试批量健康检查
    print("\n[2.1] 测试批量健康检查...")
    health = await pool.check_all_health()

    for name, status in health.items():
        status_icon = "✅" if status else "❌"
        print(f"{status_icon} {name}: {status}")

    # 测试获取 Agent
    print("\n[2.2] 测试获取 Agent...")
    claude = pool.get("claude")
    glm = pool.get("glm")

    if claude and glm:
        print("✅ 成功获取所有 Agent")
    else:
        print("❌ 获取 Agent 失败")


def test_history_manager():
    """测试历史记录管理器"""
    print("\n" + "=" * 60)
    print("测试 3: 历史记录管理器")
    print("=" * 60)

    manager = HistoryManager(storage_dir="test_history")

    # 测试创建会话
    print("\n[3.1] 测试创建会话...")
    session = manager.create_session("测试对话")
    print(f"✅ 会话创建成功: {session.session_id}")

    # 测试添加消息
    print("\n[3.2] 测试添加消息...")
    manager.add_message(session, "user", "你好")
    manager.add_message(session, "claude", "你好！有什么可以帮助你的？", "Claude Agent")
    manager.add_message(session, "user", "介绍一下 A2A 协议")
    manager.add_message(session, "claude", "A2A 是 Agent-to-Agent 协议...", "Claude Agent")
    print(f"✅ 添加了 {len(session.messages)} 条消息")

    # 测试保存会话
    print("\n[3.3] 测试保存会话...")
    manager.save_session(session)
    print(f"✅ 会话已保存")

    # 测试加载会话
    print("\n[3.4] 测试加载会话...")
    loaded = manager.load_session(session.session_id)
    if loaded and len(loaded.messages) == 4:
        print(f"✅ 会话加载成功，包含 {len(loaded.messages)} 条消息")
    else:
        print(f"❌ 会话加载失败")

    # 测试列出会话
    print("\n[3.5] 测试列出会话...")
    sessions = manager.list_sessions()
    print(f"✅ 找到 {len(sessions)} 个会话")
    for s in sessions[:3]:
        print(f"   - {s['title']} ({s['message_count']} 条消息)")

    # 测试导出 Markdown
    print("\n[3.6] 测试导出 Markdown...")
    markdown = manager.export_session_markdown(session)
    if len(markdown) > 100:
        print(f"✅ Markdown 导出成功 ({len(markdown)} 字符)")
        print(f"   预览: {markdown[:100]}...")
    else:
        print(f"❌ Markdown 导出失败")

    # 测试导出 JSON
    print("\n[3.7] 测试导出 JSON...")
    json_str = manager.export_session_json(session)
    if len(json_str) > 100:
        print(f"✅ JSON 导出成功 ({len(json_str)} 字符)")
    else:
        print(f"❌ JSON 导出失败")

    # 测试搜索
    print("\n[3.8] 测试搜索功能...")
    results = manager.search_sessions("A2A")
    print(f"✅ 搜索到 {len(results)} 个匹配的会话")

    # 清理测试数据
    print("\n[3.9] 清理测试数据...")
    manager.delete_session(session.session_id)
    print(f"✅ 测试会话已删除")


async def test_integration():
    """集成测试：完整的对话流程"""
    print("\n" + "=" * 60)
    print("测试 4: 集成测试（完整对话流程）")
    print("=" * 60)

    # 初始化
    pool = AgentPool()
    pool.register("claude", "http://127.0.0.1:10000")
    pool.register("glm", "http://127.0.0.1:10001")

    manager = HistoryManager(storage_dir="test_history")
    session = manager.create_session("集成测试对话")

    # 模拟对话
    print("\n[4.1] 模拟用户与 Claude 对话...")

    user_msg = "请用一句话介绍 A2A 协议"
    print(f"👤 用户: {user_msg}")
    manager.add_message(session, "user", user_msg)

    claude = pool.get("claude")
    result = await claude.call(user_msg)

    if result.success:
        print(f"🤖 Claude: {result.content[:100]}...")
        manager.add_message(session, "claude", result.content, "Claude Agent")
        print(f"✅ 对话成功，耗时 {result.elapsed_time:.2f}秒")
    else:
        print(f"❌ 对话失败: {result.error}")

    # 保存会话
    manager.save_session(session)
    print(f"✅ 会话已保存")

    # 清理
    manager.delete_session(session.session_id)


async def main():
    """主测试函数"""
    print("\n" + "=" * 60)
    print("A2A Multi-Agent System - 功能测试")
    print("=" * 60)

    try:
        # 测试 1: Agent 调用器
        await test_agent_caller()

        # 测试 2: Agent 连接池
        await test_agent_pool()

        # 测试 3: 历史记录管理器
        test_history_manager()

        # 测试 4: 集成测试
        await test_integration()

        print("\n" + "=" * 60)
        print("✅ 所有测试完成！")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ 测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("\n⚠️  请确保 Claude Agent 和 GLM Agent 已启动！")
    print("   启动命令: python run.py")
    input("\n按 Enter 键开始测试...")

    asyncio.run(main())
