"""
demo_learner.py — Records human demonstrations into parameterized Skills.

Why this file exists:
Allows expanding the agent's repertoire without manual code authoring.
During record mode, user interactions (clicks, keystrokes) are captured alongside
the AT-SPI element hierarchy at the interaction coordinate.
The demonstration is then distilled into a parameterized Skill with semantic TargetSpecs.
"""

from typing import Any, Dict, List, Optional
from agent.core import perception
from agent.core.resolver import TargetSpec
from agent.skills.base import Skill, Step


class DemoLearner:
    """Captures UI interactions and synthesizes parameterized skills."""

    def __init__(self):
        self.recorded_events: List[Dict[str, Any]] = []

    def log_click_event(self, x: int, y: int) -> Dict[str, Any]:
        """Finds the AT-SPI element at (x, y) and records semantic click event."""
        tree = perception.get_ui_tree(use_cache=False)
        target_el = None

        # Find smallest element containing (x, y)
        for el in tree:
            bbox = el.get("bbox", [0, 0, 0, 0])
            bx, by, bw, bh = bbox[0], bbox[1], bbox[2], bbox[3]
            if bx <= x <= bx + bw and by <= y <= by + bh:
                if target_el is None or (bw * bh < target_el["bbox"][2] * target_el["bbox"][3]):
                    target_el = el

        event = {
            "type": "click",
            "x": x,
            "y": y,
            "element": target_el,
        }
        self.recorded_events.append(event)
        return event

    def log_type_event(self, text: str) -> Dict[str, Any]:
        """Records typing interaction."""
        event = {
            "type": "type",
            "text": text,
        }
        self.recorded_events.append(event)
        return event

    def synthesize_skill(self, skill_name: str, expected_output_file: Optional[str] = None) -> Skill:
        """Converts recorded trace events into an executable Skill."""
        steps: List[Step] = []

        for i, ev in enumerate(self.recorded_events):
            if ev["type"] == "click":
                el = ev.get("element")
                if el:
                    spec = TargetSpec(
                        role=el.get("role"),
                        name=el.get("name"),
                        approximate_text=el.get("name"),
                    )
                else:
                    spec = TargetSpec(approximate_text="button")

                steps.append(Step(
                    name=f"step_click_{i+1}",
                    action_type="click",
                    target=spec,
                    default_wait=0.5,
                ))

            elif ev["type"] == "type":
                steps.append(Step(
                    name=f"step_type_{i+1}",
                    action_type="type",
                    text_payload=ev["text"],
                    default_wait=0.3,
                ))

        post = f"file_exists:{expected_output_file}" if expected_output_file else None
        return Skill(
            name=skill_name,
            description=f"Synthesized skill from demonstration: {skill_name}",
            steps=steps,
            expected_effects=[post] if post else [],
        )

