"""win_explorer_001: Open Windows Explorer in workspace and create folder 'reports_win'."""

import shutil
from pathlib import Path

id = "win_explorer_001"
app = "explorer"
gui = True


def _target(workspace: Path) -> Path:
    return Path(workspace) / "reports_win"


def setup(workspace: Path) -> None:
    Path(workspace).mkdir(parents=True, exist_ok=True)
    t = _target(workspace)
    if t.exists():
        shutil.rmtree(t, ignore_errors=True)


def prompt(workspace: Path) -> str:
    return f"Open Windows Explorer in {workspace} and create folder 'reports_win'"


def check(workspace: Path) -> bool:
    return _target(workspace).is_dir()
