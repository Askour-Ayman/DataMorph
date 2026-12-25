"""Launch a single-user server on loopback without an interactive setup prompt."""

import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
import webbrowser


def launch():
    env = dict(os.environ, DATAMORPH_LOCAL="1")
    host = "127.0.0.1"
    port = int(env.get("STREAMLIT_SERVER_PORT", "8501"))
    with socket.socket() as check:
        if os.name != "nt":
            check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            check.bind((host, port))
        except OSError:
            check.bind((host, 0))
            port = check.getsockname()[1]
    url = f"http://{host}:{port}"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "app.py",
            "--server.address=" + host,
            "--browser.serverAddress=" + host,
            f"--server.port={port}",
            f"--browser.serverPort={port}",
            "--server.headless=true",
            "--server.maxUploadSize=100",
        ],
        env=env,
        cwd=Path(__file__).resolve().parent,
    )
    try:
        for _ in range(100):
            if proc.poll() is not None:
                return proc.returncode
            try:
                with urlopen(url + "/_stcore/health", timeout=1) as r:
                    if r.status != 200:
                        continue
            except OSError:
                time.sleep(0.25)
                continue
            print("Open DataMorph at " + url, flush=True)
            if env.get("DATAMORPH_NO_BROWSER") != "1":
                try:
                    webbrowser.open(url)
                except webbrowser.Error:
                    pass
            break
        return proc.wait()
    except KeyboardInterrupt:
        return 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(launch())
