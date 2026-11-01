"""
files_001.py — Task: Create a folder named 'reports' in the home folder.
App: files (Thunar file manager)
"""
import subprocess
from pathlib import Path

id = "files_001"
app = "files"
prompt = (
    "Open the file manager (Thunar). "
    "In the home folder, create a new folder named 'reports'."
)
TARGET = Path("/root/reports")


def setup():
    subprocess.run(["pkill", "-9", "-f", "thunar"], capture_output=True)
    if TARGET.exists():
        import shutil
        shutil.rmtree(TARGET)


def check() -> bool:
    return TARGET.exists() and TARGET.is_dir()
