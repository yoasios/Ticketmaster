"""Start the Ticketmaster backend, auto-starting Redis (Memurai) if needed.

Usage:  venv\\Scripts\\python.exe run.py
"""
import os
import socket
import subprocess
import sys
import time

REDIS_HOST = "127.0.0.1"
REDIS_PORT = 6379
MEMURAI_EXE = r"C:\Program Files\Memurai\memurai.exe"


def redis_up(timeout=0.5):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        return s.connect_ex((REDIS_HOST, REDIS_PORT)) == 0
    finally:
        s.close()


def wait_for_redis(seconds=15):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if redis_up():
            return True
        time.sleep(0.3)
    return False


def main():
    if not redis_up():
        if not os.path.exists(MEMURAI_EXE):
            sys.exit(f"Redis not running and Memurai not found at {MEMURAI_EXE}")
        print("Redis not running - starting Memurai...")
        subprocess.Popen(
            [MEMURAI_EXE, "--port", str(REDIS_PORT)],
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True,
        )
        if not wait_for_redis():
            sys.exit("Memurai failed to start on port 6379")
        print("Redis is up.")
    else:
        print("Redis already running.")

    print("Starting backend on http://127.0.0.1:8000 ...")
    sys.exit(subprocess.call([
        sys.executable, "-m", "uvicorn",
        "backend.main.main:app", "--reload",
    ]))


if __name__ == "__main__":
    main()
