"""
tests/test_phase8_windows.py — Cross-platform tests for Phase 8 DesktopBackend & WindowsUIA backend.
"""

import io
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.platform import DesktopBackend, LinuxX11Backend, WindowsUIABackend, get_backend
from agent.platform.windows_uia import map_uia_role, map_win_key
from agent.skills import windows_apps
from evals.run_windows_eval import TASK_MODULES, build_skill_for_windows_task
from evals.windows_tasks import win_explorer_001, win_explorer_002, win_notepad_001, win_notepad_002


def test_backend_factory_selection(monkeypatch):
    assert isinstance(get_backend("linux"), LinuxX11Backend)
    assert isinstance(get_backend("windows"), WindowsUIABackend)
    monkeypatch.setenv("AGENT_PLATFORM", "windows")
    assert isinstance(get_backend(), WindowsUIABackend)
    monkeypatch.setenv("AGENT_PLATFORM", "linux")
    assert isinstance(get_backend(), LinuxX11Backend)


def test_role_and_key_normalization():
    assert map_uia_role("Button") == "push button"
    assert map_uia_role("Document") == "text"
    assert map_uia_role("Edit") == "text"
    assert map_uia_role("MenuItem") == "menu item"
    assert map_win_key("Return") == "enter"
    assert map_win_key("Escape") == "esc"
    assert map_win_key("F2") == "f2"
    assert map_win_key("Control_L") == "ctrl"


def test_windows_backend_denormalize_and_safe_xy():
    backend = WindowsUIABackend()
    with patch.object(backend, "get_screen_resolution", return_value=(1920, 1080)):
        assert backend.denormalize_coords(500, 500) == (960, 540)
        assert backend.normalize_coords(960, 540) == (500, 500)
        assert backend._safe_xy(0, 0) == (1, 1)
        assert backend._safe_xy(5000, 5000) == (1918, 1078)


def test_windows_backend_screenshot_encoding_and_error():
    backend = WindowsUIABackend()
    fake_raw = MagicMock()
    fake_raw.size = (4, 4)
    fake_raw.bgra = b"\x00\xff\x00\xff" * 16

    fake_sct = MagicMock()
    fake_sct.monitors = [{"width": 4, "height": 4}, {"left": 0, "top": 0, "width": 4, "height": 4}]
    fake_sct.grab.return_value = fake_raw

    mock_mss_cm = MagicMock()
    mock_mss_cm.__enter__.return_value = fake_sct

    with patch("agent.platform.windows_uia.HAS_MSS", True), patch("agent.platform.windows_uia.mss") as mm:
        mm.MSS.return_value = mock_mss_cm
        png_bytes, b64 = backend.take_screenshot()
        img = Image.open(io.BytesIO(png_bytes))
        assert img.size == (4, 4)
        assert len(b64) > 0

        fake_sct.grab.side_effect = RuntimeError("BitBlt failed")
        with pytest.raises(RuntimeError, match="locked or non-interactive"):
            backend.take_screenshot()


def test_windows_backend_uia_tree_normalization():
    backend = WindowsUIABackend()

    rect_win = MagicMock(left=100, top=50)
    rect_win.width.return_value = 800
    rect_win.height.return_value = 600

    rect_edit = MagicMock(left=110, top=120)
    rect_edit.width.return_value = 780
    rect_edit.height.return_value = 500

    mock_edit = MagicMock()
    mock_edit.rectangle.return_value = rect_edit
    mock_edit.window_text.return_value = ""
    mock_edit.element_info.control_type = "Document"
    mock_edit.is_visible.return_value = True

    mock_win = MagicMock()
    mock_win.window_text.return_value = "Untitled - Notepad"
    mock_win.element_info.class_name = "Notepad"
    mock_win.element_info.control_type = "Window"
    mock_win.rectangle.return_value = rect_win
    mock_win.is_visible.return_value = True
    mock_win.descendants.return_value = [mock_edit]

    mock_desk = MagicMock()
    mock_desk.windows.return_value = [mock_win]

    with (
        patch("agent.platform.windows_uia.HAS_PYWINAUTO", True),
        patch("agent.platform.windows_uia.WinDesktop", return_value=mock_desk),
        patch.object(backend, "get_screen_resolution", return_value=(1920, 1080)),
    ):
        tree = backend.get_ui_tree(target_app="notepad")

    roles = [e["role"] for e in tree]
    assert "frame" in roles
    assert "text" in roles
    text_node = next(e for e in tree if e["role"] == "text")
    assert text_node["bbox"] == [110, 120, 780, 500]
    assert "windows/notepad/text" in text_node["path"]


def test_windows_backend_input_and_process_allowlist():
    backend = WindowsUIABackend()
    with (
        patch("agent.platform.windows_uia.HAS_PYAUTOGUI", True),
        patch("agent.platform.windows_uia.pyautogui") as mp,
        patch.object(backend, "get_screen_resolution", return_value=(1920, 1080)),
    ):
        assert backend.press_key("ctrl+shift+n")["ok"] is True
        mp.hotkey.assert_called_with("ctrl", "shift", "n")

        assert backend.press_key("Return")["ok"] is True
        mp.press.assert_called_with("enter")

        assert backend.click(100, 200)["ok"] is True
        mp.click.assert_called_with(100, 200, button="left")

    denied = backend.launch_process("powershell -Command Remove-Item foo")
    assert denied["ok"] is False
    assert "allowlist" in denied["error"].lower()

    with patch("agent.platform.windows_uia.subprocess.Popen") as mpopen:
        ok = backend.launch_process("notepad.exe")
        assert ok["ok"] is True
        mpopen.assert_called_once()


def test_actions_and_perception_delegate_when_windows_active(monkeypatch):
    monkeypatch.setenv("AGENT_PLATFORM", "windows")
    from agent.core import actions, perception

    fake_backend = MagicMock(spec=DesktopBackend)
    fake_backend.get_screen_resolution.return_value = (1920, 1080)
    fake_backend.click.return_value = {"ok": True}
    fake_backend.take_screenshot.return_value = (b"PNGDATA", "UE5H")
    fake_backend.get_ui_tree.return_value = [{"role": "text", "name": "", "bbox": [0, 0, 100, 100]}]

    with (
        patch("agent.platform.WindowsUIABackend", return_value=fake_backend),
    ):
        assert actions.get_screen_resolution() == (1920, 1080)
        assert actions.click(10, 20)["ok"] is True
        perception.clear_step_cache()
        assert perception.take_screenshot() == (b"PNGDATA", "UE5H")
        tree = perception.get_ui_tree(target_app="notepad")
        assert tree[0]["role"] == "text"


def test_windows_tasks_setup_checks_and_skill_builders(tmp_path):
    assert len(TASK_MODULES) == 4
    with patch("evals.windows_tasks.win_notepad_001.subprocess.run"), patch("evals.windows_tasks.win_notepad_002.subprocess.run"):
        # win_notepad_001
        win_notepad_001.setup(tmp_path)
        assert win_notepad_001.check(tmp_path) is False
        (tmp_path / "notes_win.txt").write_text("buy milk\n", encoding="utf-8")
        assert win_notepad_001.check(tmp_path) is True

        # win_notepad_002
        win_notepad_002.setup(tmp_path)
        assert win_notepad_002.check(tmp_path) is False
        (tmp_path / "log_win.txt").write_text("boot line\nverified line\n", encoding="utf-8")
        assert win_notepad_002.check(tmp_path) is True

    # win_explorer_001
    win_explorer_001.setup(tmp_path)
    assert win_explorer_001.check(tmp_path) is False
    (tmp_path / "reports_win").mkdir()
    assert win_explorer_001.check(tmp_path) is True

    # win_explorer_002
    win_explorer_002.setup(tmp_path)
    assert win_explorer_002.check(tmp_path) is False
    (tmp_path / "rename_me_win.txt").rename(tmp_path / "renamed_win.txt")
    assert win_explorer_002.check(tmp_path) is True

    from agent.core.planner import SemanticSkillAgent

    for mod in TASK_MODULES:
        sk = build_skill_for_windows_task(mod.id, tmp_path)
        assert sk.steps
        planner = SemanticSkillAgent(task_id=mod.id, app=mod.app, use_learning=False)
        planner.skill = sk
        with patch("agent.core.verifier.check_and_dismiss_popups", return_value=None):
            action = planner.decide_next_action(mod.prompt(tmp_path), b"PNG", [])
        assert action["action"] == "launch"
