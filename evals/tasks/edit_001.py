"""
edit_001.py — Task: Create notes{suffix}.txt with the text 'buy milk'.
App: text_editor
"""
from pathlib import Path
from evals.tasks.common import clean_mousepad_cache, clean_process, get_suffix

id = "edit_001"
app = "text_editor"
gui = True
prompt_template = "Open text editor, type 'buy milk', and save as /root/notes{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("mousepad")
    clean_mousepad_cache()
    target = Path(f"/root/notes{get_suffix(ctx)}.txt")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/notes{get_suffix(ctx)}.txt")
    if not target.exists():
        return False
    return "buy milk" in target.read_text(encoding="utf-8").lower()
