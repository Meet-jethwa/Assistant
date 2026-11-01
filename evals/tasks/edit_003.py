"""
edit_003.py — Task: Append a line to an existing file.
App: text_editor
"""
import subprocess
from pathlib import Path

id = "edit_003"
app = "text_editor"
prompt = (
    "Open the file /root/log.txt in the text editor. "
    "Add the line 'entry added' at the end of the file. Save and close."
)
TARGET = Path("/root/log.txt")


def setup():
    subprocess.run(["pkill", "-9", "-f", "mousepad"], capture_output=True)
    _clear_mousepad_cache()
    TARGET.write_text("existing line\n", encoding="utf-8")


def check() -> bool:
    if not TARGET.exists():
        return False
    content = TARGET.read_text(encoding="utf-8")
    return "existing line" in content and "entry added" in content


def _clear_mousepad_cache():
    import shutil
    for p in [Path.home() / ".local/share/mousepad", Path.home() / ".cache/mousepad"]:
        shutil.rmtree(p, ignore_errors=True)
