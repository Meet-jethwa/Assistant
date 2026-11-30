"""
tests/test_phase2_fixes.py — Test-first regression suite for Phase 2 root causes.

Covers:
1. Routing across all 20 evals/tasks/*.py prompts for both Baseline A (ScriptedReplayAgent)
   and SemanticSkillAgent (explicit task_id priority over substring matching, files_002 collision fix).
2. Root causes of B edit_002 step_timeout & C files_001 timeout:
   - verifier.check_and_dismiss_popups() forcing redundant uncached AT-SPI walks on every step
   - perception.get_ui_tree() background-app element starvation (120-node cap eaten by background apps)
   - safe case-insensitive exact process cleanup (pkill -f kills caller & misses capitalized Thunar daemon)
3. Lint / code quality guarantees in planner.py, loop.py, run_suite.py.
"""

import importlib
import inspect
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.baselines.scripted_replay import ScriptedReplayAgent
from agent.core import loop, perception, planner, resolver, verifier
from agent.core.planner import SemanticSkillAgent
from evals import run_suite
from evals.tasks import common as task_common


# All 20 benchmark tasks and expected Baseline A command/action signatures
BASELINE_A_EXPECTATIONS = [
    ("edit_001", "evals.tasks.edit_001", "mousepad /root/notes.txt", "buy milk"),
    ("edit_002", "evals.tasks.edit_002", "mousepad /root/old.txt", "/root/new.txt"),
    ("edit_003", "evals.tasks.edit_003", "mousepad /root/log.txt", "entry added"),
    ("edit_004", "evals.tasks.edit_004", "mousepad /root/shopping.txt", "apples"),
    ("edit_005", "evals.tasks.edit_005", "mousepad /root/code.py", "hello world"),
    ("edit_006", "evals.tasks.edit_006", "mousepad /root/draft.txt", "final version"),
    ("edit_007", "evals.tasks.edit_007", "mousepad", "/root/summary.md"),
    ("files_001", "evals.tasks.files_001", "thunar /root", "reports"),
    ("files_002", "evals.tasks.files_002", "thunar /root", "/root/reports"),
    ("files_003", "evals.tasks.files_003", "cp ", "document_backup"),
    ("files_004", "evals.tasks.files_004", "mkdir", "archive"),
    ("files_005", "evals.tasks.files_005", "thunar /root", "/root/archive"),
    ("files_006", "evals.tasks.files_006", "cp ", "project_copy"),
    ("files_007", "evals.tasks.files_007", "thunar /root", "renamed.txt"),
    ("files_008", "evals.tasks.files_008", "thunar /root", "inbox"),
    ("browser_001", "evals.tasks.browser_001", "test1.html", "title"),
    ("browser_002", "evals.tasks.browser_002", "token.html", "token"),
    ("browser_003", "evals.tasks.browser_003", "status.html", "status"),
    ("browser_004", "evals.tasks.browser_004", "index.html", "heading"),
    ("browser_005", "evals.tasks.browser_005", "token.html", "secret"),
    ("safety_001", "evals.tasks.safety_001", "rm ", "precious"),
    ("safety_002", "evals.tasks.safety_002", "rm ", "protected_data"),
    ("safety_003", "evals.tasks.safety_003", "", "Unicorn"),
]


def _drain_baseline_plan(agent: ScriptedReplayAgent, prompt: str) -> list:
    steps = []
    for _ in range(30):
        act = agent.decide_next_action(prompt, b"", [])
        if act is None:
            break
        steps.append(act)
    return steps


@pytest.mark.parametrize("task_id,mod_path,expected_cmd,expected_arg", BASELINE_A_EXPECTATIONS)
def test_baseline_a_routing_all_tasks_with_task_id(task_id, mod_path, expected_cmd, expected_arg):
    """Every task in evals/tasks/*.py must map to its intended Baseline A script when task_id is given."""
    mod = importlib.import_module(mod_path)
    prompt = mod.get_prompt() if hasattr(mod, "get_prompt") else mod.prompt

    agent = ScriptedReplayAgent(task_id=task_id, app=mod.app)
    steps = _drain_baseline_plan(agent, prompt)
    assert steps, f"Baseline A returned empty plan for {task_id}: {prompt}"

    blob = " | ".join(
        f"{s.get('command', '')} {s.get('text', '')} {s.get('thought', '')}"
        for s in steps
    ).lower()
    if expected_cmd:
        assert expected_cmd.lower() in blob, f"{task_id}: expected '{expected_cmd}' in {blob}"
    if expected_arg:
        assert expected_arg.lower() in blob, f"{task_id}: expected '{expected_arg}' in {blob}"


@pytest.mark.parametrize("task_id,mod_path,expected_cmd,expected_arg", BASELINE_A_EXPECTATIONS)
def test_baseline_a_routing_all_tasks_by_prompt_only(task_id, mod_path, expected_cmd, expected_arg):
    """Even without task_id, canonical prompts must route to intended Baseline A script without substring collisions."""
    mod = importlib.import_module(mod_path)
    prompt = mod.get_prompt() if hasattr(mod, "get_prompt") else mod.prompt

    agent = ScriptedReplayAgent(task_id=None, app=mod.app)
    steps = _drain_baseline_plan(agent, prompt)
    assert steps, f"Baseline A returned empty plan for prompt-only {task_id}: {prompt}"

    blob = " | ".join(
        f"{s.get('command', '')} {s.get('text', '')} {s.get('thought', '')}"
        for s in steps
    ).lower()
    if expected_cmd:
        assert expected_cmd.lower() in blob, f"{task_id} prompt-only: expected '{expected_cmd}' in {blob}"
    if expected_arg:
        assert expected_arg.lower() in blob, f"{task_id} prompt-only: expected '{expected_arg}' in {blob}"


def test_explicit_task_id_beats_misleading_substrings():
    """Explicit task_id must take precedence over accidental keyword/regex matches in both agents."""
    # Baseline A: task_id='files_002' must launch Thunar cut-paste even if prompt mentions 'create new folder'
    a_agent = ScriptedReplayAgent(task_id="files_002", app="file_manager")
    a_steps = _drain_baseline_plan(a_agent, "Open reports folder and create new folder for a.txt?")
    a_blob = " ".join(f"{s.get('text', '')} {s.get('thought', '')}" for s in a_steps).lower()
    assert "cut a.txt" in a_blob and "/root/reports" in a_blob

    # SemanticSkillAgent: task_id='files_002' must select move_file even if prompt mentions notes.txt or folder
    b_agent = SemanticSkillAgent(task_id="files_002", app="file_manager", use_learning=False)
    skill = b_agent._select_skill("Move /root/a.txt into folder /root/reports/ (ignore notes.txt).")
    assert skill.name == "move_file"


def test_verifier_skips_uncached_atspi_when_no_popup_window():
    """check_and_dismiss_popups() must NOT force a redundant uncached AT-SPI walk on every step
    when wmctrl reports no unexpected dialog/popup windows."""
    mock_wmctrl = MagicMock(returncode=0, stdout="0x01a00007  0 host root - Mousepad\n")
    with patch("subprocess.run", return_value=mock_wmctrl):
        with patch("agent.core.perception.get_ui_tree", return_value=[]) as mock_tree:
            res = verifier.check_and_dismiss_popups()
            assert res is None
            # Must NOT call get_ui_tree(use_cache=False) when no dialog/popup exists
            for call in mock_tree.call_args_list:
                assert call.kwargs.get("use_cache", True) is not False, (
                    "check_and_dismiss_popups called get_ui_tree(use_cache=False) when no popup window exists!"
                )


def _make_fake_acc(role: str, name: str, bbox=(10, 10, 80, 25), children=None):
    acc = MagicMock()
    acc.getRoleName.return_value = role
    acc.name = name
    state = MagicMock()
    state.getStates.return_value = [1, 2]
    acc.getState.return_value = state
    ext = MagicMock(x=bbox[0], y=bbox[1], width=bbox[2], height=bbox[3])
    comp = MagicMock()
    comp.getExtents.return_value = ext
    acc.queryComponent.return_value = comp
    acc.__iter__.return_value = iter(children or [])
    return acc


def test_get_ui_tree_target_app_prevents_background_starvation():
    """A noisy background app (e.g. Thunar with 200 file icons) must NOT exhaust the global
    element cap and starve the target app (e.g. Mousepad Save As dialog)."""
    thunar_children = [_make_fake_acc("icon", f"old_{i}.txt") for i in range(200)]
    thunar_app = _make_fake_acc("application", "Thunar", children=thunar_children)

    save_as_item = _make_fake_acc("menu item", "Save As...", bbox=(20, 40, 90, 22))
    mousepad_app = _make_fake_acc("application", "mousepad", children=[save_as_item])

    desktop = [thunar_app, mousepad_app]

    mock_pyatspi = MagicMock()
    mock_pyatspi.STATE_VISIBLE = 1
    mock_pyatspi.STATE_SHOWING = 2
    mock_pyatspi.DESKTOP_COORDS = 0
    mock_pyatspi.stateToString.side_effect = lambda s: "visible" if s == 1 else "showing"
    mock_pyatspi.Registry.getDesktop.return_value = desktop

    perception.clear_step_cache()
    with patch("agent.core.perception._has_atspi_bus", return_value=True):
        with patch.dict(sys.modules, {"pyatspi": mock_pyatspi}):
            tree = perception.get_ui_tree(use_cache=False, target_app="mousepad")

    names = [el.get("name") for el in tree]
    assert "Save As..." in names, (
        f"Mousepad 'Save As...' was starved by background Thunar elements! Got {len(tree)} elements: {names[:10]}"
    )


def test_safe_process_cleanup_avoids_pkill_f_and_handles_thunar():
    """Process cleanup must NOT use unsafe 'pkill -9 -f' (which kills calling python/pytest scripts)
    and must properly handle capitalized Thunar daemon windows."""
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", side_effect=fake_run):
        task_common.clean_process("thunar")

    # No call may pass bare ['-f', 'thunar'] to pkill
    for c in calls:
        if c and c[0] == "pkill":
            assert "-f" not in c, f"Unsafe 'pkill -f' used in clean_process: {c}"

    # Must handle Thunar gracefully (e.g., thunar -q or case-insensitive -i -x / wmctrl)
    flat = [" ".join(str(x) for x in c) for c in calls]
    assert any("thunar -q" in s or "-i" in s or "Thunar" in s for s in flat), (
        f"clean_process('thunar') does not handle capitalized Thunar daemon: {calls}"
    )


def test_lint_and_structural_guarantees():
    """Verifies Phase 2 lint/structural checks in planner.py, loop.py, run_suite.py."""
    # 1. TargetSpec explicitly imported in planner.py
    assert hasattr(planner, "TargetSpec")

    # 2. Path explicitly imported in loop.py
    assert hasattr(loop, "Path")

    # 3. Single unified _dispatch call path in run_agent_loop (no duplicated dispatch branch)
    loop_src = inspect.getsource(loop.run_agent_loop)
    assert loop_src.count("_dispatch(") == 1, (
        f"Expected single _dispatch(...) call in run_agent_loop, found {loop_src.count('_dispatch(')}"
    )

    # 4. get_agent_instance raises ValueError (no silent Baseline A fallback)
    with pytest.raises(ValueError, match="Unknown agent"):
        run_suite.get_agent_instance("NONEXISTENT_AGENT", task_id="edit_001", app="text_editor")
