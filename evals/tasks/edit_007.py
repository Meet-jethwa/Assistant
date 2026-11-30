"""
edit_007.py — Task: Open text editor, write markdown note, and Save As /root/summary{suffix}.md.
App: text_editor
"""
from pathlib import Path
from evals.tasks.common import clean_mousepad_cache, clean_process, get_suffix

id = "edit_007"
app = "text_editor"
gui = True
prompt_template = "Open text editor, write 'quarterly summary ready', and save as /root/summary{suffix}.md."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("mousepad")
    clean_mousepad_cache()
    target = Path(f"/root/summary{get_suffix(ctx)}.md")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/summary{get_suffix(ctx)}.md")
    if not target.exists():
        return False
    return "quarterly summary ready" in target.read_text(encoding="utf-8").lower()
