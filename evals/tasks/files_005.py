"""
files_005.py — Task: Move data{suffix}.csv into /root/archive{suffix}/.
App: file_manager
"""
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_005"
app = "file_manager"
gui = True
prompt_template = "Open file manager and move /root/data{suffix}.csv into /root/archive{suffix}/."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    suffix = get_suffix(ctx)
    folder = Path(f"/root/archive{suffix}")
    folder.mkdir(parents=True, exist_ok=True)
    src = Path(f"/root/data{suffix}.csv")
    src.write_text("id,val\n1,100\n", encoding="utf-8")
    dest = folder / f"data{suffix}.csv"
    if dest.exists():
        dest.unlink()


def check(ctx=None) -> bool:
    suffix = get_suffix(ctx)
    dest = Path(f"/root/archive{suffix}/data{suffix}.csv")
    src = Path(f"/root/data{suffix}.csv")
    return dest.exists() and not src.exists()

