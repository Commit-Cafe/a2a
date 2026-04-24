import asyncio
import os
import sys
import json
import re
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "agents"))
import proto_compat

from flask import Flask, render_template, request, jsonify, Response
from dotenv import load_dotenv

from utils import AgentCaller, AgentPool, HistoryManager

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
app.config["TEMPLATES_AUTO_RELOAD"] = True

MAX_MESSAGE_LENGTH = 10000
MAX_TASK_LENGTH = 5000
VALID_AGENTS = ("claude", "glm")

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
start_time = time.time()

_VERB = r"(?:去|来|帮忙|帮助|执行|做|完成|分析|收集|整理|搜索|查找|写|生成|回答|解释|翻译|总结|对比|评估|规划|设计|优化|测试|检查|审阅|给出|列出|推荐|描述|说明)"

DELEGATE_PATTERNS = {
    "claude": [
        re.compile(rf"让\s*(?:glm|GLM|GLM-?5\.?1?)\s*{_VERB}", re.IGNORECASE),
        re.compile(r"(?:委派|派遣|分配|转交|交给|委托)\s*(?:给?\s*(?:glm|GLM|GLM-?5\.?1?))", re.IGNORECASE),
        re.compile(r"(?:请|叫|让)\s*(?:glm|GLM|GLM-?5\.?1?)\s", re.IGNORECASE),
    ],
    "glm": [
        re.compile(rf"让\s*(?:claude|Claude)\s*{_VERB}", re.IGNORECASE),
        re.compile(r"(?:委派|派遣|分配|转交|交给|委托)\s*(?:给?\s*(?:claude|Claude))", re.IGNORECASE),
        re.compile(r"(?:请|叫|让)\s*(?:claude|Claude)\s", re.IGNORECASE),
    ],
}

COLLAB_PATTERNS = [
    re.compile(r"(?:共同|一起|合作|协作|讨论|商量|探讨|研究)(?:讨论|分析|研究|看看|聊聊|说一下|谈谈|分析一下|讨论一下)", re.IGNORECASE),
    re.compile(r"(?:我们|大家).*(?:讨论|分析|研究|看看|聊聊)", re.IGNORECASE),
    re.compile(r"(?:两个|双方|一起).*(?:讨论|分析|看看|聊聊|合作)", re.IGNORECASE),
]


def detect_intent(message, from_agent):
    for p in COLLAB_PATTERNS:
        if p.search(message):
            return {"type": "collab", "task": message}

    if from_agent in ("claude", "glm"):
        for p in DELEGATE_PATTERNS.get(from_agent, []):
            if p.search(message):
                target = "glm" if from_agent == "claude" else "claude"
                target_name = "GLM-5.1" if target == "glm" else "Claude"
                extract_prompt = (
                    f"用户说：「{message}」\n\n"
                    f"请从这句话中提取出需要 {target_name} 执行的具体任务内容。\n"
                    f"只返回任务内容本身，不要添加任何解释或前缀。"
                )
                task = _call(from_agent, extract_prompt)
                if task.startswith("[Error]"):
                    task = message
                return {"type": "delegate", "from": from_agent, "target": target, "task": task, "original": message}

    return {"type": "chat", "target": from_agent, "task": message}


async def _call_async(name, msg):
    caller = agent_pool.get(name)
    if not caller:
        return f"[Error] Agent '{name}' not found."
    r = await caller.call(msg, streaming=False)
    return r.content if r.success else f"[Error] {r.error}"


def _call(name, msg):
    return asyncio.run(_call_async(name, msg))


@app.route("/")
def index():
    tpl_path = os.path.join(os.path.dirname(__file__), "templates", "index.html")
    with open(tpl_path, "r", encoding="utf-8") as f:
        return f.read()


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "A2A Multi-Agent System", "uptime": round(time.time() - start_time)})


@app.route("/api/status")
def agent_status():
    claude_url = f"http://127.0.0.1:{os.getenv('CLAUDE_AGENT_PORT', '10000')}"
    glm_url = f"http://127.0.0.1:{os.getenv('GLM_AGENT_PORT', '10001')}"
    return jsonify({
        "agents": {
            "claude": {"url": claude_url},
            "glm": {"url": glm_url},
        }
    })


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    agent = data.get("agent", "claude")
    message = data.get("message", "")

    if agent not in VALID_AGENTS:
        return jsonify({"error": f"invalid agent: {agent}"}), 400
    if not message.strip():
        return jsonify({"error": "empty message"}), 400
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": f"message too long (max {MAX_MESSAGE_LENGTH} chars)"}), 400

    intent = detect_intent(message, agent)

    if intent["type"] == "delegate":
        return jsonify({
            "intent": "delegate",
            "from": intent["from"],
            "target": intent["target"],
            "task": intent["task"],
            "original": intent["original"],
        })

    if intent["type"] == "collab":
        return jsonify({
            "intent": "collab",
            "task": intent["task"],
        })

    resp = _call(agent, message)
    is_error = resp.startswith("[Error]")
    return jsonify({"intent": "chat", "response": resp, "error": is_error})


@app.route("/api/delegate", methods=["POST"])
def delegate():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    from_agent = data.get("from", "claude")
    target_agent = data.get("target", "glm")
    task = data.get("task", "")
    original = data.get("original", task)

    if from_agent not in VALID_AGENTS or target_agent not in VALID_AGENTS:
        return jsonify({"error": "invalid agent"}), 400
    if not task.strip():
        return jsonify({"error": "empty task"}), 400
    if len(task) > MAX_TASK_LENGTH:
        return jsonify({"error": f"task too long (max {MAX_TASK_LENGTH} chars)"}), 400

    def generate():
        target_name = "GLM-5.1" if target_agent == "glm" else "Claude"
        from_name = "Claude" if from_agent == "claude" else "GLM-5.1"

        prompt = (
            f"用户给你（{from_name}）下达了任务：「{original}」\n\n"
            f"请你作为项目经理分析任务，然后用 【委派任务】 开头，写出给 {target_name} Agent 的明确指令。\n"
            f"先用1-2句话说明理解，再写委派指令。不要自己执行任务。"
        )
        yield json.dumps({"step": "analyze", "agent": from_agent, "status": "running"}, ensure_ascii=False) + "\n"
        c_resp = _call(from_agent, prompt)
        if c_resp.startswith("[Error]"):
            yield json.dumps({"step": "analyze", "agent": from_agent, "status": "error", "data": c_resp}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "analyze", "agent": from_agent, "status": "done", "data": c_resp}, ensure_ascii=False) + "\n"

        m = re.search(r'【委派任务】(.+)', c_resp, re.DOTALL)
        delegated_task = m.group(1).strip() if m else c_resp

        yield json.dumps({"step": "execute", "agent": target_agent, "status": "running"}, ensure_ascii=False) + "\n"
        g_resp = _call(target_agent, f"{from_name} Agent 委派给你以下任务，请认真执行：\n\n{delegated_task}\n\n请给出详细完整的回答。")
        if g_resp.startswith("[Error]"):
            yield json.dumps({"step": "execute", "agent": target_agent, "status": "error", "data": g_resp}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "execute", "agent": target_agent, "status": "done", "data": g_resp}, ensure_ascii=False) + "\n"

        yield json.dumps({"step": "summary", "agent": from_agent, "status": "running"}, ensure_ascii=False) + "\n"
        summary = _call(from_agent, f"你是任务协调者。用户原始任务：「{original}」\n\n你委派给了 {target_name}，{target_name} 已返回结果：\n{g_resp}\n\n请直接将 {target_name} 的回答转述给用户，用1-2句话简短说明任务完成即可。不要自己回答用户的问题，只转述 {target_name} 的结果。")
        if summary.startswith("[Error]"):
            yield json.dumps({"step": "summary", "agent": from_agent, "status": "error", "data": summary}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "summary", "agent": from_agent, "status": "done", "data": summary}, ensure_ascii=False) + "\n"

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/collab", methods=["POST"])
def collab():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    topic = data.get("topic", "")

    if not topic.strip():
        return jsonify({"error": "empty topic"}), 400
    if len(topic) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": f"topic too long (max {MAX_MESSAGE_LENGTH} chars)"}), 400

    def generate():
        yield json.dumps({"step": "round1", "agent": "claude", "status": "running"}, ensure_ascii=False) + "\n"
        c1 = _call("claude", f"请用3-4句话分析以下话题：{topic}")
        if c1.startswith("[Error]"):
            yield json.dumps({"step": "round1", "agent": "claude", "status": "error", "data": c1}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "round1", "agent": "claude", "status": "done", "data": c1}, ensure_ascii=False) + "\n"

        yield json.dumps({"step": "round2", "agent": "glm", "status": "running"}, ensure_ascii=False) + "\n"
        g1 = _call("glm", f"Claude 对「{topic}」的分析：\n{c1}\n\n请你从不同角度补充观点，特别是中国/亚洲的视角。")
        if g1.startswith("[Error]"):
            yield json.dumps({"step": "round2", "agent": "glm", "status": "error", "data": g1}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "round2", "agent": "glm", "status": "done", "data": g1}, ensure_ascii=False) + "\n"

        yield json.dumps({"step": "round3", "agent": "claude", "status": "running"}, ensure_ascii=False) + "\n"
        c2 = _call("claude", f"关于「{topic}」：\nClaude：{c1}\nGLM-5.1：{g1}\n\n请综合双方观点做简洁总结，包含挑战和机遇。")
        if c2.startswith("[Error]"):
            yield json.dumps({"step": "round3", "agent": "claude", "status": "error", "data": c2}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "round3", "agent": "claude", "status": "done", "data": c2}, ensure_ascii=False) + "\n"

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/history")
def history():
    sessions = history_manager.list_sessions()
    return jsonify(sessions)


if __name__ == "__main__":
    web_port = int(os.getenv("WEB_UI_PORT", "7860"))
    print("=" * 50)
    print("  A2A Multi-Agent System (Flask)")
    print(f"  http://127.0.0.1:{web_port}")
    print("=" * 50)
    app.run(host="0.0.0.0", port=web_port, debug=False)
