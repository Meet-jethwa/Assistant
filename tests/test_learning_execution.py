"""
tests/test_learning_execution.py — Verifies that learning actively modifies agent decision traces.

Proves:
1. SemanticSkillAgent(use_learning=True) actively consults locator memory, timing calibration,
   and strategy bandit, logging 'learned_item_used' in its decisions.
2. Control agent (use_learning=False) does not use learned items and retains default static parameters.
3. Decisions between learning and control diverge on the exact same task scenario.
4. Active items in KnowledgeStore transition properly through candidate -> active -> retired lifecycle.
"""

import sys
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.core.planner import SemanticSkillAgent
from agent.learning.store import KnowledgeItem, KnowledgeStore
from agent.learning.locator_memory import LocatorMemory
from agent.learning.timing import TimingCalibrator
from agent.skills.base import Skill, Step
from agent.core.resolver import TargetSpec, ResolvedElement


def test_learning_vs_control_timing_divergence(tmp_path):
    """Verifies that calibrated wait timing modifies the action duration in learning mode only."""
    store_file = tmp_path / "test_store.json"
    store = KnowledgeStore(store_path=str(store_file))

    # Seed an active calibrated timing item for "wait_for_window" in text_editor
    store.items["timing_text_editor_latency_wait_for_window"] = KnowledgeItem(
        id="timing_text_editor_latency_wait_for_window",
        type="timing",
        app="text_editor",
        key="latency_wait_for_window",
        value={"calibrated_wait": 3.75},
        status="active",
    )
    store.save()

    # Custom test skill with a wait step
    test_skill = Skill(
        name="test_timing_skill",
        description="Testing timing calibration",
        steps=[
            Step(name="wait_for_window", action_type="wait", default_wait=1.0),
        ],
    )

    agent_learning = SemanticSkillAgent(task_id="edit_001", app="text_editor", use_learning=True, store=store)
    agent_learning.skill = test_skill

    agent_control = SemanticSkillAgent(task_id="edit_001", app="text_editor", use_learning=False)
    agent_control.skill = Skill(
        name="test_timing_skill",
        description="Testing timing calibration",
        steps=[
            Step(name="wait_for_window", action_type="wait", default_wait=1.0),
        ],
    )

    # Execute step on both agents
    dec_learning = agent_learning.decide_next_action("prompt", b"", [])
    dec_control = agent_control.decide_next_action("prompt", b"", [])

    assert dec_learning is not None
    assert dec_control is not None

    # Control must use static default 1.0s
    assert dec_control["duration"] == 1.0
    assert "learned_item_used" not in dec_control

    # Learning agent must use calibrated 3.75s and log learned_item_used
    assert dec_learning["duration"] == 3.75
    assert dec_learning["learned_item_used"] == {
        "type": "timing",
        "key": "latency_wait_for_window",
        "value": 3.75,
    }


def test_learning_vs_control_bandit_shortcut_divergence(tmp_path):
    """Verifies that strategy bandit chooses alternative shortcuts when reinforced."""
    store_file = tmp_path / "test_store.json"
    store = KnowledgeStore(store_path=str(store_file))

    test_skill_learning = Skill(
        name="test_save_skill",
        description="Save file via dialog or shortcut",
        steps=[
            Step(
                name="save_step",
                action_type="click",
                target=TargetSpec(name="Save"),
                alternative_strategy="ctrl+s",
            ),
        ],
    )
    test_skill_control = Skill(
        name="test_save_skill",
        description="Save file via dialog or shortcut",
        steps=[
            Step(
                name="save_step",
                action_type="click",
                target=TargetSpec(name="Save"),
                alternative_strategy="ctrl+s",
            ),
        ],
    )

    agent_learning = SemanticSkillAgent(task_id="edit_001", app="text_editor", use_learning=True, store=store)
    agent_learning.skill = test_skill_learning
    # Reinforce shortcut arm in bandit
    agent_learning.bandit.arms["shortcut"] = {"trials": 10, "successes": 10.0, "total_steps": 10.0}
    agent_learning.bandit.arms["semantic_click"] = {"trials": 10, "successes": 0.0, "total_steps": 50.0}

    agent_control = SemanticSkillAgent(task_id="edit_001", app="text_editor", use_learning=False)
    agent_control.skill = test_skill_control

    # Mock resolver resolving the target button
    mock_resolved = ResolvedElement(
        center_x=200, center_y=100, bbox=[190, 90, 20, 20],
        strategy_used="atspi_exact", confidence=1.0,
    )
    with patch("agent.core.resolver.resolve", return_value=mock_resolved):
        dec_control = agent_control.decide_next_action("prompt", b"", [])
        dec_learning = agent_learning.decide_next_action("prompt", b"", [])

    # Control attempts click resolution
    assert dec_control["action"] == "click"
    assert dec_control["coordinate"] == [200, 100]

    # Learning bandit selects shortcut key directly
    assert dec_learning["action"] == "key"
    assert dec_learning["text"] == "ctrl+s"
    assert dec_learning["learned_item_used"]["type"] == "bandit_arm"
    assert dec_learning["learned_item_used"]["value"] == "shortcut"


def test_locator_memory_lifecycle(tmp_path):
    """Verifies that locator memory promotes candidate to active after 3 successes and retires after failures."""
    store_file = tmp_path / "test_store.json"
    store = KnowledgeStore(store_path=str(store_file))
    mem = LocatorMemory(store=store)

    app = "file_manager"
    key = "file_manager_new_folder"

    # Step 1: First success creates a candidate
    mem.record_success(app, key, winning_strategy="atspi_exact", confidence=1.0, run_id="run_1")
    item = store.items.get(f"locator_{app}_{key}_run_1") or list(store.items.values())[0]
    assert item.status == "candidate"
    assert store.find_active("locator", app, key) is None

    # Step 2: 2nd and 3rd successes promote candidate to active
    mem.record_success(app, key, winning_strategy="atspi_exact", confidence=1.0, run_id="run_2")
    mem.record_success(app, key, winning_strategy="atspi_exact", confidence=1.0, run_id="run_3")
    active_item = store.find_active("locator", app, key)
    assert active_item is not None
    assert active_item.status == "active"
    assert mem.get_preferred_strategy(app, key) == "atspi_exact"

    # Step 3: Repeated failures retire the active item
    mem.record_failure(app, key, failed_strategy="atspi_exact", run_id="run_4")
    mem.record_failure(app, key, failed_strategy="atspi_exact", run_id="run_5")
    assert store.find_active("locator", app, key) is None
    assert active_item.status == "retired"


def test_timing_calibrator_p90(tmp_path):
    """Verifies that timing calibrator calculates p90 + safety margin across observations."""
    store_file = tmp_path / "test_store.json"
    store = KnowledgeStore(store_path=str(store_file))
    calibrator = TimingCalibrator(store=store)

    app = "browser"
    op = "page_load"

    # Record 4 latencies: [1.0, 1.2, 1.5, 2.0]
    calibrator.record_latency(app, op, 1.0)
    calibrator.record_latency(app, op, 1.2)
    calibrator.record_latency(app, op, 1.5)
    calibrator.record_latency(app, op, 2.0)

    wait = calibrator.get_wait_time(app, op, default_wait=0.5)
    assert wait > 1.8  # p90 of [1.0, 1.2, 1.5, 2.0] is ~1.85 + 0.3 margin = ~2.15
    active_item = store.find_active("timing", app, f"latency_{op}")
    assert active_item is not None
    assert active_item.status == "active"


def test_bandit_persists_across_agent_instances(tmp_path):
    """Verifies bandit trials survive across SemanticSkillAgent instances via KnowledgeStore."""
    store_file = tmp_path / "bandit_store.json"
    store1 = KnowledgeStore(store_path=str(store_file))
    agent1 = SemanticSkillAgent(task_id="edit_001", app="text_editor", use_learning=True, store=store1)

    target_key = "text_editor_Save"
    ctx_key = f"{target_key}_arm"
    # Simulate exploration outcomes in run 1 & 2
    agent1.bandit.update("semantic_click", success=False, steps=2, context_key=ctx_key)
    agent1.bandit.update("shortcut", success=True, steps=1, context_key=ctx_key)
    agent1.bandit.update("shortcut", success=True, steps=1, context_key=ctx_key)

    # Fresh agent loading from the same KnowledgeStore on disk
    store2 = KnowledgeStore(store_path=str(store_file))
    agent2 = SemanticSkillAgent(task_id="edit_001", app="text_editor", use_learning=True, store=store2)
    chosen = agent2.bandit.select_arm(["semantic_click", "shortcut"], context_key=ctx_key)
    assert chosen == "shortcut"


def test_gui_skills_integrity():
    """Ensures edit_002 includes dialog waits and files_001 does not cheat with mkdir -p."""
    from agent.skills import editor, files

    save_as = editor.build_save_as_skill("/root/old.txt", "/root/new.txt")
    step_names = [s.name for s in save_as.steps]
    assert "wait_save_dialog" in step_names
    assert step_names.index("wait_save_dialog") > step_names.index("trigger_save_as")
    assert step_names.index("enter_new_path") > step_names.index("wait_save_dialog")
    assert "wait_for_disk_write" in step_names

    create_folder = files.build_create_folder_skill("/root/reports")
    for st in create_folder.steps:
        assert "mkdir" not in (st.text_payload or ""), "GUI create_folder skill must not shell-bypass via mkdir"
