"""
test_features_v2.py — Unit tests for:
1. Normalized Coordinates ([0, 1000] scale)
2. Playwright Web Automation Driver Interface
3. Backtracking & Recovery State Machine (RecoveryEngine)
4. Set-of-Marks Visual Grounding
"""

import os
import tempfile
import numpy as np
from unittest.mock import MagicMock, patch

from agent.core import actions, perception
from agent.core.loop import _execute_action
from agent.core.web_driver import BrowserAutomation
from agent.safety.guards import RecoveryEngine, StuckDetector


# ── 1. Normalized Coordinates ───────────────────────────────────────────────

def test_screen_resolution_and_coordinate_conversions():
    # get_screen_resolution() now raises RuntimeError when xdotool is absent.
    # In tests, we mock subprocess.check_output to return a known resolution.
    with patch("subprocess.check_output", return_value=b"1280 800"):
        w, h = actions.get_screen_resolution()
    assert w == 1280 and h == 800

    # All denormalize_coords tests use the mocked resolution.
    with patch("subprocess.check_output", return_value=b"1280 800"):
        x_px, y_px = actions.denormalize_coords(0, 0)
        assert x_px == 0 and y_px == 0

        x_px, y_px = actions.denormalize_coords(500, 500)
        assert abs(x_px - (w // 2)) <= 1
        assert abs(y_px - (h // 2)) <= 1

        x_px, y_px = actions.denormalize_coords(1000, 1000)
        assert x_px == w - 1
        assert y_px == h - 1

        # Clamping out-of-bound coordinates
        x_px_neg, y_px_neg = actions.denormalize_coords(-50, -100)
        assert x_px_neg == 0 and y_px_neg == 0

        x_px_over, y_px_over = actions.denormalize_coords(1500, 2000)
        assert x_px_over == w - 1 and y_px_over == h - 1

        # Roundtrip normalization
        x_norm, y_norm = actions.normalize_coords(w // 2, h // 2)
        assert abs(x_norm - 500) <= 2
        assert abs(y_norm - 500) <= 2


def test_normalize_bbox():
    # Explicit screen dimensions bypass live geometry query.
    bbox = perception.normalize_bbox(128, 80, 256, 160, screen_w=1280, screen_h=800)
    assert bbox["x_norm"] == 100
    assert bbox["y_norm"] == 100
    assert bbox["w_norm"] == 200
    assert bbox["h_norm"] == 200


def test_action_execution_with_normalized_coordinates(monkeypatch):
    mock_run = MagicMock(return_value={"ok": True})
    monkeypatch.setattr(actions, "_run_xdotool", mock_run)
    # Mock geometry so get_screen_resolution() doesn't need xdotool
    monkeypatch.setattr(actions, "get_screen_resolution", lambda: (1280, 800))

    # Click with normalized coords
    res_click = _execute_action({"action": "click", "x_norm": 500, "y_norm": 500})
    assert res_click["ok"] is True
    assert mock_run.called

    # Double click
    mock_run.reset_mock()
    res_dbl = _execute_action({"action": "double_click", "x_norm": 250, "y_norm": 250})
    assert res_dbl["ok"] is True
    assert mock_run.called

    # Mouse move
    mock_run.reset_mock()
    res_move = _execute_action({"action": "mouse_move", "x_norm": 750, "y_norm": 750})
    assert res_move["ok"] is True
    assert mock_run.called


# ── 2. Playwright Web Driver Interface ──────────────────────────────────────

def test_web_driver_interface():
    driver = BrowserAutomation(display=":1")
    assert driver.display == ":1"
    assert driver.page is None
    assert driver.browser is None

    # Before start, selectors safely return False
    assert driver.click_selector("#btn") is False
    assert driver.fill_input("#input", "test") is False
    assert driver.get_text("#title") is None

    # Close should not crash when not running
    driver.close()
    assert driver.page is None


# ── 3. Backtracking & Recovery State Machine ────────────────────────────────

def test_recovery_engine_tiers_and_reset():
    engine = RecoveryEngine(max_retries=3)
    assert engine.attempts == 0

    mock_actions = MagicMock()
    mock_actions.press_key = MagicMock(return_value={"ok": True})
    mock_actions.execute_click = MagicMock(return_value={"ok": True})
    mock_actions.key_chord = MagicMock(return_value={"ok": True})

    # Tier 1: ESC
    tier1 = engine.execute_recovery_step(mock_actions)
    assert tier1 == "RECOVERY_ESC_PRESSED"
    assert engine.attempts == 1
    mock_actions.press_key.assert_called_with("Escape")

    # Tier 2: Neutral focus
    tier2 = engine.execute_recovery_step(mock_actions)
    assert tier2 == "RECOVERY_NEUTRAL_FOCUS"
    assert engine.attempts == 2
    mock_actions.execute_click.assert_called_with(950, 50)

    # Tier 3: Alt+Tab
    tier3 = engine.execute_recovery_step(mock_actions)
    assert tier3 == "RECOVERY_ALT_TAB"
    assert engine.attempts == 3
    mock_actions.key_chord.assert_called_with("alt+Tab")

    # Max retries exceeded
    tier4 = engine.execute_recovery_step(mock_actions)
    assert tier4 == "RECOVERY_FAILED"
    assert engine.attempts == 4

    # Reset
    engine.reset()
    assert engine.attempts == 0


def test_stuck_detector_history_reset():
    detector = StuckDetector(threshold_steps=3)
    mock_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + b"\x00" * 30

    detector.check(mock_png)
    detector.check(mock_png)
    assert len(detector.history_hashes) == 2

    detector.reset_history()
    assert len(detector.history_hashes) == 0

    # Next checks should not trigger stuck prematurely
    stuck, _ = detector.check(mock_png)
    assert stuck is False


# ── 4. Set-of-Marks Overlay ────────────────────────────────────────────────

def test_generate_set_of_marks():
    import cv2  # type: ignore

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_img = tmp.name

    try:
        # Create a blank 400x300 image
        blank = np.zeros((300, 400, 3), dtype=np.uint8)
        cv2.imwrite(tmp_img, blank)

        elements = [
            {"name": "btn1", "bbox": [50, 60, 100, 40]},
            {"name": "input2", "x": 180, "y": 60, "width": 120, "height": 40},
        ]

        som_path, mark_map = perception.generate_set_of_marks(tmp_img, elements)
        assert os.path.exists(som_path)
        assert len(mark_map) == 2

        # Element 1 center: 50 + 50 = 100, 60 + 20 = 80
        assert mark_map[1] == (100, 80)
        # Element 2 center: 180 + 60 = 240, 60 + 20 = 80
        assert mark_map[2] == (240, 80)

        # Output image should be readable
        tagged_img = cv2.imread(som_path)
        assert tagged_img is not None
        assert tagged_img.shape == (300, 400, 3)

    finally:
        if os.path.exists(tmp_img):
            os.remove(tmp_img)
        som_cand = tmp_img.replace(".png", "_som.png")
        if os.path.exists(som_cand):
            os.remove(som_cand)


# ── 5. Active Recovery Engine execute_recovery & Fallback Elements ──────────

def test_execute_recovery_method():
    engine = RecoveryEngine(max_retries=3)
    mock_actions = MagicMock()

    # Attempt 1: ESC
    assert engine.execute_recovery(mock_actions) == "RECOVERY_ESC"
    mock_actions.press_key.assert_called_with("Escape")

    # Attempt 2: Neutral Click
    assert engine.execute_recovery(mock_actions) == "RECOVERY_NEUTRAL_CLICK"
    mock_actions.execute_click.assert_called_with(950, 50)

    # Attempt 3: Alt+Tab
    assert engine.execute_recovery(mock_actions) == "RECOVERY_ALT_TAB"
    mock_actions.key_chord.assert_called_with("alt+Tab")

    # Attempt 4: Exhausted
    assert engine.execute_recovery(mock_actions) == "RECOVERY_EXHAUSTED"


def test_visual_contour_extraction_and_unified_elements():
    import cv2  # type: ignore
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_img = tmp.name

    try:
        # Create an image with a clear white rectangle on black background
        canvas = np.zeros((400, 500, 3), dtype=np.uint8)
        cv2.rectangle(canvas, (50, 60), (180, 140), (255, 255, 255), -1)
        cv2.imwrite(tmp_img, canvas)

        boxes = perception.extract_visual_bounding_boxes(tmp_img)
        assert isinstance(boxes, list)
        assert len(boxes) >= 1
        assert "x" in boxes[0] and "w" in boxes[0]

        unified = perception.get_unified_elements(tmp_img)
        assert isinstance(unified, list)
    finally:
        if os.path.exists(tmp_img):
            os.remove(tmp_img)


def test_dict_normalize_bbox():
    # Test dict input signature
    b_dict = {"x": 200, "y": 100, "w": 400, "h": 200}
    norm = perception.normalize_bbox(b_dict, screen_w=1000, screen_h=1000)
    assert norm["x_norm"] == 200
    assert norm["y_norm"] == 100
    assert norm["w_norm"] == 400
    assert norm["h_norm"] == 200


def test_memory_distill_and_perturbed_promotion():
    from agent.memory.distill import parameterize_action, distill_skill_card
    from agent.memory.promote import generate_task_variation, run_promotion_gate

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

