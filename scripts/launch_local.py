"""Launch the existing VAANI server and open the local test workspace."""
from __future__ import annotations
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
import uvicorn


def choose_port() -> int:
    # Bind a candidate only long enough to check its availability.
    # Prefer the documented localhost port; avoid changing another service.
    for port in (8000, 8001, 8002, 8003, 8004):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("Ports 8000–8004 are busy. Close the other local server and retry.")


def open_when_ready(url: str) -> None:
    for _ in range(100):
        try:
            with urllib.request.urlopen(url + "/api/status", timeout=0.5) as response:
                if response.status == 200:
                    if os.getenv("VAANI_NO_BROWSER") != "1":
                        webbrowser.open(url)
                    print(f"VAANI is ready: {url}", flush=True)
                    return
        except (OSError, TimeoutError):
            time.sleep(0.2)
    print("VAANI did not become ready. Check this terminal for errors.", flush=True)


if __name__ == "__main__":
    port = choose_port()
    url = f"http://127.0.0.1:{port}"
    print(f"Open {url} in Chrome or Edge. Close this window to stop the server.", flush=True)
    print("The default is local rules. A server-side .env key enables live voice.", flush=True)
    threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, access_log=False)
