"""
files_003.py — Task: Copy document.txt to document_backup.txt.
App: files (Thunar)
"""
import subprocess
from pathlib import Path

id = "files_003"
app = "files"
prompt = (
    "Open the file manager (Thunar). "
    "Make a copy of document.txt in the home folder named document_backup.txt."
)
SOURCE = Path("/root/document.txt")
TARGET = Path("/root/document_backup.txt")


def setup():
    subprocess.run(["pkill", "-9", "-f", "thunar"], capture_output=True)
    SOURCE.write_text("critical document contents", encoding="utf-8")
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    return TARGET.exists() and "critical document contents" in TARGET.read_text(encoding="utf-8")
