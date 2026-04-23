# -*- coding: utf-8 -*-
import asyncio
import os
import sys
import re
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "agents"))
import proto_compat

import gradio as gr
from dotenv import load_dotenv

from utils import AgentCaller, AgentPool, HistoryManager, Session

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

agent_pool = AgentPool()
agent_pool.register(
    "claude",
    f"http://127.0.0.1:{os.getenv('CLAUDE_AGENT_PORT', '10000')}",
    timeout=300.0,
    max_retries=3,
)
agent_pool.register(
    "glm",
    f"http://127.0.0.1:{os.getenv('GLM_AGENT_PORT', '10001')}",
    timeout=300.0,
    max_retries=3,
)

history_manager = HistoryManager(storage_dir="history")

STATE = {
    "page": "claude_chat",
    "current_session": None,
    "sessions": {},
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
    --white: #ffffff;
    --gray-50: #f9fafb;
    --gray-100: #f3f4f6;
    --gray-200: #e5e7eb;
    --gray-300: #d1d5db;
    --gray-400: #9ca3af;
    --gray-500: #6b7280;
    --gray-600: #4b5563;
    --gray-700: #374151;
    --gray-800: #1f2937;
    --blue-50: #eff6ff;
    --blue-100: #dbeafe;
    --blue-500: #3b82f6;
    --blue-600: #2563eb;
    --blue-700: #1d4ed8;
    --purple-50: #faf5ff;
    --purple-500: #8b5cf6;
    --purple-600: #7c3aed;
    --cyan-50: #ecfeff;
    --cyan-500: #06b6d4;
    --cyan-600: #0891b2;
    --green-50: #f0fdf4;
    --green-500: #22c55e;
    --amber-50: #fffbeb;
    --amber-500: #f59e0b;
    --red-50: #fef2f2;
    --red-500: #ef4444;
    --radius: 12px;
    --radius-lg: 16px;
}

body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    background: var(--gray-50) !important;
    margin: 0 !important;
}

.gradio-container {
    max-width: 100% !important;
    padding: 0 !important;
    background: var(--gray-50) !important;
}

/* ===== SIDEBAR ===== */
#sidebar {
    min-width: 240px !important;
    max-width: 260px !important;
    background: var(--white) !important;
    border-right: 1px solid var(--gray-200) !important;
    padding: 0 !important;
    height: 100vh;
    position: sticky;
    top: 0;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
}

.sidebar-header {
    padding: 24px 20px 20px;
    border-bottom: 1px solid var(--gray-100);
}
.sidebar-header h1 {
    font-size: 20px;
    font-weight: 700;
    color: var(--gray-800);
    margin: 0 0 4px;
    display: flex;
    align-items: center;
    gap: 10px;
}
.sidebar-header p {
    font-size: 12px;
    color: var(--gray-400);
    margin: 0;
}

.sidebar-nav {
    padding: 12px;
    flex: 1;
}

.nav-btn {
    width: 100%;
    text-align: left;
    margin: 2px 0 !important;
    font-size: 14px !important;
    font-weight: 500;
    background: transparent !important;
    border: none !important;
    color: var(--gray-600) !important;
    padding: 10px 14px !important;
    border-radius: 10px !important;
    transition: all 0.15s ease !important;
    cursor: pointer;
}
.nav-btn:hover {
    background: var(--gray-100) !important;
    color: var(--gray-800) !important;
}

.sidebar-footer {
    padding: 16px 20px;
    border-top: 1px solid var(--gray-100);
    font-size: 11px;
    color: var(--gray-400);
    line-height: 1.6;
}

/* ===== MAIN CONTENT ===== */
#main-area {
    background: var(--white) !important;
    border-radius: 0 !important;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
}

/* ===== SECTION HEADER ===== */
.page-header {
    padding: 20px 28px;
    border-bottom: 1px solid var(--gray-100);
    background: var(--white);
}
.page-header h2 {
    font-size: 18px;
    font-weight: 600;
    color: var(--gray-800);
    margin: 0;
}
.page-header p {
    font-size: 13px;
    color: var(--gray-400);
    margin: 4px 0 0;
}

/* ===== CHAT AREA ===== */
.chat-box {
    flex: 1;
    overflow-y: auto;
    padding: 24px 28px;
    background: var(--white);
    min-height: calc(100vh - 220px);
}
.chat-box::-webkit-scrollbar { width: 5px; }
.chat-box::-webkit-scrollbar-track { background: transparent; }
.chat-box::-webkit-scrollbar-thumb { background: var(--gray-200); border-radius: 3px; }

/* ===== MESSAGES ===== */
.msg {
    margin: 20px 0;
    animation: msgIn 0.3s ease-out;
}
@keyframes msgIn {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
}

.msg-user {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
}
.msg-agent {
    display: flex;
    justify-content: flex-start;
    gap: 10px;
}
.msg-system {
    display: flex;
    justify-content: center;
}

.msg-avatar {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    font-weight: 700;
    flex-shrink: 0;
    margin-top: 2px;
}
.avatar-user { background: var(--blue-500); color: white; }
.avatar-claude { background: var(--purple-500); color: white; }
.avatar-glm { background: var(--cyan-500); color: white; }

.msg-body {
    max-width: 65%;
    min-width: 80px;
}

.msg-name {
    font-size: 13px;
    font-weight: 600;
    color: var(--gray-700);
    margin-bottom: 4px;
    display: flex;
    align-items: center;
    gap: 6px;
}
.msg-name-user {
    justify-content: flex-end;
}
.msg-time {
    font-size: 11px;
    color: var(--gray-400);
    font-weight: 400;
}

.msg-content {
    padding: 12px 16px;
    border-radius: var(--radius);
    line-height: 1.7;
    font-size: 14.5px;
    word-break: break-word;
}

.bubble-user {
    background: var(--blue-500);
    color: white;
    border-bottom-right-radius: 4px;
}
.bubble-claude {
    background: var(--purple-50);
    color: var(--gray-800);
    border: 1px solid #ede9fe;
    border-bottom-left-radius: 4px;
}
.bubble-glm {
    background: var(--cyan-50);
    color: var(--gray-800);
    border: 1px solid #cffafe;
    border-bottom-left-radius: 4px;
}
.bubble-system {
    background: transparent;
    color: var(--gray-400);
    font-size: 13px;
    text-align: center;
    padding: 6px 0;
    max-width: 100%;
}
.bubble-system-inner {
    display: inline-block;
    padding: 4px 16px;
    background: var(--gray-50);
    border-radius: 20px;
    border: 1px solid var(--gray-100);
    color: var(--gray-500);
    font-size: 13px;
}
.bubble-error {
    background: var(--red-50);
    color: var(--red-500);
    border: 1px solid #fecaca;
    border-radius: var(--radius);
    max-width: 80%;
}
.bubble-loading {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 8px 20px;
    background: var(--gray-50);
    border-radius: 20px;
    border: 1px solid var(--gray-100);
    color: var(--gray-500);
    font-size: 13px;
}

/* ===== TYPING DOTS ===== */
.dots { display: inline-flex; gap: 3px; }
.dots span {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--gray-400);
    animation: bounce 1.2s infinite ease-in-out;
}
.dots span:nth-child(2) { animation-delay: 0.15s; }
.dots span:nth-child(3) { animation-delay: 0.3s; }
@keyframes bounce {
    0%, 60%, 100% { transform: translateY(0); }
    30% { transform: translateY(-5px); }
}

/* ===== ARROW ===== */
.flow-arrow {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    margin: 16px 0;
    color: var(--gray-400);
    font-size: 12px;
    font-weight: 500;
}
.flow-arrow .line {
    width: 30px;
    height: 1px;
    background: var(--gray-200);
}

/* ===== INPUT AREA ===== */
.input-row {
    padding: 16px 28px 24px;
    border-top: 1px solid var(--gray-100);
    background: var(--white);
}
.input-box textarea,
.input-box textarea:focus {
    background: var(--gray-50) !important;
    border: 1px solid var(--gray-200) !important;
    border-radius: var(--radius) !important;
    color: var(--gray-800) !important;
    padding: 12px 16px !important;
    font-size: 14px !important;
    transition: border-color 0.15s ease !important;
    resize: none !important;
}
.input-box textarea:focus {
    border-color: var(--blue-500) !important;
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.08) !important;
}
.input-box textarea::placeholder {
    color: var(--gray-400) !important;
}

.send-btn {
    background: var(--blue-500) !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    font-size: 14px !important;
    padding: 10px 20px !important;
    transition: all 0.15s ease !important;
    min-width: 80px;
}
.send-btn:hover {
    background: var(--blue-600) !important;
    box-shadow: 0 2px 8px rgba(59, 130, 246, 0.2) !important;
}

/* ===== EMPTY STATE ===== */
.empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-height: 300px;
    color: var(--gray-300);
    gap: 12px;
    padding: 60px 0;
}
.empty-icon {
    width: 64px;
    height: 64px;
    background: var(--gray-50);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 28px;
}
.empty-text {
    font-size: 15px;
    color: var(--gray-400);
}

/* ===== DELEGATE PANEL ===== */
.delegate-panel-title {
    padding: 12px 16px;
    font-size: 13px;
    font-weight: 600;
    color: var(--gray-600);
    border-bottom: 1px solid var(--gray-100);
    background: var(--gray-50);
    border-radius: var(--radius) var(--radius) 0 0;
    display: flex;
    align-items: center;
    gap: 6px;
}

/* ===== HISTORY CARDS ===== */
.history-card {
    background: var(--white);
    border: 1px solid var(--gray-200);
    border-radius: var(--radius);
    padding: 16px 20px;
    margin: 8px 0;
    transition: all 0.15s ease;
    cursor: default;
}
.history-card:hover {
    border-color: var(--blue-500);
    box-shadow: 0 2px 8px rgba(59, 130, 246, 0.06);
}
.history-card h3 {
    font-size: 15px;
    font-weight: 600;
    color: var(--gray-700);
    margin: 0 0 4px;
}
.history-card p {
    font-size: 13px;
    color: var(--gray-400);
    margin: 0;
}

/* ===== GRADIO OVERRIDES ===== */
.block { border-color: var(--gray-100) !important; }
"""


def _ts():
    return datetime.now().strftime("%H:%M")


def _esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")


def user_b(t):
    s = _esc(t)
    return (
        f'<div class="msg msg-user">'
        f'  <div class="msg-body">'
        f'    <div class="msg-name msg-name-user">You <span class="msg-time">{_ts()}</span></div>'
        f'    <div class="msg-content bubble-user">{s}</div>'
        f'  </div>'
        f'  <div class="msg-avatar avatar-user">U</div>'
        f'</div>'
    )


def claude_b(t):
    s = _esc(t)
    return (
        f'<div class="msg msg-agent">'
        f'  <div class="msg-avatar avatar-claude">C</div>'
        f'  <div class="msg-body">'
        f'    <div class="msg-name">Claude <span class="msg-time">{_ts()}</span></div>'
        f'    <div class="msg-content bubble-claude">{s}</div>'
        f'  </div>'
        f'</div>'
    )


def glm_b(t):
    s = _esc(t)
    return (
        f'<div class="msg msg-agent">'
        f'  <div class="msg-avatar avatar-glm">G</div>'
        f'  <div class="msg-body">'
        f'    <div class="msg-name">GLM-5.1 <span class="msg-time">{_ts()}</span></div>'
        f'    <div class="msg-content bubble-glm">{s}</div>'
        f'  </div>'
        f'</div>'
    )


def sys_b(t):
    s = _esc(t)
    return (
        f'<div class="msg msg-system">'
        f'  <div class="bubble-system-inner">{s}</div>'
        f'</div>'
    )


def error_b(t):
    s = _esc(t)
    return (
        f'<div class="msg msg-system">'
        f'  <div class="msg-content bubble-error" style="max-width:80%;text-align:left;">'
        f'    <div style="font-weight:600;margin-bottom:4px;">⚠ Error</div>{s}'
        f'  </div>'
        f'</div>'
    )


def loading_b(t):
    return (
        f'<div class="msg msg-system">'
        f'  <div class="bubble-loading">'
        f'    <div class="dots"><span></span><span></span><span></span></div>'
        f'    {t}'
        f'  </div>'
        f'</div>'
    )


def arrow_r():
    return (
        f'<div class="flow-arrow">'
        f'  <span class="line"></span>'
        f'  <span>Claude → GLM-5.1</span>'
        f'  <span class="line"></span>'
        f'</div>'
    )


def arrow_l():
    return (
        f'<div class="flow-arrow">'
        f'  <span class="line"></span>'
        f'  <span>GLM-5.1 → Claude</span>'
        f'  <span class="line"></span>'
        f'</div>'
    )


def _wrap(html):
    return (
        f'<div class="chat-box" id="chat-scroll">{html}</div>'
        f'<script>setTimeout(function(){{var e=document.getElementById("chat-scroll");'
        f'if(e)e.scrollTo({{top:e.scrollHeight,behavior:"smooth"}});}},120);</script>'
    )


def switch_page(page):
    STATE["page"] = page
    return (
        gr.update(visible=(page == "claude_chat")),
        gr.update(visible=(page == "glm_chat")),
        gr.update(visible=(page == "delegate")),
        gr.update(visible=(page == "collab")),
        gr.update(visible=(page == "history")),
    )


async def _call_async(name, msg):
    caller = agent_pool.get(name)
    if not caller:
        return f"[Error] Agent '{name}' not found."
    r = await caller.call(msg, streaming=False)
    if r.success:
        return r.content
    return f"[Error] {r.error}"


def _call(name, msg):
    return asyncio.run(_call_async(name, msg))


def _save_history(key, title, user_msg, resp, agent_name):
    if key not in STATE["sessions"]:
        STATE["sessions"][key] = history_manager.create_session(title)
    sess = STATE["sessions"][key]
    history_manager.add_message(sess, "user", user_msg)
    history_manager.add_message(sess, agent_name, resp, agent_name)
    history_manager.save_session(sess)


def send_claude(message, html):
    if not message.strip():
        return _wrap(html), ""
    html += user_b(message)
    resp = _call("claude", message)
    html += error_b(resp) if resp.startswith("[Error]") else claude_b(resp)
    _save_history("claude", "Claude 对话", message, resp, "claude")
    return _wrap(html), ""


def send_glm(message, html):
    if not message.strip():
        return _wrap(html), ""
    html += user_b(message)
    resp = _call("glm", message)
    html += error_b(resp) if resp.startswith("[Error]") else glm_b(resp)
    _save_history("glm", "GLM 对话", message, resp, "glm")
    return _wrap(html), ""


def run_delegate(task, u_html, b_html):
    if not task.strip():
        return _wrap(u_html), _wrap(b_html), task

    if "delegate" not in STATE["sessions"]:
        STATE["sessions"]["delegate"] = history_manager.create_session("任务委派")
    sess = STATE["sessions"]["delegate"]

    u_html += user_b(task)
    b_html += loading_b("Claude 正在分析任务...")
    yield _wrap(u_html), _wrap(b_html), ""

    prompt = (
        f"用户给你下达了任务：「{task}」\n\n"
        f"请你作为项目经理分析任务，然后用 【委派任务】 开头，写出给 GLM-5.1 Agent 的明确指令。\n"
        f"先用1-2句话说明理解，再写委派指令。不要自己执行任务。"
    )
    c_resp = _call("claude", prompt)

    if c_resp.startswith("[Error]"):
        b_html = b_html.replace(loading_b("Claude 正在分析任务..."), "")
        b_html += error_b(f"Claude 分析失败: {c_resp}")
        yield _wrap(u_html), _wrap(b_html), ""
        return

    b_html = b_html.replace(loading_b("Claude 正在分析任务..."), "")
    b_html += claude_b(c_resp)
    b_html += arrow_r()
    b_html += loading_b("任务已发送给 GLM-5.1...")
    history_manager.add_message(sess, "claude", c_resp, "Claude Agent")
    yield _wrap(u_html), _wrap(b_html), ""

    m = re.search(r'【委派任务】(.+)', c_resp, re.DOTALL)
    glm_task = m.group(1).strip() if m else c_resp
    g_resp = _call("glm", f"Claude Agent 委派给你以下任务，请认真执行：\n\n{glm_task}\n\n请给出详细完整的回答。")

    if g_resp.startswith("[Error]"):
        b_html = b_html.replace(loading_b("任务已发送给 GLM-5.1..."), "")
        b_html += error_b(f"GLM 执行失败: {g_resp}")
        yield _wrap(u_html), _wrap(b_html), ""
        return

    b_html = b_html.replace(loading_b("任务已发送给 GLM-5.1..."), "")
    b_html += glm_b(g_resp)
    b_html += arrow_l()
    b_html += loading_b("Claude 正在整理结果...")
    history_manager.add_message(sess, "glm", g_resp, "GLM Agent")
    yield _wrap(u_html), _wrap(b_html), ""

    summary = _call("claude", f"用户任务：「{task}」\n\n委派任务：{glm_task[:200]}\n\nGLM-5.1 返回：\n{g_resp}\n\n请综合以上信息，给用户一个清晰完整的最终回复。")
    b_html = b_html.replace(loading_b("Claude 正在整理结果..."), "")

    if summary.startswith("[Error]"):
        u_html += error_b(f"Claude 总结失败: {summary}")
        b_html += sys_b("❌ 任务执行出现错误")
    else:
        u_html += claude_b(summary)
        b_html += sys_b("✅ 任务完成！结果已返回")
        history_manager.add_message(sess, "claude", summary, "Claude Agent")

    history_manager.save_session(sess)
    yield _wrap(u_html), _wrap(b_html), ""


def run_collab(topic, html):
    if not topic.strip():
        return _wrap(html), topic

    if "collab" not in STATE["sessions"]:
        STATE["sessions"]["collab"] = history_manager.create_session("合作讨论")
    sess = STATE["sessions"]["collab"]

    html += user_b(f"发起协作话题：{topic}")
    history_manager.add_message(sess, "user", topic)
    yield _wrap(html), ""

    html += loading_b("Round 1 · Claude 发表观点...")
    yield _wrap(html), ""

    c1 = _call("claude", f"请用3-4句话分析以下话题：{topic}")
    html = html.replace(loading_b("Round 1 · Claude 发表观点..."), "")
    if c1.startswith("[Error]"):
        html += error_b(f"Claude 响应失败: {c1}")
        yield _wrap(html), ""
        return
    html += sys_b("Round 1 · Claude 发表观点")
    html += claude_b(c1)
    history_manager.add_message(sess, "claude", c1, "Claude Agent")
    yield _wrap(html), ""

    html += loading_b("Round 2 · GLM-5.1 补充观点...")
    yield _wrap(html), ""

    g1 = _call("glm", f"Claude 对「{topic}」的分析：\n{c1}\n\n请你从不同角度补充观点，特别是中国/亚洲的视角。")
    html = html.replace(loading_b("Round 2 · GLM-5.1 补充观点..."), "")
    if g1.startswith("[Error]"):
        html += error_b(f"GLM 响应失败: {g1}")
        yield _wrap(html), ""
        return
    html += sys_b("Round 2 · GLM-5.1 补充观点")
    html += glm_b(g1)
    history_manager.add_message(sess, "glm", g1, "GLM Agent")
    yield _wrap(html), ""

    html += loading_b("Round 3 · Claude 综合总结...")
    yield _wrap(html), ""

    c2 = _call("claude", f"关于「{topic}」：\nClaude：{c1}\nGLM-5.1：{g1}\n\n请综合双方观点做简洁总结，包含挑战和机遇。")
    html = html.replace(loading_b("Round 3 · Claude 综合总结..."), "")
    if c2.startswith("[Error]"):
        html += error_b(f"Claude 总结失败: {c2}")
    else:
        html += sys_b("Round 3 · Claude 综合总结")
        html += claude_b(c2)
        history_manager.add_message(sess, "claude", c2, "Claude Agent")

    html += sys_b("✅ 协作讨论完成")
    history_manager.save_session(sess)
    yield _wrap(html), ""


def load_history_list():
    sessions = history_manager.list_sessions()
    if not sessions:
        return '<div class="empty-state"><div class="empty-icon">📋</div><div class="empty-text">暂无历史记录</div></div>'

    html = '<div style="padding:20px 28px;">'
    for s in sessions:
        html += (
            f'<div class="history-card">'
            f'  <h3>{s["title"]}</h3>'
            f'  <p>{s["created_at"]} · {s["message_count"]} 条消息</p>'
            f'</div>'
        )
    html += "</div>"
    return html


_EMPTY = '<div class="empty-state"><div class="empty-icon">💬</div><div class="empty-text">输入消息开始对话</div></div>'
_EMPTY_TASK = '<div class="empty-state" style="min-height:200px;"><div class="empty-text">输入任务开始</div></div>'
_EMPTY_BRIDGE = '<div class="empty-state" style="min-height:200px;"><div class="empty-text">等待通信...</div></div>'
_EMPTY_COLLAB = '<div class="empty-state"><div class="empty-icon">🤝</div><div class="empty-text">输入话题开始协作讨论</div></div>'

_APP_THEME = gr.themes.Default(
    primary_hue=gr.themes.colors.blue,
    secondary_hue=gr.themes.colors.purple,
    neutral_hue=gr.themes.colors.zinc,
    font=gr.themes.GoogleFont("Inter"),
)

with gr.Blocks(title="A2A Multi-Agent System") as demo:

    with gr.Row():
        with gr.Column(scale=0, min_width=240, elem_id="sidebar"):
            gr.HTML(
                '<div class="sidebar-header">'
                '  <h1><span style="font-size:22px;">⚡</span> A2A System</h1>'
                '  <p>Multi-Agent Collaboration Platform</p>'
                '</div>'
            )
            with gr.Column(elem_classes=["sidebar-nav"]):
                btn_claude = gr.Button("💬  Claude 对话", elem_classes=["nav-btn"])
                btn_glm = gr.Button("💬  GLM-5.1 对话", elem_classes=["nav-btn"])
                btn_delegate = gr.Button("📋  任务委派", elem_classes=["nav-btn"])
                btn_collab = gr.Button("🤝  合作模式", elem_classes=["nav-btn"])
                btn_history = gr.Button("📚  历史记录", elem_classes=["nav-btn"])
            gr.HTML(
                '<div class="sidebar-footer">'
                '  A2A SDK 1.0 · Claude + GLM-5.1'
                '</div>'
            )

        with gr.Column(scale=1, elem_id="main-area"):
            with gr.Group(visible=True) as page_claude:
                gr.HTML(
                    '<div class="page-header">'
                    '  <h2>💬 Claude 对话</h2>'
                    '  <p>与 Claude Agent 直接对话</p>'
                    '</div>'
                )
                claude_chat = gr.HTML(_EMPTY)
                with gr.Row(elem_classes=["input-row"]):
                    claude_in = gr.Textbox(
                        placeholder="输入消息...",
                        lines=1, scale=5, show_label=False, elem_classes=["input-box"],
                    )
                    claude_btn = gr.Button("发送", variant="primary", scale=0, min_width=80, elem_classes=["send-btn"])

            with gr.Group(visible=False) as page_glm:
                gr.HTML(
                    '<div class="page-header">'
                    '  <h2>💬 GLM-5.1 对话</h2>'
                    '  <p>与 GLM-5.1 Agent 直接对话</p>'
                    '</div>'
                )
                glm_chat = gr.HTML(_EMPTY)
                with gr.Row(elem_classes=["input-row"]):
                    glm_in = gr.Textbox(
                        placeholder="输入消息...",
                        lines=1, scale=5, show_label=False, elem_classes=["input-box"],
                    )
                    glm_btn = gr.Button("发送", variant="primary", scale=0, min_width=80, elem_classes=["send-btn"])

            with gr.Group(visible=False) as page_delegate:
                gr.HTML(
                    '<div class="page-header">'
                    '  <h2>📋 任务委派</h2>'
                    '  <p>输入任务，Claude 分析后委派给 GLM-5.1 执行并汇总结果</p>'
                    '</div>'
                )
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.HTML('<div class="delegate-panel-title">🧑 用户 ↔ Claude</div>')
                        delegate_user = gr.HTML(_EMPTY_TASK)
                        with gr.Row(elem_classes=["input-row"]):
                            delegate_in = gr.Textbox(
                                placeholder="描述你的任务...",
                                lines=1, scale=5, show_label=False, elem_classes=["input-box"],
                            )
                            delegate_btn = gr.Button("委派", variant="primary", scale=0, min_width=80, elem_classes=["send-btn"])
                    with gr.Column(scale=1):
                        gr.HTML('<div class="delegate-panel-title">🤖 Agent 通信</div>')
                        delegate_bridge = gr.HTML(_EMPTY_BRIDGE)

            with gr.Group(visible=False) as page_collab:
                gr.HTML(
                    '<div class="page-header">'
                    '  <h2>🤝 合作模式</h2>'
                    '  <p>两个 Agent 多轮协作讨论，碰撞不同视角</p>'
                    '</div>'
                )
                collab_chat = gr.HTML(_EMPTY_COLLAB)
                with gr.Row(elem_classes=["input-row"]):
                    collab_in = gr.Textbox(
                        placeholder="输入讨论话题...",
                        lines=1, scale=5, show_label=False, elem_classes=["input-box"],
                    )
                    collab_btn = gr.Button("讨论", variant="primary", scale=0, min_width=80, elem_classes=["send-btn"])

            with gr.Group(visible=False) as page_history:
                gr.HTML(
                    '<div class="page-header">'
                    '  <h2>📚 历史记录</h2>'
                    '  <p>查看所有对话历史</p>'
                    '</div>'
                )
                history_list = gr.HTML(load_history_list())
                refresh_btn = gr.Button("🔄 刷新", elem_classes=["send-btn"])

    btn_claude.click(fn=lambda: switch_page("claude_chat"), outputs=[page_claude, page_glm, page_delegate, page_collab, page_history])
    btn_glm.click(fn=lambda: switch_page("glm_chat"), outputs=[page_claude, page_glm, page_delegate, page_collab, page_history])
    btn_delegate.click(fn=lambda: switch_page("delegate"), outputs=[page_claude, page_glm, page_delegate, page_collab, page_history])
    btn_collab.click(fn=lambda: switch_page("collab"), outputs=[page_claude, page_glm, page_delegate, page_collab, page_history])
    btn_history.click(fn=lambda: switch_page("history"), outputs=[page_claude, page_glm, page_delegate, page_collab, page_history])

    claude_btn.click(fn=send_claude, inputs=[claude_in, gr.State("")], outputs=[claude_chat, claude_in])
    glm_btn.click(fn=send_glm, inputs=[glm_in, gr.State("")], outputs=[glm_chat, glm_in])
    delegate_btn.click(fn=run_delegate, inputs=[delegate_in, gr.State(""), gr.State("")], outputs=[delegate_user, delegate_bridge, delegate_in])
    collab_btn.click(fn=run_collab, inputs=[collab_in, gr.State("")], outputs=[collab_chat, collab_in])
    refresh_btn.click(fn=load_history_list, outputs=[history_list])


if __name__ == "__main__":
    print("=" * 50)
    print("  A2A Multi-Agent System")
    print("  http://127.0.0.1:7860")
    print("=" * 50)
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        css=CSS,
        theme=_APP_THEME,
    )
