"""
future/voice/tests/test_memory_distill.py — Unit tests for skill distillation
moved out of tests/test_features_v2.py during Phase 1 cleanup.
"""

from agent.memory.distill import parameterize_action, distill_skill_card
from agent.memory.promote import generate_task_variation, run_promotion_gate


def test_memory_distill_and_perturbed_promotion():
    # Parameterize template variables
    action = {"type": "type", "text": "notes.txt"}
    parameterized = parameterize_action(action, {"FILE_NAME": "notes.txt"})
    assert parameterized["text"] == "{{FILE_NAME}}"

    card = distill_skill_card("save_doc", "Mousepad", ["Press ctrl+s", "Type {{FILE_NAME}}"], {"FILE_NAME": "test.txt"})
    assert card["name"] == "save_doc"
    assert "FILE_NAME" in card["variables"]

    # Perturbed task generation
    base = {"filename": "doc.txt", "text": "hello"}
    v1 = generate_task_variation(base, 1)
    v2 = generate_task_variation(base, 2)
    assert v1["filename"] != base["filename"]
    assert v1["filename"] != v2["filename"]

    # Promotion gate
    promoted = run_promotion_gate(card, base)
    assert promoted is True
