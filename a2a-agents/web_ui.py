import asyncio
import os
import sys
import re
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "agents"))
import proto_compat  # noqa: F401

import gradio as gr
import httpx
from dotenv import load_dotenv

from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types.a2a_pb2 import Role, SendMessageRequest

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

CLAUDE_URL = f"http://127.0.0.1:{os.getenv('CLAUDE_AGENT_PORT', '10000')}"
GLM_URL = f"http://127.0.0.1:{os.getenv('GLM_AGENT_PORT', '10001')}"

CSS = """
#left-menu { min-width: 180px; max-width: 200px; }
#left-menu .menu-btn { width: 100%; text-align: left; margin: 4px 0; font-size: 15px; }
.chat-area { height: calc(100vh - 280px); min-height: 400px; overflow-y: auto; padding: 12px; border: 1px solid #e0e0e0; border-radius: 12px; background: #fafafa; }
"""

STATE = {"page": "claude_chat", "claude_html": "", "glm_html": "", "delegate_user_html": "", "delegate_bridge_html": "", "collab_html": ""}


def _extract_text(chunk_str):
    m = re.search(r'text:\s*"((?:[^"\\]|\\.)*?)"', chunk_str, re.DOTALL)
    if m:
        t = m.group(1).replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"')
        return t
    m2 = re.search(r'text:\s*"(.*)"', chunk_str, re.DOTALL)
    if m2:
        return m2.group(1).replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"')
    return ""


async def _call(base_url, message):
    try:
        async with httpx.AsyncClient(timeout=300.0) as c:
            r = A2ACardResolver(httpx_client=c, base_url=base_url)
            card = await r.get_agent_card()
            client = await create_client(agent=card, client_config=ClientConfig(streaming=False, httpx_client=c))
            result = ""
            async for chunk in client.send_message(SendMessageRequest(message=new_text_message(message, role=Role.ROLE_USER))):
                t = _extract_text(str(chunk))
                if t:
                    result = t
            await client.close()
            return result or "No response."
    except Exception as e:
        return f"[Error] {type(e).__name__}: {str(e)[:300]}"


def call_sync(url, msg):
    return asyncio.run(_call(url, msg))


def _ts():
    return datetime.now().strftime("%H:%M:%S")


def _bubble(color, bg, border_c, icon, name, text):
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
    return f'<div style="margin:8px 0;padding:12px 16px;background:{bg};border-radius:12px;border-left:4px solid {border_c};"><b style="color:{color};">{icon} {name}</b> <span style="color:#aaa;font-size:12px;">{_ts()}</span><br><div style="margin-top:6px;line-height:1.6;">{safe}</div></div>'


def user_b(t):
    return _bubble("#1565C0", "#E3F2FD", "#1976D2", "🧑", "You", t)

def claude_b(t):
    return _bubble("#6A1B9A", "#F3E5F5", "#7B1FA2", "🤖", "Claude", t)

def glm_b(t):
    return _bubble("#1B5E20", "#E8F5E9", "#2E7D32", "🤖", "GLM-5.1", t)

def sys_b(t):
    return _bubble("#E65100", "#FFF8E1", "#F57F17", "⚙️", "System", t)

def arrow_r():
    return '<div style="text-align:center;margin:6px 0;font-size:18px;color:#7B1FA2;">Claude ➡️ GLM-5.1</div>'

def arrow_l():
    return '<div style="text-align:center;margin:6px 0;font-size:18px;color:#2E7D32;">GLM-5.1 ➡️ Claude</div>'


def _scroll_wrap(html):
    return f'<div class="chat-area" id="scroll-area">{html}</div><script>setTimeout(function(){{var el=document.getElementById("scroll-area");if(el)el.scrollTop=el.scrollHeight;}},100);</script>'


def switch_page(page):
    STATE["page"] = page
    return (
        gr.update(visible=(page == "claude_chat")),
        gr.update(visible=(page == "glm_chat")),
        gr.update(visible=(page == "delegate")),
        gr.update(visible=(page == "collab")),
    )


def send_claude(message, history_html):
    if not message.strip():
        return _scroll_wrap(history_html), ""
    history_html += user_b(message)
    resp = call_sync(CLAUDE_URL, message)
    history_html += claude_b(resp)
    STATE["claude_html"] = history_html
    return _scroll_wrap(history_html), ""


def send_glm(message, history_html):
    if not message.strip():
        return _scroll_wrap(history_html), ""
    history_html += user_b(message)
    resp = call_sync(GLM_URL, message)
    history_html += glm_b(resp)
    STATE["glm_html"] = history_html
    return _scroll_wrap(history_html), ""


def run_delegate(task, user_h, bridge_h):
    if not task.strip():
        return _scroll_wrap(user_h), _scroll_wrap(bridge_h), task

    user_h += user_b(task)
    bridge_h += sys_b("🚀 Claude 正在分析任务...")

    STATE["delegate_user_html"] = user_h
    STATE["delegate_bridge_html"] = bridge_h
    yield _scroll_wrap(user_h), _scroll_wrap(bridge_h), ""

    prompt = (
        f"用户给你下达了任务：「{task}」\n\n"
        f"请你作为项目经理分析任务，然后用 【委派任务】 开头，写出给 GLM-5.1 Agent 的明确指令。\n"
        f"先用1-2句话说明理解，再写委派指令。不要自己执行任务。"
    )
    claude_resp = call_sync(CLAUDE_URL, prompt)

    bridge_h += claude_b(claude_resp)
    bridge_h += arrow_r()
    bridge_h += sys_b("📨 任务已发送给 GLM-5.1，等待执行...")
    STATE["delegate_bridge_html"] = bridge_h
    yield _scroll_wrap(user_h), _scroll_wrap(bridge_h), ""

    m = re.search(r'【委派任务】(.+)', claude_resp, re.DOTALL)
    glm_task = m.group(1).strip() if m else claude_resp

    glm_resp = call_sync(GLM_URL, f"Claude Agent 委派给你以下任务，请认真执行：\n\n{glm_task}\n\n请给出详细完整的回答。")

    bridge_h += glm_b(glm_resp)
    bridge_h += arrow_l()
    bridge_h += sys_b("📨 GLM-5.1 已返回结果，Claude 正在整理...")
    STATE["delegate_bridge_html"] = bridge_h
    yield _scroll_wrap(user_h), _scroll_wrap(bridge_h), ""

    summary = call_sync(CLAUDE_URL, f"用户任务：「{task}」\n\n委派任务：{glm_task[:200]}\n\nGLM-5.1 返回：\n{glm_resp}\n\n请综合以上信息，给用户一个清晰完整的最终回复。")

    user_h += claude_b(summary)
    bridge_h += sys_b("✅ 任务完成！结果已发送给用户。")
    STATE["delegate_user_html"] = user_h
    STATE["delegate_bridge_html"] = bridge_h
    yield _scroll_wrap(user_h), _scroll_wrap(bridge_h), ""


def run_collab(topic, collab_h):
    if not topic.strip():
        return _scroll_wrap(collab_h), topic

    collab_h += user_b(f"发起协作话题：{topic}")
    STATE["collab_html"] = collab_h
    yield _scroll_wrap(collab_h), ""

    collab_h += sys_b("Round 1: Claude 发表观点...")
    yield _scroll_wrap(collab_h), ""

    c1 = call_sync(CLAUDE_URL, f"请用3-4句话分析以下话题：{topic}")
    collab_h += claude_b(c1)
    STATE["collab_html"] = collab_h
    yield _scroll_wrap(collab_h), ""

    collab_h += sys_b("Round 2: GLM-5.1 补充观点...")
    yield _scroll_wrap(collab_h), ""

    g1 = call_sync(GLM_URL, f"Claude 对「{topic}」的分析：\n{c1}\n\n请你从不同角度补充观点，特别是中国/亚洲的视角。")
    collab_h += glm_b(g1)
    STATE["collab_html"] = collab_h
    yield _scroll_wrap(collab_h), ""

    collab_h += sys_b("Round 3: Claude 综合总结...")
    yield _scroll_wrap(collab_h), ""

    c2 = call_sync(CLAUDE_URL, f"关于「{topic}」：\nClaude：{c1}\nGLM-5.1：{g1}\n\n请综合双方观点做简洁总结，包含挑战和机遇。")
    collab_h += claude_b(c2)
    collab_h += sys_b("✅ 协作讨论完成！")
    STATE["collab_html"] = collab_h
    yield _scroll_wrap(collab_h), ""


with gr.Blocks(title="A2A Multi-Agent System") as demo:

    gr.Markdown("# 🤝 A2A Multi-Agent System")

    with gr.Row():
        with gr.Column(scale=0, min_width=200):
            gr.Markdown("### 📋 导航菜单")
            btn_claude = gr.Button("💬 Claude 对话", elem_classes=["menu-btn"])
            btn_glm = gr.Button("💬 GLM-5.1 对话", elem_classes=["menu-btn"])
            btn_delegate = gr.Button("📋 任务委派", elem_classes=["menu-btn"])
            btn_collab = gr.Button("🤝 合作模式", elem_classes=["menu-btn"])

        with gr.Column(scale=1):
            with gr.Group(visible=True) as page_claude:
                gr.Markdown("### 💬 Claude 对话窗口")
                claude_chat = gr.HTML('<div style="padding:20px;color:#999;text-align:center;">开始与 Claude 对话...</div>')
                with gr.Row():
                    claude_in = gr.Textbox(placeholder="输入消息...", lines=2, scale=5, show_label=False)
                    claude_btn = gr.Button("发送", variant="primary", scale=1)

            with gr.Group(visible=False) as page_glm:
                gr.Markdown("### 💬 GLM-5.1 对话窗口")
                glm_chat = gr.HTML('<div style="padding:20px;color:#999;text-align:center;">开始与 GLM-5.1 对话...</div>')
                with gr.Row():
                    glm_in = gr.Textbox(placeholder="输入消息...", lines=2, scale=5, show_label=False)
                    glm_btn = gr.Button("发送", variant="primary", scale=1)

            with gr.Group(visible=False) as page_delegate:
                gr.Markdown("### 📋 任务委派 — 输入任务，Claude 委派给 GLM-5.1 执行")
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("**🧑 用户 ↔ Claude**")
                        delegate_user = gr.HTML('<div style="padding:20px;color:#999;text-align:center;">输入任务开始...</div>')
                        with gr.Row():
                            delegate_in = gr.Textbox(placeholder="输入任务...", lines=2, scale=5, show_label=False)
                            delegate_btn = gr.Button("🚀 发送", variant="primary", scale=1)
                    with gr.Column(scale=1):
                        gr.Markdown("**🤖 Claude ↔ GLM-5.1 通信**")
                        delegate_bridge = gr.HTML('<div style="padding:20px;color:#999;text-align:center;">等待通信...</div>')

            with gr.Group(visible=False) as page_collab:
                gr.Markdown("### 🤝 合作模式 — 输入话题，两个 Agent 多轮协作讨论")
                collab_chat = gr.HTML('<div style="padding:20px;color:#999;text-align:center;">输入话题开始讨论...</div>')
                with gr.Row():
                    collab_in = gr.Textbox(placeholder="输入讨论话题...", lines=2, scale=5, show_label=False)
                    collab_btn = gr.Button("🚀 开始讨论", variant="primary", scale=1)

    gr.Markdown('<div style="text-align:center;color:#888;font-size:12px;">A2A SDK 1.0 | Claude Opus 4.6 + GLM-5.1</div>')

    btn_claude.click(fn=lambda: switch_page("claude_chat"), outputs=[page_claude, page_glm, page_delegate, page_collab])
    btn_glm.click(fn=lambda: switch_page("glm_chat"), outputs=[page_claude, page_glm, page_delegate, page_collab])
    btn_delegate.click(fn=lambda: switch_page("delegate"), outputs=[page_claude, page_glm, page_delegate, page_collab])
    btn_collab.click(fn=lambda: switch_page("collab"), outputs=[page_claude, page_glm, page_delegate, page_collab])

    claude_btn.click(fn=send_claude, inputs=[claude_in, gr.State("")], outputs=[claude_chat, claude_in])
    glm_btn.click(fn=send_glm, inputs=[glm_in, gr.State("")], outputs=[glm_chat, glm_in])
    delegate_btn.click(fn=run_delegate, inputs=[delegate_in, gr.State(""), gr.State("")], outputs=[delegate_user, delegate_bridge, delegate_in])
    collab_btn.click(fn=run_collab, inputs=[collab_in, gr.State("")], outputs=[collab_chat, collab_in])


if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860, share=False, css=CSS)
