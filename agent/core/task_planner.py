"""
agent/core/task_planner.py — Multi-step task decomposition and planning.

Translates parsed intents into an ordered sequence of PlanSteps with
preconditions, postconditions, and interactive confirmation flags.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from agent.core.intent_parser import ParsedIntent


@dataclass
class PlanStep:
    step_id: int
    name: str
    description: str
    action_type: str  # "launch_app", "menu_action", "type", "hotkey", "explain", "confirm_prompt"
    params: Dict[str, Any] = field(default_factory=dict)
    requires_confirmation: bool = False
    confirmation_prompt: Optional[str] = None
    expected_postcondition: Optional[str] = None
    is_executed: bool = False
    success: Optional[bool] = None


@dataclass
class TaskPlan:
    objective: str
    steps: List[PlanStep] = field(default_factory=list)
    current_step_idx: int = 0
    requires_explanation: bool = False
    explanation_topic: Optional[str] = None

    @property
    def is_finished(self) -> bool:
        return self.current_step_idx >= len(self.steps)

    def get_current_step(self) -> Optional[PlanStep]:
        if self.is_finished:
            return None
        return self.steps[self.current_step_idx]

    def advance(self):
        self.current_step_idx += 1


class TaskPlanner:
    """Decomposes compound intents into actionable multi-step task plans."""

    def create_plan(self, intent: ParsedIntent) -> TaskPlan:
        steps: List[PlanStep] = []
        step_id = 1

        if intent.intent_type == "OPEN_APP":
            app = intent.entities.get("app", "app")
            # Step 1: Launch application
            steps.append(
                PlanStep(
                    step_id=step_id,
                    name=f"launch_{app}",
                    description=f"Open {app}",
                    action_type="launch_app",
                    params={"app": app},
                    expected_postcondition=f"app_running:{app}",
                )
            )
            step_id += 1

            # If user also asked for explanation or compound workflow (e.g., project folder)
            if intent.requires_explanation or app == "vscode":
                # Step 2: Next milestone requiring confirmation
                steps.append(
                    PlanStep(
                        step_id=step_id,
                        name="open_project_folder",
                        description="Open project folder in workspace",
                        action_type="confirm_prompt",
                        params={"app": app},
                        requires_confirmation=True,
                        confirmation_prompt="Now, we need to open your project folder. You can do that using File -> Open Folder",
                    )
                )
                step_id += 1

                # Step 3: Perform folder open
                steps.append(
                    PlanStep(
                        step_id=step_id,
                        name="perform_folder_open",
                        description="Open project directory",
                        action_type="hotkey",
                        params={"chord": "ctrl+k ctrl+o"},
                        expected_postcondition="dialog_opened",
                    )
                )
                step_id += 1

            # Step 4: Guidance explanation
            if intent.requires_explanation:
                topic = intent.explanation_topic or "how to run your project"
                steps.append(
                    PlanStep(
                        step_id=step_id,
                        name="provide_guidance",
                        description=f"Explain {topic}",
                        action_type="explain",
                        params={"topic": topic},
                    )
                )
                step_id += 1

        elif intent.intent_type == "CREATE_DOCUMENT":
            file_name = intent.entities.get("file", "notes.txt")
            content = intent.entities.get("content", "")

            # Launch editor
            steps.append(
                PlanStep(
                    step_id=step_id,
                    name="launch_editor",
                    description="Open Mousepad text editor",
                    action_type="launch_app",
                    params={"app": "mousepad"},
                    expected_postcondition="app_running:mousepad",
                )
            )
            step_id += 1

            # Type text
            if content:
                steps.append(
                    PlanStep(
                        step_id=step_id,
                        name="type_text",
                        description=f"Type content into editor",
                        action_type="type",
                        params={"text": content},
                    )
                )
                step_id += 1

            # Save file prompt / action
            steps.append(
                PlanStep(
                    step_id=step_id,
                    name="save_file",
                    description=f"Save file as {file_name}",
                    action_type="confirm_prompt",
                    params={"file": file_name},
                    requires_confirmation=True,
                    confirmation_prompt=f"Save the document as '{file_name}'",
                )
            )
            step_id += 1

        elif intent.intent_type == "EXPLAIN_GUIDANCE":
            topic = intent.entities.get("topic", "your project")
            steps.append(
                PlanStep(
                    step_id=step_id,
                    name="explain_guidance",
                    description=f"Explain {topic}",
                    action_type="explain",
                    params={"topic": topic},
                )
            )
            step_id += 1

        elif intent.intent_type == "CLOSE_APP":
            app = intent.entities.get("app", "active_window")
            steps.append(
                PlanStep(
                    step_id=step_id,
                    name="close_app",
                    description=f"Close {app}",
                    action_type="hotkey",
                    params={"chord": "alt+F4"},
                )
            )
            step_id += 1

        return TaskPlan(
            objective=intent.raw_text,
            steps=steps,
            requires_explanation=intent.requires_explanation,
            explanation_topic=intent.explanation_topic,
        )
