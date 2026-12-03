"""
voice_frontend/container_runner.py — Container-side executor for voice JSON commands.

Reads a single validated `computer-agent.voice.v1` JSON object from stdin, builds the
corresponding deterministic skill/planner for the fixed command set, and executes it
through `run_agent_loop`. Never runs arbitrary shell commands.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from voice_frontend.bridge import validate_json_command
from voice_frontend.intent_classifier import COMMAND_SPECS


def _build_skill_for_voice_command(command: str, params: Dict[str, str]):
    from agent.skills import editor, files

    if command == "create_folder":
        return files.build_create_folder_skill(folder_path=f"/root/{params['folder']}")
    if command == "move_file":
        return files.build_move_file_skill(
            src_path=f"/root/{params['filename']}",
            dest_path=f"/root/{params['dest_folder']}/{params['filename']}",
        )
    if command == "write_note":
        return editor.build_open_and_type_skill(
            file_path=f"/root/{params['filename']}",
            text_to_type=f"{params['text']}\n",
        )
    if command == "save_as":
        return editor.build_save_as_skill(
            original_file=f"/root/{params['src_file']}",
            new_file=f"/root/{params['dest_file']}",
        )
    if command == "rename_file":
        return files.build_rename_file_skill(
            src_path=f"/root/{params['src_file']}",
            new_name=params["dest_file"],
        )
    raise ValueError(f"Unsupported command: {command}")


def execute_voice_json(payload: Dict[str, Any], loop_fn: Optional[Any] = None) -> Dict[str, Any]:
    """Validates and executes a single voice JSON payload inside the container environment."""
    validate_json_command(payload)
    command = payload["command"]
    spec = COMMAND_SPECS[command]
    task_id = spec["task_id"]
    app = spec["app"]
    agent_tier = payload.get("agent", "B")

    from agent.core.loop import run_agent_loop
    from agent.core.planner import SemanticSkillAgent
    from agent.baselines.scripted_replay import ScriptedReplayAgent

    if agent_tier == "A":
        agent_model = ScriptedReplayAgent(task_id=task_id, app=app)
    else:
        agent_model = SemanticSkillAgent(
            task_id=task_id,
            app=app,
            use_learning=(agent_tier == "C"),
        )
        # Override skill with exact extracted voice slots (so custom folder/note names work)
        agent_model.skill = _build_skill_for_voice_command(command, payload["params"])

    runner = loop_fn or run_agent_loop
    result = runner(
        task_prompt=payload["prompt"],
        task_id=task_id,
        app=app,
        model=agent_model,
    )
    return {
        "ok": result.stopped_reason is None,
        "command": command,
        "task_id": task_id,
        "steps": result.steps,
        "seconds": result.seconds,
        "stopped_reason": result.stopped_reason or "completed",
        "run_id": result.run_id,
    }


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        sys.stderr.write("Expected JSON payload on stdin.\n")
        return 1
    payload = json.loads(raw)
    out = execute_voice_json(payload)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
