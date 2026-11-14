"""
edit_005.py — Task: Create code{suffix}.py containing 'print(\"hello world\")'.
App: text_editor
"""
from pathlib import Path
from evals.tasks.common import clean_mousepad_cache, clean_process, get_suffix

id = "edit_005"
app = "text_editor"
gui = True
prompt_template = "Open text editor, type 'print(\"hello world\")', and save as /root/code{suffix}.py."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("mousepad")
    clean_mousepad_cache()
    target = Path(f"/root/code{get_suffix(ctx)}.py")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/code{get_suffix(ctx)}.py")
    if not target.exists():
        return False
    return 'print("hello world")' in target.read_text(encoding="utf-8")

