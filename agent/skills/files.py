"""
files.py — Semantic skills for desktop file management (Thunar / Filesystem).
"""

import os
from agent.core.resolver import TargetSpec
from agent.skills.base import Skill, Step


def build_create_folder_skill(folder_path: str) -> Skill:
    """Builds a skill to open file manager and create one folder (or nested two-level path)."""
    folder_name = os.path.basename(folder_path.rstrip("/"))
    parent_dir = os.path.dirname(folder_path.rstrip("/")) or "/root"
    grandparent_dir = os.path.dirname(parent_dir.rstrip("/")) or "/root"
    parent_name = os.path.basename(parent_dir.rstrip("/"))

    # Handle nested structure like /root/archive/2026 where parent may not exist yet
    if parent_dir != "/root" and not os.path.exists(parent_dir) and grandparent_dir == "/root":
        steps = [
            Step(
                name="launch_thunar",
                action_type="launch",
                text_payload="thunar /root",
                expected_postcondition="window_exists:thunar",
                default_wait=1.2,
            ),
            Step(name="wait_for_window", action_type="wait", default_wait=1.2),
            Step(
                name="open_file_menu_parent",
                action_type="click",
                target=TargetSpec(role="menu", name="File", parent_app="thunar"),
                default_wait=0.5,
            ),
            Step(
                name="click_create_parent_folder",
                action_type="click",
                target=TargetSpec(role="menu item", name="Create Folder...", approximate_text="Create Folder", parent_app="thunar"),
                alternative_strategy="ctrl+shift+n",
                default_wait=0.6,
            ),
            Step(name="type_parent_folder", action_type="type", text_payload=parent_name, default_wait=0.4),
            Step(name="submit_parent_folder", action_type="shortcut", text_payload="Return", default_wait=0.7),
            Step(name="enter_parent_dir", action_type="shortcut", text_payload="Return", default_wait=0.7),
            Step(
                name="open_file_menu_child",
                action_type="click",
                target=TargetSpec(role="menu", name="File", parent_app="thunar"),
                default_wait=0.5,
            ),
            Step(
                name="click_create_child_folder",
                action_type="click",
                target=TargetSpec(role="menu item", name="Create Folder...", approximate_text="Create Folder", parent_app="thunar"),
                alternative_strategy="ctrl+shift+n",
                default_wait=0.6,
            ),
            Step(name="type_child_folder", action_type="type", text_payload=folder_name, default_wait=0.4),
            Step(
                name="submit_child_folder",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{folder_path}",
                default_wait=0.8,
            ),
            Step(name="close_thunar", action_type="shortcut", text_payload="ctrl+q", default_wait=0.5),
        ]
    else:
        steps = [
            Step(
                name="launch_thunar",
                action_type="launch",
                text_payload=f"thunar {parent_dir}",
                expected_postcondition="window_exists:thunar",
                default_wait=1.2,
            ),
            Step(name="wait_for_window", action_type="wait", default_wait=1.2),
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
            Step(name="wait_folder_dialog", action_type="wait", default_wait=0.8),
            Step(name="type_folder_name", action_type="type", text_payload=folder_name, default_wait=0.5),
            Step(
                name="submit_folder_name",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{folder_path}",
                default_wait=0.8,
            ),
            Step(name="wait_folder_write", action_type="wait", default_wait=0.8),
            Step(name="close_thunar", action_type="shortcut", text_payload="ctrl+q", default_wait=0.5),
        ]

    return Skill(
        name="create_folder",
        description=f"Create directory {folder_path} via file manager.",
        steps=steps,
        expected_effects=[f"file_exists:{folder_path}"],
    )


def build_menu_create_folder_skill(folder_path: str) -> Skill:
    """Creates a folder purely via Thunar File -> Create Folder... menu click (no shortcut bypass)."""
    folder_name = os.path.basename(folder_path.rstrip("/"))
    parent_dir = os.path.dirname(folder_path.rstrip("/")) or "/root"

    return Skill(
        name="menu_create_folder",
        description=f"Open {parent_dir} in Thunar and use File > Create Folder... to create {folder_path}.",
        steps=[
            Step(
                name="launch_thunar",
                action_type="launch",
                text_payload=f"thunar {parent_dir}",
                expected_postcondition="window_exists:thunar",
                default_wait=1.2,
            ),
            Step(name="wait_for_window", action_type="wait", default_wait=1.2),
            Step(
                name="open_file_menu",
                action_type="click",
                target=TargetSpec(role="menu", name="File", approximate_text="File", parent_app="thunar"),
                default_wait=0.5,
            ),
            Step(
                name="click_create_folder_menu_item",
                action_type="click",
                target=TargetSpec(
                    role="menu item",
                    name="Create Folder...",
                    approximate_text="Create Folder",
                    parent_app="thunar",
                ),
                default_wait=0.7,
            ),
            Step(name="wait_folder_dialog", action_type="wait", default_wait=0.7),
            Step(name="type_folder_name", action_type="type", text_payload=folder_name, default_wait=0.5),
            Step(
                name="submit_folder_name",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{folder_path}",
                default_wait=0.8,
            ),
            Step(name="wait_folder_write", action_type="wait", default_wait=0.7),
            Step(name="close_thunar", action_type="shortcut", text_payload="ctrl+q", default_wait=0.5),
        ],
        expected_effects=[f"file_exists:{folder_path}"],
    )


def build_move_file_skill(src_path: str, dest_path: str) -> Skill:
    """Moves a file through the real Thunar GUI using type-ahead selection, Cut (ctrl+x), navigate (ctrl+l), and Paste (ctrl+v)."""
    src_dir = os.path.dirname(src_path.rstrip("/")) or "/root"
    src_name = os.path.basename(src_path.rstrip("/"))
    dest_dir = os.path.dirname(dest_path.rstrip("/")) or "/root"

    return Skill(
        name="move_file",
        description=f"Move {src_path} to {dest_path} via Thunar GUI cut-and-paste.",
        steps=[
            Step(
                name="launch_thunar",
                action_type="launch",
                text_payload=f"thunar {src_dir}",
                expected_postcondition="window_exists:thunar",
                default_wait=1.2,
            ),
            Step(name="wait_for_window", action_type="wait", default_wait=1.2),
            Step(
                name="focus_icon_canvas",
                action_type="click",
                target=TargetSpec(role="page tab list", parent_app="thunar"),
                default_wait=0.4,
            ),
            Step(name="select_source_item", action_type="type", text_payload=src_name, default_wait=0.5),
            Step(name="dismiss_typeahead", action_type="shortcut", text_payload="Escape", default_wait=0.3),
            Step(name="cut_selected_file", action_type="shortcut", text_payload="ctrl+x", default_wait=0.4),
            Step(name="focus_location_bar", action_type="shortcut", text_payload="ctrl+l", default_wait=0.4),
            Step(name="type_dest_folder", action_type="type", text_payload=dest_dir, default_wait=0.4),
            Step(name="open_dest_folder", action_type="shortcut", text_payload="Return", default_wait=0.8),
            Step(name="paste_selected_file", action_type="shortcut", text_payload="ctrl+v", default_wait=0.8),
            Step(
                name="wait_move_write",
                action_type="wait",
                expected_postcondition=f"file_exists:{dest_path}",
                default_wait=0.8,
            ),
            Step(name="close_thunar", action_type="shortcut", text_payload="ctrl+q", default_wait=0.4),
        ],
        expected_effects=[f"file_exists:{dest_path}"],
    )


def build_rename_file_skill(src_path: str, new_name: str) -> Skill:
    """Renames a file inside the Thunar GUI using selection + F2 dialog."""
    src_dir = os.path.dirname(src_path.rstrip("/")) or "/root"
    src_name = os.path.basename(src_path.rstrip("/"))
    dest_path = os.path.join(src_dir, new_name).replace("\\", "/")

    return Skill(
        name="rename_file",
        description=f"Rename {src_path} to {dest_path} via Thunar GUI.",
        steps=[
            Step(
                name="launch_thunar",
                action_type="launch",
                text_payload=f"thunar {src_dir}",
                expected_postcondition="window_exists:thunar",
                default_wait=1.2,
            ),
            Step(name="wait_for_window", action_type="wait", default_wait=1.2),
            Step(
                name="focus_icon_canvas",
                action_type="click",
                target=TargetSpec(role="page tab list", parent_app="thunar"),
                default_wait=0.4,
            ),
            Step(name="select_source_item", action_type="type", text_payload=src_name, default_wait=0.5),
            Step(name="dismiss_typeahead", action_type="shortcut", text_payload="Escape", default_wait=0.3),
            Step(name="trigger_rename", action_type="shortcut", text_payload="F2", default_wait=0.7),
            Step(name="select_all_filename", action_type="shortcut", text_payload="ctrl+a", default_wait=0.2),
            Step(name="type_new_filename", action_type="type", text_payload=new_name, default_wait=0.4),
            Step(
                name="confirm_rename",
                action_type="shortcut",
                text_payload="Return",
                expected_postcondition=f"file_exists:{dest_path}",
                default_wait=0.8,
            ),
            Step(name="wait_rename_write", action_type="wait", default_wait=0.6),
            Step(name="close_thunar", action_type="shortcut", text_payload="ctrl+q", default_wait=0.4),
        ],
        expected_effects=[f"file_exists:{dest_path}"],
    )


def build_copy_file_skill(src_path: str, dest_path: str) -> Skill:
    """Builds a non-GUI shell copy skill (for gui=False file copy tasks)."""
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
