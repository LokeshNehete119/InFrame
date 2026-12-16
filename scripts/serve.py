"""Own the local web process and give the indexing worker time to finish its current sample."""
import asyncio
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time

from filelock import FileLock, Timeout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STATE = ROOT / ".cache" / "server"
STATE.mkdir(parents=True, exist_ok=True)
LOCK = FileLock(STATE / "running.lock")
STOP = STATE / "stop.request"


def stop():
    try:
        with LOCK.acquire(timeout=0):
            return
    except Timeout:
        STOP.touch()
    with LOCK.acquire(timeout=180):
        pass


def serve():
    import uvicorn
    with LOCK.acquire(timeout=0):
        STOP.unlink(missing_ok=True)
        for port in (3000, 8000):
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))
        server = uvicorn.Server(uvicorn.Config("backend.api:app", host="127.0.0.1", port=8000))
        web = subprocess.Popen([shutil.which("node") or "node", "node_modules/next/dist/bin/next",
                                "start", "-H", "127.0.0.1", "-p", "3000"], cwd=ROOT/"frontend")
        done = threading.Event()

        def watch():
            while not done.wait(.25):
                if STOP.exists() or web.poll() is not None:
                    server.should_exit = True
                    break
        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        try:
            print("Open http://127.0.0.1:3000. Run scripts/stop.ps1 to close the workspace.", flush=True)
            if sys.platform == "win32":
                # Python 3.13's proactor can skip detaching a reset media
                # socket. Server.wait_closed() then holds the workspace lock.
                asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
            else:
                server.run()
            if not server.started or web.poll() not in (None, 0):
                raise RuntimeError("A service failed to start or exited unexpectedly.")
        finally:
            done.set()
            watcher.join()
            if web.poll() is None:
                web.terminate()
            web.wait()
            STOP.unlink(missing_ok=True)


if __name__ == "__main__":
    os.chdir(ROOT)
    if sys.argv[1:] == ["--stop"]:
        stop()
    else:
        serve()
