"""
files_002.py — Task: Move a.txt into the reports/ folder.
App: files (Thunar)
"""
import subprocess
import shutil
from pathlib import Path

id = "files_002"
app = "files"
prompt = (
    "Open the file manager (Thunar). "
    "Move the file a.txt from the home folder into the reports folder."
)
SOURCE = Path("/root/a.txt")
REPORTS = Path("/root/reports")
TARGET = REPORTS / "a.txt"


def setup():
    subprocess.run(["pkill", "-9", "-f", "thunar"], capture_output=True)
    REPORTS.mkdir(exist_ok=True)
    SOURCE.write_text("file a content", encoding="utf-8")
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    # a.txt must be inside reports/, and not in home root anymore
    return TARGET.exists() and not SOURCE.exists()
