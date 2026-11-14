"""
edit_006.py — Task: Replace content of draft{suffix}.txt with 'final version'.
App: text_editor
"""
from pathlib import Path
from evals.tasks.common import clean_mousepad_cache, clean_process, get_suffix

id = "edit_006"
app = "text_editor"
gui = True
prompt_template = "Open /root/draft{suffix}.txt, select all text, replace with 'final version', and save."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("mousepad")
    clean_mousepad_cache()
    draft = Path(f"/root/draft{get_suffix(ctx)}.txt")
    draft.write_text("rough sketch work\n", encoding="utf-8")


def check(ctx=None) -> bool:
    draft = Path(f"/root/draft{get_suffix(ctx)}.txt")
    if not draft.exists():
        return False
    content = draft.read_text(encoding="utf-8").strip()
    return content == "final version"

