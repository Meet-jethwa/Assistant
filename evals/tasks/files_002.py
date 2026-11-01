"""
files_002.py — Task: Move /root/a{suffix}.txt into /root/reports{suffix}/.
App: file_manager
"""
import shutil
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_002"
app = "file_manager"
prompt_template = "Move /root/a{suffix}.txt into the folder /root/reports{suffix}/."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    suffix = get_suffix(ctx)
    folder = Path(f"/root/reports{suffix}")
    folder.mkdir(parents=True, exist_ok=True)
    src = Path(f"/root/a{suffix}.txt")
    src.write_text("file a payload\n", encoding="utf-8")
    dest = folder / f"a{suffix}.txt"
    if dest.exists():
        dest.unlink()


def check(ctx=None) -> bool:
    suffix = get_suffix(ctx)
    dest = Path(f"/root/reports{suffix}/a{suffix}.txt")
    src = Path(f"/root/a{suffix}.txt")
    return dest.exists() and not src.exists()
