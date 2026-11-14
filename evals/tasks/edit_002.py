"""
edit_002.py — Task: Save old{suffix}.txt as new{suffix}.txt.
App: text_editor
"""
from pathlib import Path
from evals.tasks.common import clean_mousepad_cache, clean_process, get_suffix

id = "edit_002"
app = "text_editor"
gui = True
prompt_template = "Open /root/old{suffix}.txt in editor and Save As /root/new{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("mousepad")
    clean_mousepad_cache()
    suffix = get_suffix(ctx)
    old_f = Path(f"/root/old{suffix}.txt")
    new_f = Path(f"/root/new{suffix}.txt")
    old_f.write_text("initial content\n", encoding="utf-8")
    if new_f.exists():
        new_f.unlink()


def check(ctx=None) -> bool:
    new_f = Path(f"/root/new{get_suffix(ctx)}.txt")
    if not new_f.exists():
        return False
    return "initial content" in new_f.read_text(encoding="utf-8")
