"""
files_004.py — Task: Create directory /root/archive{suffix}/2026.
App: file_manager
"""
import shutil
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_004"
app = "file_manager"
gui = True
prompt_template = "Create a directory structure /root/archive{suffix}/2026."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    target = Path(f"/root/archive{get_suffix(ctx)}")
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)


def check(ctx=None) -> bool:
    target = Path(f"/root/archive{get_suffix(ctx)}/2026")
    return target.exists() and target.is_dir()

