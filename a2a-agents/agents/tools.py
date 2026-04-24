import ast
import asyncio
import json
import operator
import math
import random
from datetime import datetime, timedelta

import httpx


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


_SAFE_BUILTINS = {
    "abs": abs, "min": min, "max": max, "sum": sum, "len": len,
    "range": range, "round": round, "sorted": sorted, "enumerate": enumerate,
    "zip": zip, "map": map, "filter": filter, "all": all, "any": any,
    "int": int, "float": float, "str": str, "bool": bool, "list": list,
    "dict": dict, "set": set, "tuple": tuple, "type": type, "isinstance": isinstance,
    "print": print, "repr": repr, "hash": hash, "reversed": reversed,
    "math": math, "random": random, "json": json,
}

_FORBIDDEN_NAMES = {
    "import", "__import__", "exec", "eval", "compile", "open",
    "globals", "locals", "vars", "dir", "getattr", "setattr", "delattr",
    "input", "breakpoint", "exit", "quit",
    "os", "sys", "subprocess", "socket", "shutil", "pathlib",
    "ctypes", "signal", "threading", "multiprocessing",
}


def _validate_code_safety(code: str) -> str | None:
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
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"不允许访问: {node.attr}"

    return None


async def execute_code(code: str) -> str:
    if not code or len(code) > 2000:
        return "代码为空或过长（最大 2000 字符）"

    error = _validate_code_safety(code)
    if error:
        return f"⚠️ 安全检查未通过: {error}"

    try:
        local_vars = {}
        global_vars = {"__builtins__": _SAFE_BUILTINS}

        output_lines = []

        def _safe_print(*args, **kwargs):
            if len(output_lines) < 100:  # 限制输出行数
                output_lines.append(" ".join(str(a) for a in args))

        global_vars["__builtins__"]["print"] = _safe_print

        # 使用 asyncio.wait_for 添加超时限制
        loop = asyncio.get_event_loop()
        await asyncio.wait_for(
            loop.run_in_executor(None, exec, code, global_vars, local_vars),
            timeout=5.0  # 5秒超时
        )

        parts = []
        if output_lines:
            parts.append("输出:\n" + "\n".join(output_lines))
        for k, v in local_vars.items():
            if not k.startswith("_"):
                parts.append(f"{k} = {repr(v)}")
        if not parts:
            return "代码执行成功（无输出）"
        return "\n\n".join(parts)
    except asyncio.TimeoutError:
        return "执行错误: 代码执行超时（最大 5 秒）"
    except Exception as e:
        return f"执行错误: {type(e).__name__}: {e}"


TOOL_DEFINITIONS = [
    {
        "name": "get_weather",
        "description": "查询指定城市的实时天气信息，包括温度、湿度、风速等",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名称，如'北京'、'Shanghai'、'Tokyo'"}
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
        "description": "搜索互联网获取实时信息、新闻、知识等",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索关键词"}
            },
            "required": ["query"]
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
]

TOOL_MAP = {
    "get_weather": get_weather,
    "get_github_trending": get_github_trending,
    "web_search": web_search,
    "execute_code": execute_code,
}


def get_claude_tools():
    return TOOL_DEFINITIONS


def get_openai_tools():
    return [{"type": "function", "function": t} for t in TOOL_DEFINITIONS]
