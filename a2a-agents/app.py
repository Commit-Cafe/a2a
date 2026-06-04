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
import queue as _queue_mod
from typing import Dict, List, Optional

from agents import proto_compat  # noqa: F401
from agents.shared import SecretStr
from agents.glm_agent.agent_executor import GLMAgent
from agents.deepseek_agent.agent_executor import DeepSeekAgent
from agents.minimax_agent.agent_executor import MiniMaxAgent
from agents.agent_config import (
    AGENT_META,
    VALID_AGENTS,
    DEFAULT_ENABLED,
    AGENT_DISPLAY_NAMES,
    DELEGATION_MAP,
    COLLAB_DEFAULT_PARTICIPANTS,
    PROGRAMMING_WORKFLOW_ROLES,
    get_env_port,
    build_auth_header,
    resolve_agent_url,
    to_meta_payload,
    is_known_agent,
)
from config import config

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
# VALID_AGENTS / _agent_enabled 现从 agents.agent_config 单一数据源派生
VALID_AGENTS_LOCAL = VALID_AGENTS  # 向后兼容（请优先使用 agents.agent_config）
_agent_enabled = dict(DEFAULT_ENABLED)


# ──────────────────────────────────────────────
#  输入验证与清理
# ──────────────────────────────────────────────


def validate_input(data: dict, required_fields: list, max_lengths: dict = None) -> Optional[tuple]:
    """
    验证输入数据

    Args:
        data: 请求数据
        required_fields: 必需字段列表
        max_lengths: 字段最大长度字典 {field: max_length}

    Returns:
        None 如果验证通过，否则返回 (error_message, status_code)
    """
    if not data:
        return ("invalid request", 400)

    # 检查必需字段
    for field in required_fields:
        if field not in data or not str(data[field]).strip():
            return (f"missing or empty field: {field}", 400)

    # 检查长度限制
    if max_lengths:
        for field, max_len in max_lengths.items():
            if field in data and len(str(data[field])) > max_len:
                return (f"{field} too long (max {max_len} chars)", 400)

    return None


# ──────────────────────────────────────────────
#  启动验证与配置
# ──────────────────────────────────────────────

# 执行启动验证
if not config.MOCK_MODE:
    is_valid, error_msg = config.validate_api_keys()
    if not is_valid:
        logger.error(f"启动失败：{error_msg}\n\n解决方案：")
        logger.error("  1. 在 .env 文件中配置 API Keys")
        logger.error("  2. 或设置环境变量 MOCK_MODE=true 启用 Mock 模式")
        sys.exit(1)
    logger.info("✓ API Keys 验证通过")
else:
    logger.warning("⚠️  Mock 模式已启用，Agent 功能将受限")

# 初始化 Agent Pool（使用 A2A 协议 + Bearer Token 鉴权支持）
# 从 agent_config 单一数据源动态注册 3 个 Agent（GLM / DeepSeek / MiniMax）
# N-3 fix: 只注册有可用 API Key 的 agent，未配置的不进 pool（避免无意义的 401 调用）
agent_pool = AgentPool()
_KEY_BY_AID = {
    "glm": config.GLM_API_KEY,
    "deepseek": config.DEEPSEEK_API_KEY,
    "minimax": config.MINIMAX_API_KEY,
}
for _aid in VALID_AGENTS:
    if config._is_placeholder(_KEY_BY_AID.get(_aid)):
        logger.warning(f"Agent '{_aid}' 的 API Key 未配置或为占位符，跳过 A2A pool 注册（该 agent 不可用）")
        continue
    agent_pool.register(
        _aid,
        resolve_agent_url(_aid),
        headers=build_auth_header(_aid),
        timeout=config.API_TIMEOUT,
        max_retries=3,
    )
    logger.info(f"Agent '{_aid}' 已注册到 A2A pool (URL: {resolve_agent_url(_aid)})")

# 保留直接实例化的 Agent（用于关闭时清理 / 编程工作流直接调用）
# 注：阶段 -1 仅保留 GLM / DeepSeek / MiniMax，Claude 已移除
_agents_instances = {}

if config.GLM_API_KEY:
    _agents_instances["glm"] = GLMAgent(
        api_key=SecretStr(config.GLM_API_KEY),
        base_url=os.getenv("GLM_BASE_URL", "https://open.bigmodel.cn/api/coding/paas/v4"),
        model=os.getenv("GLM_MODEL", "glm-5.1"),
    )

if config.DEEPSEEK_API_KEY:
    _agents_instances["deepseek"] = DeepSeekAgent(
        api_key=SecretStr(config.DEEPSEEK_API_KEY),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    )

if config.MINIMAX_API_KEY:
    _agents_instances["minimax"] = MiniMaxAgent(
        api_key=SecretStr(config.MINIMAX_API_KEY),
        base_url=os.getenv("MINIMAX_BASE_URL", "https://api.minimax.chat/v1"),
        model=os.getenv("MINIMAX_MODEL", "MiniMax-M3"),
    )

glm_agent = _agents_instances.get("glm")
deepseek_agent = _agents_instances.get("deepseek")
minimax_agent = _agents_instances.get("minimax")

history_manager = HistoryManager(storage_dir="history")
start_time = time.time()

# ──────────────────────────────────────────────
#  线程安全的事件循环管理器
# ──────────────────────────────────────────────

class EventLoopManager:
    """线程安全的事件循环管理器"""
    def __init__(self):
        self._loop = None
        self._loop_thread = None
        self._lock = threading.Lock()
        self._shutdown = False

    def get_loop(self):
        """获取或创建事件循环（线程安全）"""
        with self._lock:
            if self._shutdown:
                raise RuntimeError("事件循环管理器已关闭")

            if self._loop is None or self._loop.is_closed():
                self._loop = asyncio.new_event_loop()
                self._loop_thread = threading.Thread(
                    target=self._loop.run_forever,
                    daemon=False,  # 改为非守护线程，确保任务完成
                    name="AsyncEventLoop"
                )
                self._loop_thread.start()

            return self._loop

    def run_async(self, coro, timeout=None):
        """在事件循环中运行协程（线程安全）"""
        if timeout is None:
            timeout = config.API_TIMEOUT
        loop = self.get_loop()
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        try:
            return future.result(timeout=timeout)
        except asyncio.TimeoutError:
            future.cancel()
            raise TimeoutError(f"异步操作超时（{timeout}秒）")
        except Exception as e:
            logger.error(f"异步操作失败: {type(e).__name__}: {e}")
            raise

    def shutdown(self, timeout=None):
        """优雅关闭事件循环"""
        if timeout is None:
            timeout = config.SHUTDOWN_TIMEOUT
        with self._lock:
            if self._shutdown:
                return

            self._shutdown = True

            if self._loop and not self._loop.is_closed():
                # 停止事件循环
                self._loop.call_soon_threadsafe(self._loop.stop)

                # 等待线程结束
                if self._loop_thread and self._loop_thread.is_alive():
                    self._loop_thread.join(timeout=timeout)

                # 关闭循环
                self._loop.close()
                self._loop = None
                self._loop_thread = None


# 全局事件循环管理器
_event_loop_manager = EventLoopManager()


def _get_loop():
    """获取事件循环（向后兼容）"""
    return _event_loop_manager.get_loop()


def _run_async(coro, timeout=None):
    """运行异步协程（向后兼容）"""
    return _event_loop_manager.run_async(coro, timeout)


# ──────────────────────────────────────────────
#  LRU 缓存实现（线程安全）
# ──────────────────────────────────────────────

from collections import OrderedDict

class LRUCache:
    """线程安全的 LRU 缓存，支持 TTL 和后台清理"""
    def __init__(self, capacity: int = None, ttl: int = None):
        self.cache = OrderedDict()
        self.capacity = capacity or config.MAX_SESSIONS
        self.ttl = ttl or config.SESSION_TIMEOUT
        self.timestamps = {}
        self.lock = threading.Lock()
        self._shutdown = False

        # 启动后台清理线程
        self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
        self._cleanup_thread.start()

    def _cleanup_loop(self):
        """后台清理过期项"""
        while not self._shutdown:
            time.sleep(60)  # 每分钟清理一次
            with self.lock:
                now = time.time()
                expired = [k for k, ts in self.timestamps.items() if now - ts > self.ttl]
                for k in expired:
                    self.cache.pop(k, None)
                    self.timestamps.pop(k, None)
                if expired:
                    logger.debug(f"LRU 缓存清理了 {len(expired)} 个过期项")

    def shutdown(self):
        """停止后台清理线程"""
        self._shutdown = True

    def get(self, key):
        with self.lock:
            if key not in self.cache:
                return None
            # 检查是否过期
            if time.time() - self.timestamps[key] > self.ttl:
                self.cache.pop(key, None)
                self.timestamps.pop(key, None)
                return None
            # 移到末尾（最近使用）
            self.cache.move_to_end(key)
            return self.cache[key]

    def put(self, key, value):
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = value
            self.timestamps[key] = time.time()
            # 超过容量，删除最旧的
            if len(self.cache) > self.capacity:
                oldest = next(iter(self.cache))
                del self.cache[oldest]
                del self.timestamps[oldest]

    def remove(self, key):
        with self.lock:
            self.cache.pop(key, None)
            self.timestamps.pop(key, None)


# 使用 LRU 缓存替代无限增长的字典
abort_events = LRUCache()  # 使用 config.MAX_SESSIONS 和 config.SESSION_TIMEOUT


def _register_abort(req_id):
    if req_id:
        evt = threading.Event()
        abort_events.put(req_id, evt)
        return evt
    return None


def _remove_abort(req_id):
    abort_events.remove(req_id)


def _shutdown_loop():
    """优雅关闭事件循环和 HTTP 客户端"""
    # 先关闭 HTTP 客户端（在循环关闭前）
    try:
        for _agent in _agents_instances.values():
            _event_loop_manager.run_async(_agent.close(), timeout=config.SHUTDOWN_TIMEOUT)
    except Exception as e:
        logger.error(f"关闭 HTTP 客户端失败: {e}")

    # 停止 LRU 缓存清理线程
    try:
        abort_events.shutdown()
    except Exception as e:
        logger.error(f"关闭 LRU 缓存失败: {e}")

    # 再关闭事件循环管理器
    try:
        _event_loop_manager.shutdown(timeout=config.SHUTDOWN_TIMEOUT)
    except Exception as e:
        logger.error(f"关闭事件循环失败: {e}")


atexit.register(_shutdown_loop)


def _is_similar(text1, text2, threshold=0.8):
    """使用 SequenceMatcher 计算文本相似度"""
    if not text1 or not text2:
        return False
    from difflib import SequenceMatcher
    ratio = SequenceMatcher(None, text1, text2).ratio()
    return ratio > threshold

_VERB = r"(?:去|来|帮忙|帮助|执行|做|完成|分析|收集|整理|搜索|查找|写|生成|回答|解释|翻译|总结|对比|评估|规划|设计|优化|测试|检查|审阅|给出|列出|推荐|描述|说明)"


def _build_delegate_patterns() -> Dict[str, List[re.Pattern]]:
    """
    根据 DELEGATION_MAP 动态生成委派正则。
    阶段 -1: 不再硬编码 Agent 名称，关键词从 agent_config 单一数据源派生。
    """
    patterns: Dict[str, List[re.Pattern]] = {}
    for agent_id, targets in DELEGATION_MAP.items():
        agent_patterns: List[re.Pattern] = []
        for target_id in targets:
            display = AGENT_DISPLAY_NAMES.get(target_id, target_id)
            agent_patterns.extend([
                re.compile(rf"让\s*(?:{target_id}|{display})\s*{_VERB}", re.IGNORECASE),
                re.compile(r"(?:委派|派遣|分配|转交|交给|委托)\s*(?:给?\s*(?:" + target_id + r"|" + re.escape(display) + r"))", re.IGNORECASE),
                re.compile(r"(?:请|叫|让)\s*(?:" + target_id + r"|" + re.escape(display) + r")\s", re.IGNORECASE),
            ])
        patterns[agent_id] = agent_patterns
    return patterns


DELEGATE_PATTERNS: Dict[str, List[re.Pattern]] = _build_delegate_patterns()

COLLAB_PATTERNS = [
    re.compile(r"(?:共同|一起|合作|协作|讨论|商量|探讨|研究)(?:讨论|分析|研究|看看|聊聊|说一下|谈谈|分析一下|讨论一下)", re.IGNORECASE),
    re.compile(r"(?:我们|大家).*(?:讨论|分析|研究|看看|聊聊)", re.IGNORECASE),
    re.compile(r"(?:两个|双方|一起).*(?:讨论|分析|看看|聊聊|合作)", re.IGNORECASE),
]


def detect_intent(message, from_agent):
    for p in COLLAB_PATTERNS:
        if p.search(message):
            return {"type": "collab", "task": message}

    if from_agent in VALID_AGENTS:
        for p in DELEGATE_PATTERNS.get(from_agent, []):
            if p.search(message):
                msg_lower = message.lower()
                mentioned = []
                for aid in VALID_AGENTS:
                    if aid in msg_lower or AGENT_DISPLAY_NAMES.get(aid, "").lower() in msg_lower:
                        mentioned.append(aid)

                if len(mentioned) > 1:
                    return {"type": "orchestrate", "task": message}

                if mentioned:
                    target = mentioned[0]
                else:
                    others = [a for a in VALID_AGENTS if a != from_agent]
                    target = others[0] if others else from_agent

                if target == from_agent:
                    others = [a for a in VALID_AGENTS if a != from_agent]
                    target = others[0] if others else from_agent

                target_name = AGENT_DISPLAY_NAMES.get(target, target)
                extract_prompt = (
                    f"用户说：「{message}」\n\n"
                    f"请从这句话中提取出需要 {target_name} 执行的具体任务内容。\n"
                    f"只返回任务内容本身，不要添加任何解释或前缀。"
                )
                task = _run_async(_call_direct(from_agent, extract_prompt))
                if task.startswith("[Error]"):
                    task = message
                return {"type": "delegate", "from": from_agent, "target": target, "task": task, "original": message}

    return {"type": "chat", "target": from_agent, "task": message}


def _get_agent(name):
    """获取 Agent Caller（使用 A2A 协议）"""
    return agent_pool.get(name)


async def _call_direct(name, msg, session_id="system"):
    """直接调用 Agent（使用 A2A 协议），失败时自动 fallback 到其他可用 Agent"""
    caller = agent_pool.get(name)
    if not caller:
        # M-5 fix: 排除自己，避免选回同名 agent 形成循环
        fallback = agent_pool.get_any_available(exclude=[name])
        if fallback:
            logger.warning(f"Agent '{name}' not found, fallback to '{fallback}'")
            name = fallback
            caller = agent_pool.get(name)
        if not caller:
            return f"[Error] Agent '{name}' not found and no fallback available"

    try:
        result = await caller.call(msg, streaming=False)
        if result.success:
            return result.content
        else:
            # 主 Agent 失败，尝试 fallback
            fallback = agent_pool.get_any_available(exclude=[name])
            if fallback:
                logger.warning(f"Agent '{name}' call failed, fallback to '{fallback}'")
                fb_caller = agent_pool.get(fallback)
                if fb_caller:
                    fb_result = await fb_caller.call(msg, streaming=False)
                    if fb_result.success:
                        return fb_result.content
            return f"[Error] {result.error}"
    except Exception as e:
        logger.error(f"Agent call failed: {name}, error: {e}")
        # 异常时也尝试 fallback
        fallback = agent_pool.get_any_available(exclude=[name])
        if fallback:
            try:
                fb_caller = agent_pool.get(fallback)
                if fb_caller:
                    fb_result = await fb_caller.call(msg, streaming=False)
                    if fb_result.success:
                        logger.info(f"Fallback to '{fallback}' succeeded")
                        return fb_result.content
            except Exception:
                pass
        return f"[Error] {type(e).__name__}: {e}"


async def _call_streaming(name, msg, session_id, on_chunk):
    """流式调用 Agent（使用 A2A 协议）"""
    caller = agent_pool.get(name)
    if not caller:
        return f"[Error] Agent '{name}' not found"

    try:
        result = await caller.call(msg, streaming=True, on_chunk=on_chunk)
        if result.success:
            return result.content
        else:
            return f"[Error] {result.error}"
    except Exception as e:
        logger.error(f"Streaming call failed: {name}, error: {e}")
        return f"[Error] {type(e).__name__}: {e}"


def _call_streaming_sync(name, msg, session_id):
    """同步流式调用 Agent（使用 A2A 协议）— 实时 yield chunks"""
    caller = agent_pool.get(name)
    if not caller:
        yield f"[Error] Agent '{name}' not found"
        return

    import queue as _queue
    q = _queue.Queue()
    error_holder = [None]
    done_flag = [False]

    def collect_chunk(chunk):
        q.put(chunk)

    def run_call():
        try:
            _run_async(caller.call(msg, streaming=True, on_chunk=collect_chunk))
        except Exception as e:
            logger.error(f"Streaming sync call failed: {name}, error: {e}")
            error_holder[0] = f"[Error] {type(e).__name__}: {e}"
        finally:
            done_flag[0] = True
            q.put(None)  # sentinel

    t = threading.Thread(target=run_call, daemon=True)
    t.start()

    empty_count = 0
    max_empty = 100  # 最多 100 次空等待（约5分钟超时）
    while True:
        try:
            item = q.get(timeout=3.0)
            empty_count = 0
        except _queue_mod.Empty:
            empty_count += 1
            if empty_count > max_empty or done_flag[0]:
                if error_holder[0]:
                    yield error_holder[0]
                return
            continue
        if item is None:
            break
        yield item

    if error_holder[0]:
        yield error_holder[0]


def _is_aborted(req_id):
    if not req_id:
        return False
    evt = abort_events.get(req_id)
    return evt is not None and evt.is_set()


# ── Frontend serving ────────────────────────────────────────────────────────
# Order of preference:
#   1. New Vue 3 build at static/dist/index.html (impeccable-compliant redesign)
#   2. Fallback to legacy templates/index.html if dist hasn't been built yet
_DIST_DIR = os.path.join(os.path.dirname(__file__), "static", "dist")
_DIST_INDEX = os.path.join(_DIST_DIR, "index.html")
_LEGACY_INDEX = os.path.join(os.path.dirname(__file__), "templates", "index.html")


def _serve_vue_index():
    if os.path.isfile(_DIST_INDEX):
        with open(_DIST_INDEX, "r", encoding="utf-8") as f:
            return f.read()
    with open(_LEGACY_INDEX, "r", encoding="utf-8") as f:
        return f.read()


@app.route("/")
def index():
    return _serve_vue_index()


@app.route("/assets/<path:filename>")
def vue_assets(filename):
    """Serve Vite-emitted hashed assets (CSS/JS/fonts/images)."""
    from flask import send_from_directory
    if os.path.isdir(_DIST_DIR):
        return send_from_directory(os.path.join(_DIST_DIR, "assets"), filename)
    return ("", 404)


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "A2A Multi-Agent System", "uptime": round(time.time() - start_time)})


@app.route("/api/status")
def agent_status():
    """返回每个 Agent 的状态/模型（从 agent_config 与实例化对象动态派生）。"""
    agents_status = {}
    for aid in VALID_AGENTS:
        meta = AGENT_META.get(aid, {})
        instance = _agents_instances.get(aid)
        agents_status[aid] = {
            "display_name": meta.get("display_name", aid),
            "model": getattr(instance, "model", meta.get("provider", "")),
            "provider": meta.get("provider", ""),
            "port_a2a": get_env_port(aid),
        }
    return jsonify({"agents": agents_status})


@app.route("/api/agent-meta")
def agent_meta_api():
    """
    返回 Agent 元数据列表，供前端动态渲染使用。

    阶段 -1 改造：前端无需再硬编码 Agent 列表，从本接口拉取后渲染侧边栏与卡片。
    """
    return jsonify({
        "agents": to_meta_payload(_agent_enabled),
        "default_collab_participants": list(COLLAB_DEFAULT_PARTICIPANTS),
    })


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
    agent = data.get("agent") or VALID_AGENTS[0]
    message = data.get("message", "")
    session_id = data.get("session_id", "default")
    req_id = data.get("req_id", "")

    if agent not in VALID_AGENTS:
        return jsonify({"error": f"invalid agent: {agent}"}), 400
    if not _agent_enabled.get(agent, True):
        return jsonify({"error": f"Agent {agent} is currently disabled"}), 403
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

    if intent["type"] == "orchestrate":
        return jsonify({"intent": "orchestrate", "task": intent["task"]})

    _register_abort(req_id)

    def generate():
        start_time = time.time()
        q = _queue_mod.Queue()
        done_flag = threading.Event()
        streamed = [False]

        def on_chunk(text):
            streamed[0] = True
            q.put(text)

        def run_invoke():
            try:
                caller = agent_pool.get(agent)
                if not caller:
                    q.put(None)
                    q.put(f"Agent '{agent}' not found")
                    return
                result = _run_async(caller.call(message, streaming=(on_chunk is not None), on_chunk=on_chunk))
                if result.success:
                    if isinstance(result.content, str) and not streamed[0]:
                        q.put(result.content)
                else:
                    q.put(None)
                    q.put(result.error or "Agent call failed")
            except Exception as e:
                q.put(None)
                q.put(str(e))
            finally:
                done_flag.set()

        t = threading.Thread(target=run_invoke, daemon=True)
        t.start()

        while not done_flag.is_set() or not q.empty():
            if time.time() - start_time > 600:
                yield json.dumps({"type": "error", "data": "请求超时（10分钟）"}, ensure_ascii=False) + "\n"
                return

            if _is_aborted(req_id):
                _remove_abort(req_id)
                yield json.dumps({"type": "aborted"}, ensure_ascii=False) + "\n"
                return

            try:
                item = q.get(timeout=3.0)
                if item is None:
                    try:
                        err_item = q.get(timeout=1.0)
                    except _queue_mod.Empty:
                        err_item = "unknown"
                    yield json.dumps({"type": "error", "data": err_item}, ensure_ascii=False) + "\n"
                    return
                yield json.dumps({"type": "chunk", "data": item}, ensure_ascii=False) + "\n"
            except _queue_mod.Empty:
                now = time.time()
                yield json.dumps({"type": "heartbeat", "time": now}, ensure_ascii=False) + "\n"

        yield json.dumps({"type": "done"}, ensure_ascii=False) + "\n"
        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/delegate", methods=["POST"])
def delegate():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    from_agent = data.get("from") or VALID_AGENTS[0]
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
        target_name = AGENT_DISPLAY_NAMES.get(target_agent, target_agent)
        from_name = AGENT_DISPLAY_NAMES.get(from_agent, from_agent)
        q = _queue_mod.Queue()

        def worker():
            try:
                prompt = (
                    f"用户给你（{from_name}）下达了任务：「{original}」\n\n"
                    f"请你作为项目经理分析任务，然后用 【委派任务】 开头，写出给 {target_name} Agent 的明确指令。\n"
                    f"先用1-2句话说明理解，再写委派指令。不要自己执行任务。"
                )

                if _is_aborted(req_id):
                    q.put(("aborted", None, None, None))
                    return

                q.put(("step", "analyze", from_agent, {"status": "running"}))
                c_resp = _run_async(_call_direct(from_agent, prompt, session_id))
                if c_resp.startswith("[Error]"):
                    q.put(("step", "analyze", from_agent, {"status": "error", "data": c_resp}))
                    return
                q.put(("step", "analyze", from_agent, {"status": "done", "data": c_resp}))

                if _is_aborted(req_id):
                    q.put(("aborted", None, None, None))
                    return

                m = re.search(r'【委派任务】(.+)', c_resp, re.DOTALL)
                delegated_task = m.group(1).strip() if m else c_resp

                q.put(("step", "execute", target_agent, {"status": "running"}))
                g_resp = _run_async(_call_direct(target_agent, f"{from_name} Agent 委派给你以下任务，请认真执行：\n\n{delegated_task}\n\n请给出详细完整的回答。", session_id))
                if g_resp.startswith("[Error]"):
                    q.put(("step", "execute", target_agent, {"status": "error", "data": g_resp}))
                    return
                q.put(("step", "execute", target_agent, {"status": "done", "data": g_resp}))

                if _is_aborted(req_id):
                    q.put(("aborted", None, None, None))
                    return

                q.put(("step", "summary", from_agent, {"status": "running"}))
                summary = _run_async(_call_direct(from_agent, f"你是任务协调者。用户原始任务：「{original}」\n\n你委派给了 {target_name}，{target_name} 已返回结果：\n{g_resp}\n\n请直接将 {target_name} 的回答转述给用户，用1-2句话简短说明任务完成即可。不要自己回答用户的问题，只转述 {target_name} 的结果。", session_id))
                if summary.startswith("[Error]"):
                    q.put(("step", "summary", from_agent, {"status": "error", "data": summary}))
                    return
                q.put(("step", "summary", from_agent, {"status": "done", "data": summary}))
            except Exception as e:
                q.put(("error", None, None, {"data": str(e)}))
            finally:
                q.put(("done", None, None, None))

        t = threading.Thread(target=worker, daemon=True)
        t.start()

        while True:
            try:
                msg_type, step, agent, payload = q.get(timeout=3.0)
            except _queue_mod.Empty:
                yield json.dumps({"step": "heartbeat", "time": time.time()}, ensure_ascii=False) + "\n"
                continue

            if msg_type == "aborted":
                _remove_abort(req_id)
                yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
                return
            elif msg_type == "error":
                yield json.dumps({"step": "error", "data": payload.get("data", "unknown")}, ensure_ascii=False) + "\n"
                return
            elif msg_type == "done":
                _remove_abort(req_id)
                return
            elif msg_type == "step":
                yield json.dumps({"step": step, "agent": agent, **payload}, ensure_ascii=False) + "\n"

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/collab", methods=["POST"])
def collab():
    """
    协作讨论（N-agent 模式）。

    阶段 -1 改造：原设计硬编码 2 个 Agent（Claude + GLM）交替发言。
    改造后接受 participants 列表参数，支持任意数量 Agent 轮替发言。
    """
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    topic = data.get("topic", "")
    session_id = data.get("session_id", "default")
    req_id = data.get("req_id", "")
    max_rounds = min(data.get("max_rounds", 3), 20)
    participants = data.get("participants") or list(COLLAB_DEFAULT_PARTICIPANTS)

    # 校验 participants
    participants = [p for p in participants if p in VALID_AGENTS]
    if not participants:
        participants = [p for p in COLLAB_DEFAULT_PARTICIPANTS if p in VALID_AGENTS]
    if len(participants) < 2:
        return jsonify({"error": "至少需要 2 个 Agent 参与协作讨论"}), 400

    if not topic.strip():
        return jsonify({"error": "empty topic"}), 400
    if len(topic) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": f"topic too long (max {MAX_MESSAGE_LENGTH} chars)"}), 400

    _register_abort(req_id)

    # 初始化用户消息通道
    collab_channel_id = f"collab-{session_id}"
    _ = get_user_channel(collab_channel_id)

    def generate():
        round_num = 0
        last_responses: Dict[str, str] = {aid: "" for aid in participants}
        agent_sessions: Dict[str, str] = {
            aid: f"collab-{aid}-{session_id}" for aid in participants
        }

        while round_num < max_rounds:
            if _is_aborted(req_id):
                yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
                _remove_abort(req_id)
                return

            user_fb = get_user_channel(collab_channel_id).format_pending()
            if user_fb:
                yield json.dumps({"step": "user_feedback", "data": user_fb}, ensure_ascii=False) + "\n"

            is_final_round = (round_num == max_rounds - 1)

            for i, current_agent in enumerate(participants):
                if _is_aborted(req_id):
                    yield json.dumps({"step": "aborted"}, ensure_ascii=False) + "\n"
                    _remove_abort(req_id)
                    return

                if round_num == 0 and i == 0:
                    prompt = f"请用3-4句话分析以下话题：{topic}"
                else:
                    other_views = "\n".join(
                        f"{AGENT_DISPLAY_NAMES.get(aid, aid)}说：{last_responses.get(aid, '')}"
                        for aid in participants
                        if aid != current_agent and last_responses.get(aid)
                    )
                    if is_final_round and i == len(participants) - 1:
                        prompt = (
                            f"关于「{topic}」的讨论：\n{other_views}\n\n"
                            f"这是最后一轮发言，请对整个讨论进行总结陈词，"
                            f"回顾多方观点并给出你的最终立场。"
                        )
                    else:
                        prompt = (
                            f"关于「{topic}」的讨论：\n{other_views}\n\n"
                            f"请基于以上观点继续讨论，补充新角度或反驳。"
                        )

                if user_fb:
                    prompt += f"\n\n{user_fb}"

                yield json.dumps({
                    "step": f"round{round_num + 1}",
                    "agent": current_agent,
                    "status": "running",
                    "round": round_num + 1,
                }, ensure_ascii=False) + "\n"

                current_session = agent_sessions[current_agent]
                full_response = ""
                for chunk in _call_streaming_sync(current_agent, prompt, current_session):
                    if chunk.startswith("[Error]"):
                        yield json.dumps({
                            "step": f"round{round_num + 1}",
                            "agent": current_agent,
                            "status": "error",
                            "data": chunk,
                        }, ensure_ascii=False) + "\n"
                        return
                    full_response += chunk
                    yield json.dumps({
                        "step": f"round{round_num + 1}",
                        "agent": current_agent,
                        "status": "streaming",
                        "data": chunk,
                    }, ensure_ascii=False) + "\n"

                last_responses[current_agent] = full_response
                should_end = "[DISCUSSION_END]" in full_response
                clean_resp = full_response.replace("[DISCUSSION_END]", "").strip()

                yield json.dumps({
                    "step": f"round{round_num + 1}",
                    "agent": current_agent,
                    "status": "done",
                    "data": clean_resp,
                }, ensure_ascii=False) + "\n"

                if should_end:
                    yield json.dumps({"step": "completed", "reason": "讨论达成共识"}, ensure_ascii=False) + "\n"
                    _remove_abort(req_id)
                    return

            # 多 Agent 时，简单做相似度收敛检测
            if round_num >= 2 and len(participants) == 2:
                a, b = participants
                if last_responses.get(a) and last_responses.get(b) and _is_similar(last_responses[a], last_responses[b]):
                    yield json.dumps({"step": "completed", "reason": "观点已趋同，讨论结束"}, ensure_ascii=False) + "\n"
                    _remove_abort(req_id)
                    return

            round_num += 1

        yield json.dumps({"step": "completed", "reason": f"达到最大轮次 ({max_rounds})"}, ensure_ascii=False) + "\n"
        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


# ──────────────────────────────────────────────
#  编程协作工作流 API (Programming Collaboration Workflow)
# ──────────────────────────────────────────────

from agents.programming_workflow import (
    ProgrammingWorkflow, WorkflowSession, WORKSPACE_BASE,
    push_user_message, get_user_channel,
)
from dataclasses import asdict

# 工作流会话存储（线程安全，LRU 淘汰）
MAX_WORKFLOW_SESSIONS = 64
_wf_sessions_lock = threading.Lock()
_workflow_sessions: OrderedDict = OrderedDict()


def _serialize_session(session: WorkflowSession) -> dict:
    try:
        return asdict(session)
    except Exception:
        return {"session_id": session.session_id, "user_request": session.user_request,
                "status": session.status, "error": session.error}


def _run_workflow_in_thread(coro, progress_q, done_flag):
    """
    在独立线程中运行工作流协程，使用独立的事件循环。
    这样工作流不受主事件循环超时限制。
    """
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(coro)
    except Exception as e:
        progress_q.put({"phase": "error", "message": f"{type(e).__name__}: {e}"})
        logger.error(f"工作流执行异常: {type(e).__name__}: {e}", exc_info=True)
    finally:
        try:
            # 取消所有待处理任务
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()

            # 等待取消完成（最多等待 5 秒）
            if pending:
                loop.run_until_complete(asyncio.wait(pending, timeout=5.0))

            # 关闭所有异步生成器
            loop.run_until_complete(loop.shutdown_asyncgens())

            # 关闭事件循环
            loop.close()
        except Exception as e:
            logger.error(f"清理事件循环失败: {type(e).__name__}: {e}")
        finally:
            done_flag.set()


@app.route("/api/project/user-message", methods=["POST"])
def project_user_message():
    """工作流运行期间，用户发送消息注入到当前工作流"""
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400

    session_id = data.get("session_id", "")
    message = data.get("message", "")

    if not message.strip():
        return jsonify({"error": "消息不能为空"}), 400
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": f"消息过长 (max {MAX_MESSAGE_LENGTH} chars)"}), 400

    push_user_message(session_id, message)
    logger.info(f"用户反馈已注入工作流 {session_id}: {message[:50]}...")

    return jsonify({"success": True, "message": "反馈已注入，将在下一轮 Agent 交互中生效"})


@app.route("/api/collab/user-message", methods=["POST"])
def collab_user_message():
    """协作空间中用户插话"""
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    message = data.get("message", "")
    collab_id = data.get("collab_id", "default")
    if not message.strip():
        return jsonify({"error": "消息不能为空"}), 400
    push_user_message(f"collab-{collab_id}", message)
    return jsonify({"success": True})


@app.route("/api/project/start", methods=["POST"])
def project_start():
    """启动完整编程协作工作流（4阶段，SSE 流式推送）"""
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400

    requirements = data.get("requirements", "")
    req_id = data.get("req_id", "")

    if not requirements.strip():
        return jsonify({"error": "需求不能为空"}), 400
    if len(requirements) > MAX_TASK_LENGTH:
        return jsonify({"error": f"需求描述过长 (max {MAX_TASK_LENGTH} chars)"}), 400

    _register_abort(req_id)

    def generate():
        progress_q = _queue_mod.Queue()
        done_flag = threading.Event()
        session_holder = [None]

        def on_progress(event: dict):
            progress_q.put(event)

        async def run():
            workflow = ProgrammingWorkflow(agent_pool)
            session = await workflow.run_full_workflow(requirements, on_progress=on_progress)
            session_holder[0] = session
            with _wf_sessions_lock:
                if len(_workflow_sessions) >= MAX_WORKFLOW_SESSIONS:
                    oldest_key = next(iter(_workflow_sessions))
                    del _workflow_sessions[oldest_key]
                _workflow_sessions[session.session_id] = session

        t = threading.Thread(target=_run_workflow_in_thread,
                             args=(run(), progress_q, done_flag), daemon=True)
        t.start()

        while not done_flag.is_set() or not progress_q.empty():
            if _is_aborted(req_id):
                _remove_abort(req_id)
                yield json.dumps({"phase": "aborted"}, ensure_ascii=False) + "\n"
                return

            try:
                item = progress_q.get(timeout=3.0)
                phase = item.get("phase", "")

                if phase == "error":
                    yield json.dumps(item, ensure_ascii=False) + "\n"
                    return
                elif phase == "content":
                    yield json.dumps(item, ensure_ascii=False) + "\n"
                elif phase == "thinking":
                    yield json.dumps(item, ensure_ascii=False) + "\n"
                elif phase == "completed":
                    pass
                else:
                    yield json.dumps(item, ensure_ascii=False) + "\n"
            except _queue_mod.Empty:
                yield json.dumps({"phase": "heartbeat", "time": time.time()}, ensure_ascii=False) + "\n"

        session = session_holder[0]
        if session:
            result = {"phase": "completed", "session_id": session.session_id}
            result["summary"] = {
                "prd_generated": bool(session.prd),
                "tech_decision_made": bool(session.tech_decision),
                "tasks_defined": len(session.task_list) > 0 or bool(session.responsibility_map),
                "iterations": session.iteration_count,
                "quality_score": session.quality_score,
                "workspace": f"workspace/{session.session_id}/",
            }
            yield json.dumps(result, ensure_ascii=False) + "\n"
        else:
            yield json.dumps({"phase": "completed", "error": "session lost"}, ensure_ascii=False) + "\n"

        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/project/phase/<phase_name>", methods=["POST"])
def project_run_phase(phase_name):
    """单独运行某个阶段（支持断点续跑）"""
    valid_phases = ("phase1", "phase2", "phase3", "phase4")
    if phase_name not in valid_phases:
        return jsonify({"error": f"无效阶段: {phase_name}，可选: {valid_phases}"}), 400

    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400

    session_id = data.get("session_id", "")
    requirements = data.get("requirements", "")

    session = None
    with _wf_sessions_lock:
        if session_id and session_id in _workflow_sessions:
            session = _workflow_sessions[session_id]
            _workflow_sessions.move_to_end(session_id)
    if session is None and requirements:
        session = WorkflowSession(
            session_id=session_id or f"wf_{uuid.uuid4().hex[:8]}",
            user_request=requirements,
            created_at=time.strftime("%Y-%m-%d %H:%M:%S"),
            updated_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        with _wf_sessions_lock:
            _workflow_sessions[session.session_id] = session
    else:
        return jsonify({"error": "需要 session_id 或 requirements"}), 400

    req_id = data.get("req_id", "")
    _register_abort(req_id)

    def generate():
        progress_q = _queue_mod.Queue()
        done_flag = threading.Event()

        def on_progress(event: dict):
            progress_q.put(event)

        phase_methods = {
            "phase1": "phase1_understand_requirements",
            "phase2": "phase2_discuss_tech_stack",
            "phase3": "phase3_assign_responsibilities",
            "phase4": "phase4_iterative_development",
        }

        async def run():
            workflow = ProgrammingWorkflow(agent_pool)
            await getattr(workflow, phase_methods[phase_name])(session, on_progress=on_progress)

        t = threading.Thread(target=_run_workflow_in_thread,
                             args=(run(), progress_q, done_flag), daemon=True)
        t.start()

        while not done_flag.is_set() or not progress_q.empty():
            if _is_aborted(req_id):
                _remove_abort(req_id)
                yield json.dumps({"phase": "aborted"}, ensure_ascii=False) + "\n"
                return

            try:
                item = progress_q.get(timeout=3.0)
                phase = item.get("phase", "")

                if phase == "error":
                    yield json.dumps(item, ensure_ascii=False) + "\n"
                    return
                else:
                    yield json.dumps(item, ensure_ascii=False) + "\n"
            except _queue_mod.Empty:
                yield json.dumps({"phase": "heartbeat", "time": time.time()}, ensure_ascii=False) + "\n"

        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/project/status/<project_id>", methods=["GET"])
def project_status(project_id):
    """查询工作流会话状态"""
    with _wf_sessions_lock:
        session = _workflow_sessions.get(project_id)
        if session:
            _workflow_sessions.move_to_end(project_id)
    if session:
        return jsonify({"success": True, "source": "workflow", "session": _serialize_session(session)})

    try:
        project_file = os.path.join(WORKSPACE_BASE, "projects", project_id, "project.json")
        if os.path.exists(project_file):
            with open(project_file, "r", encoding="utf-8") as f:
                project_data = json.load(f)
            return jsonify({"success": True, "source": "file", "project": project_data})
        else:
            return jsonify({"error": "项目不存在"}), 404
    except Exception as e:
        logger.error(f"查询项目状态失败: {type(e).__name__}: {e}")
        return jsonify({"error": f"查询失败: {type(e).__name__}"}), 500


@app.route("/api/project/workspace/<session_id>/<path:filename>", methods=["GET"])
def project_file(session_id, filename):
    """读取工作区文件（供前端查看文档和代码，支持子目录路径）"""
    from urllib.parse import unquote
    import pathlib

    # URL 解码（防止 %2e%2e 等编码绕过）
    filename = unquote(filename)

    # 严格验证：禁止 .. 和反斜杠
    if ".." in filename or filename.startswith("/") or "\\" in filename:
        return jsonify({"error": "非法路径"}), 403

    # 清理 session_id（只允许字母数字和 -_）
    safe_session = re.sub(r'[^a-zA-Z0-9_-]', '', session_id)
    if not safe_session or safe_session != session_id:
        return jsonify({"error": "无效的会话ID"}), 400

    # 清理文件名（只允许字母数字、点、斜杠、-_）
    safe_filename = re.sub(r'[^a-zA-Z0-9_./\-]', '', filename)
    if not safe_filename:
        return jsonify({"error": "无效文件路径"}), 400

    filepath = os.path.join(WORKSPACE_BASE, safe_session, safe_filename)

    # 使用 os.path.commonpath 确保在同一根目录下（防止符号链接绕过）
    real_base = os.path.realpath(os.path.join(WORKSPACE_BASE, safe_session))
    real_file = os.path.realpath(filepath)

    try:
        if os.path.commonpath([real_file, real_base]) != real_base:
            return jsonify({"error": "路径越权"}), 403
    except ValueError:
        # Windows 上不同驱动器会抛出 ValueError
        return jsonify({"error": "路径越权"}), 403

    if not os.path.isfile(filepath):
        return jsonify({"error": "文件不存在"}), 404

    # HTML 文件直接返回（可在浏览器中打开运行）
    if filepath.endswith((".html", ".htm")):
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        return Response(content, mimetype="text/html")

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    return jsonify({"success": True, "content": content, "file": filepath})


@app.route("/api/project/workspace/<session_id>", methods=["GET"])
def project_workspace_list(session_id):
    """列出工作区文件（递归列出子目录）"""
    safe_session = "".join(c for c in session_id if c.isalnum() or c in "-_")
    dir_path = os.path.join(WORKSPACE_BASE, safe_session)

    if not os.path.isdir(dir_path):
        return jsonify({"success": True, "files": []})

    files = []
    for root, dirs, filenames in os.walk(dir_path):
        for fname in sorted(filenames):
            fp = os.path.join(root, fname)
            rel = os.path.relpath(fp, dir_path)
            # 统一使用正斜杠，方便前端拼接 URL
            rel_url = rel.replace("\\", "/")
            files.append({"name": rel_url, "size": os.path.getsize(fp)})

    return jsonify({"success": True, "session_id": session_id, "files": files})


@app.route("/api/history")
def history():
    sessions = history_manager.list_sessions()
    return jsonify(sessions)


# ──────────────────────────────────────────────
#  编排引擎 API (Orchestrator Engine)
# ──────────────────────────────────────────────

from agents.orchestrator.engine import OrchestratorEngine
from agents.orchestrator.models import NegotiationConfig

_orchestrator = OrchestratorEngine.get_instance()
_orchestrator_initialized = threading.Event()


def _init_orchestrator():
    if _orchestrator_initialized.is_set():
        return
    try:
        loop = asyncio.new_event_loop()
        loop.run_until_complete(_orchestrator.initialize())
        loop.close()
        _orchestrator_initialized.set()
        logger.info("OrchestratorEngine initialized successfully")
    except Exception as e:
        logger.error(f"OrchestratorEngine init failed: {e}")


def _run_orchestrator_async(coro, timeout=300):
    loop = _get_loop()
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result(timeout=timeout)


@app.route("/api/agents")
def list_agents():
    return jsonify({"agents": _orchestrator.get_agents_info()})


@app.route("/api/agents/health")
def agents_health():
    try:
        result = _run_orchestrator_async(_orchestrator.health_check(), timeout=15)
        return jsonify({"health": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/agents/toggle", methods=["POST"])
def toggle_agent():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400
    agent_id = data.get("agent_id", "")
    enabled = data.get("enabled", True)
    if agent_id not in VALID_AGENTS:
        return jsonify({"error": f"unknown agent: {agent_id}"}), 400
    _agent_enabled[agent_id] = enabled

    registry = _orchestrator.get_registry()
    info = registry.get(agent_id)
    if info:
        info.status = "available" if enabled else "disabled"

    agent_name = AGENT_DISPLAY_NAMES.get(agent_id, agent_id)
    logger.info(f"Agent {agent_name} {'enabled' if enabled else 'disabled'}")
    return jsonify({"success": True, "agent_id": agent_id, "enabled": enabled, "agents": _agent_enabled})


@app.route("/api/agents/status")
def agents_status():
    return jsonify({"agents": _agent_enabled})


@app.route("/api/orchestrate", methods=["POST"])
def orchestrate():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400

    message = data.get("message", "")
    session_id = data.get("session_id", "default")
    req_id = data.get("req_id", "")
    preferred_agent = data.get("preferred_agent")
    mode = data.get("mode", "auto")

    if not message.strip():
        return jsonify({"error": "empty message"}), 400
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": f"message too long (max {MAX_MESSAGE_LENGTH} chars)"}), 400

    _register_abort(req_id)

    if not _orchestrator_initialized.is_set():
        _init_orchestrator()

    def generate():
        progress_q = _queue_mod.Queue()
        done_flag = threading.Event()
        error_holder = [None]

        def on_progress(event: dict):
            progress_q.put(event)

        async def run():
            return await _orchestrator.orchestrate(
                user_message=message,
                session_id=session_id,
                preferred_agent=preferred_agent,
                mode=mode,
                on_progress=on_progress,
            )

        def run_in_thread():
            try:
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(run())
                progress_q.put({"phase": "_final_result", "result": result})
                loop.close()
            except Exception as e:
                error_holder[0] = str(e)
            finally:
                done_flag.set()

        t = threading.Thread(target=run_in_thread, daemon=True)
        t.start()

        agent_display_names = AGENT_DISPLAY_NAMES

        while not done_flag.is_set() or not progress_q.empty():
            if _is_aborted(req_id):
                _remove_abort(req_id)
                yield json.dumps({"phase": "aborted"}, ensure_ascii=False) + "\n"
                return

            try:
                item = progress_q.get(timeout=3.0)
                phase = item.get("phase", "")

                if phase == "_final_result":
                    wf_result = item.get("result")
                    if wf_result:
                        summary_parts = []
                        for r in wf_result.results:
                            if r.success and r.content:
                                summary_parts.append(r.content)
                        yield json.dumps({
                            "phase": "completed",
                            "success": wf_result.success,
                            "summary": wf_result.summary,
                            "results": [
                                {
                                    "agent": r.agent_id,
                                    "agent_name": agent_display_names.get(r.agent_id, r.agent_id),
                                    "success": r.success,
                                    "content": r.content if r.success else None,
                                    "error": r.error if not r.success else None,
                                }
                                for r in wf_result.results
                            ],
                        }, ensure_ascii=False) + "\n"
                    continue

                yield json.dumps(item, ensure_ascii=False) + "\n"
            except _queue_mod.Empty:
                yield json.dumps({"phase": "heartbeat", "time": time.time()}, ensure_ascii=False) + "\n"

        if error_holder[0]:
            yield json.dumps({"phase": "error", "message": error_holder[0]}, ensure_ascii=False) + "\n"

        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/negotiate", methods=["POST"])
def negotiate():
    data = request.json
    if not data:
        return jsonify({"error": "invalid request"}), 400

    topic = data.get("topic", "")
    participants = data.get("participants", [])
    max_rounds = min(data.get("max_rounds", 5), 20)
    req_id = data.get("req_id", "")

    if not topic.strip():
        return jsonify({"error": "empty topic"}), 400

    _register_abort(req_id)

    if not _orchestrator_initialized.is_set():
        _init_orchestrator()

    def generate():
        progress_q = _queue_mod.Queue()
        done_flag = threading.Event()

        def on_progress(event: dict):
            progress_q.put(event)

        async def run():
            return await _orchestrator.negotiate(
                topic=topic,
                participants=participants if participants else None,
                max_rounds=max_rounds,
                on_progress=on_progress,
            )

        negotiation_result_holder = [None]

        def run_in_thread():
            try:
                loop = asyncio.new_event_loop()
                result = loop.run_until_complete(run())
                negotiation_result_holder[0] = result
                progress_q.put({"phase": "_negotiation_done", "result": result})
                loop.close()
            except Exception as e:
                progress_q.put({"phase": "error", "message": str(e)})
            finally:
                done_flag.set()

        t = threading.Thread(target=run_in_thread, daemon=True)
        t.start()

        while not done_flag.is_set() or not progress_q.empty():
            if _is_aborted(req_id):
                _remove_abort(req_id)
                yield json.dumps({"phase": "aborted"}, ensure_ascii=False) + "\n"
                return

            try:
                item = progress_q.get(timeout=3.0)
                phase = item.get("phase", "")

                if phase == "_negotiation_done":
                    nr = item.get("result")
                    yield json.dumps({
                        "phase": "completed",
                        "session_id": nr.session_id,
                        "consensus_reached": nr.consensus_reached,
                        "rounds": nr.rounds,
                        "summary": nr.summary,
                    }, ensure_ascii=False) + "\n"
                    continue

                yield json.dumps(item, ensure_ascii=False) + "\n"
            except _queue_mod.Empty:
                yield json.dumps({"phase": "heartbeat", "time": time.time()}, ensure_ascii=False) + "\n"

        _remove_abort(req_id)

    return Response(generate(), mimetype="text/event-stream")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
    web_port = config.WEB_UI_PORT
    logger.info("=" * 50)
    logger.info("  A2A Multi-Agent System (Flask + Orchestrator Engine)")
    logger.info(f"  http://127.0.0.1:{web_port}")
    logger.info("=" * 50)
    _get_loop()
    _init_orchestrator()
    app.run(host="0.0.0.0", port=web_port, debug=False)
