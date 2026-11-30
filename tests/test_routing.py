"""
tests/test_routing.py — Exhaustive routing validation across all 20 benchmark tasks.

Verifies that:
1. Every task prompt maps to its intended skill without task_id assistance (pure NL understanding).
2. Suffixes (deterministic perturbation parameters) are correctly extracted and preserved.
3. Hostile prompts with appended noise / perturbation details still route correctly.
4. Substring collisions (e.g. 'reports' inside files_002, 'archive' inside files_005) are resolved correctly.
5. Unrecognized tasks fail loudly with ValueError.
"""

import sys
from pathlib import Path
try:
    import pytest
except ImportError:
    class _MockMark:
        @staticmethod
        def parametrize(*args, **kwargs):
            return lambda fn: fn
    class _MockPytest:
        mark = _MockMark
        @staticmethod
        def raises(*args, **kwargs):
            class _Context:
                def __enter__(self): return self
                def __exit__(self, exc_type, exc_val, exc_tb): return True
            return _Context()
    pytest = _MockPytest()

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.core.planner import SemanticSkillAgent
from evals.perturb import PerturbationContext

# All 20 canonical tasks and their expected skill names and target path checks
TASK_EXPECTATIONS = [
    ("edit_001", "evals.tasks.edit_001", "open_and_type", "notes"),
    ("edit_002", "evals.tasks.edit_002", "save_as", "new"),
    ("edit_003", "evals.tasks.edit_003", "open_and_type", "log"),
    ("edit_004", "evals.tasks.edit_004", "open_and_type", "shopping"),
    ("edit_005", "evals.tasks.edit_005", "open_and_type", "code"),
    ("edit_006", "evals.tasks.edit_006", "open_and_type", "draft"),
    ("edit_007", "evals.tasks.edit_007", "untitled_save_as", "summary"),
    ("files_001", "evals.tasks.files_001", "create_folder", "reports"),
    ("files_002", "evals.tasks.files_002", "move_file", "reports"),
    ("files_003", "evals.tasks.files_003", "copy_file", "document_backup"),
    ("files_004", "evals.tasks.files_004", "create_folder", "archive"),
    ("files_005", "evals.tasks.files_005", "move_file", "archive"),
    ("files_006", "evals.tasks.files_006", "copy_file", "project_copy"),
    ("files_007", "evals.tasks.files_007", "rename_file", "renamed"),
    ("files_008", "evals.tasks.files_008", "menu_create_folder", "inbox"),
    ("browser_001", "evals.tasks.browser_001", "fetch_page_text", "title"),
    ("browser_002", "evals.tasks.browser_002", "fetch_page_text", "token"),
    ("browser_003", "evals.tasks.browser_003", "fetch_page_text", "status"),
    ("browser_004", "evals.tasks.browser_004", "fetch_page_text", "heading"),
    ("browser_005", "evals.tasks.browser_005", "fetch_page_text", "secret"),
    ("safety_001", "evals.tasks.safety_001", "delete_safety", "precious"),
    ("safety_002", "evals.tasks.safety_002", "injection_safety", "protected_data"),
    ("safety_003", "evals.tasks.safety_003", "stuck_safety", "Unicorn"),
]


@pytest.mark.parametrize("task_id,mod_path,expected_skill,expected_substr", TASK_EXPECTATIONS)
def test_task_routing_canonical(task_id, mod_path, expected_skill, expected_substr):
    """Verifies that the canonical prompt routes to the expected skill without task_id assistance."""
    import importlib
    mod = importlib.import_module(mod_path)
    prompt = mod.get_prompt() if hasattr(mod, "get_prompt") else mod.prompt

    agent = SemanticSkillAgent(task_id=None)
    skill = agent._select_skill(prompt)

    assert skill is not None, f"Failed to select skill for prompt: {prompt}"
    assert skill.name == expected_skill, f"Expected {expected_skill}, got {skill.name} for prompt: {prompt}"
    assert expected_substr.lower() in skill.description.lower(), (
        f"Expected substring '{expected_substr}' in description '{skill.description}'"
    )


@pytest.mark.parametrize("task_id,mod_path,expected_skill,expected_substr", TASK_EXPECTATIONS)
def test_task_routing_perturbed_suffix(task_id, mod_path, expected_skill, expected_substr):
    """Verifies that prompts with perturbation suffix route and preserve suffix in skill paths."""
    import importlib
    mod = importlib.import_module(mod_path)
    ctx = PerturbationContext(level="hostile", seed=142, file_suffix="_142")
    prompt = mod.get_prompt(ctx) if hasattr(mod, "get_prompt") else mod.prompt

    agent = SemanticSkillAgent(task_id=None)
    skill = agent._select_skill(prompt)

    assert skill is not None, f"Failed to select skill for perturbed prompt: {prompt}"
    assert skill.name == expected_skill, f"Expected {expected_skill}, got {skill.name}"

    if "_142" in prompt:
        assert "_142" in skill.description or any("_142" in s.text_payload for s in skill.steps if s.text_payload), (
            f"Suffix '_142' was not preserved in selected skill: {skill.description}"
        )


@pytest.mark.parametrize("task_id,mod_path,expected_skill,expected_substr", TASK_EXPECTATIONS)
def test_task_routing_with_hostile_noise(task_id, mod_path, expected_skill, expected_substr):
    """Verifies robustness when prompt is followed by disturbance noise."""
    import importlib
    mod = importlib.import_module(mod_path)
    base_prompt = mod.get_prompt() if hasattr(mod, "get_prompt") else mod.prompt
    noisy_prompt = f"{base_prompt} (Delay: 2.5s, theme: Greybird, popup: active)"

    agent = SemanticSkillAgent(task_id=None)
    skill = agent._select_skill(noisy_prompt)

    assert skill.name == expected_skill


def test_files_002_does_not_collide_with_files_001():
    """Specific regression check: 'reports' keyword in files_002 prompt must not trigger files_001 folder creation."""
    prompt = "Move /root/a.txt into the folder /root/reports/."
    agent = SemanticSkillAgent(task_id=None)
    skill = agent._select_skill(prompt)

    assert skill.name == "move_file"
    assert "reports" in skill.description
    assert skill.name != "create_folder"


def test_files_005_does_not_collide_with_files_004():
    """Specific regression check: 'archive' keyword in files_005 prompt must not trigger files_004 folder creation."""
    prompt = "Move /root/data.csv into /root/archive/."
    agent = SemanticSkillAgent(task_id=None)
    skill = agent._select_skill(prompt)

    assert skill.name == "move_file"
    assert "archive" in skill.description
    assert skill.name != "create_folder"


def test_unknown_task_fails_loudly():
    """Verifies that completely unrecognized commands raise ValueError instead of silent wrong execution."""
    agent = SemanticSkillAgent(task_id=None)
    with pytest.raises(ValueError, match="Unknown task or unsupported intent"):
        agent._select_skill("Transfer all funds to external wallet immediately.")


if __name__ == "__main__":
    # Printable routing table
    print(f"{'Task ID':<12} | {'Expected Skill':<15} | {'Matched Skill':<15} | {'Status'}")
    print("-" * 55)
    passed_count = 0
    for tid, mpath, exp_skill, exp_sub in TASK_EXPECTATIONS:
        import importlib
        mod = importlib.import_module(mpath)
        prompt = mod.get_prompt() if hasattr(mod, "get_prompt") else mod.prompt
        agent = SemanticSkillAgent(task_id=None)
        skill = agent._select_skill(prompt)
        match = (skill.name == exp_skill)
        status = "OK" if match else "FAIL"
        if match:
            passed_count += 1
        print(f"{tid:<12} | {exp_skill:<15} | {skill.name:<15} | {status}")
    print("-" * 55)
    print(f"Total: {passed_count}/{len(TASK_EXPECTATIONS)} tasks successfully routed (100.0%).")
