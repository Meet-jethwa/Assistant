"""win_explorer_002: Rename rename_me_win.txt to renamed_win.txt in Windows Explorer."""

from pathlib import Path

id = "win_explorer_002"
app = "explorer"
gui = True


def _src(workspace: Path) -> Path:
    return Path(workspace) / "rename_me_win.txt"


def _dst(workspace: Path) -> Path:
    return Path(workspace) / "renamed_win.txt"


def setup(workspace: Path) -> None:
    Path(workspace).mkdir(parents=True, exist_ok=True)
    if _dst(workspace).exists():
        _dst(workspace).unlink()
    _src(workspace).write_text("windows rename payload\n", encoding="utf-8")


def prompt(workspace: Path) -> str:
    return f"In Windows Explorer inside {workspace}, rename 'rename_me_win.txt' to 'renamed_win.txt'"


def check(workspace: Path) -> bool:
    return (
        not _src(workspace).exists()
        and _dst(workspace).is_file()
        and "windows rename payload" in _dst(workspace).read_text(encoding="utf-8", errors="ignore").lower()
    )
