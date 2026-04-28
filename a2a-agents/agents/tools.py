import ast
import asyncio
import ipaddress
import json
import operator
import math
import random
import re
import os
import shlex
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import httpx


# ──────────────────────────────────────────────
#  配置常量
# ──────────────────────────────────────────────

# Web Fetch 配置
MAX_FETCH_CONTENT_LENGTH = 15000
MAX_FETCH_RETURN_LENGTH = 12000

# Code Execution 配置
MAX_CODE_LENGTH = 2000
MAX_CODE_OUTPUT_LINES = 100
CODE_EXECUTION_TIMEOUT = 5.0

# File Operations 配置
MAX_FILE_SIZE = 1024 * 1024  # 1MB
MAX_FILE_READ_SIZE = 500 * 1024  # 500KB
COMMAND_TIMEOUT = 30.0

# 工作目录白名单（可通过环境变量配置）
ALLOWED_WORKSPACES = [
    os.path.abspath(os.getenv("WORKSPACE_DIR", "./workspace")),
    os.path.abspath(os.getenv("PROJECTS_DIR", "./projects")),
]

# 命令白名单
ALLOWED_COMMANDS = {
    "git": ["status", "log", "diff", "add", "commit", "push", "pull", "branch", "checkout", "clone", "init"],
    "npm": ["install", "run", "test", "build", "start", "list"],
    "python": ["-m", "-c", "--version"],
    "pip": ["install", "list", "show", "freeze"],
    "node": ["--version"],
    "ls": [],
    "pwd": [],
    "cat": [],
    "echo": [],
}


# ──────────────────────────────────────────────
#  Todo Store (P1: 任务规划)
# ──────────────────────────────────────────────

_todo_store = {}
_todo_store_lock = threading.Lock()
_MAX_TODO_SESSIONS = 100

def _get_todos(session_id: str) -> list:
    with _todo_store_lock:
        if session_id not in _todo_store:
            # 容量限制
            if len(_todo_store) >= _MAX_TODO_SESSIONS:
                oldest_key = next(iter(_todo_store))
                del _todo_store[oldest_key]
            _todo_store[session_id] = []
        return _todo_store[session_id]


async def todo_write(todos: str) -> str:
    if not todos:
        return "No todos provided."
    try:
        parsed = json.loads(todos) if isinstance(todos, str) else todos
    except json.JSONDecodeError:
        lines = [l.strip() for l in todos.split("\n") if l.strip()]
        parsed = [{"id": str(i+1), "content": l, "status": "pending", "priority": "medium"} for i, l in enumerate(lines)]

    if not isinstance(parsed, list):
        return "Invalid format: expected a list."

    with _todo_store_lock:
        _todo_store["default"] = parsed
    summary_lines = []
    for t in parsed:
        status_icon = {"completed": "✅", "in_progress": "🔄", "pending": "⬜"}.get(t.get("status", "pending"), "⬜")
        summary_lines.append(f"{status_icon} [{t.get('id', '?')}] {t.get('content', '')} ({t.get('status', 'pending')})")
    return "Todo list updated:\n" + "\n".join(summary_lines)


async def todo_read(session_id: str = "default") -> str:
    todos = _get_todos(session_id)
    if not todos:
        return "Todo list is empty."
    lines = []
    for t in todos:
        status_icon = {"completed": "✅", "in_progress": "🔄", "pending": "⬜"}.get(t.get("status", "pending"), "⬜")
        lines.append(f"{status_icon} [{t.get('id', '?')}] {t.get('content', '')} ({t.get('status', 'pending')})")
    return "Current todo list:\n" + "\n".join(lines)


# ──────────────────────────────────────────────
#  P2: web_fetch - 网页抓取
# ──────────────────────────────────────────────

BLOCKED_HOSTS = {
    "localhost", "127.0.0.1", "0.0.0.0", "::1",
    "169.254.169.254",
    "metadata.google.internal", "metadata", "metadata.azure.com",
}

BLOCKED_SUFFIXES = (".local", ".internal", ".intranet")

BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
]


def _is_safe_url(url: str) -> bool:
    """检查 URL 是否安全（防止 SSRF 攻击）"""
    try:
        from urllib.parse import urlparse
        import socket

        parsed = urlparse(url)
        hostname = parsed.hostname

        if not hostname:
            return False

        # 检查黑名单主机名
        if hostname.lower() in BLOCKED_HOSTS:
            return False

        # 检查内网域名后缀
        if any(hostname.lower().endswith(s) for s in BLOCKED_SUFFIXES):
            return False

        # 解析 IP 地址
        try:
            addr_info = socket.getaddrinfo(hostname, None)
            for family, _, _, _, sockaddr in addr_info:
                try:
                    ip = ipaddress.ip_address(sockaddr[0])

                    # 检查是否在黑名单网络中
                    for network in BLOCKED_NETWORKS:
                        if ip in network:
                            return False

                    # 检查特殊 IP 类型
                    if ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local:
                        return False
                except ValueError:
                    pass
        except (socket.gaierror, ValueError):
            return False

        return True
    except Exception:
        return False


async def web_fetch(url: str) -> str:
    """抓取网页内容（带 SSRF 防护，禁用自动重定向，防止 DNS rebinding）"""
    if not url or len(url) > 500:
        return "URL无效"
    if not re.match(r'^https?://', url):
        return "URL必须以 http:// 或 https:// 开头"

    # 验证初始 URL
    if not _is_safe_url(url):
        return "禁止访问该地址"

    try:
        # 创建自定义传输，在连接时再次验证 DNS（防止 DNS rebinding）
        import socket
        from urllib.parse import urlparse

        class SafeTransport(httpx.AsyncHTTPTransport):
            async def handle_async_request(self, request):
                # 在实际连接前再次验证 DNS
                parsed = urlparse(str(request.url))
                hostname = parsed.hostname

                if hostname:
                    try:
                        addr_info = socket.getaddrinfo(hostname, None)
                        for family, _, _, _, sockaddr in addr_info:
                            try:
                                ip = ipaddress.ip_address(sockaddr[0])
                                # 检查是否解析到内网 IP（DNS rebinding 攻击）
                                if ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local:
                                    raise ValueError(f"DNS rebinding detected: {hostname} -> {sockaddr[0]}")

                                for network in BLOCKED_NETWORKS:
                                    if ip in network:
                                        raise ValueError(f"DNS rebinding to blocked network: {hostname} -> {sockaddr[0]}")
                            except ValueError as e:
                                if "DNS rebinding" in str(e):
                                    raise
                    except socket.gaierror:
                        pass

                return await super().handle_async_request(request)

        # 使用自定义传输
        transport = SafeTransport()

        # 禁用自动重定向，手动处理每次跳转
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False, transport=transport) as client:
            current_url = url
            redirect_count = 0
            max_redirects = 5

            while redirect_count < max_redirects:
                r = await client.get(current_url, headers={"User-Agent": "A2A-Agent/1.0"})

                # 检查是否是重定向
                if r.status_code in (301, 302, 303, 307, 308):
                    redirect_url = r.headers.get("Location")
                    if not redirect_url:
                        return "重定向响应缺少 Location 头"

                    # 处理相对 URL
                    from urllib.parse import urljoin
                    redirect_url = urljoin(current_url, redirect_url)

                    # 验证重定向目标
                    if not _is_safe_url(redirect_url):
                        return f"重定向到不安全的地址: {redirect_url}"

                    current_url = redirect_url
                    redirect_count += 1
                    continue

                # 非重定向响应
                if r.status_code != 200:
                    return f"请求失败: HTTP {r.status_code}"

                content_type = r.headers.get("content-type", "")
                text = r.text

                if len(text) > MAX_FETCH_CONTENT_LENGTH:
                    text = text[:MAX_FETCH_CONTENT_LENGTH] + "\n\n... [内容已截断]"

                if "html" in content_type:
                    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL | re.IGNORECASE)
                    text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
                    text = re.sub(r'<[^>]+>', ' ', text)
                    text = re.sub(r'\s+', ' ', text).strip()

                return text[:MAX_FETCH_RETURN_LENGTH]

            return f"重定向次数过多（超过 {max_redirects} 次）"

    except httpx.TimeoutException:
        return f"请求超时: {url}"
    except httpx.RequestError as e:
        return f"网络错误: {type(e).__name__}"
    except Exception as e:
        return f"抓取失败: {type(e).__name__}"


# ──────────────────────────────────────────────
#  原有工具: get_weather
# ──────────────────────────────────────────────

async def get_weather(city: str) -> str:
    if not city or len(city) > 100:
        return "城市名称无效"
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            r = await client.get(
                f"https://wttr.in/{city}?format=j1",
                headers={"Accept-Language": "zh-CN"},
            )
            r.raise_for_status()
            try:
                data = r.json()
            except json.JSONDecodeError:
                return f"天气数据格式错误（{city}）"

            if not isinstance(data, dict):
                return "天气数据格式错误"

            current = data.get("current_condition")
            if not current or not isinstance(current, list) or len(current) == 0:
                return f"无法获取 {city} 的天气数据"

            cur = current[0]
            areas = data.get("nearest_area")
            area = areas[0] if areas and isinstance(areas, list) and len(areas) > 0 else {}

            def _nested(d, *keys, default=""):
                for k in keys:
                    if not isinstance(d, dict):
                        return default
                    v = d.get(k)
                    if v is None:
                        return default
                    if isinstance(v, list) and len(v) > 0 and isinstance(v[0], dict):
                        d = v[0]
                    else:
                        d = v
                return d if isinstance(d, str) else default

            location = _nested(area, "areaName", "value", default=city)
            country = _nested(area, "country", "value", default="")
            temp = cur.get("temp_C", "?")
            feels = cur.get("FeelsLikeC", "?")
            humidity = cur.get("humidity", "?")
            lang_zh = cur.get("lang_zh")
            if lang_zh and isinstance(lang_zh, list) and len(lang_zh) > 0:
                desc = lang_zh[0].get("value", "")
            else:
                wd = cur.get("weatherDesc")
                desc = wd[0].get("value", "") if wd and isinstance(wd, list) and len(wd) > 0 else "未知"
            wind = cur.get("windspeedKmph", "?")
            wind_dir = cur.get("winddir16Point", "")
            visibility = cur.get("visibility", "?")

            return (
                f"📍 {location}, {country}\n"
                f"🌤 {desc}\n"
                f"🌡 温度: {temp}°C (体感 {feels}°C)\n"
                f"💧 湿度: {humidity}%\n"
                f"🌬 风速: {wind} km/h {wind_dir}\n"
                f"👁 能见度: {visibility} km"
            )
    except httpx.TimeoutException:
        return f"天气查询超时（{city}）"
    except httpx.HTTPStatusError as e:
        return f"天气服务错误: HTTP {e.response.status_code}"
    except httpx.RequestError:
        return f"网络连接失败，无法查询 {city} 天气"
    except Exception as e:
        return f"天气查询失败: {type(e).__name__}"


# ──────────────────────────────────────────────
#  原有工具: get_github_trending
# ──────────────────────────────────────────────

async def get_github_trending(since: str = "daily", language: str = "") -> str:
    if since not in ("daily", "weekly", "monthly"):
        since = "daily"
    if language and len(language) > 50:
        return "语言参数过长"
    try:
        url = f"https://api.github.com/search/repositories?q=stars:>100+pushed:>{_since_date(since)}&sort=stars&order=desc&per_page=10"
        if language:
            url += f"+language:{language}"
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(url, headers={
                "Accept": "application/vnd.github.v3+json",
                "User-Agent": "A2A-Agent",
            })
            if r.status_code == 403:
                return "GitHub API 请求频率限制，请稍后再试"
            if r.status_code != 200:
                return f"GitHub API 请求失败: HTTP {r.status_code}"
            try:
                data = r.json()
            except json.JSONDecodeError:
                return "GitHub 返回数据格式错误"

            repos = data.get("items", [])
            if not isinstance(repos, list) or not repos:
                return "未找到热门项目"
            lines = [f"🔥 GitHub 热门项目 ({since}):\n"]
            for i, repo in enumerate(repos[:10], 1):
                if not isinstance(repo, dict):
                    continue
                name = repo.get("full_name", "")
                desc = (repo.get("description") or "")[:80]
                stars = repo.get("stargazers_count", 0)
                lang_name = repo.get("language") or ""
                url_link = repo.get("html_url", "")
                lines.append(f"{i}. ⭐{stars:,} [{name}]({url_link}) ({lang_name})\n   {desc}")
            return "\n\n".join(lines)
    except httpx.TimeoutException:
        return "GitHub API 请求超时"
    except httpx.RequestError:
        return "网络连接失败，无法访问 GitHub"
    except Exception as e:
        return f"GitHub Trending 查询失败: {type(e).__name__}"


def _since_date(since: str) -> str:
    d = datetime.now() - timedelta(days={"weekly": 7, "monthly": 30}.get(since, 1))
    return d.strftime("%Y-%m-%d")


# ──────────────────────────────────────────────
#  原有工具: web_search
# ──────────────────────────────────────────────

async def web_search(query: str) -> str:
    if not query or len(query) > 200:
        return "搜索关键词无效"
    try:
        params = {"q": query, "format": "json", "no_html": 1, "skip_disambig": 1}
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get("https://api.duckduckgo.com/", params=params)
            if r.status_code != 200:
                return f"搜索失败: HTTP {r.status_code}"
            try:
                data = r.json()
            except json.JSONDecodeError:
                return "搜索返回数据格式错误"

            if not isinstance(data, dict):
                return f"未找到关于「{query}」的相关信息"

            results = []
            abstract = data.get("Abstract", "")
            if abstract:
                results.append(f"📖 摘要:\n{abstract}")
                src = data.get("AbstractSource", "")
                if src:
                    results.append(f"来源: {src}")

            related = data.get("RelatedTopics", [])
            if isinstance(related, list):
                items = []
                for item in related[:5]:
                    if isinstance(item, dict) and item.get("Text"):
                        items.append(f"• {item['Text'][:150]}")
                if items:
                    results.append("📌 相关信息:\n" + "\n".join(items))

            if not results:
                return f"未找到关于「{query}」的相关信息"
            return "\n\n".join(results)
    except httpx.TimeoutException:
        return "搜索请求超时"
    except httpx.RequestError:
        return "网络连接失败，无法搜索"
    except Exception as e:
        return f"搜索失败: {type(e).__name__}"


# ──────────────────────────────────────────────
#  原有工具: execute_code
# ──────────────────────────────────────────────

# 基础安全内置函数（不包含 print，print 在执行时动态注入）
_SAFE_BUILTINS = {
    "abs": abs, "min": min, "max": max, "sum": sum, "len": len,
    "range": range, "round": round, "sorted": sorted, "enumerate": enumerate,
    "zip": zip, "map": map, "filter": filter, "all": all, "any": any,
    "int": int, "float": float, "str": str, "bool": bool, "list": list,
    "dict": dict, "set": set, "tuple": tuple, "reversed": reversed,
    "repr": repr,
    "math": math, "random": random, "json": json,
}

_FORBIDDEN_NAMES = {
    "import", "__import__", "exec", "eval", "compile", "open",
    "globals", "locals", "vars", "dir", "getattr", "setattr", "delattr",
    "input", "breakpoint", "exit", "quit",
    "os", "sys", "subprocess", "socket", "shutil", "pathlib",
    "ctypes", "signal", "threading", "multiprocessing",
    "type", "isinstance", "hash", "hasattr",
}

_DANGEROUS_ATTRS = {
    "__class__", "__bases__", "__subclasses__", "__globals__",
    "__code__", "__dict__", "__mro__", "__init__", "__new__",
    "__builtins__", "__import__", "__loader__", "__spec__",
}


def _validate_code_safety(code: str) -> str | None:
    # 添加字符串拼接检测（防止绕过魔术方法检查）
    if "__" in code:
        return "不允许在代码中使用双下划线（魔术方法/属性）"

    # 禁止属性访问函数（可能绕过检查）
    if any(func in code for func in ["getattr", "setattr", "delattr", "hasattr"]):
        return "不允许使用属性访问函数（getattr/setattr/delattr/hasattr）"

    # 限制代码长度
    if len(code) > MAX_CODE_LENGTH:
        return f"代码过长（最大 {MAX_CODE_LENGTH} 字符）"

    # 禁止多行字符串（可能隐藏恶意代码）
    if '"""' in code or "'''" in code:
        return "不允许使用多行字符串"

    # 禁止字符串格式化可能导致的注入
    if any(pattern in code for pattern in ["{__", "f'{__", 'f"{__']):
        return "不允许在格式化字符串中访问魔术方法"

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"语法错误: {e}"

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return "不允许使用 import 导入模块"
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _FORBIDDEN_NAMES:
                return f"不允许调用: {node.func.id}"
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return f"不允许访问: {node.id}"
        if isinstance(node, ast.Attribute):
            if node.attr in _DANGEROUS_ATTRS:
                return f"不允许访问危险属性: {node.attr}"
            if node.attr.startswith("__"):
                return f"不允许访问: {node.attr}"

    return None


async def execute_code(code: str) -> str:
    """在安全沙箱中执行 Python 代码（线程安全，使用局部变量）"""
    if not code or len(code) > MAX_CODE_LENGTH:
        return f"代码为空或过长（最大 {MAX_CODE_LENGTH} 字符）"

    error = _validate_code_safety(code)
    if error:
        return f"⚠️ 安全检查未通过: {error}"

    try:
        # 使用局部变量避免竞态条件
        output_lines = []

        def _safe_print(*args, **kwargs):
            """线程安全的 print 函数（闭包捕获局部 output_lines）"""
            if len(output_lines) < MAX_CODE_OUTPUT_LINES:
                output_lines.append(" ".join(str(a) for a in args))

        local_vars = {}
        # 创建包含 print 的安全内置函数字典
        global_vars = {
            "__builtins__": {
                **_SAFE_BUILTINS,
                "print": _safe_print  # 使用局部闭包
            }
        }

        loop = asyncio.new_event_loop()
        try:
            await asyncio.wait_for(
                loop.run_in_executor(None, exec, code, global_vars, local_vars),
                timeout=CODE_EXECUTION_TIMEOUT
            )
        finally:
            loop.close()

        parts = []
        if output_lines:
            parts.append("输出:\n" + "\n".join(output_lines))

        # 限制变量输出数量，防止输出过多
        var_count = 0
        for k, v in local_vars.items():
            if not k.startswith("_") and var_count < 10:
                parts.append(f"{k} = {repr(v)[:200]}")  # 限制每个变量的输出长度
                var_count += 1

        if not parts:
            return "代码执行成功（无输出）"
        return "\n\n".join(parts)
    except asyncio.TimeoutError:
        return f"执行错误: 代码执行超时（最大 {CODE_EXECUTION_TIMEOUT} 秒）"
    except Exception as e:
        return f"执行错误: {type(e).__name__}: {e}"


# ──────────────────────────────────────────────
#  文件操作工具 (File Operations)
# ──────────────────────────────────────────────

def _validate_path(path: str) -> tuple[bool, str]:
    """验证路径是否在允许的工作空间内（防止路径遍历攻击）"""
    try:
        # 规范化路径，解析所有符号链接和相对路径
        abs_path = os.path.abspath(path)
        real_path = os.path.realpath(abs_path)

        # 检查是否在白名单工作空间内
        for workspace in ALLOWED_WORKSPACES:
            real_workspace = os.path.realpath(workspace)
            # 使用 os.path.commonpath 确保路径真正在工作空间内
            try:
                common = os.path.commonpath([real_path, real_workspace])
                if common == real_workspace:
                    return True, real_path
            except ValueError:
                # 不同驱动器（Windows）或路径格式不兼容
                continue

        return False, f"路径必须在允许的工作空间内: {', '.join(ALLOWED_WORKSPACES)}"
    except Exception as e:
        return False, f"路径验证失败: {type(e).__name__}: {e}"


async def read_file(path: str) -> str:
    """读取文件内容"""
    if not path or len(path) > 500:
        return "路径无效或过长"

    valid, result = _validate_path(path)
    if not valid:
        return f"⚠️ 安全检查未通过: {result}"

    abs_path = result

    try:
        if not os.path.exists(abs_path):
            return f"文件不存在: {path}"

        if not os.path.isfile(abs_path):
            return f"不是文件: {path}"

        file_size = os.path.getsize(abs_path)
        if file_size > MAX_FILE_READ_SIZE:
            return f"文件过大（{file_size} 字节），最大支持 {MAX_FILE_READ_SIZE} 字节"

        with open(abs_path, "r", encoding="utf-8") as f:
            content = f.read()

        return f"📄 文件: {path}\n📏 大小: {file_size} 字节\n\n{content}"
    except UnicodeDecodeError:
        return f"文件编码错误，无法读取为文本: {path}"
    except PermissionError:
        return f"权限不足，无法读取文件: {path}"
    except Exception as e:
        return f"读取文件失败: {type(e).__name__}: {e}"


async def write_file(path: str, content: str) -> str:
    """写入文件内容"""
    if not path or len(path) > 500:
        return "路径无效或过长"

    if not content:
        return "内容不能为空"

    if len(content) > MAX_FILE_SIZE:
        return f"内容过大（{len(content)} 字节），最大支持 {MAX_FILE_SIZE} 字节"

    valid, result = _validate_path(path)
    if not valid:
        return f"⚠️ 安全检查未通过: {result}"

    abs_path = result

    try:
        # 确保父目录存在
        parent_dir = os.path.dirname(abs_path)
        os.makedirs(parent_dir, exist_ok=True)

        with open(abs_path, "w", encoding="utf-8") as f:
            f.write(content)

        file_size = os.path.getsize(abs_path)
        return f"✅ 文件已写入: {path}\n📏 大小: {file_size} 字节"
    except PermissionError:
        return f"权限不足，无法写入文件: {path}"
    except Exception as e:
        return f"写入文件失败: {type(e).__name__}: {e}"


async def list_directory(path: str = ".") -> str:
    """列出目录内容"""
    if len(path) > 500:
        return "路径过长"

    valid, result = _validate_path(path)
    if not valid:
        return f"⚠️ 安全检查未通过: {result}"

    abs_path = result

    try:
        if not os.path.exists(abs_path):
            return f"目录不存在: {path}"

        if not os.path.isdir(abs_path):
            return f"不是目录: {path}"

        entries = []
        for entry in sorted(os.listdir(abs_path)):
            entry_path = os.path.join(abs_path, entry)
            if os.path.isdir(entry_path):
                entries.append(f"📁 {entry}/")
            else:
                size = os.path.getsize(entry_path)
                entries.append(f"📄 {entry} ({size} 字节)")

        if not entries:
            return f"📂 目录为空: {path}"

        return f"📂 目录: {path}\n\n" + "\n".join(entries)
    except PermissionError:
        return f"权限不足，无法访问目录: {path}"
    except Exception as e:
        return f"列出目录失败: {type(e).__name__}: {e}"


def _validate_command(command: str) -> tuple[bool, str]:
    """验证命令是否在白名单内（防止命令注入）"""
    parts = command.split()
    if not parts:
        return False, "命令为空"

    cmd = parts[0]
    if cmd not in ALLOWED_COMMANDS:
        return False, f"命令不在白名单内: {cmd}。允许的命令: {', '.join(ALLOWED_COMMANDS.keys())}"

    # 检查子命令
    allowed_subcmds = ALLOWED_COMMANDS[cmd]
    if allowed_subcmds and len(parts) > 1:
        subcmd = parts[1]
        # 跳过以 - 开头的参数
        if not subcmd.startswith("-") and subcmd not in allowed_subcmds:
            return False, f"子命令不在白名单内: {cmd} {subcmd}。允许的子命令: {', '.join(allowed_subcmds)}"

    # 严格验证所有参数，防止配置注入和命令注入
    for part in parts[1:]:
        # 禁止危险的配置注入参数
        if part.startswith("-c") or (part.startswith("--") and "=" in part and "config" in part.lower()):
            return False, "不允许使用配置注入参数（-c, --config=）"

        # 禁止包含危险字符的参数
        dangerous_chars = [";", "|", "&", "$", "`", "\n", "\r"]
        if any(c in part for c in dangerous_chars):
            return False, f"参数包含危险字符: {part}"

        # 禁止命令替换
        if "$(" in part or "${" in part or "`" in part:
            return False, f"参数包含命令替换: {part}"

    return True, ""


async def run_command(command: str, cwd: str = ".") -> str:
    """执行 Shell 命令（使用白名单和参数化执行防止命令注入）"""
    if not command or len(command) > 1000:
        return "命令无效或过长"

    # 验证命令
    valid, error = _validate_command(command)
    if not valid:
        return f"⚠️ 安全检查未通过: {error}"

    # 验证工作目录
    valid, result = _validate_path(cwd)
    if not valid:
        return f"⚠️ 工作目录安全检查未通过: {result}"

    abs_cwd = result

    try:
        # 使用 shlex.split 安全拆分命令
        try:
            cmd_parts = shlex.split(command)
        except ValueError as e:
            return f"命令格式错误: {e}"

        # 使用 create_subprocess_exec 而非 shell（防止命令注入）
        process = await asyncio.create_subprocess_exec(
            *cmd_parts,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=abs_cwd
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=COMMAND_TIMEOUT
            )
        except asyncio.TimeoutError:
            process.kill()
            return f"⏱️ 命令执行超时（最大 {COMMAND_TIMEOUT} 秒）"

        output_parts = []
        if stdout:
            output_parts.append(f"📤 标准输出:\n{stdout.decode('utf-8', errors='replace')}")
        if stderr:
            output_parts.append(f"⚠️ 标准错误:\n{stderr.decode('utf-8', errors='replace')}")

        exit_code = process.returncode
        status = "✅ 成功" if exit_code == 0 else f"❌ 失败 (退出码: {exit_code})"

        result_text = f"🔧 命令: {command}\n📂 工作目录: {cwd}\n{status}\n\n"
        if output_parts:
            result_text += "\n\n".join(output_parts)
        else:
            result_text += "（无输出）"

        return result_text
    except FileNotFoundError:
        return f"命令不存在: {cmd_parts[0] if cmd_parts else command}"
    except Exception as e:
        return f"执行命令失败: {type(e).__name__}: {e}"


async def analyze_code(path: str, language: str = "python") -> str:
    """分析代码文件结构"""
    if not path or len(path) > 500:
        return "路径无效或过长"

    valid, result = _validate_path(path)
    if not valid:
        return f"⚠️ 安全检查未通过: {result}"

    abs_path = result

    try:
        if not os.path.exists(abs_path):
            return f"文件不存在: {path}"

        if not os.path.isfile(abs_path):
            return f"不是文件: {path}"

        with open(abs_path, "r", encoding="utf-8") as f:
            code = f.read()

        if language.lower() == "python":
            try:
                tree = ast.parse(code)

                functions = []
                classes = []
                imports = []

                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef):
                        args = [arg.arg for arg in node.args.args]
                        functions.append(f"  - {node.name}({', '.join(args)})")
                    elif isinstance(node, ast.ClassDef):
                        methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
                        classes.append(f"  - {node.name} (方法: {', '.join(methods)})")
                    elif isinstance(node, (ast.Import, ast.ImportFrom)):
                        if isinstance(node, ast.Import):
                            for alias in node.names:
                                imports.append(f"  - import {alias.name}")
                        else:
                            module = node.module or ""
                            names = [alias.name for alias in node.names]
                            imports.append(f"  - from {module} import {', '.join(names)}")

                result_parts = [f"🐍 Python 代码分析: {path}\n"]

                if imports:
                    result_parts.append(f"📦 导入 ({len(imports)}):\n" + "\n".join(imports[:10]))
                if classes:
                    result_parts.append(f"🏛️ 类 ({len(classes)}):\n" + "\n".join(classes[:10]))
                if functions:
                    result_parts.append(f"⚙️ 函数 ({len(functions)}):\n" + "\n".join(functions[:10]))

                if not (imports or classes or functions):
                    result_parts.append("（未发现函数、类或导入）")

                return "\n\n".join(result_parts)
            except SyntaxError as e:
                return f"Python 语法错误: {e}"
        else:
            return f"暂不支持 {language} 语言的代码分析"
    except UnicodeDecodeError:
        return f"文件编码错误: {path}"
    except Exception as e:
        return f"代码分析失败: {type(e).__name__}: {e}"


# ──────────────────────────────────────────────
#  工具注册表
# ──────────────────────────────────────────────

TOOL_DEFINITIONS = [
    {
        "name": "get_weather",
        "description": "查询指定城市的实时天气信息，包括温度、湿度、风速、能见度等详细数据",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名称，如'北京'、'深圳'、'Shanghai'、'Tokyo'"}
            },
            "required": ["city"]
        }
    },
    {
        "name": "get_github_trending",
        "description": "获取 GitHub 上的热门/趋势项目，可按时间和编程语言筛选",
        "parameters": {
            "type": "object",
            "properties": {
                "since": {"type": "string", "enum": ["daily", "weekly", "monthly"], "description": "时间范围：daily/weekly/monthly"},
                "language": {"type": "string", "description": "编程语言筛选，如'python'、'javascript'，留空为全部"}
            },
            "required": []
        }
    },
    {
        "name": "web_search",
        "description": "搜索互联网获取实时信息、新闻、知识等。使用DuckDuckGo搜索引擎。",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "web_fetch",
        "description": "抓取指定URL的网页内容，将HTML转为纯文本返回。适用于获取特定网页的详细信息。",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "要抓取的网页URL，必须以http://或https://开头"}
            },
            "required": ["url"]
        }
    },
    {
        "name": "execute_code",
        "description": "在安全沙箱中执行 Python 代码（仅支持数学计算和数据处理，禁止文件/网络/系统操作）",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "要执行的 Python 代码（限制数学计算和基本数据处理）"}
            },
            "required": ["code"]
        }
    },
    {
        "name": "todo_write",
        "description": "创建或更新任务规划列表。对于多步骤复杂任务，必须先规划再执行。todos参数为JSON数组，每项包含id/content/status/priority字段。",
        "parameters": {
            "type": "object",
            "properties": {
                "todos": {
                    "type": "string",
                    "description": "JSON格式的任务列表，如: [{\"id\":\"1\",\"content\":\"查询天气\",\"status\":\"pending\",\"priority\":\"high\"}]"
                }
            },
            "required": ["todos"]
        }
    },
    {
        "name": "todo_read",
        "description": "读取当前的任务规划列表，查看各任务的状态和进度",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "read_file",
        "description": "读取文件内容。支持读取代码文件、配置文件、文本文件等。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "文件路径（相对于工作空间）"}
            },
            "required": ["path"]
        }
    },
    {
        "name": "write_file",
        "description": "写入文件内容。可用于创建新文件或覆盖现有文件。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "文件路径（相对于工作空间）"},
                "content": {"type": "string", "description": "要写入的文件内容"}
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "list_directory",
        "description": "列出目录中的文件和子目录。用于浏览项目结构。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "目录路径（相对于工作空间），默认为当前目录"}
            },
            "required": []
        }
    },
    {
        "name": "run_command",
        "description": "执行 Shell 命令（仅限白名单命令：git, npm, python, pip 等）。用于运行测试、构建项目、Git 操作等。",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "要执行的命令"},
                "cwd": {"type": "string", "description": "工作目录（相对于工作空间），默认为当前目录"}
            },
            "required": ["command"]
        }
    },
    {
        "name": "analyze_code",
        "description": "分析代码文件结构，提取函数、类、导入等信息。目前支持 Python 代码分析。",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "代码文件路径"},
                "language": {"type": "string", "description": "编程语言，默认为 python"}
            },
            "required": ["path"]
        }
    },
]

TOOL_MAP = {
    "get_weather": get_weather,
    "get_github_trending": get_github_trending,
    "web_search": web_search,
    "web_fetch": web_fetch,
    "execute_code": execute_code,
    "todo_write": todo_write,
    "todo_read": todo_read,
    "read_file": read_file,
    "write_file": write_file,
    "list_directory": list_directory,
    "run_command": run_command,
    "analyze_code": analyze_code,
}


def get_claude_tools():
    return TOOL_DEFINITIONS


def get_openai_tools():
    tools = []
    for t in TOOL_DEFINITIONS:
        tool = {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"]
            }
        }
        tools.append(tool)
    return tools


# ──────────────────────────────────────────────
#  P0: 动态 Reminder 生成器
# ──────────────────────────────────────────────

def build_reminder(user_message: str, round_num: int) -> str:
    parts = [
        "[System Reminder] Remember your core task:",
        f"- Original user request: {user_message[:200]}",
        f"- This is tool call round {round_num}/5.",
        "- After receiving tool results, format them nicely and respond to the user.",
        "- If the tool result is sufficient, provide your final answer. Do NOT call more tools unnecessarily.",
    ]
    todos = _todo_store.get("default", [])
    if todos:
        active = [t for t in todos if t.get("status") in ("pending", "in_progress")]
        if active:
            parts.append(f"- Active todos: {len(active)} remaining. Current focus: {active[0].get('content', '')}")
    return "\n".join(parts)
