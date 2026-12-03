"""
evals/run_windows_eval.py — Experimental Windows Notepad & Explorer benchmark runner (Phase 8).

Pre-flight verifies interactive desktop access (`mss` screenshot + `pywinauto` UIA windows)
before launching tasks so locked/non-interactive Windows sessions fail fast and honestly
without fabricating numbers.
"""

import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.platform.windows_uia import WindowsUIABackend
from agent.skills import windows_apps
from evals.windows_tasks import (
    win_explorer_001,
    win_explorer_002,
    win_notepad_001,
    win_notepad_002,
)

TASK_MODULES = [
    win_notepad_001,
    win_notepad_002,
    win_explorer_001,
    win_explorer_002,
]


def build_skill_for_windows_task(task_id: str, workspace: Path):
    if task_id == "win_notepad_001":
        return windows_apps.build_windows_notepad_type_save_skill(str(workspace / "notes_win.txt"), "buy milk")
    if task_id == "win_notepad_002":
        return windows_apps.build_windows_notepad_append_save_skill(str(workspace / "log_win.txt"), "verified line")
    if task_id == "win_explorer_001":
        return windows_apps.build_windows_explorer_create_folder_skill(str(workspace), "reports_win")
    if task_id == "win_explorer_002":
        return windows_apps.build_windows_explorer_rename_file_skill(
            str(workspace), "rename_me_win.txt", "renamed_win.txt"
        )
    raise ValueError(f"Unknown Windows task id: {task_id}")


def probe_interactive_desktop() -> Dict[str, Any]:
    """Probes live Windows desktop capture & UIA accessibility tree without modifying state."""
    backend = WindowsUIABackend()
    info: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "platform": sys.platform,
        "resolution": None,
        "screenshot_ok": False,
        "screenshot_error": None,
        "uia_window_count": 0,
        "interactive": False,
    }
    try:
        info["resolution"] = list(backend.get_screen_resolution())
    except Exception as e:
        info["screenshot_error"] = str(e)
        return info

    try:
        png_bytes, _ = backend.take_screenshot()
        info["screenshot_ok"] = len(png_bytes) > 0
    except Exception as e:
        info["screenshot_error"] = str(e)

    try:
        from pywinauto import Desktop as WinDesktop
        wins = WinDesktop(backend="uia").windows()
        info["uia_window_count"] = len(wins)
    except Exception:
        info["uia_window_count"] = 0

    info["interactive"] = bool(info["screenshot_ok"] and info["uia_window_count"] > 0)
    return info


def run_windows_benchmark(repeats: int = 3, dry_run: bool = False) -> Dict[str, Any]:
    os.environ["AGENT_PLATFORM"] = "windows"
    probe = probe_interactive_desktop()
    results_dir = REPO_ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    status_path = results_dir / "windows_eval_status.json"

    if dry_run:
        out = {"mode": "dry_run", "probe": probe, "tasks": [m.id for m in TASK_MODULES]}
        status_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        return out

    if not probe["interactive"]:
        out = {
            "mode": "live",
            "status": "blocked_non_interactive_session",
            "reason": probe.get("screenshot_error") or "UIA returned 0 top-level windows (workstation locked or detached session)",
            "probe": probe,
            "runs_executed": 0,
        }
        status_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        return out

    from agent.core.loop import run_agent_loop
    from agent.core.planner import SemanticSkillAgent

    rows: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="agent_win_eval_") as td:
        workspace = Path(td)
        for mod in TASK_MODULES:
            for rep in range(1, repeats + 1):
                mod.setup(workspace)
                agent = SemanticSkillAgent(task_id=mod.id, app=mod.app, use_learning=False)
                agent.skill = build_skill_for_windows_task(mod.id, workspace)
                loop_res = run_agent_loop(
                    task_prompt=mod.prompt(workspace),
                    task_id=mod.id,
                    app=mod.app,
                    model=agent,
                    traces_dir=str(REPO_ROOT / "traces"),
                )
                passed = bool(mod.check(workspace))
                rows.append({
                    "task_id": mod.id,
                    "app": mod.app,
                    "repeat": rep,
                    "success": passed,
                    "steps": loop_res.steps,
                    "seconds": loop_res.seconds,
                    "stop_reason": loop_res.stopped_reason or "completed",
                })

    csv_path = results_dir / "windows_eval_runs.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["task_id", "app", "repeat", "success", "steps", "seconds", "stop_reason"])
        w.writeheader()
        w.writerows(rows)

    passed_n = sum(1 for r in rows if r["success"])
    out = {
        "mode": "live",
        "status": "completed",
        "runs_executed": len(rows),
        "passed": passed_n,
        "success_rate": round((passed_n / len(rows) * 100.0) if rows else 0.0, 1),
        "csv_path": str(csv_path),
        "probe": probe,
    }
    status_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Run experimental Phase 8 Windows Notepad & Explorer benchmark")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    res = run_windows_benchmark(repeats=args.repeats, dry_run=args.dry_run)
    print(json.dumps(res, indent=2))
    return 0 if res.get("status") == "completed" or args.dry_run else 2


if __name__ == "__main__":
    raise SystemExit(main())
