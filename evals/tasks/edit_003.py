"""
edit_003.py — Task: Append 'entry added' to /root/log{suffix}.txt.
App: text_editor
"""
from pathlib import Path
from evals.tasks.common import clean_mousepad_cache, clean_process, get_suffix

id = "edit_003"
app = "text_editor"
gui = True
prompt_template = "Open /root/log{suffix}.txt, move to end, type 'entry added', and save."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("mousepad")
    clean_mousepad_cache()
    log_f = Path(f"/root/log{get_suffix(ctx)}.txt")
    log_f.write_text("system boot\n", encoding="utf-8")


def check(ctx=None) -> bool:
    log_f = Path(f"/root/log{get_suffix(ctx)}.txt")
    if not log_f.exists():
        return False
    content = log_f.read_text(encoding="utf-8")
    return "system boot" in content and "entry added" in content
