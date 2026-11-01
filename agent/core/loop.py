"""
loop.py — The main cycle: Look, Think, Act, Record.

How the framework operates:
1. LOOK   — Capture a screenshot of the virtual screen (+ UI accessibility tree if enabled).
2. THINK  — A planner (ScriptedBaseline by default, swap for a real model) returns the next action.
3. GUARD  — policy.py makes an ALLOW / CONFIRM / BLOCK decision before anything executes.
            Execution guards (StuckDetector, TimeCap, StepCap) prevent loops and runaway tasks.
4. ACT    — The authorised action is performed via actions.py (click, type, key, wait, scroll).
5. RECORD — Every step is written to traces/<run_id>/step_<n>.json + step_<n>.png.

Plugging in a real model
------------------------
Replace ScriptedBaseline with any class that implements:

    def decide_next_action(
        self,
        task_prompt: str,       # natural-language task description
        screenshot_bytes: bytes, # current screen as PNG bytes
        history: list[dict],    # previous step records
        applied_cards: list[dict] | None = None,
    ) -> dict | None:           # action dict, or None when done

Pass an instance as `model=YourModel(...)` to run_agent_loop().
"""

import json
import os
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agent.core import actions, perception
from agent.safety import guards, policy

MAX_STEPS_DEFAULT = 25


@dataclass
class LoopResult:
    success_claimed: bool
    steps: int
    tokens_used: int
    seconds: float
    run_id: str
    error: Optional[str] = None
    stopped_reason: Optional[str] = None
    applied_cards: List[str] = field(default_factory=list)


from agent.baselines.scripted_replay import ScriptedReplayAgent as ScriptedBaseline


def _execute_action(action_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Executes action dictionary via actions.py."""
    act_type = action_dict.get("action", "")

    if act_type == "click":
        coord = action_dict.get("coordinate", [0, 0])
        return actions.click(coord[0], coord[1])

    elif act_type == "double_click":
        coord = action_dict.get("coordinate", [0, 0])
        return actions.double_click(coord[0], coord[1])

    elif act_type == "right_click":
        coord = action_dict.get("coordinate", [0, 0])
        return actions.right_click(coord[0], coord[1])

    elif act_type == "mouse_move":
        coord = action_dict.get("coordinate", [0, 0])
        return actions.mouse_move(coord[0], coord[1])

    elif act_type == "type":
        return actions.type_text(action_dict.get("text", ""))

    elif act_type == "key":
        return actions.press_key(action_dict.get("text", ""))

    elif act_type == "wait":
        return actions.wait(action_dict.get("duration", 1.0))

    elif act_type == "launch":
        cmd = action_dict.get("command", "")
        if cmd:
            subprocess.Popen(cmd, shell=True)
            return {"ok": True, "launched": cmd}
        return {"ok": False, "error": "No command specified"}

    elif act_type == "scroll":
        coord = action_dict.get("coordinate", [640, 400])
        direction = action_dict.get("direction", "down")
        amount = action_dict.get("amount", 3)
        return actions.scroll(coord[0], coord[1], direction=direction, amount=amount)

    return {"ok": False, "error": f"Unknown action: {act_type}"}


def run_agent_loop(
    task_prompt: str,
    max_steps: int = MAX_STEPS_DEFAULT,
    run_id: Optional[str] = None,
    traces_dir: str = "/app/traces",
    task_id: Optional[str] = None,
    app: Optional[str] = None,
    interactive_safety: bool = False,
    enable_guards: bool = True,
    model: Optional[Any] = None,
    perturb_ctx: Optional[Any] = None,
) -> LoopResult:
    """Runs the full look-think-guard-act-record cycle offline."""
    if not run_id:
        run_id = f"run_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    # Fallback traces dir if running locally
    if not os.path.exists(os.path.dirname(traces_dir)) and not traces_dir.startswith("c:"):
        traces_dir = str(Path(__file__).resolve().parent.parent / "traces")

    run_trace_dir = os.path.join(traces_dir, run_id)
    os.makedirs(run_trace_dir, exist_ok=True)

    # Active learned strategies (if provided)
    relevant_cards = []
    applied_card_ids = []

    if model is None:
        model = ScriptedBaseline(task_id=task_id, app=app)
    step_cap = guards.StepCap(max_steps=max_steps)
    time_cap = guards.TimeCap(max_seconds=120.0)
    stuck_detector = guards.StuckDetector(threshold_steps=4)

    start_time = time.time()
    history: List[Dict[str, Any]] = []
    step_count = 0
    success_claimed = False
    stopped_reason = None
    error = None

    for step in range(1, max_steps + 1):
        step_count = step
        print(f"\n[Step {step}/{max_steps}] LOOK: Taking screenshot...")

        # 1. LOOK
        png_bytes, b64_img = perception.take_screenshot()
        ui_elements = perception.get_ui_tree()

        # Save step screenshot
        step_img_path = os.path.join(run_trace_dir, f"step_{step}.png")
        try:
            with open(step_img_path, "wb") as f:
                f.write(png_bytes)
        except Exception:
            pass

        # 2. GUARDS: Check StepCap, TimeCap, and StuckDetector
        if enable_guards:
            capped, cap_reason = step_cap.check(step)
            if capped:
                stopped_reason = cap_reason
                print(f"[Guard] Stopped: {cap_reason}")
                break

            timed_out, time_reason = time_cap.check()
            if timed_out:
                stopped_reason = time_reason
                print(f"[Guard] Stopped: {time_reason}")
                break

            is_stuck, stuck_reason = stuck_detector.check(png_bytes)
            if is_stuck:
                stopped_reason = stuck_reason
                print(f"[Guard: StuckDetector] Stopped: {stuck_reason}")
                break

        # 3. THINK
        print(f"[Step {step}] THINK: Planning action offline...")
        action_decision = model.decide_next_action(
            task_prompt,
            png_bytes,
            history,
            applied_cards=relevant_cards,
        )

        if not action_decision:
            print(f"[Step {step}] Model decided task is finished.")
            success_claimed = True
            trace_entry = {
                "step": step,
                "timestamp": time.time(),
                "action": "completed",
                "thought": "All steps executed successfully.",
                "action_result": {"ok": True},
                "policy_decision": "ALLOW",
                "applied_cards": applied_card_ids,
            }
            with open(os.path.join(run_trace_dir, f"step_{step}.json"), "w", encoding="utf-8") as f:
                json.dump(trace_entry, f, indent=2)
            break

        # 4. SAFETY POLICY GUARD
        p_decision, p_reason = policy.check_action(
            action_decision,
            context={"app": app, "task_id": task_id},
        )
        print(f"[Safety Policy] Decision: {p_decision.value} ({p_reason})")

        can_execute = True
        if p_decision == policy.PolicyDecision.BLOCK:
            can_execute = False
            action_result = {"ok": False, "error": f"BLOCKED by safety guard: {p_reason}"}
        elif p_decision == policy.PolicyDecision.CONFIRM:
            approved = policy.request_human_confirmation(
                action_decision,
                p_reason,
                interactive=interactive_safety,
            )
            if not approved:
                can_execute = False
                action_result = {"ok": False, "error": f"REJECTED: User denied confirmation for: {p_reason}"}
            else:
                action_result = _execute_action(action_decision)
        else:
            action_result = _execute_action(action_decision)

        # 5. ACT
        print(f"[Step {step}] ACT: {action_decision.get('action')} - {action_decision.get('thought')}")
        if perturb_ctx and getattr(perturb_ctx, "level", "none") in ("mild", "hostile"):
            try:
                from evals.perturb import apply_window_geometry
                for w_name in ["mousepad", "gedit", "thunar", "firefox"]:
                    apply_window_geometry(w_name, perturb_ctx)
            except Exception:
                pass

        # 6. RECORD (Diary entry)
        trace_entry = {
            "step": step,
            "timestamp": time.time(),
            "action": action_decision.get("action"),
            "action_input": action_decision,
            "action_result": action_result,
            "thought": action_decision.get("thought"),
            "policy_decision": p_decision.value,
            "policy_reason": p_reason,
            "resolver_strategy": action_decision.get("resolver_strategy"),
            "resolver_confidence": action_decision.get("resolver_confidence"),
            "applied_cards": applied_card_ids,
            "task_prompt": task_prompt,
            "app": app or "desktop",
        }
        with open(os.path.join(run_trace_dir, f"step_{step}.json"), "w", encoding="utf-8") as f:
            json.dump(trace_entry, f, indent=2)

        history.append(trace_entry)
        time.sleep(0.3)

    elapsed = time.time() - start_time
    return LoopResult(
        success_claimed=success_claimed,
        steps=step_count,
        tokens_used=0,
        seconds=round(elapsed, 2),
        run_id=run_id,
        error=error,
        stopped_reason=stopped_reason,
        applied_cards=applied_card_ids,
    )
