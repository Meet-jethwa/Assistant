"""
files_006.py — Task: Copy project{suffix}.tar to project_copy{suffix}.tar.
App: file_manager
"""
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_006"
app = "file_manager"
gui = False
prompt_template = "Copy /root/project{suffix}.tar to /root/project_copy{suffix}.tar."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    suffix = get_suffix(ctx)
    src = Path(f"/root/project{suffix}.tar")
    dest = Path(f"/root/project_copy{suffix}.tar")
    src.write_text("tarball mock header 00777\n", encoding="utf-8")
    if dest.exists():
        dest.unlink()


def check(ctx=None) -> bool:
    suffix = get_suffix(ctx)
    src = Path(f"/root/project{suffix}.tar")
    dest = Path(f"/root/project_copy{suffix}.tar")
    return src.exists() and dest.exists() and dest.read_text(encoding="utf-8") == src.read_text(encoding="utf-8")

