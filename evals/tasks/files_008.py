"""
files_008.py — Task: Open Thunar and create folder 'inbox{suffix}' via the File menu GUI.
App: file_manager
"""
import shutil
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_008"
app = "file_manager"
gui = True
prompt_template = "Open file manager and use the File menu to create a new folder named 'inbox{suffix}' in /root."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    target = Path(f"/root/inbox{get_suffix(ctx)}")
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)


def check(ctx=None) -> bool:
    target = Path(f"/root/inbox{get_suffix(ctx)}")
    return target.exists() and target.is_dir()
