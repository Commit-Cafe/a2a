# A2A Multi-Agent System - Code Review Report

**审查日期**: 2026-04-27  
**审查范围**: `a2a-agents/` 目录  
**项目版本**: v0.2.3

---

## 📋 执行摘要

本项目是一个基于 A2A 协议的多 Agent 协作系统，整体架构清晰，代码质量较好。经过多轮迭代优化，已修复大量问题。但仍存在一些需要关注的安全、性能和代码质量问题。

**总体评分**: 7.5/10

---

## 🔴 严重问题 (Critical Issues)

### 1. **会话管理存在竞态条件风险**
**位置**: `agents/session_manager.py:39-59`

**问题描述**:
```python
def get_history(self, session_id):
    with self._lock:
        now = time.time()
        expired = [sid for sid, ts in self._timestamps.items() if now - ts > SESSION_TIMEOUT]
        for sid in expired:
            self._store.pop(sid, None)
            self._timestamps.pop(sid, None)
        self._timestamps[session_id] = now
        return self._store.setdefault(session_id, [])
```

`get_history()` 和 `add_history()` 都在锁内执行清理逻辑，导致重复代码。更严重的是，`get_history()` 返回的是可变列表的直接引用，调用者可能在锁外修改它，导致线程不安全。

**建议修复**:
```python
def get_history(self, session_id):
    with self._lock:
        self._cleanup()  # 提取为独立方法
        self._timestamps[session_id] = time.time()
        return list(self._store.setdefault(session_id, []))  # 返回副本

def _cleanup(self):
    # 必须在锁内调用
    now = time.time()
    expired = [sid for sid, ts in self._timestamps.items() if now - ts > SESSION_TIMEOUT]
    for sid in expired:
        self._store.pop(sid, None)
        self._timestamps.pop(sid, None)
```

---

### 2. **代码执行沙箱存在绕过风险**
**位置**: `agents/tools.py:324-342`

**问题描述**:
```python
_FORBIDDEN_NAMES = {
    "import", "__import__", "exec", "eval", "compile", "open",
    # ...
}

def _validate_code_safety(code: str) -> str | None:
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return "不允许使用 import 导入模块"
        # ...
```

**安全漏洞**:
1. 可以通过 `getattr(__builtins__, 'eval')` 绕过检查
2. 可以通过 `[x for x in ().__class__.__bases__[0].__subclasses__() if x.__name__ == 'Popen'][0]` 访问危险类
3. `_SAFE_BUILTINS` 中包含 `type`、`isinstance`，可用于反射攻击

**建议修复**:
```python
# 使用 RestrictedPython 库，或者：
_SAFE_BUILTINS = {
    "abs": abs, "min": min, "max": max, "sum": sum, "len": len,
    "range": range, "round": round, "sorted": sorted,
    "int": int, "float": float, "str": str, "bool": bool,
    "list": list, "dict": dict, "set": set, "tuple": tuple,
    "print": print,  # 自定义的安全版本
    "math": math, "random": random, "json": json,
}
# 移除 type, isinstance, getattr, hash 等危险函数

# 添加更严格的检查
def _validate_code_safety(code: str) -> str | None:
    # ... 现有检查 ...
    
    # 检查危险的属性访问
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            if node.attr in ('__class__', '__bases__', '__subclasses__', '__globals__', '__code__'):
                return f"不允许访问: {node.attr}"
```

---

### 3. **SSRF 防护不完整**
**位置**: `agents/tools.py:70-94`

**问题描述**:
```python
BLOCKED_HOSTS = {
    "localhost", "127.0.0.1", "0.0.0.0",
    "169.254.169.254",  # AWS metadata
    "metadata.google.internal",
}
```

**缺失的防护**:
1. 未检查 IPv6 回环地址 (`::1`, `::ffff:127.0.0.1`)
2. 未检查 `127.0.0.0/8` 整个段
3. 未检查 DNS 重绑定攻击（域名先解析到公网 IP，再解析到内网 IP）
4. 未检查 `0.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`
5. 未检查 `169.254.0.0/16` (链路本地地址)

**建议修复**:
```python
import ipaddress

BLOCKED_HOSTS = {
    "localhost", "127.0.0.1", "0.0.0.0", "::1",
    "169.254.169.254", "metadata.google.internal",
    "metadata", "metadata.azure.com",
}

BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),  # IPv6 私有地址
]

async def web_fetch(url: str) -> str:
    # ... 现有检查 ...
    
    try:
        addr_info = socket.getaddrinfo(hostname, None)
        for family, _, _, _, sockaddr in addr_info:
            ip = ipaddress.ip_address(sockaddr[0])
            
            # 检查是否在黑名单网络中
            for network in BLOCKED_NETWORKS:
                if ip in network:
                    return "禁止访问内网或私有地址"
            
            if ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local:
                return "禁止访问内网或私有地址"
    except Exception:
        pass
```

---

## 🟡 重要问题 (Major Issues)

### 4. **全局共享 HTTP 客户端未正确管理生命周期**
**位置**: `agents/glm_agent/agent_executor.py:29`, `agents/claude_agent/agent_executor.py:31`

**问题描述**:
```python
_shared_client = httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=15.0))
```

创建了全局 `AsyncClient` 但从未关闭，可能导致资源泄漏。虽然使用连接池是好的，但应该在应用关闭时清理。

**建议修复**:
```python
# 在 app.py 中添加生命周期管理
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    # 启动时
    yield
    # 关闭时
    await claude_agent.close()
    await glm_agent.close()

app = Flask(__name__)
# 或者在 Flask 中使用 teardown_appcontext

# 在 agent_executor.py 中添加
class ClaudeAgent:
    async def close(self):
        await _shared_client.aclose()
```

---

### 5. **事件循环管理混乱**
**位置**: `app.py:56-72`

**问题描述**:
```python
def _get_loop():
    global _loop, _loop_thread
    if _loop is None or _loop.is_closed():
        _loop = asyncio.new_event_loop()
        _loop_thread = threading.Thread(target=_loop.run_forever, daemon=True)
        _loop_thread.start()
    return _loop

def _run_async(coro):
    loop = _get_loop()
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result(timeout=300)
```

在 Flask 同步环境中创建独立事件循环是合理的，但存在问题：
1. 300 秒超时过长，可能导致请求挂起
2. 没有异常处理，`future.result()` 可能抛出未捕获异常
3. 事件循环从不停止，daemon 线程可能导致资源未清理

**建议修复**:
```python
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

# 添加优雅关闭
import atexit

def _shutdown_loop():
    global _loop
    if _loop and not _loop.is_closed():
        _loop.call_soon_threadsafe(_loop.stop)
        if _loop_thread:
            _loop_thread.join(timeout=5)
        _loop.close()

atexit.register(_shutdown_loop)
```

---

### 6. **协作讨论相似度检测算法过于简单**
**位置**: `app.py:113-122`

**问题描述**:
```python
def _is_similar(text1, text2, threshold=0.8):
    if not text1 or not text2:
        return False
    min_len = min(len(text1), len(text2))
    max_len = max(len(text1), len(text2))
    if min_len == 0:
        return False
    match_count = sum(1 for a, b in zip(text1, text2) if a == b)
    ratio = match_count / max_len
    return ratio > threshold
```

这个算法只比较字符级别的前缀匹配，无法检测语义相似性。例如：
- "我认为 A 更好" 和 "A 确实更优秀" 语义相似但字符不同
- "AAAAAAA" 和 "AAAAAAB" 会被判定为高度相似

**建议修复**:
```python
from difflib import SequenceMatcher

def _is_similar(text1, text2, threshold=0.8):
    if not text1 or not text2:
        return False
    
    # 使用 SequenceMatcher 计算相似度
    ratio = SequenceMatcher(None, text1, text2).ratio()
    return ratio > threshold

# 或者使用更高级的方法（需要额外依赖）:
# from sentence_transformers import SentenceTransformer, util
# model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
# embeddings = model.encode([text1, text2])
# similarity = util.cos_sim(embeddings[0], embeddings[1]).item()
```

---

### 7. **工具调用轮次限制可能导致任务未完成**
**位置**: `agents/glm_agent/agent_executor.py:78-117`, `agents/claude_agent/agent_executor.py:199-232`

**问题描述**:
```python
max_rounds = 5
for round_idx in range(max_rounds):
    # ... 工具调用逻辑 ...
    
return result if isinstance(result, str) else "Tool call limit reached."
```

硬编码 5 轮限制可能导致复杂任务无法完成。而且错误消息 "Tool call limit reached" 对用户不友好。

**建议修复**:
```python
MAX_TOOL_ROUNDS = int(os.getenv("MAX_TOOL_ROUNDS", "10"))

for round_idx in range(MAX_TOOL_ROUNDS):
    # ...
    
    if round_idx == MAX_TOOL_ROUNDS - 1:
        logger.warning(f"达到最大工具调用轮次 ({MAX_TOOL_ROUNDS})，任务可能未完成")
        return result + f"\n\n[注意: 已达到最大工具调用轮次 ({MAX_TOOL_ROUNDS})，部分任务可能未完成]"
```

---

## 🟢 次要问题 (Minor Issues)

### 8. **日志记录不一致**
**位置**: 多处

虽然已经从 `print` 迁移到 `logging`，但日志级别使用不一致：
- `app.py:38-40` 使用 `logger.warning` 记录配置缺失
- `agents/tools.py` 中没有日志记录
- 错误处理中混用 `logger.error` 和 `traceback.print_exc()`

**建议**:
```python
# 统一日志格式和级别
# 配置缺失 -> WARNING
# API 错误 -> ERROR
# 工具调用 -> DEBUG
# 用户操作 -> INFO

# 在 tools.py 中添加日志
logger = logging.getLogger("a2a-tools")

async def get_weather(city: str) -> str:
    logger.info(f"查询天气: {city}")
    try:
        # ...
    except Exception as e:
        logger.error(f"天气查询失败: {city}, 错误: {e}")
        return f"天气查询失败: {type(e).__name__}"
```

---

### 9. **硬编码的魔法数字**
**位置**: 多处

代码中存在大量硬编码数字：
- `tools.py:104`: `15000` (内容截断长度)
- `tools.py:113`: `12000` (返回长度)
- `tools.py:345`: `2000` (代码最大长度)
- `tools.py:359`: `100` (输出行数限制)
- `app.py:29-31`: `10000`, `5000` (消息长度限制)

**建议**:
```python
# 在文件顶部定义常量
MAX_FETCH_CONTENT_LENGTH = 15000
MAX_FETCH_RETURN_LENGTH = 12000
MAX_CODE_LENGTH = 2000
MAX_CODE_OUTPUT_LINES = 100
CODE_EXECUTION_TIMEOUT = 5.0

MAX_MESSAGE_LENGTH = 10000
MAX_TASK_LENGTH = 5000
```

---

### 10. **错误消息国际化不完整**
**位置**: 多处

错误消息混合使用中英文，不利于国际化：
- `agents/claude_agent/agent_executor.py:308`: `"Claude API 错误 (HTTP {r.status_code})"`
- `agents/tools.py:72`: `"URL无效"`

**建议**: 统一使用中文或英文，或者实现 i18n 机制。

---

### 11. **缺少输入验证**
**位置**: `agents/tools.py:202-244`

`get_github_trending()` 函数对 `language` 参数只检查长度，未验证是否为有效的编程语言名称。

**建议**:
```python
VALID_LANGUAGES = {
    "python", "javascript", "typescript", "java", "go", "rust",
    "c", "cpp", "csharp", "php", "ruby", "swift", "kotlin", # ...
}

async def get_github_trending(since: str = "daily", language: str = "") -> str:
    if since not in ("daily", "weekly", "monthly"):
        since = "daily"
    if language:
        if len(language) > 50:
            return "语言参数过长"
        # 可选：验证是否为已知语言
        # if language.lower() not in VALID_LANGUAGES:
        #     return f"不支持的语言: {language}"
```

---

### 12. **TODO 存储未持久化**
**位置**: `agents/tools.py:18-54`

`_todo_store` 是内存字典，重启后丢失。对于任务规划功能，应该考虑持久化。

**建议**:
```python
import json
from pathlib import Path

TODO_STORAGE_DIR = Path("data/todos")
TODO_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

def _save_todos(session_id: str, todos: list):
    file_path = TODO_STORAGE_DIR / f"{session_id}.json"
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(todos, f, ensure_ascii=False, indent=2)

def _load_todos(session_id: str) -> list:
    file_path = TODO_STORAGE_DIR / f"{session_id}.json"
    if file_path.exists():
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []
```

---

## 🔵 代码质量建议 (Code Quality)

### 13. **类型注解不完整**

许多函数缺少类型注解，降低了代码可维护性：

```python
# 当前
async def web_fetch(url: str) -> str:
    # ...

# 建议
from typing import Optional

async def web_fetch(url: str, timeout: float = 15.0) -> str:
    # ...

def _is_similar(text1: str, text2: str, threshold: float = 0.8) -> bool:
    # ...
```

---

### 14. **异常处理过于宽泛**

多处使用 `except Exception` 捕获所有异常：

```python
# agents/tools.py:118
except Exception as e:
    return f"抓取失败: {type(e).__name__}"
```

**建议**: 分别处理不同类型的异常，提供更精确的错误信息。

---

### 15. **重复代码**

`ClaudeAgent` 和 `GLMAgent` 有大量相似代码（会话管理、工具调用、流式处理）。

**建议**: 提取公共基类 `BaseAgent`，减少重复。

```python
class BaseAgent:
    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
    
    async def invoke(self, user_message: str, session_id: str = "default", on_chunk=None) -> str:
        raise NotImplementedError
    
    async def _handle_tool_calls(self, tool_calls):
        # 公共工具调用逻辑
        pass

class ClaudeAgent(BaseAgent):
    # Claude 特定实现
    pass

class GLMAgent(BaseAgent):
    # GLM 特定实现
    pass
```

---

### 16. **缺少单元测试**

项目中没有发现测试文件。建议添加：
- `tests/test_tools.py` - 测试工具函数
- `tests/test_session_manager.py` - 测试会话管理
- `tests/test_agents.py` - 测试 Agent 逻辑
- `tests/test_api.py` - 测试 Flask API

---

## 🎯 性能优化建议

### 17. **协作讨论可以并行化**

当前协作讨论是串行的，可以考虑让两个 Agent 并行思考（在非依赖轮次）。

### 18. **缓存 Agent Card**

`agent_caller.py:145` 每次调用都获取 Agent Card，可以缓存。

```python
class AgentCaller:
    def __init__(self, ...):
        # ...
        self._card_cache = None
    
    async def _get_card(self):
        if self._card_cache is None:
            resolver = A2ACardResolver(...)
            self._card_cache = await resolver.get_agent_card()
        return self._card_cache
```

---

## 📊 架构建议

### 19. **考虑引入消息队列**

当前所有请求都是同步处理，高并发时可能阻塞。建议引入 Celery 或 RQ 处理长时间任务。

### 20. **添加速率限制**

API 端点缺少速率限制，容易被滥用。建议使用 `flask-limiter`：

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

@app.route("/api/chat", methods=["POST"])
@limiter.limit("10 per minute")
def chat():
    # ...
```

---

## ✅ 优点总结

1. **架构清晰**: 模块划分合理，职责明确
2. **已修复大量问题**: v0.2.3 版本修复了会话管理、日志、SSRF 等问题
3. **文档完善**: README 和技术文档详细
4. **错误处理**: 大部分地方有适当的异常处理
5. **安全意识**: 已实现代码沙箱、SSRF 防护等安全措施

---

## 🚀 优先修复建议

**P0 (立即修复)**:
1. 修复会话管理竞态条件 (#1)
2. 加强代码执行沙箱 (#2)
3. 完善 SSRF 防护 (#3)

**P1 (本周修复)**:
4. 修复 HTTP 客户端生命周期管理 (#4)
5. 改进事件循环管理 (#5)
6. 优化相似度检测算法 (#6)

**P2 (下个迭代)**:
7. 统一日志记录 (#8)
8. 消除硬编码数字 (#9)
9. 添加单元测试 (#16)
10. 添加速率限制 (#20)

---

## 📝 总结

项目整体质量良好，已经过多轮优化。主要问题集中在安全加固、并发安全和代码质量方面。建议优先修复 P0 级别的安全问题，然后逐步改进代码质量和性能。

**最终评分**: 7.5/10
- 架构设计: 8/10
- 代码质量: 7/10
- 安全性: 6/10 (存在沙箱绕过和 SSRF 风险)
- 性能: 7/10
- 可维护性: 8/10
- 文档: 9/10
