import os
import subprocess
import sys
import time
import signal
import threading

ROOT = os.path.dirname(os.path.abspath(__file__))
CLAUDE_DIR = os.path.join(ROOT, "agents", "claude_agent")
GLM_DIR = os.path.join(ROOT, "agents", "glm_agent")

processes = []


def start_agent(name, cwd, port):
    print(f"[START] {name} on port {port}...")
    proc = subprocess.Popen(
        [sys.executable, "__main__.py"],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    processes.append(proc)

    def log_output():
        for line in proc.stdout:
            if "Uvicorn running" in line:
                print(f"[READY] {name} - {line.strip()}")
            elif "ERROR" in line:
                print(f"[ERROR] {name} - {line.strip()}")

    t = threading.Thread(target=log_output, daemon=True)
    t.start()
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
    for proc in processes:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    print("[STOP] All services stopped.")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "web"

    print("=" * 55)
    print("  A2A Multi-Agent System - Launcher")
    print("  Claude Agent + GLM-5.1 Agent")
    print("=" * 55)

    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, ".env"))

    claude_port = os.getenv("CLAUDE_AGENT_PORT", "10000")
    glm_port = os.getenv("GLM_AGENT_PORT", "10001")
    web_port = os.getenv("WEB_UI_PORT", "7860")

    start_agent("Claude Agent", CLAUDE_DIR, claude_port)
    start_agent("GLM-5.1 Agent", GLM_DIR, glm_port)

    print("[WAIT] Waiting for agents to start...")
    c_ok = wait_for_port(int(claude_port))
    g_ok = wait_for_port(int(glm_port))

    if not c_ok or not g_ok:
        print("[ERROR] Failed to start agents!")
        cleanup()
        sys.exit(1)

    print(f"\n[OK] Both agents are running!")
    print(f"  Claude Agent: http://127.0.0.1:{claude_port}")
    print(f"  GLM Agent:    http://127.0.0.1:{glm_port}")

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
        agent = sys.argv[2] if len(sys.argv) > 2 else "claude"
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
