"""
edit_001.py — Task: Create notes.txt with the text "buy milk".
App: text_editor
"""
import subprocess
from pathlib import Path

id = "edit_001"
app = "text_editor"
prompt = "Open the text editor (mousepad), type the text 'buy milk', and save the file as notes.txt in the home folder."
TARGET = Path("/root/notes.txt")


def setup():
    """Remove target file so we start from a clean state."""
    subprocess.run(["pkill", "-9", "-f", "mousepad"], capture_output=True)
    _clear_mousepad_cache()
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    """Return True only if the file exists and contains 'buy milk'."""
    if not TARGET.exists():
        return False
    content = TARGET.read_text(encoding="utf-8").strip()
    return "buy milk" in content.lower()


def _clear_mousepad_cache():
    import shutil
    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        shutil.rmtree(p, ignore_errors=True)
