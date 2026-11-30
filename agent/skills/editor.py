"""
editor.py — Semantic skills for desktop text editors (Mousepad/Gedit).
"""

from agent.core.resolver import TargetSpec
from agent.skills.base import Skill, Step


def build_open_and_type_skill(file_path: str, text_to_type: str) -> Skill:
    """Builds a skill to launch editor, type text into buffer, and save."""
    return Skill(
        name="open_and_type",
        description=f"Open editor with {file_path}, type text, and save.",
        steps=[
            Step(
                name="launch_editor",
                action_type="launch",
                text_payload=f"mousepad {file_path}",
                expected_postcondition="window_exists:mousepad",
                default_wait=1.2,
            ),
            Step(
                name="wait_for_window",
                action_type="wait",
                default_wait=1.2,
            ),
            Step(
                name="focus_editor_buffer",
                action_type="click",
                target=TargetSpec(
                    role="text",
                    parent_app="mousepad",
                ),
                default_wait=0.5,
            ),
            Step(
                name="type_content",
                action_type="type",
                text_payload=text_to_type,
                default_wait=0.3,
            ),
            Step(
                name="save_file",
                action_type="click",
                target=TargetSpec(
                    role="menu item",
                    name="Save",
                    approximate_text="Save",
                    parent_app="mousepad",
                ),
                text_payload="ctrl+s",
                alternative_strategy="ctrl+s",
                expected_postcondition=f"file_exists:{file_path}",
                default_wait=0.8,
            ),
            Step(
                name="wait_for_save",
                action_type="wait",
                default_wait=0.8,
            ),
            Step(
                name="close_editor",
                action_type="shortcut",
                text_payload="ctrl+q",
                default_wait=0.5,
            ),
        ],
        expected_effects=[f"file_exists:{file_path}"],
    )


def build_save_as_skill(original_file: str, new_file: str) -> Skill:
    """Builds a skill to open an existing file and Save As new path."""
    return Skill(
        name="save_as",
        description=f"Open {original_file} and Save As {new_file}.",
        steps=[
            Step(
                name="launch_editor",
                action_type="launch",
                text_payload=f"mousepad {original_file}",
                expected_postcondition="window_exists:mousepad",
                default_wait=1.2,
            ),
            Step(
                name="wait_for_window",
                action_type="wait",
                default_wait=1.0,
            ),
            Step(
                name="trigger_save_as",
                action_type="click",
                target=TargetSpec(
                    role="menu item",
                    name="Save As...",
                    approximate_text="Save As",
                    parent_app="mousepad",
                ),
                text_payload="ctrl+shift+s",
                alternative_strategy="ctrl+shift+s",
                default_wait=1.0,
            ),
            Step(
                name="wait_save_dialog",
                action_type="wait",
                default_wait=1.2,
            ),
            Step(
                name="select_filename",
                action_type="shortcut",
                text_payload="ctrl+a",
                default_wait=0.3,
            ),
            Step(
                name="enter_new_path",
                action_type="type",
                text_payload=f"{new_file}",
                default_wait=0.5,
            ),
            Step(
                name="confirm_save_dialog",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{new_file}",
                default_wait=1.0,
            ),
            Step(
                name="wait_for_disk_write",
                action_type="wait",
                default_wait=1.0,
            ),
            Step(
                name="close_editor",
                action_type="shortcut",
                text_payload="ctrl+q",
                default_wait=0.5,
            ),
        ],
        expected_effects=[f"file_exists:{new_file}"],
    )


def build_untitled_type_save_as_skill(new_file: str, text_to_type: str) -> Skill:
    """Opens a fresh untitled editor buffer, types text, and uses Save As to write new_file."""
    return Skill(
        name="untitled_save_as",
        description=f"Open editor, type text, and Save As {new_file}.",
        steps=[
            Step(
                name="launch_editor",
                action_type="launch",
                text_payload="mousepad",
                expected_postcondition="window_exists:mousepad",
                default_wait=1.2,
            ),
            Step(name="wait_for_window", action_type="wait", default_wait=1.2),
            Step(
                name="focus_editor_buffer",
                action_type="click",
                target=TargetSpec(role="text", parent_app="mousepad"),
                default_wait=0.5,
            ),
            Step(name="type_content", action_type="type", text_payload=text_to_type, default_wait=0.4),
            Step(
                name="trigger_save_as",
                action_type="click",
                target=TargetSpec(
                    role="menu item",
                    name="Save As...",
                    approximate_text="Save As",
                    parent_app="mousepad",
                ),
                text_payload="ctrl+shift+s",
                alternative_strategy="ctrl+shift+s",
                default_wait=1.0,
            ),
            Step(name="wait_save_dialog", action_type="wait", default_wait=1.2),
            Step(name="select_filename", action_type="shortcut", text_payload="ctrl+a", default_wait=0.3),
            Step(name="enter_new_path", action_type="type", text_payload=new_file, default_wait=0.5),
            Step(
                name="confirm_save_dialog",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{new_file}",
                default_wait=1.0,
            ),
            Step(name="wait_for_disk_write", action_type="wait", default_wait=0.8),
            Step(name="close_editor", action_type="shortcut", text_payload="ctrl+q", default_wait=0.5),
        ],
        expected_effects=[f"file_exists:{new_file}"],
    )
