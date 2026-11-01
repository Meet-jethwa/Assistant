"""
browser_001.py — Task: Open local test page and write page title to /root/title.txt.
App: browser (Firefox)
"""
import subprocess
from pathlib import Path
from evals.test_server import start_server

id = "browser_001"
app = "browser"
prompt = (
    "Open the web browser (Firefox) to the local test page http://127.0.0.1:8080/test1.html. "
    "Read the page title and save it to /root/title.txt."
)
TARGET = Path("/root/title.txt")


def setup():
    start_server()
    subprocess.run(["pkill", "-9", "-f", "firefox"], capture_output=True)
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    if not TARGET.exists():
        return False
    content = TARGET.read_text(encoding="utf-8").strip().lower()
    return "local test portal" in content
