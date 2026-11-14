"""
edit_004.py — Task: Create shopping{suffix}.txt with items.
App: text_editor
"""
from pathlib import Path
from evals.tasks.common import clean_mousepad_cache, clean_process, get_suffix

id = "edit_004"
app = "text_editor"
gui = True
prompt_template = "Open text editor, type 'apples\\nbananas\\noranges\\n', and save as /root/shopping{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("mousepad")
    clean_mousepad_cache()
    target = Path(f"/root/shopping{get_suffix(ctx)}.txt")
    if target.exists():
        target.unlink()


def check(ctx=None) -> bool:
    target = Path(f"/root/shopping{get_suffix(ctx)}.txt")
    if not target.exists():
        return False
    content = target.read_text(encoding="utf-8").lower()
    return "apples" in content and "bananas" in content and "oranges" in content
