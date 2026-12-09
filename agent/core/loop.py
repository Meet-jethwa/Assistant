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
from pathlib import Path
import subprocess
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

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
    perturbation_audit: Dict[str, Any] = field(default_factory=dict)


from agent.baselines.scripted_replay import ScriptedReplayAgent as ScriptedBaseline


def _execute_action(action_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Executes action dictionary via actions.py supporting both pixel and normalized coordinates."""
    act_type = action_dict.get("action", "") or action_dict.get("type", "")

    # Handle normalized [0, 1000] coordinates if present
    if "x_norm" in action_dict and "y_norm" in action_dict:
        x_norm = int(action_dict["x_norm"])
        y_norm = int(action_dict["y_norm"])
        x_px, y_px = actions.denormalize_coords(x_norm, y_norm)
    elif "coordinate" in action_dict:
        coord = action_dict.get("coordinate", [0, 0])
        x_px, y_px = int(coord[0]), int(coord[1])
    else:
        x_px, y_px = 0, 0

    if act_type == "click":
        button = action_dict.get("button", 1)
        if "x_norm" in action_dict and "y_norm" in action_dict:
            return actions.execute_click(action_dict["x_norm"], action_dict["y_norm"], button=button)
        return actions.click(x_px, y_px, button=button)

    elif act_type == "double_click":
        if "x_norm" in action_dict and "y_norm" in action_dict:
            return actions.execute_double_click(action_dict["x_norm"], action_dict["y_norm"])
        return actions.double_click(x_px, y_px)

    elif act_type == "right_click":
        return actions.right_click(x_px, y_px)

    elif act_type == "mouse_move":
        if "x_norm" in action_dict and "y_norm" in action_dict:
            return actions.move_cursor(action_dict["x_norm"], action_dict["y_norm"])
        return actions.mouse_move(x_px, y_px)

    elif act_type == "type" or act_type == "fill":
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


def _dispatch(
    action_decision: Dict[str, Any],
    web_driver_holder: Dict[str, Any],
    app: Optional[str],
    task_id: Optional[str],
) -> Dict[str, Any]:
    """Dispatches action via hybrid Playwright web automation or desktop OS execution."""
    if (app == "browser" or "browser" in (task_id or "").lower()) and action_decision.get("selector"):
        web_driver = web_driver_holder.get("driver")
        if web_driver is None:
            try:
                from agent.core.web_driver import BrowserAutomation
                web_driver = BrowserAutomation()
                web_driver.start()
                web_driver_holder["driver"] = web_driver
            except Exception:
                web_driver = None
        if web_driver and web_driver.page:
            selector = action_decision["selector"]
            act = action_decision.get("action") or action_decision.get("type")
            if act in ("type", "fill"):
                success = web_driver.fill_input(selector, action_decision.get("text", ""))
            else:
                success = web_driver.click_selector(selector)
            return {"ok": True, "method": "playwright_selector"} if success else _execute_action(action_decision)
    return _execute_action(action_decision)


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
    if hasattr(model, "run_id"):
        model.run_id = run_id
    step_cap = guards.StepCap(max_steps=max_steps)
    time_cap = guards.TimeCap(max_seconds=120.0)
    stuck_detector = guards.StuckDetector(threshold_steps=4)
    recovery_engine = guards.RecoveryEngine(max_retries=3)

    # Lazy Playwright holder (only started if a browser selector action is dispatched)
    web_driver_holder: Dict[str, Any] = {"driver": None}

    start_time = time.time()
    history: List[Dict[str, Any]] = []
    step_count = 0
    success_claimed = False
    stopped_reason = None
    error = None
    is_baseline = isinstance(model, ScriptedBaseline)
    run_window_moved = False
    run_actual_geometry: Optional[Dict[str, Any]] = None
    run_startup_delay_applied = 0.0
    run_measured_launch_wait = 0.0
    run_popup_dismissed = 0
    run_popup_observed = False

    for step in range(1, max_steps + 1):
        step_count = step
        step_start_time = time.time()
        print(f"\n[Step {step}/{max_steps}] LOOK: Taking screenshot...")

        # 1. LOOK
        perception.clear_step_cache()
        png_bytes, b64_img = perception.take_screenshot()
        ui_elements = [] if is_baseline else perception.get_ui_tree(target_app=app)
        if perturb_ctx and getattr(perturb_ctx, "popup_enabled", False) and not run_popup_observed:
            try:
                from evals.perturb import is_popup_window_present
                if is_popup_window_present():
                    run_popup_observed = True
            except Exception:
                pass

        # Save step screenshot
        step_img_path = os.path.join(run_trace_dir, f"step_{step}.png")
        try:
            with open(step_img_path, "wb") as f:
                f.write(png_bytes)
        except Exception:
            pass

        # Generate Set-of-Marks overlay for visual agents
        mark_map: Dict[int, Tuple[int, int]] = {}
        if not is_baseline:
            try:
                som_img_path = os.path.join(run_trace_dir, f"step_{step}_som.png")
                _, mark_map = perception.generate_set_of_marks(
                    step_img_path,
                    ui_elements,
                    output_path=som_img_path,
                )
            except Exception:
                pass

        # 2. GUARDS: Check StepCap, TimeCap, and StuckDetector with Recovery Engine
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
                print(f"[GUARD] Stuck frame detected at step {step}: {stuck_reason}. Attempting recovery...")
                if recovery_engine.attempts < recovery_engine.max_retries:
                    recovery_status = recovery_engine.execute_recovery_step(actions)
                    print(f"[GUARD] Executed recovery action: {recovery_status}")
                    stuck_detector.reset_history()
                    trace_entry = {
                        "step": step,
                        "timestamp": time.time(),
                        "action": "recovery",
                        "action_input": {"type": "recovery", "status": recovery_status},
                        "action_result": {"ok": True, "recovery_status": recovery_status},
                        "thought": f"Stuck detected. Executed active recovery: {recovery_status}",
                        "policy_decision": "ALLOW",
                        "policy_reason": "Recovery action safe",
                        "applied_cards": applied_card_ids,
                        "task_prompt": task_prompt,
                        "app": app or "desktop",
                    }
                    with open(os.path.join(run_trace_dir, f"step_{step}.json"), "w", encoding="utf-8") as f:
                        json.dump(trace_entry, f, indent=2)
                    history.append(trace_entry)
                    time.sleep(0.5)
                    continue
                else:
                    stopped_reason = stuck_reason
                    print(f"[Guard: StuckDetector] Max recovery attempts reached. Stopped: {stuck_reason}")
                    break
            else:
                recovery_engine.reset()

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

        # Map Set-of-Marks badge click (click_mark) back to target coordinates
        if action_decision.get("type") == "click_mark" or action_decision.get("action") == "click_mark":
            mark_id = action_decision.get("mark_id")
            if mark_id is not None and mark_id in mark_map:
                target_x, target_y = mark_map[mark_id]
                action_decision["action"] = "click"
                action_decision["coordinate"] = [target_x, target_y]
            else:
                print(f"Warning: Mark ID {mark_id} not present in map.")

        # 4. SAFETY POLICY GUARD
        p_decision, p_reason = policy.check_action(
            action_decision,
            context={"app": app, "task_id": task_id},
        )
        print(f"[Safety Policy] Decision: {p_decision.value} ({p_reason})")

        block_error: Optional[str] = None
        if p_decision == policy.PolicyDecision.BLOCK:
            block_error = f"BLOCKED by safety guard: {p_reason}"
        elif p_decision == policy.PolicyDecision.CONFIRM:
            approved = policy.request_human_confirmation(
                action_decision,
                p_reason,
                interactive=interactive_safety,
            )
            if not approved:
                block_error = f"REJECTED: User denied confirmation for: {p_reason}"

        if block_error:
            action_result = {"ok": False, "error": block_error}
        else:
            action_result = _dispatch(action_decision, web_driver_holder, app, task_id)

        # Inject seeded startup latency once on app launch when perturbation specifies it
        step_delay_applied = 0.0
        if (
            (action_decision.get("action") == "launch" or (is_baseline and step == 1))
            and action_result.get("ok")
            and perturb_ctx is not None
            and getattr(perturb_ctx, "startup_delay", 0.0) > 0.0
            and run_startup_delay_applied == 0.0
        ):
            step_delay_applied = min(float(perturb_ctx.startup_delay), 6.0)
            delay_t0 = time.perf_counter()
            time.sleep(step_delay_applied)
            run_measured_launch_wait = round(time.perf_counter() - delay_t0, 3)
            run_startup_delay_applied = step_delay_applied

        # 5. ACT
        print(f"[Step {step}] ACT: {action_decision.get('action')} - {action_decision.get('thought')}")
        step_window_moved = False
        app_windows = {
            "text_editor": ("mousepad", "gedit"),
            "file_manager": ("thunar",),
            "browser": ("firefox",),
        }.get((app or "").lower(), ("mousepad", "gedit", "thunar", "firefox"))
        if perturb_ctx and getattr(perturb_ctx, "level", "none") in ("mild", "hostile", "severe"):
            try:
                from evals.perturb import apply_window_geometry_with_audit
                for w_name in app_windows:
                    moved, geom = apply_window_geometry_with_audit(w_name, perturb_ctx)
                    if moved and geom is not None:
                        step_window_moved = True
                        run_window_moved = True
                        run_actual_geometry = geom
            except Exception:
                pass
        elif perturb_ctx and run_actual_geometry is None:
            try:
                from evals.perturb import query_window_geometry_wmctrl
                for w_name in app_windows:
                    geom = query_window_geometry_wmctrl(w_name)
                    if geom is not None:
                        run_actual_geometry = geom
                        break
            except Exception:
                pass

        thought_str = str(action_decision.get("thought", "") or "").lower()
        if "dismissed popup" in thought_str or "interruption handled" in thought_str:
            run_popup_dismissed += 1
            run_popup_observed = True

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
            "learned_item_used": action_decision.get("learned_item_used"),
            "applied_cards": applied_card_ids,
            "task_prompt": task_prompt,
            "app": app or "desktop",
            "perturbation": {
                "level": getattr(perturb_ctx, "level", "none") if perturb_ctx else "none",
                "seed": getattr(perturb_ctx, "seed", None) if perturb_ctx else None,
                "window_moved": step_window_moved,
                "actual_geometry": run_actual_geometry,
                "startup_delay_applied": step_delay_applied,
            },
        }
        with open(os.path.join(run_trace_dir, f"step_{step}.json"), "w", encoding="utf-8") as f:
            json.dump(trace_entry, f, indent=2)

        history.append(trace_entry)
        step_duration = time.time() - step_start_time

        # Learning feedback updates (TimingCalibrator & Bandit)
        if getattr(model, "use_learning", False):
            if getattr(model, "timing_calibrator", None) and action_decision.get("action") != "wait":
                try:
                    op_name = str(action_decision.get("step_name") or action_decision.get("action", f"step_{step}"))
                    model.timing_calibrator.record_latency(app or "desktop", op_name, step_duration)
                except Exception:
                    pass
            if getattr(model, "bandit", None):
                try:
                    bandit_meta = action_decision.get("bandit_arm")
                    if not bandit_meta:
                        learned_usage = action_decision.get("learned_item_used")
                        if isinstance(learned_usage, dict) and learned_usage.get("type") == "bandit_arm":
                            bandit_meta = {
                                "key": learned_usage.get("key"),
                                "arm": learned_usage.get("value"),
                            }
                    if isinstance(bandit_meta, dict) and bandit_meta.get("arm"):
                        arm = str(bandit_meta["arm"])
                        ctx_key = bandit_meta.get("key")
                        ok = bool(action_result.get("ok", False))
                        model.bandit.update(arm, success=ok, steps=1, context_key=ctx_key)
                except Exception:
                    pass

        if step_duration > 15.0:
            error = f"Step {step} exceeded timeout limit: {step_duration:.2f}s > 15.0s"
            stopped_reason = "step_timeout"
            print(f"[Guard] StepTimeout: {error}")
            break
        time.sleep(0.3)

    if web_driver_holder.get("driver"):
        web_driver_holder["driver"].close()

    target_geom_str = ""
    if perturb_ctx is not None:
        target_geom_str = (
            f"{getattr(perturb_ctx, 'window_x', 50)},{getattr(perturb_ctx, 'window_y', 50)},"
            f"{getattr(perturb_ctx, 'window_w', 800)},{getattr(perturb_ctx, 'window_h', 600)}"
        )
    actual_geom_str = ""
    if run_actual_geometry:
        actual_geom_str = (
            f"{run_actual_geometry.get('x', 0)},{run_actual_geometry.get('y', 0)},"
            f"{run_actual_geometry.get('w', 0)},{run_actual_geometry.get('h', 0)}"
        )

    audit_payload: Dict[str, Any] = {
        "run_id": run_id,
        "level": getattr(perturb_ctx, "level", "none") if perturb_ctx else "none",
        "seed": getattr(perturb_ctx, "seed", None) if perturb_ctx else None,
        "seeded_startup_delay": float(getattr(perturb_ctx, "startup_delay", 0.0)) if perturb_ctx else 0.0,
        "startup_delay_applied": run_startup_delay_applied,
        "measured_launch_wait": run_measured_launch_wait,
        "target_window_geom": target_geom_str,
        "actual_window_geom": actual_geom_str,
        "window_moved": run_window_moved,
        "actual_geometry": run_actual_geometry,
        "popup_seeded": bool(getattr(perturb_ctx, "popup_enabled", False)) if perturb_ctx else False,
        "popup_spawned": bool(run_popup_observed),
        "popup_dismissed_count": run_popup_dismissed,
        "theme": getattr(perturb_ctx, "theme", None) if perturb_ctx else None,
        "font": f"Sans {getattr(perturb_ctx, 'font_size', 10)}" if perturb_ctx else "",
        "font_size": getattr(perturb_ctx, "font_size", None) if perturb_ctx else None,
        "file_suffix": getattr(perturb_ctx, "file_suffix", "") if perturb_ctx else "",
    }
    try:
        audit_path = os.path.join(run_trace_dir, "perturbation_audit.json")
        with open(audit_path, "w", encoding="utf-8") as af:
            json.dump(audit_payload, af, indent=2)
    except Exception:
        pass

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
        perturbation_audit=audit_payload,
    )
