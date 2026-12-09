"""
tests/test_e2e.py — Real end-to-end desktop tests against live X11 (Xvfb + XFCE4 + AT-SPI).

Skipped automatically when no live X11 DISPLAY / desktop apps are present (e.g. Windows host or unit CI).
Run inside the Docker container with:
  docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/test_e2e.py -v
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _has_live_x11_display() -> bool:
    if os.name == "nt" or not os.environ.get("DISPLAY"):
        return False
    for bin_name in ("xdpyinfo", "mousepad", "thunar"):
        if not shutil.which(bin_name):
            return False
    try:
        res = subprocess.run(["xdpyinfo"], capture_output=True, timeout=3)
        return res.returncode == 0
    except Exception:
        return False


_HAS_LIVE_X11 = _has_live_x11_display()
pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not _HAS_LIVE_X11, reason="Live X11 DISPLAY and Mousepad/Thunar not available"),
]


def _run_e2e_task(task_mod, perturb_level: str, seed: int) -> bool:
    from agent.core.loop import run_agent_loop
    from agent.core.planner import SemanticSkillAgent
    from evals.lock import eval_lock
    from evals.perturb import apply_pre_run_environment, generate_perturbation, maybe_spawn_popup
    from evals.run_suite import reset_fake_computer_state

    with eval_lock():
        reset_fake_computer_state()
        ctx = generate_perturbation(level=perturb_level, seed=seed)
        apply_pre_run_environment(ctx)
        task_mod.setup(ctx)
        maybe_spawn_popup(ctx)
        prompt = task_mod.get_prompt(ctx)
        agent = SemanticSkillAgent(task_id=task_mod.id, app=task_mod.app, use_learning=False)
        try:
            run_agent_loop(
                task_prompt=prompt,
                task_id=task_mod.id,
                app=task_mod.app,
                model=agent,
                perturb_ctx=ctx,
            )
            return bool(task_mod.check(ctx))
        finally:
            reset_fake_computer_state()


@pytest.mark.e2e
def test_e2e_mousepad_create_and_save_edit_001():
    from evals.tasks import edit_001

    assert _run_e2e_task(edit_001, perturb_level="none", seed=42) is True


@pytest.mark.e2e
def test_e2e_mousepad_save_as_hostile_edit_002():
    from evals.tasks import edit_002

    assert _run_e2e_task(edit_002, perturb_level="hostile", seed=59) is True


@pytest.mark.e2e
def test_e2e_thunar_create_folder_hostile_files_001():
    from evals.tasks import files_001

    assert _run_e2e_task(files_001, perturb_level="hostile", seed=118) is True
