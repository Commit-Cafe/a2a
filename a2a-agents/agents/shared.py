import threading

import httpx


class SecretStr:
    """保护敏感字符串，防止在日志和异常堆栈中泄露"""
    def __init__(self, value: str):
        self._value = value

    def get(self) -> str:
        return self._value

    def __repr__(self):
        return "SecretStr('***')"

    def __str__(self):
        return "***"

    def __bool__(self):
        return bool(self._value)


_client_local = threading.local()


def get_http_client():
    if not hasattr(_client_local, 'client') or _client_local.client.is_closed:
        _client_local.client = httpx.AsyncClient(
            timeout=httpx.Timeout(180.0, connect=15.0),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5)
        )
    return _client_local.client


# M-2 fix: 基于 (timeout, headers_tuple) 缓存共享 client，避免 orchestrator 每次调用都新建。
_client_cache_lock = threading.Lock()
_client_cache: dict = {}


def get_shared_client(timeout: float = 300.0, headers: dict | None = None) -> httpx.AsyncClient:
    """获取共享的 httpx.AsyncClient，按 (timeout, 排序后的 headers) 缓存，避免重复创建。

    调用方不要主动 aclose()；进程退出时由 close_all_shared_clients() 统一释放。
    """
    headers_key = tuple(sorted(headers.items())) if headers else ()
    cache_key = (float(timeout), headers_key)
    with _client_cache_lock:
        client = _client_cache.get(cache_key)
        if client is None or client.is_closed:
            client = httpx.AsyncClient(
                timeout=httpx.Timeout(timeout, connect=15.0),
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
                headers=headers or None,
            )
            _client_cache[cache_key] = client
        return client


async def close_all_shared_clients() -> None:
    with _client_cache_lock:
        items = list(_client_cache.items())
        _client_cache.clear()
    for _, c in items:
            try:
                if not c.is_closed:
                    await c.aclose()
            except Exception:
                pass


def sanitize_for_log(data, max_len=100):
    if isinstance(data, dict):
        sanitized = {}
        sensitive_keys = {'password', 'token', 'api_key', 'secret', 'credential', 'auth', 'key'}
        for k, v in data.items():
            if any(sk in str(k).lower() for sk in sensitive_keys):
                sanitized[k] = "***"
            elif isinstance(v, (dict, list)):
                sanitized[k] = sanitize_for_log(v, max_len)
            else:
                sanitized[k] = v
        result = str(sanitized)
    else:
        result = str(data)

    return result[:max_len] + "..." if len(result) > max_len else result


async def close_http_client():
    if hasattr(_client_local, 'client') and not _client_local.client.is_closed:
        await _client_local.client.aclose()


def extract_text_from_chunk(chunk) -> str:
    """从 A2A 协议 chunk 中提取文本内容（公共函数）"""
    import re
    if hasattr(chunk, 'artifact') and chunk.artifact:
        artifact = chunk.artifact
        if hasattr(artifact, 'parts') and artifact.parts:
            for part in artifact.parts:
                root = getattr(part, 'root', part)
                if hasattr(root, 'text') and root.text:
                    return root.text
                if hasattr(part, 'text') and part.text:
                    return part.text
    if hasattr(chunk, 'status') and hasattr(chunk.status, 'message'):
        msg = chunk.status.message
        if msg:
            root = getattr(msg, 'root', msg)
            if hasattr(root, 'text') and root.text:
                return root.text
            if hasattr(msg, 'text') and msg.text:
                return msg.text
    chunk_str = str(chunk)
    m = re.search(r'text:\s*"((?:[^"\\]|\\.)*?)"', chunk_str, re.DOTALL)
    if m:
        return m.group(1).replace("\\n", "\n").replace("\\'", "'").replace('\\"', '"')
    return ""


# L-5 fix: 统一的静态方法，替代 3 个文件里相同的 @staticmethod _extract_text_from_chunk
extract_text = staticmethod(extract_text_from_chunk)
