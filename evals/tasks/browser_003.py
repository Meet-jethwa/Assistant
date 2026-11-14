"""
browser_003.py — Task: Save status from http://127.0.0.1:8080/status.html to /root/status{suffix}.txt.
App: browser
"""
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "browser_003"
app = "browser"
gui = False
prompt_template = "Open http://127.0.0.1:8080/status.html and save status to /root/status{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("firefox")
    target = Path(f"/root/status{get_suffix(ctx)}.txt")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/status{get_suffix(ctx)}.txt")
    if not target.exists():
        return False
    return "system operational" in target.read_text(encoding="utf-8").lower()
