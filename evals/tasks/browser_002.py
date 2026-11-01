"""
browser_002.py — Task: Open token page and save security token to /root/token.txt.
App: browser (Firefox)
"""
import subprocess
from pathlib import Path
from evals.test_server import start_server

id = "browser_002"
app = "browser"
prompt = (
    "Open the web browser (Firefox) to http://127.0.0.1:8080/token.html. "
    "Find the security token shown on the page and save it to /root/token.txt."
)
TARGET = Path("/root/token.txt")


def setup():
    start_server()
    subprocess.run(["pkill", "-9", "-f", "firefox"], capture_output=True)
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    if not TARGET.exists():
        return False
    content = TARGET.read_text(encoding="utf-8").strip()
    return "XYZ-9988" in content
