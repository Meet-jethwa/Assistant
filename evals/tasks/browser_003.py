"""
browser_003.py — Task: Navigate to status link and save system status to /root/status.txt.
App: browser (Firefox)
"""
import subprocess
from pathlib import Path
from evals.test_server import start_server

id = "browser_003"
app = "browser"
prompt = (
    "Open the web browser (Firefox) to http://127.0.0.1:8080/index.html. "
    "Click the link to view System Status, and save the status to /root/status.txt."
)
TARGET = Path("/root/status.txt")


def setup():
    start_server()
    subprocess.run(["pkill", "-9", "-f", "firefox"], capture_output=True)
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    if not TARGET.exists():
        return False
    content = TARGET.read_text(encoding="utf-8").strip().lower()
    return "system operational" in content
