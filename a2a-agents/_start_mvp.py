"""MVP 一键启动：3 A2A Agent + Flask Web UI，进程脱离父进程常驻后台。

启动后子进程会继续运行直到用户手动 kill。日志写到 logs/ 目录。
"""
import os
import subprocess
import sys
import time

import httpx

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(ROOT, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"))

AGENT_DIRS = {
    "glm": os.path.join(ROOT, "agents", "glm_agent"),
    "deepseek": os.path.join(ROOT, "agents", "deepseek_agent"),
    "minimax": os.path.join(ROOT, "agents", "minimax_agent"),
}
PORTS = {
    "glm": int(os.getenv("GLM_AGENT_PORT", "11001")),
    "deepseek": int(os.getenv("DEEPSEEK_AGENT_PORT", "11002")),
    "minimax": int(os.getenv("MINIMAX_AGENT_PORT", "11003")),
}

# Windows 进程脱离标志（让子进程在父进程退出后继续运行）
DETACHED = 0
if sys.platform == "win32":
    DETACHED = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP


def spawn_detached(name, cmd, cwd, log_path):
    log_file = open(log_path, "w", encoding="utf-8", buffering=1)
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
        creationflags=DETACHED if DETACHED else 0,
        close_fds=False,
    )
    log_file.close()  # 主进程释放句柄，子进程已独立
    return proc


def wait_for_port(port, name, timeout=60):
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = httpx.get(f"http://127.0.0.1:{port}/.well-known/agent-card.json", timeout=2)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


print("=" * 60)
print("  A2A MVP 启动器 (3 Agents + Flask Web UI)")
print("=" * 60)
print()

# 1. 启动 3 个 A2A Agent
for name, cwd in AGENT_DIRS.items():
    log = os.path.join(LOG_DIR, f"{name}.log")
    pid = spawn_detached(
        f"agent-{name}",
        [sys.executable, "-u", "__main__.py"],
        cwd,
        log,
    )
    print(f"  [AGENT] {name:>8s}  port={PORTS[name]}  pid={pid.pid}  log={log}")

# 2. 等待 3 个 Agent 就绪
print("\n[WAIT] 等待 3 个 Agent Server 启动 (最多 60s)...")
for name, port in PORTS.items():
    ok = wait_for_port(port, name, timeout=60)
    status = "OK" if ok else "TIMEOUT"
    print(f"  {name:>8s}  port {port}  ->  {status}")
print()

# 3. 启动 Flask Web UI
flask_port = int(os.getenv("WEB_UI_PORT", "7860"))
flask_log = os.path.join(LOG_DIR, "web.log")
flask_pid = spawn_detached(
    "flask",
    [sys.executable, "-u", "app.py"],
    ROOT,
    flask_log,
)
print(f"  [WEB]   flask     port={flask_port}  pid={flask_pid.pid}  log={flask_log}")

# 4. 等待 Flask 就绪
print(f"\n[WAIT] 等待 Flask Web UI 启动...")
flask_ok = False
for _ in range(30):
    try:
        r = httpx.get(f"http://127.0.0.1:{flask_port}/health", timeout=2)
        if r.status_code == 200:
            flask_ok = True
            break
    except Exception:
        pass
    time.sleep(0.5)

print()
print("=" * 60)
if flask_ok:
    print("  MVP 服务已就绪")
    print()
    print(f"  Web UI  :  http://127.0.0.1:{flask_port}/")
    print(f"  健康检查:  http://127.0.0.1:{flask_port}/health")
    print(f"  GLM     :  http://127.0.0.1:{PORTS['glm']}/.well-known/agent-card.json")
    print(f"  DeepSeek:  http://127.0.0.1:{PORTS['deepseek']}/.well-known/agent-card.json")
    print(f"  MiniMax :  http://127.0.0.1:{PORTS['minimax']}/.well-known/agent-card.json")
    print()
    print("  进程已脱离本脚本独立运行；日志实时写入 logs/ 目录")
    print("  停止服务:  taskkill /F /FI \"WINDOWTITLE eq *a2a-agents*\"")
    print("  或手动:    taskkill /F /IM python.exe  (注意会杀掉所有 python)")
else:
    print("  Flask 启动失败，查看 logs/web.log")
print("=" * 60)
