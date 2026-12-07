"""
demo_hello.py — Phase 1 verification demo.

Task:
"Open the text editor, type the words 'hello robot', and save the file as hello.txt in the home folder."

Test Criteria:
After running, a direct OS-level check confirms ~/hello.txt exists and contains "hello robot".
Prints a clear PASS or FAIL with metrics (steps, tokens, seconds).
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from agent.loop import run_agent_loop

TASK_PROMPT = (
    "Open the text editor (Mousepad or Text Editor from the Applications menu or dock), "
    "type the words 'hello robot' into the editor, and save the file as hello.txt in the home folder."
)

TARGET_FILE = Path.home() / "hello.txt"


def setup_clean_state() -> None:
    """Ensure no stale windows, clean file state, and no session-restore dialogs."""
    import subprocess
    import shutil

    try:
        subprocess.run(["pkill", "-9", "-f", "mousepad"], capture_output=True, timeout=5)
        subprocess.run(["pkill", "-9", "-f", "gedit"], capture_output=True, timeout=5)
    except Exception:
        pass

    # Remove Mousepad session restore caches so the crash popup never blocks
    for cache_path in [
        Path.home() / ".local/share/mousepad",
        Path.home() / ".cache/mousepad",
    ]:
        if cache_path.exists():
            shutil.rmtree(cache_path, ignore_errors=True)

    # Clean target files
    for target in [TARGET_FILE, Path("/app/hello.txt"), Path("./hello.txt")]:
        if target.exists():
            target.unlink()

    # Clear GUI state
    from agent import actions
    actions.press_key("Escape")
    actions.press_key("Escape")
    actions.click(640, 400)
    print(f"[Setup] Verified clean starting state: {TARGET_FILE} does not exist.")


def check_result() -> bool:
    """Objective verification of real file state without asking the model."""
    if not TARGET_FILE.exists():
        print(f"[Check FAIL] Target file does not exist: {TARGET_FILE}")
        return False

    try:
        content = TARGET_FILE.read_text(encoding="utf-8").strip()
        print(f"[Check] Read file content: '{content}'")
        if "hello robot" in content.lower():
            print("[Check PASS] Found 'hello robot' in file!")
            return True
        else:
            print(f"[Check FAIL] Expected 'hello robot', got '{content}'")
            return False
    except Exception as e:
        print(f"[Check FAIL] Error reading file: {e}")
        return False


def main():
    print("=" * 60)
    print("  PHASE 1 DEMO: Hello Robot Task")
    print("=" * 60)

    setup_clean_state()

    print("\nStarting Agent Loop...")
    result = run_agent_loop(task_prompt=TASK_PROMPT, max_steps=25)

    print("\n" + "=" * 60)
    print("  AGENT RUN SUMMARY")
    print("=" * 60)
    print(f"Run ID:          {result.run_id}")
    print(f"Steps executed:  {result.steps}")
    print(f"Tokens used:     {result.tokens_used}")
    print(f"Execution time:  {result.seconds}s")
    print(f"Success claimed: {result.success_claimed}")

    if result.error:
        print(f"Error encountered: {result.error}")

    print("\nRunning objective validation check...")
    passed = check_result()

    print("\n" + "#" * 60)
    if passed:
        print("                 >>> PASS <<<")
        print("  The robot opened the editor, typed, and saved hello.txt!")
    else:
        print("                 >>> FAIL <<<")
        print(f"  Check the trace diary at: traces/{result.run_id}/")
    print("#" * 60 + "\n")

    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
