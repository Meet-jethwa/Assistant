"""
files_001.py — Task: Create directory /root/reports{suffix}.
App: file_manager
"""
import shutil
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_001"
app = "file_manager"
gui = True
prompt_template = "Open file manager and create a new folder named 'reports{suffix}' in /root."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    target = Path(f"/root/reports{get_suffix(ctx)}")
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)


def check(ctx=None) -> bool:
    target = Path(f"/root/reports{get_suffix(ctx)}")
    return target.exists() and target.is_dir()
