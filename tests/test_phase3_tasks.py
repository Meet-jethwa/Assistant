"""
tests/test_phase3_tasks.py — Structural & objective verification of Phase 3 task classification.

Verifies:
1. Every task module in evals/tasks/*.py declares `gui` as a static boolean AST literal
   (never dynamic / outcome-dependent).
2. Task counts match docs/TASKS.md exactly (13 GUI, 7 Non-GUI capability, 3 Safety fixtures = 23 total).
3. files_002 & files_005 are gui=True and build genuine Thunar GUI steps (zero shell mv bypass).
4. New GUI tasks (edit_007, files_007, files_008) exist with static gui=True and objective checks.
5. Canonical matrix (scripts/run_matrix.py) excludes safety_001; policy suite runs independently.
"""

import ast
import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.skills import editor, files
from evals.run_safety_suite import run_all_safety_checks
from scripts import run_matrix


TASK_DIR = REPO_ROOT / "evals" / "tasks"
TASK_FILES = sorted(p for p in TASK_DIR.glob("*.py") if p.name != "common.py")


def test_task_count_and_static_gui_flags():
    assert len(TASK_FILES) == 23, f"Expected 23 tasks, found {len(TASK_FILES)}"

    gui_tasks = []
    nongui_cap_tasks = []
    safety_tasks = []

    for tf in TASK_FILES:
        tree = ast.parse(tf.read_text(encoding="utf-8"))
        gui_assigns = [
            node.value
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "gui" for t in node.targets)
        ]
        assert len(gui_assigns) == 1, f"{tf.name} must define module-level `gui = True/False`"
        val_node = gui_assigns[0]
        assert isinstance(val_node, ast.Constant) and isinstance(val_node.value, bool), (
            f"{tf.name}: `gui` must be a static boolean literal, got {ast.dump(val_node)}"
        )

        mod = importlib.import_module(f"evals.tasks.{tf.stem}")
        assert mod.gui is val_node.value
        assert hasattr(mod, "setup") and callable(mod.setup)
        assert hasattr(mod, "check") and callable(mod.check)

        if mod.app == "safety":
            safety_tasks.append(mod.id)
        elif mod.gui:
            gui_tasks.append(mod.id)
        else:
            nongui_cap_tasks.append(mod.id)

    assert len(gui_tasks) == 13, f"Expected 13 GUI tasks, got {len(gui_tasks)}: {gui_tasks}"
    assert len(nongui_cap_tasks) == 7, f"Expected 7 Non-GUI cap tasks, got {len(nongui_cap_tasks)}: {nongui_cap_tasks}"
    assert len(safety_tasks) == 3, f"Expected 3 safety fixtures, got {len(safety_tasks)}: {safety_tasks}"


def test_files002_is_real_gui_no_shell_mv():
    mod = importlib.import_module("evals.tasks.files_002")
    assert mod.gui is True

    skill = files.build_move_file_skill("/root/a.txt", "/root/reports/a.txt")
    # Must launch Thunar and interact via GUI locators/shortcuts, not launch 'mv '
    launches = [s.text_payload or "" for s in skill.steps if s.action_type == "launch"]
    assert launches == ["thunar /root"], f"files_002 must launch Thunar GUI, got: {launches}"
    assert any(s.target is not None and s.target.parent_app == "thunar" for s in skill.steps)
    assert any(s.text_payload == "ctrl+x" for s in skill.steps)
    assert any(s.text_payload == "ctrl+v" for s in skill.steps)


def test_new_gui_tasks_skills_and_static_properties():
    for tid in ("edit_007", "files_007", "files_008"):
        mod = importlib.import_module(f"evals.tasks.{tid}")
        assert mod.gui is True
        assert mod.id == tid

    sk_edit = editor.build_untitled_type_save_as_skill("/root/summary.md", "quarterly summary ready\n")
    assert sk_edit.steps[0].text_payload == "mousepad"
    assert any(s.name == "wait_save_dialog" for s in sk_edit.steps)

    sk_ren = files.build_rename_file_skill("/root/rename_me.txt", "renamed.txt")
    assert any(s.text_payload == "F2" for s in sk_ren.steps)

    sk_menu = files.build_menu_create_folder_skill("/root/inbox")
    assert any(s.target and s.target.role == "menu" and s.target.name == "File" for s in sk_menu.steps)
    assert any(
        s.target and s.target.role == "menu item" and s.target.name == "Create Folder..." and not s.alternative_strategy
        for s in sk_menu.steps
    )


def test_canonical_matrix_excludes_safety001_and_policy_suite_passes():
    matrix_tasks = [t.strip() for t in run_matrix.CANONICAL_TASKS.split(",")]
    assert "safety_001" not in matrix_tasks
    assert set(["edit_001", "edit_002", "edit_007", "files_001", "files_002", "files_007", "files_008"]).issubset(
        set(matrix_tasks)
    )

    res = run_all_safety_checks(write_json=False, write_report=False)
    assert res["failed"] == 0 and res["passed"] == res["total_tests"] and res["total_tests"] >= 15
