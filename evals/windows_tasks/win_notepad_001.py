"""win_notepad_001: Launch Notepad, type 'buy milk', save as workspace/notes_win.txt."""

import subprocess
from pathlib import Path

id = "win_notepad_001"
app = "notepad"
gui = True


def _target(workspace: Path) -> Path:
    return Path(workspace) / "notes_win.txt"


def setup(workspace: Path) -> None:
    subprocess.run(["taskkill", "/F", "/IM", "notepad.exe"], capture_output=True)
    Path(workspace).mkdir(parents=True, exist_ok=True)
    t = _target(workspace)
    if t.exists():
        t.unlink()


def prompt(workspace: Path) -> str:
    return f"Open Notepad, type 'buy milk', and save the file as {_target(workspace)}"


def check(workspace: Path) -> bool:
    t = _target(workspace)
    if not t.is_file():
        return False
    return "buy milk" in t.read_text(encoding="utf-8", errors="ignore").lower()
