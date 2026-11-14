"""
browser_004.py — Task: Save heading from http://127.0.0.1:8080/index.html to /root/heading{suffix}.txt.
App: browser
"""
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "browser_004"
app = "browser"
gui = False
prompt_template = "Open http://127.0.0.1:8080/index.html and save main heading to /root/heading{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("firefox")
    target = Path(f"/root/heading{get_suffix(ctx)}.txt")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/heading{get_suffix(ctx)}.txt")
    if not target.exists():
        return False
    return "portal" in target.read_text(encoding="utf-8").lower()

