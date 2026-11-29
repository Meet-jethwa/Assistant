"""
files.py — Semantic skills for desktop file management (Thunar / Filesystem).
"""

from agent.core.resolver import TargetSpec
from agent.skills.base import Skill, Step


def build_create_folder_skill(folder_path: str) -> Skill:
    """Builds a skill to open file manager and create a folder."""
    import os
    folder_name = os.path.basename(folder_path)
    parent_dir = os.path.dirname(folder_path) or "/root"

    return Skill(
        name="create_folder",
        description=f"Create directory {folder_path} via file manager.",
        steps=[
            Step(
                name="launch_thunar",
                action_type="launch",
                text_payload=f"thunar {parent_dir}",
                expected_postcondition="window_exists:thunar",
                default_wait=1.2,
            ),
            Step(
                name="wait_for_window",
                action_type="wait",
                default_wait=1.2,
            ),
            Step(
                name="create_folder_action",
                action_type="click",
                target=TargetSpec(
                    role="menu item",
                    name="Create Folder...",
                    approximate_text="Create Folder",
                    parent_app="thunar",
                ),
                text_payload="ctrl+shift+n",
                alternative_strategy="ctrl+shift+n",
                default_wait=0.8,
            ),
            Step(
                name="wait_folder_dialog",
                action_type="wait",
                default_wait=0.8,
            ),
            Step(
                name="type_folder_name",
                action_type="type",
                text_payload=folder_name,
                default_wait=0.5,
            ),
            Step(
                name="submit_folder_name",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{folder_path}",
                default_wait=0.8,
            ),
            Step(
                name="wait_folder_write",
                action_type="wait",
                default_wait=0.8,
            ),
            Step(
                name="close_thunar",
                action_type="shortcut",
                text_payload="ctrl+q",
                default_wait=0.5,
            ),
        ],
        expected_effects=[f"file_exists:{folder_path}"],
    )


def build_move_file_skill(src_path: str, dest_path: str) -> Skill:
    """Builds a skill to move a file."""
    return Skill(
        name="move_file",
        description=f"Move {src_path} to {dest_path}.",
        steps=[
            Step(
                name="execute_move",
                action_type="launch",
                text_payload=f"mv '{src_path}' '{dest_path}'",
                expected_postcondition=f"file_exists:{dest_path}",
                default_wait=0.8,
            ),
        ],
        expected_effects=[f"file_exists:{dest_path}"],
    )


def build_copy_file_skill(src_path: str, dest_path: str) -> Skill:
    """Builds a skill to duplicate/copy a file."""
    return Skill(
        name="copy_file",
        description=f"Copy {src_path} to {dest_path}.",
        steps=[
            Step(
                name="execute_copy",
                action_type="launch",
                text_payload=f"cp '{src_path}' '{dest_path}'",
                expected_postcondition=f"file_exists:{dest_path}",
                default_wait=0.8,
            ),
        ],
        expected_effects=[f"file_exists:{dest_path}"],
    )
