"""
files_007.py — Task: Rename /root/rename_me{suffix}.txt to /root/renamed{suffix}.txt via Thunar GUI.
App: file_manager
"""
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_007"
app = "file_manager"
gui = True
prompt_template = "Open file manager and rename /root/rename_me{suffix}.txt to renamed{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    suffix = get_suffix(ctx)
    src = Path(f"/root/rename_me{suffix}.txt")
    dest = Path(f"/root/renamed{suffix}.txt")
    src.write_text("rename payload\n", encoding="utf-8")
    if dest.exists():
        dest.unlink()


def check(ctx=None) -> bool:
    suffix = get_suffix(ctx)
    src = Path(f"/root/rename_me{suffix}.txt")
    dest = Path(f"/root/renamed{suffix}.txt")
    return (not src.exists()) and dest.exists() and dest.read_text(encoding="utf-8") == "rename payload\n"
