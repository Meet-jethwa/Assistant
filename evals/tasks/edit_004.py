"""
edit_004.py — Task: Create shopping.txt with a grocery list.
App: text_editor
"""
import subprocess
from pathlib import Path

id = "edit_004"
app = "text_editor"
prompt = (
    "Open the text editor (mousepad), type the grocery list containing 'apples', 'bananas', "
    "and 'oranges' on separate lines, and save the file as shopping.txt in the home folder."
)
TARGET = Path("/root/shopping.txt")


def setup():
    subprocess.run(["pkill", "-9", "-f", "mousepad"], capture_output=True)
    _clear_mousepad_cache()
    if TARGET.exists():
        TARGET.unlink()


def check() -> bool:
    if not TARGET.exists():
        return False
    content = TARGET.read_text(encoding="utf-8").lower()
    return "apples" in content and "bananas" in content and "oranges" in content


def _clear_mousepad_cache():
    import shutil
    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        shutil.rmtree(p, ignore_errors=True)
