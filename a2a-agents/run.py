import os
import subprocess
import sys
import time
import signal
import threading

ROOT = os.path.dirname(os.path.abspath(__file__))
GLM_DIR = os.path.join(ROOT, "agents", "glm_agent")
DEEPSEEK_DIR = os.path.join(ROOT, "agents", "deepseek_agent")
MINIMAX_DIR = os.path.join(ROOT, "agents", "minimax_agent")

processes = []


def start_agent(name, cwd, port, log_dir="logs"):
    print(f"[START] {name} on port {port}...")
    # M-6 fix: 写到日志文件而非 PIPE，避免 Windows PIPE buffer 满导致子进程阻塞
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, f"{name.replace(' ', '_').replace('-', '_').lower()}.log")
    log_file = open(log_path, "w", encoding="utf-8", buffering=1)  # 行缓冲
    proc = subprocess.Popen(
        [sys.executable, "-u", "__main__.py"],
        cwd=cwd,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )
    processes.append((proc, log_file))
    print(f"[START] {name} logs: {log_path}")
    return proc


def wait_for_port(port, timeout=30):
    import httpx
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = httpx.get(f"http://127.0.0.1:{port}/.well-known/agent-card.json", timeout=2)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


def cleanup():
    print("\n[STOP] Shutting down all services...")
    for proc, log_file in processes:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        try:
            log_file.close()
        except Exception:
            pass
    print("[STOP] All services stopped.")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "web"

    print("=" * 55)
    print("  A2A Multi-Agent System - Launcher")
    print("  GLM-5.1 Agent + DeepSeek Agent + MiniMax Agent")
    print("=" * 55)

    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, ".env"))

    glm_port = os.getenv("GLM_AGENT_PORT", "11001")
    deepseek_port = os.getenv("DEEPSEEK_AGENT_PORT", "11002")
    minimax_port = os.getenv("MINIMAX_AGENT_PORT", "11003")
    web_port = os.getenv("WEB_UI_PORT", "7860")

    start_agent("GLM-5.1 Agent", GLM_DIR, glm_port)
    start_agent("DeepSeek Agent", DEEPSEEK_DIR, deepseek_port)
    start_agent("MiniMax Agent", MINIMAX_DIR, minimax_port)

    print("[WAIT] Waiting for agents to start...")
    g_ok = wait_for_port(int(glm_port))
    d_ok = wait_for_port(int(deepseek_port))
    m_ok = wait_for_port(int(minimax_port))

    if not g_ok or not d_ok or not m_ok:
        print("[ERROR] Failed to start agents!")
        if not g_ok: print(f"  GLM Agent (port {glm_port}) failed")
        if not d_ok: print(f"  DeepSeek Agent (port {deepseek_port}) failed")
        if not m_ok: print(f"  MiniMax Agent (port {minimax_port}) failed")
        cleanup()
        sys.exit(1)

    print(f"\n[OK] All agents are running!")
    print(f"  GLM Agent:      http://127.0.0.1:{glm_port}")
    print(f"  DeepSeek Agent: http://127.0.0.1:{deepseek_port}")
    print(f"  MiniMax Agent:  http://127.0.0.1:{minimax_port}")

    if mode == "web":
        print(f"\n[START] Launching Web UI...")
        print(f"  Open: http://127.0.0.1:{web_port}")
        print(f"\n  Press Ctrl+C to stop all services.\n")
        try:
            subprocess.run(
                [sys.executable, os.path.join(ROOT, "app.py")],
                cwd=ROOT,
            )
        except KeyboardInterrupt:
            pass
        except FileNotFoundError:
            print(f"[ERROR] app.py not found at {os.path.join(ROOT, 'app.py')}")
        except Exception as e:
            print(f"[ERROR] Web UI error: {e}")
        finally:
            cleanup()
    elif mode == "chat":
        agent = sys.argv[2] if len(sys.argv) > 2 else "glm"
        print(f"\n[START] Opening chat with {agent}...")
        try:
            subprocess.run(
                [sys.executable, os.path.join(ROOT, "chat.py"), agent],
                cwd=ROOT,
            )
        except KeyboardInterrupt:
            pass
        except FileNotFoundError:
            print(f"[ERROR] chat.py not found")
        except Exception as e:
            print(f"[ERROR] Chat error: {e}")
        finally:
            cleanup()
    else:
        print(f"\n  Agents running. Press Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            cleanup()


if __name__ == "__main__":
    main()
