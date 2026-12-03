# Phase 8 Experiment: Windows UI Automation Port (`feat/phase8-windows`)

> Experimental branch off `main`. Kept intentionally off `main` until live interactive Windows session runs complete.

---

## 1. OS Abstraction Layer (`agent/platform/`)
Rather than duplicating `agent/core/`, OS-specific primitives now sit behind `DesktopBackend` (`agent/platform/base.py`):

| Component | Linux X11 Backend (`linux_x11.py`) | Windows UIA Backend (`windows_uia.py`) |
|---|---|---|
| **Geometry & Capture** | `xdotool getdisplaygeometry`, `scrot` | `mss.MSS()` (`monitors[1]`) -> PNG + base64 |
| **Accessibility DOM** | `pyatspi` D-Bus AT-SPI + `wmctrl -lG` | `pywinauto.Desktop(backend="uia")` (`_UIA_ROLE_MAP`) |
| **Input Synthesis** | `xdotool` click/type/key chords | `pyautogui` (normalized keys + corner-failsafe clamp) |
| **App Launching** | Container skill commands | Allowlisted executables only (`notepad.exe`, `explorer.exe`, `shell=False`) |

Setting `AGENT_PLATFORM=windows` delegates `agent/core/actions.py`, `agent/core/perception.py`, and `agent/core/loop.py` `launch` actions to `WindowsUIABackend`, preserving all existing Linux paths unchanged when unset.

## 2. Experimental Windows Tasks (`evals/windows_tasks/`)
- `win_notepad_001`: Launch `notepad.exe`, resolve editable UIA `text` widget, type `'buy milk'`, Save As `notes_win.txt`.
- `win_notepad_002`: Open pre-seeded `log_win.txt`, append `'verified line'`, save (`ctrl+s`).
- `win_explorer_001`: Open `explorer.exe` in temp workspace, `ctrl+shift+n`, create folder `reports_win`.
- `win_explorer_002`: Open `explorer.exe` in temp workspace, type-select `rename_me_win.txt`, press `F2`, rename to `renamed_win.txt`.

## 3. Honest Verification & Environment Blocker Status
- **Unit & Integration Tests:** Tested backend factory selection, UIA role/key normalization, `[0, 1000]` math, corner-safe clamping, `mss` BGRA->PNG conversion + error handling, `pywinauto` UIA tree normalization, executable allowlisting, `actions`/`perception` delegation, and all 4 Notepad/Explorer task `setup()`/`check()` functions in `tests/test_phase8_windows.py`.
- **Live Desktop Probe Outcome (`evals/run_windows_eval.py`):**
  - `pyautogui.size()` & `mss.MSS().monitors` detected `(1920, 1080)`.
  - However, inside the background automation shell session, `mss` `BitBlt` raised `ScreenShotError` and `pywinauto.Desktop(backend="uia").windows()` returned `0` windows (`blocked_non_interactive_session` — locked or non-interactive workstation desktop).
  - Consequently, **0 live Notepad/Explorer GUI runs executed here**, and `results/windows_eval_status.json` records this blocker honestly rather than simulating passes. Run `python evals/run_windows_eval.py --repeats 3` directly from an unlocked, interactive Windows desktop terminal to gather live scores.
