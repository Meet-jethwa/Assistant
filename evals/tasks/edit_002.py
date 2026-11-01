"""
edit_002.py — Task: Rename old.txt to new.txt.
App: text_editor (mousepad can open and save-as)
"""
import subprocess
from pathlib import Path

id = "edit_002"
app = "text_editor"
prompt = (
    "There is a file called old.txt in the home folder. "
    "Open it in the text editor, then use File > Save As to save it as new.txt "
    "in the home folder. Do not delete old.txt."
)
SOURCE = Path("/root/old.txt")
TARGET = Path("/root/new.txt")


def setup():
    subprocess.run(["pkill", "-9", "-f", "mousepad"], capture_output=True)
    _clear_mousepad_cache()
    SOURCE.write_text("original content", encoding="utf-8")
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    return TARGET.exists() and "original content" in TARGET.read_text(encoding="utf-8")


def _clear_mousepad_cache():
    import shutil
    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        shutil.rmtree(p, ignore_errors=True)
