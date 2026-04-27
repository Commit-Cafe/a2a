import asyncio
import logging
import os
import sys
import json
import re
import time
import threading
import uuid
import atexit

from agents import proto_compat  # noqa: F401
from agents.claude_agent.agent_executor import ClaudeAgent
from agents.glm_agent.agent_executor import GLMAgent

from flask import Flask, request, jsonify, Response
from dotenv import load_dotenv

from utils import AgentCaller, AgentPool, HistoryManager

logger = logging.getLogger("a2a-web")

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
app.config["TEMPLATES_AUTO_RELOAD"] = True

# 配置常量
MAX_MESSAGE_LENGTH = 10000
MAX_TASK_LENGTH = 5000
VALID_AGENTS = ("claude", "glm")

# 验证 API Keys
claude_api_key = os.getenv("CLAUDE_API_KEY", "")
glm_api_key = os.getenv("GLM_API_KEY", "")

if not claude_api_key:
    logger.warning("CLAUDE_API_KEY 未配置，Claude Agent 可能无法正常工作")
if not glm_api_key:
    logger.warning("GLM_API_KEY 未配置，GLM Agent 可能无法正常工作")

claude_agent = ClaudeAgent(
    api_key=claude_api_key,
    base_url=os.getenv("CLAUDE_BASE_URL", "https://cc-vibe.com"),
    model=os.getenv("CLAUDE_MODEL", "claude-opus-4-6"),
)
glm_agent = GLMAgent(
    api_key=glm_api_key,
    base_url=os.getenv("GLM_BASE_URL", "https://open.bigmodel.cn/api/coding/paas/v4"),
    model=os.getenv("GLM_MODEL", "glm-5.1"),
)

history_manager = HistoryManager(storage_dir="history")
start_time = time.time()

_loop = None
_loop_thread = None


def _get_loop():
    global _loop, _loop_thread
    if _loop is None or _loop.is_closed():
        _loop = asyncio.new_event_loop()
        _loop_thread = threading.Thread(target=_loop.run_forever, daemon=True)
        _loop_thread.start()
    return _loop


def _run_async(coro, timeout=180):
    loop = _get_loop()
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    try:
        return future.result(timeout=timeout)
    except asyncio.TimeoutError:
        future.cancel()
        raise TimeoutError(f"异步操作超时（{timeout}秒）")
    except Exception as e:
        logger.error(f"异步操作失败: {type(e).__name__}: {e}")
        raise


abort_events = {}
_abort_timestamps = {}
ABORT_EVENT_TTL = 600


def _cleanup_abort_events():
    now = time.time()
    expired = [rid for rid, ts in _abort_timestamps.items() if now - ts > ABORT_EVENT_TTL]
    for rid in expired:
        abort_events.pop(rid, None)
        _abort_timestamps.pop(rid, None)


def _register_abort(req_id):
    if req_id:
        _cleanup_abort_events()
        evt = threading.Event()
        abort_events[req_id] = evt
        _abort_timestamps[req_id] = time.time()
        return evt
    return None


def _remove_abort(req_id):
    abort_events.pop(req_id, None)
    _abort_timestamps.pop(req_id, None)


def _periodic_abort_cleanup():
    while True:
        time.sleep(300)
        _cleanup_abort_events()


_cleanup_thread = threading.Thread(target=_periodic_abort_cleanup, daemon=True)
_cleanup_thread.start()


def _shutdown_loop():
    """优雅关闭事件循环和 HTTP 客户端"""
    global _loop
    if _loop and not _loop.is_closed():
        _loop.call_soon_threadsafe(_loop.stop)
        if _loop_thread:
            _loop_thread.join(timeout=5)
        _loop.close()
    # 关闭 Agent HTTP 客户端
    try:
        _run_async(claude_agent.close())
        _run_async(glm_agent.close())
    except Exception as e:
        logger.error(f"关闭 HTTP 客户端失败: {e}")


atexit.register(_shutdown_loop)


def _is_similar(text1, text2, threshold=0.8):
    """使用 SequenceMatcher 计算文本相似度"""
    if not text1 or not text2:
        return False
    from difflib import SequenceMatcher
    ratio = SequenceMatcher(None, text1, text2).ratio()
    return ratio > threshold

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
                task = _call_direct(from_agent, extract_prompt)
                if task.startswith("[Error]"):
                    task = message
                return {"type": "delegate", "from": from_agent, "target": target, "task": task, "original": message}

    return {"type": "chat", "target": from_agent, "task": message}


def _get_agent(name):
    return claude_agent if name == "claude" else glm_agent


def _call_direct(name, msg, session_id="system"):
    agent = _get_agent(name)
    try:
        return _run_async(agent.invoke(msg, session_id=session_id))
    except Exception as e:
        return f"[Error] {e}"


async def _call_streaming(name, msg, session_id, on_chunk):
    """流式调用 Agent"""
    agent = _get_agent(name)
    try:
        return await agent.invoke(msg, session_id=session_id, on_chunk=on_chunk)
    except Exception as e:
        return f"[Error] {e}"


def _call_streaming_sync(name, msg, session_id):
    agent = _get_agent(name)
    chunks = []

    def collect_chunk(chunk):
        chunks.append(chunk)

    try:
        _run_async(agent.invoke(msg, session_id=session_id, on_chunk=collect_chunk))
        for chunk in chunks:
            yield chunk
    except Exception as e:
        yield f"[Error] {e}"


def _is_aborted(req_id):
    if not req_id:
        return False
    evt = abort_events.get(req_id)
    return evt is not None and evt.is_set()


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
    return jsonify({"agents": {"claude": {"model": claude_agent.model}, "glm": {"model": glm_agent.model}}})


@app.route("/api/session")
def new_session():
    sid = str(uuid.uuid4())[:8]
    return jsonify({"session_id": sid})


@app.route("/api/abort/<req_id>", methods=["POST"])
def abort_request(req_id):
    evt = abort_events.get(req_id)
    if evt:
        evt.set()
    return jsonify({"ok": True})


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    agent = data.get("agent", "claude")
    message = data.get("message", "")
    session_id = data.get("session_id", "default")
    req_id = data.get("req_id", "")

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
        return jsonify({"intent": "collab", "task": intent["task"]})

    _register_abort(req_id)

    def generate():
        a = _get_agent(agent)
        q = []
        done_flag = threading.Event()
        streamed = [False]

        def on_chunk(text):
            streamed[0] = True
            q.append(text)

        def run_invoke():
            try:
                result = _run_async(a.invoke(message, session_id=session_id, on_chunk=on_chunk))
                if isinstance(result, str) and not streamed[0]:
                    q.append(result)
            except Exception as e:
                q.append(None)
                q.append(str(e))
            finally:
                done_flag.set()

        t = threading.Thread(target=run_invoke, daemon=True)
        t.start()

        while not done_flag.is_set() or q:
            if _is_aborted(req_id):
                _remove_abort(req_id)
                yield json.dumps({"type": "aborted"}, ensure_ascii=False) + "\n"
                return

            if q:
                item = q.pop(0)
                if item is None:
                    yield json.dumps({"type": "error", "data": q.pop(0) if q else "unknown"}, ensure_ascii=False) + "\n"
                    return
                yield json.dumps({"type": "chunk", "data": item}, ensure_ascii=False) + "\n"
            else:
                time.sleep(0.02)

        yield json.dumps({"type": "done"}, ensure_ascii=False) + "\n"
        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/delegate", methods=["POST"])
def delegate():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    from_agent = data.get("from", "claude")
    target_agent = data.get("target", "glm")
    task = data.get("task", "")
    original = data.get("original", task)
    session_id = data.get("session_id", "default")
    req_id = data.get("req_id", "")

    if from_agent not in VALID_AGENTS or target_agent not in VALID_AGENTS:
        return jsonify({"error": "invalid agent"}), 400
    if not task.strip():
        return jsonify({"error": "empty task"}), 400
    if len(task) > MAX_TASK_LENGTH:
        return jsonify({"error": f"task too long (max {MAX_TASK_LENGTH} chars)"}), 400

    _register_abort(req_id)

    def generate():
        target_name = "GLM-5.1" if target_agent == "glm" else "Claude"
        from_name = "Claude" if from_agent == "claude" else "GLM-5.1"

        prompt = (
            f"用户给你（{from_name}）下达了任务：「{original}」\n\n"
            f"请你作为项目经理分析任务，然后用 【委派任务】 开头，写出给 {target_name} Agent 的明确指令。\n"
            f"先用1-2句话说明理解，再写委派指令。不要自己执行任务。"
        )

        if _is_aborted(req_id):
            yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
            _remove_abort(req_id)
            return

        yield json.dumps({"step": "analyze", "agent": from_agent, "status": "running"}, ensure_ascii=False) + "\n"
        c_resp = _call_direct(from_agent, prompt, session_id)
        if c_resp.startswith("[Error]"):
            yield json.dumps({"step": "analyze", "agent": from_agent, "status": "error", "data": c_resp}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "analyze", "agent": from_agent, "status": "done", "data": c_resp}, ensure_ascii=False) + "\n"

        if _is_aborted(req_id):
            yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
            _remove_abort(req_id)
            return

        m = re.search(r'【委派任务】(.+)', c_resp, re.DOTALL)
        delegated_task = m.group(1).strip() if m else c_resp

        yield json.dumps({"step": "execute", "agent": target_agent, "status": "running"}, ensure_ascii=False) + "\n"
        g_resp = _call_direct(target_agent, f"{from_name} Agent 委派给你以下任务，请认真执行：\n\n{delegated_task}\n\n请给出详细完整的回答。", session_id)
        if g_resp.startswith("[Error]"):
            yield json.dumps({"step": "execute", "agent": target_agent, "status": "error", "data": g_resp}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "execute", "agent": target_agent, "status": "done", "data": g_resp}, ensure_ascii=False) + "\n"

        if _is_aborted(req_id):
            yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
            _remove_abort(req_id)
            return

        yield json.dumps({"step": "summary", "agent": from_agent, "status": "running"}, ensure_ascii=False) + "\n"
        summary = _call_direct(from_agent, f"你是任务协调者。用户原始任务：「{original}」\n\n你委派给了 {target_name}，{target_name} 已返回结果：\n{g_resp}\n\n请直接将 {target_name} 的回答转述给用户，用1-2句话简短说明任务完成即可。不要自己回答用户的问题，只转述 {target_name} 的结果。", session_id)
        if summary.startswith("[Error]"):
            yield json.dumps({"step": "summary", "agent": from_agent, "status": "error", "data": summary}, ensure_ascii=False) + "\n"
            return
        yield json.dumps({"step": "summary", "agent": from_agent, "status": "done", "data": summary}, ensure_ascii=False) + "\n"

        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/collab", methods=["POST"])
def collab():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    topic = data.get("topic", "")
    session_id = data.get("session_id", "default")
    req_id = data.get("req_id", "")
    max_rounds = min(data.get("max_rounds", 3), 20)  # 增加到 20 轮

    if not topic.strip():
        return jsonify({"error": "empty topic"}), 400
    if len(topic) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": f"topic too long (max {MAX_MESSAGE_LENGTH} chars)"}), 400

    _register_abort(req_id)

    def generate():
        round_num = 0
        last_claude = ""
        last_glm = ""
        claude_session = f"collab-c-{session_id}"
        glm_session = f"collab-g-{session_id}"

        while round_num < max_rounds:
            if _is_aborted(req_id):
                yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
                _remove_abort(req_id)
                return

            is_claude_turn = (round_num % 2 == 0)
            current_agent = "claude" if is_claude_turn else "glm"
            agent_name = "Claude" if is_claude_turn else "GLM-5.1"

            # 判断是否是最后一轮
            is_final_round = (round_num == max_rounds - 1)

            if round_num == 0:
                prompt = f"请用3-4句话分析以下话题：{topic}"
            else:
                prev_name = "GLM-5.1" if is_claude_turn else "Claude"
                prev_text = last_glm if is_claude_turn else last_claude

                if is_final_round:
                    # 最后一轮，要求进行总结
                    prompt = (
                        f"关于「{topic}」的讨论：\n"
                        f"{prev_name}说：{prev_text}\n\n"
                        f"这是最后一轮发言，请对整个讨论进行总结陈词，回顾双方观点并给出你的最终立场。"
                    )
                else:
                    prompt = (
                        f"关于「{topic}」的讨论：\n"
                        f"{prev_name}说：{prev_text}\n\n"
                        f"请基于以上观点继续讨论，补充新角度或反驳对方观点。"
                    )

            yield json.dumps({"step": f"round{round_num + 1}", "agent": current_agent, "status": "running", "round": round_num + 1}, ensure_ascii=False) + "\n"

            current_session = claude_session if is_claude_turn else glm_session

            # 流式输出
            full_response = ""
            for chunk in _call_streaming_sync(current_agent, prompt, current_session):
                if chunk.startswith("[Error]"):
                    yield json.dumps({"step": f"round{round_num + 1}", "agent": current_agent, "status": "error", "data": chunk}, ensure_ascii=False) + "\n"
                    return
                full_response += chunk
                yield json.dumps({"step": f"round{round_num + 1}", "agent": current_agent, "status": "streaming", "data": chunk}, ensure_ascii=False) + "\n"

            resp = full_response

            if is_claude_turn:
                last_claude = resp
            else:
                last_glm = resp

            should_end = "[DISCUSSION_END]" in resp
            clean_resp = resp.replace("[DISCUSSION_END]", "").strip()

            yield json.dumps({"step": f"round{round_num + 1}", "agent": current_agent, "status": "done", "data": clean_resp}, ensure_ascii=False) + "\n"

            if should_end:
                yield json.dumps({"step": "completed", "reason": "agents agree discussion is sufficient"}, ensure_ascii=False) + "\n"
                _remove_abort(req_id)
                return

            if round_num >= 3:
                prev = last_claude if is_claude_turn else last_glm
                if prev and _is_similar(clean_resp, prev):
                    yield json.dumps({"step": "completed", "reason": "观点已趋同，讨论结束"}, ensure_ascii=False) + "\n"
                    _remove_abort(req_id)
                    return

            round_num += 1

        yield json.dumps({"step": "completed", "reason": f"reached max rounds ({max_rounds})"}, ensure_ascii=False) + "\n"
        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


# ──────────────────────────────────────────────
#  编程协作场景 API (Programming Collaboration)
# ──────────────────────────────────────────────

@app.route("/api/project/analyze", methods=["POST"])
def project_analyze():
    """场景1: 项目需求分析与技术选型"""
    data = request.json
    requirements = data.get("requirements", "")

    if not requirements or len(requirements) > MAX_TASK_LENGTH:
        return jsonify({"error": "需求描述无效或过长"}), 400

    try:
        # 1. Claude 分析需求
        claude_analysis = _run_async(claude_agent.invoke(
            f"作为架构师，分析以下项目需求，提出技术方案（包括技术栈、架构设计、模块划分）：\n\n{requirements}",
            session_id="project_analyze"
        ))

        # 2. GLM 补充建议
        glm_suggestion = _run_async(glm_agent.invoke(
            f"基于以下技术方案，补充中文技术生态的建议（如国内可用的替代方案、部署建议等）：\n\nClaude的技术方案：\n{claude_analysis}",
            session_id="project_analyze"
        ))

        # 3. Claude 总结
        summary = _run_async(claude_agent.invoke(
            f"总结最终的技术选型建议：\n\nClaude方案：\n{claude_analysis}\n\nGLM建议：\n{glm_suggestion}",
            session_id="project_analyze"
        ))

        return jsonify({
            "success": True,
            "analysis": claude_analysis,
            "suggestion": glm_suggestion,
            "summary": summary
        })
    except Exception as e:
        logger.error(f"项目分析失败: {type(e).__name__}: {e}")
        return jsonify({"error": f"分析失败: {type(e).__name__}"}), 500


@app.route("/api/project/breakdown", methods=["POST"])
def project_breakdown():
    """场景2: 任务分解与分工"""
    data = request.json
    tech_plan = data.get("tech_plan", "")
    project_name = data.get("project_name", "未命名项目")

    if not tech_plan or len(tech_plan) > MAX_TASK_LENGTH:
        return jsonify({"error": "技术方案无效或过长"}), 400

    try:
        # 1. Claude 分解任务
        tasks = _run_async(claude_agent.invoke(
            f"将以下技术方案分解为具体任务，定义模块接口和依赖关系：\n\n{tech_plan}\n\n"
            "要求：\n1. 每个任务包含：任务ID、标题、描述、依赖关系\n2. 定义清晰的模块接口\n3. 按优先级排序",
            session_id="project_breakdown"
        ))

        # 2. GLM 评估
        evaluation = _run_async(glm_agent.invoke(
            f"为以下任务分配优先级（P0/P1/P2）和评估工作量（小时）：\n\n{tasks}",
            session_id="project_breakdown"
        ))

        # 3. 保存任务清单
        project_id = str(uuid.uuid4())[:8]
        project_dir = f"projects/{project_id}"

        # 使用文件操作工具保存
        from agents.tools import write_file
        task_data = {
            "project_id": project_id,
            "project_name": project_name,
            "tech_plan": tech_plan,
            "tasks": tasks,
            "evaluation": evaluation,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "planning"
        }

        _run_async(write_file(
            f"{project_dir}/project.json",
            json.dumps(task_data, ensure_ascii=False, indent=2)
        ))

        return jsonify({
            "success": True,
            "project_id": project_id,
            "project_name": project_name,
            "tasks": tasks,
            "evaluation": evaluation
        })
    except Exception as e:
        logger.error(f"任务分解失败: {type(e).__name__}: {e}")
        return jsonify({"error": f"分解失败: {type(e).__name__}"}), 500


@app.route("/api/project/implement", methods=["POST"])
def project_implement():
    """场景3: 代码实现与审查"""
    data = request.json
    task_description = data.get("task", "")
    project_id = data.get("project_id", "")
    file_name = data.get("file_name", "main.py")

    if not task_description or len(task_description) > MAX_TASK_LENGTH:
        return jsonify({"error": "任务描述无效或过长"}), 400

    if not project_id:
        return jsonify({"error": "缺少 project_id"}), 400

    try:
        # 1. Claude 实现代码
        code = _run_async(claude_agent.invoke(
            f"实现以下任务的代码：\n\n{task_description}\n\n"
            "要求：\n1. 包含完整的函数、类定义\n2. 添加中文注释\n3. 包含类型注解\n4. 遵循PEP 8规范",
            session_id=f"implement_{project_id}"
        ))

        # 2. GLM 代码审查
        review = _run_async(glm_agent.invoke(
            f"审查以下代码，指出问题和改进建议：\n\n```python\n{code}\n```\n\n"
            "审查要点：\n1. 逻辑正确性\n2. 安全性\n3. 性能\n4. 代码风格",
            session_id=f"review_{project_id}"
        ))

        # 3. 如果有问题，Claude 修复
        final_code = code
        if any(keyword in review for keyword in ["问题", "错误", "建议修改", "需要改进"]):
            fixed_code = _run_async(claude_agent.invoke(
                f"根据审查意见修复代码：\n\n原代码：\n```python\n{code}\n```\n\n审查意见：\n{review}",
                session_id=f"fix_{project_id}"
            ))
            final_code = fixed_code

        # 4. 保存代码文件
        from agents.tools import write_file
        file_path = f"projects/{project_id}/src/{file_name}"
        save_result = _run_async(write_file(file_path, final_code))

        return jsonify({
            "success": True,
            "code": final_code,
            "review": review,
            "file_path": file_path,
            "save_result": save_result
        })
    except Exception as e:
        logger.error(f"代码实现失败: {type(e).__name__}: {e}")
        return jsonify({"error": f"实现失败: {type(e).__name__}"}), 500


@app.route("/api/project/status/<project_id>", methods=["GET"])
def project_status(project_id):
    """查询项目状态"""
    try:
        from agents.tools import read_file
        project_file = f"projects/{project_id}/project.json"
        content = _run_async(read_file(project_file))

        if "文件不存在" in content or "安全检查未通过" in content:
            return jsonify({"error": "项目不存在"}), 404

        # 提取 JSON 内容（去除文件信息前缀）
        json_start = content.find("{")
        if json_start != -1:
            project_data = json.loads(content[json_start:])
            return jsonify({"success": True, "project": project_data})
        else:
            return jsonify({"error": "项目数据格式错误"}), 500
    except Exception as e:
        logger.error(f"查询项目状态失败: {type(e).__name__}: {e}")
        return jsonify({"error": f"查询失败: {type(e).__name__}"}), 500


@app.route("/api/history")
def history():
    sessions = history_manager.list_sessions()
    return jsonify(sessions)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
    web_port = int(os.getenv("WEB_UI_PORT", "7860"))
    logger.info("=" * 50)
    logger.info("  A2A Multi-Agent System (Flask)")
    logger.info(f"  http://127.0.0.1:{web_port}")
    logger.info("=" * 50)
    _get_loop()
    app.run(host="0.0.0.0", port=web_port, debug=False)
