"""
agent/skills/windows_apps.py — Parameterized GUI skills for Windows Notepad & Explorer (Phase 8).
"""

from agent.core.resolver import TargetSpec
from agent.skills.base import Skill, Step


def build_windows_notepad_type_save_skill(file_path: str, text_to_type: str = "buy milk") -> Skill:
    """Opens Windows Notepad, locates UIA text control, types text, and saves via Save dialog."""
    return Skill(
        name="win_notepad_type_and_save",
        description=f"Open Notepad, type payload, and save as {file_path}",
        preconditions=[],
        steps=[
            Step(
                name="launch_notepad",
                action_type="launch",
                text_payload="notepad.exe",
                default_wait=1.5,
            ),
            Step(
                name="wait_for_notepad",
                action_type="wait",
                default_wait=1.2,
            ),
            Step(
                name="focus_notepad_editor",
                action_type="click",
                target=TargetSpec(role="text", parent_app="notepad"),
                alternative_strategy="ctrl+n",
                default_wait=0.4,
            ),
            Step(
                name="type_notepad_text",
                action_type="type",
                text_payload=text_to_type,
                default_wait=0.4,
            ),
            Step(
                name="open_save_dialog",
                action_type="shortcut",
                text_payload="ctrl+s",
                default_wait=1.0,
            ),
            Step(
                name="enter_save_path",
                action_type="type",
                text_payload=file_path,
                default_wait=0.4,
            ),
            Step(
                name="confirm_save",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{file_path}",
                default_wait=0.8,
            ),
            Step(
                name="close_notepad",
                action_type="shortcut",
                text_payload="alt+F4",
                default_wait=0.4,
            ),
        ],
    )


def build_windows_notepad_append_save_skill(file_path: str, text_to_append: str = "verified line") -> Skill:
    """Opens an existing text file in Notepad, moves to end, appends text, and saves."""
    return Skill(
        name="win_notepad_append_and_save",
        description=f"Open {file_path} in Notepad, append line, and save",
        preconditions=[],
        steps=[
            Step(
                name="launch_notepad_with_file",
                action_type="launch",
                text_payload=f'notepad.exe "{file_path}"',
                default_wait=1.5,
            ),
            Step(
                name="wait_for_notepad",
                action_type="wait",
                default_wait=1.2,
            ),
            Step(
                name="focus_notepad_buffer",
                action_type="click",
                target=TargetSpec(role="text", parent_app="notepad"),
                default_wait=0.4,
            ),
            Step(
                name="move_to_end",
                action_type="shortcut",
                text_payload="ctrl+end",
                default_wait=0.2,
            ),
            Step(
                name="newline_before_append",
                action_type="shortcut",
                text_payload="Return",
                default_wait=0.2,
            ),
            Step(
                name="type_appended_line",
                action_type="type",
                text_payload=text_to_append,
                default_wait=0.4,
            ),
            Step(
                name="save_existing_file",
                action_type="shortcut",
                text_payload="ctrl+s",
                default_wait=0.8,
            ),
            Step(
                name="close_notepad",
                action_type="shortcut",
                text_payload="alt+F4",
                default_wait=0.4,
            ),
        ],
    )


def build_windows_explorer_create_folder_skill(parent_dir: str, folder_name: str = "reports_win") -> Skill:
    """Opens Windows Explorer at parent_dir and creates folder_name via Ctrl+Shift+N."""
    return Skill(
        name="win_explorer_create_folder",
        description=f"Open Explorer in {parent_dir} and create {folder_name}",
        preconditions=[],
        steps=[
            Step(
                name="launch_explorer",
                action_type="launch",
                text_payload=f'explorer.exe "{parent_dir}"',
                default_wait=1.6,
            ),
            Step(
                name="wait_for_explorer",
                action_type="wait",
                default_wait=1.2,
            ),
            Step(
                name="new_folder_shortcut",
                action_type="shortcut",
                text_payload="ctrl+shift+n",
                default_wait=0.8,
            ),
            Step(
                name="type_folder_name",
                action_type="type",
                text_payload=folder_name,
                default_wait=0.3,
            ),
            Step(
                name="confirm_folder_name",
                action_type="shortcut",
                text_payload="Return",
                default_wait=0.8,
            ),
            Step(
                name="close_explorer",
                action_type="shortcut",
                text_payload="alt+F4",
                default_wait=0.4,
            ),
        ],
    )


def build_windows_explorer_rename_file_skill(parent_dir: str, src_name: str, new_name: str) -> Skill:
    """Opens Windows Explorer at parent_dir, type-selects src_name, presses F2, and renames."""
    return Skill(
        name="win_explorer_rename_file",
        description=f"Rename {src_name} to {new_name} inside {parent_dir}",
        preconditions=[],
        steps=[
            Step(
                name="launch_explorer",
                action_type="launch",
                text_payload=f'explorer.exe "{parent_dir}"',
                default_wait=1.6,
            ),
            Step(
                name="wait_for_explorer",
                action_type="wait",
                default_wait=1.2,
            ),
            Step(
                name="focus_explorer_list",
                action_type="click",
                target=TargetSpec(role="list", parent_app="explorer"),
                default_wait=0.4,
            ),
            Step(
                name="type_select_item",
                action_type="type",
                text_payload=src_name,
                default_wait=0.4,
            ),
            Step(
                name="press_f2_rename",
                action_type="shortcut",
                text_payload="F2",
                default_wait=0.6,
            ),
            Step(
                name="select_all_name",
                action_type="shortcut",
                text_payload="ctrl+a",
                default_wait=0.2,
            ),
            Step(
                name="type_new_name",
                action_type="type",
                text_payload=new_name,
                default_wait=0.3,
            ),
            Step(
                name="confirm_rename",
                action_type="shortcut",
                text_payload="Return",
                default_wait=0.8,
            ),
            Step(
                name="close_explorer",
                action_type="shortcut",
                text_payload="alt+F4",
                default_wait=0.4,
            ),
        ],
    )
