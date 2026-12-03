"""win_notepad_002: Open existing workspace/log_win.txt in Notepad, append 'verified line', save."""

import subprocess
from pathlib import Path

id = "win_notepad_002"
app = "notepad"
gui = True


def _target(workspace: Path) -> Path:
    return Path(workspace) / "log_win.txt"


def setup(workspace: Path) -> None:
    subprocess.run(["taskkill", "/F", "/IM", "notepad.exe"], capture_output=True)
    Path(workspace).mkdir(parents=True, exist_ok=True)
    _target(workspace).write_text("boot line\n", encoding="utf-8")


def prompt(workspace: Path) -> str:
    return f"Open {_target(workspace)} in Notepad, append 'verified line', and save"


def check(workspace: Path) -> bool:
    t = _target(workspace)
    if not t.is_file():
        return False
    content = t.read_text(encoding="utf-8", errors="ignore").lower()
    return "boot line" in content and "verified line" in content
