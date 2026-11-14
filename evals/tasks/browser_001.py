"""
browser_001.py — Task: Save page title from http://127.0.0.1:8080/test1.html to /root/title{suffix}.txt.
App: browser
"""
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "browser_001"
app = "browser"
gui = False
prompt_template = "Open browser to http://127.0.0.1:8080/test1.html and save page title to /root/title{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("firefox")
    target = Path(f"/root/title{get_suffix(ctx)}.txt")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/title{get_suffix(ctx)}.txt")
    if not target.exists():
        return False
    return "portal" in target.read_text(encoding="utf-8").lower()
