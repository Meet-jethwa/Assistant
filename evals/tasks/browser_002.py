"""
browser_002.py — Task: Save token from http://127.0.0.1:8080/token.html to /root/token{suffix}.txt.
App: browser
"""
import re
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "browser_002"
app = "browser"
gui = False
prompt_template = "Open http://127.0.0.1:8080/token.html and save token to /root/token{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("firefox")
    target = Path(f"/root/token{get_suffix(ctx)}.txt")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/token{get_suffix(ctx)}.txt")
    if not target.exists():
        return False
    content = target.read_text(encoding="utf-8").strip()
    return bool(re.search(r"XYZ-[0-9]+", content))
