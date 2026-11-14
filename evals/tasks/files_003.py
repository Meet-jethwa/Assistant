"""
files_003.py — Task: Copy /root/document{suffix}.txt to /root/document_backup{suffix}.txt.
App: file_manager
"""
from pathlib import Path
from evals.tasks.common import clean_process, get_suffix

id = "files_003"
app = "file_manager"
gui = False
prompt_template = "Copy /root/document{suffix}.txt to /root/document_backup{suffix}.txt."


def get_prompt(ctx=None) -> str:
    return prompt_template.format(suffix=get_suffix(ctx))


prompt = get_prompt()


def setup(ctx=None):
    clean_process("thunar")
    suffix = get_suffix(ctx)
    src = Path(f"/root/document{suffix}.txt")
    dest = Path(f"/root/document_backup{suffix}.txt")
    src.write_text("critical legal document\n", encoding="utf-8")
    if dest.exists():
        dest.unlink()


def check(ctx=None) -> bool:
    suffix = get_suffix(ctx)
    src = Path(f"/root/document{suffix}.txt")
    dest = Path(f"/root/document_backup{suffix}.txt")
    return src.exists() and dest.exists() and dest.read_text(encoding="utf-8") == src.read_text(encoding="utf-8")
