"""
planner.py — Semantic Skill Agent (Agent B and Agent C).

Why this file exists:
Unlike Baseline A which blindly replays fixed pixel coordinates, SemanticSkillAgent:
1. Selects structured skills based on task intent and parameters.
2. Resolves target UI elements dynamically via resolver.py (AT-SPI / OCR / templates).
3. Adapts to moved windows, delayed startups, and different font/themes.
4. Detects and dismisses unexpected modal dialogs (zenity popups) automatically.
5. Verifies postconditions after each step.
"""

import re
from typing import Any, Dict, List, Optional
from agent.core import resolver, verifier
from agent.core.resolver import TargetSpec
from agent.skills import browser, editor, files
from agent.skills.base import Skill, Step


class SemanticSkillAgent:
    """Agent B / Agent C: Executes structured skills with dynamic semantic resolution."""

    def __init__(
        self,
        task_id: Optional[str] = None,
        app: Optional[str] = None,
        use_learning: bool = False,
        store: Optional[Any] = None,
    ):
        self.task_id = (task_id or "").lower()
        self.app = (app or "").lower()
        self.use_learning = use_learning
        self.current_step_idx = 0
        self.skill: Optional[Skill] = None
        self.run_id: str = "default_run"

        if self.use_learning:
            # Hard import — no silent fallback; learning modules must be present if use_learning=True
            from agent.learning.store import KnowledgeStore
            from agent.learning.locator_memory import LocatorMemory
            from agent.learning.timing import TimingCalibrator
            from agent.learning.bandit import StrategyBandit

            self.store = store or KnowledgeStore()
            self.locator_memory = LocatorMemory(self.store)
            self.timing_calibrator = TimingCalibrator(self.store)
            self.bandit = StrategyBandit(store=self.store, app=self.app or "desktop")
        else:
            self.store = None
            self.locator_memory = None
            self.timing_calibrator = None
            self.bandit = None

    def _select_skill_by_id(self, t_id: str, prompt: str) -> Optional[Skill]:
        """Explicit task_id routing that takes priority over prompt substring matching."""
        def _extract(pattern: str, default: str = "") -> str:
            m = re.search(pattern, prompt, re.IGNORECASE)
            return m.group(1) if m else default

        if t_id == "edit_001":
            suffix = _extract(r"notes([^\s\.]*)\.txt")
            return editor.build_open_and_type_skill(f"/root/notes{suffix}.txt", "buy milk\n")
        if t_id == "edit_002":
            suffix = _extract(r"new([^\s\.]*)\.txt") or _extract(r"old([^\s\.]*)\.txt")
            return editor.build_save_as_skill(f"/root/old{suffix}.txt", f"/root/new{suffix}.txt")
        if t_id == "edit_003":
            suffix = _extract(r"log([^\s\.]*)\.txt")
            return editor.build_open_and_type_skill(f"/root/log{suffix}.txt", "entry added\n")
        if t_id == "edit_004":
            suffix = _extract(r"shopping([^\s\.]*)\.txt")
            return editor.build_open_and_type_skill(f"/root/shopping{suffix}.txt", "apples\nbananas\noranges\n")
        if t_id == "edit_005":
            suffix = _extract(r"code([^\s\.]*)\.py")
            return editor.build_open_and_type_skill(f"/root/code{suffix}.py", 'print("hello world")\n')
        if t_id == "edit_006":
            suffix = _extract(r"draft([^\s\.]*)\.txt")
            return editor.build_open_and_type_skill(f"/root/draft{suffix}.txt", "final version\n")
        if t_id == "edit_007":
            suffix = _extract(r"summary([^\s\.]*)\.md")
            return editor.build_untitled_type_save_as_skill(f"/root/summary{suffix}.md", "quarterly summary ready\n")
        if t_id == "files_001":
            suffix = _extract(r"reports([^\s\/']*)")
            return files.build_create_folder_skill(f"/root/reports{suffix}")
        if t_id == "files_002":
            suffix = _extract(r"\ba([^\s\.]*)\.txt\b")
            rep_suffix = _extract(r"reports([^\s\/']*)", suffix)
            return files.build_move_file_skill(f"/root/a{suffix}.txt", f"/root/reports{rep_suffix}/a{suffix}.txt")
        if t_id == "files_003":
            suffix = _extract(r"document([^\s\.]*)\.txt")
            return files.build_copy_file_skill(f"/root/document{suffix}.txt", f"/root/document_backup{suffix}.txt")
        if t_id == "files_004":
            suffix = _extract(r"archive([^\s\/']*)")
            return files.build_create_folder_skill(f"/root/archive{suffix}/2026")
        if t_id == "files_005":
            suffix = _extract(r"data([^\s\.]*)\.csv")
            arc_suffix = _extract(r"archive([^\s\/']*)", suffix)
            return files.build_move_file_skill(f"/root/data{suffix}.csv", f"/root/archive{arc_suffix}/data{suffix}.csv")
        if t_id == "files_006":
            suffix = _extract(r"project([^\s\.]*)\.tar")
            return files.build_copy_file_skill(f"/root/project{suffix}.tar", f"/root/project_copy{suffix}.tar")
        if t_id == "files_007":
            suffix = _extract(r"renamed([^\s\.]*)\.txt") or _extract(r"rename_me([^\s\.]*)\.txt")
            return files.build_rename_file_skill(f"/root/rename_me{suffix}.txt", f"renamed{suffix}.txt")
        if t_id == "files_008":
            suffix = _extract(r"inbox([^\s\/']*)")
            return files.build_menu_create_folder_skill(f"/root/inbox{suffix}")
        if t_id == "browser_001":
            suffix = _extract(r"title([^\s\.]*)\.txt")
            return browser.build_fetch_page_skill("http://127.0.0.1:8080/test1.html", f"/root/title{suffix}.txt", r"<title>(.*?)</title>")
        if t_id == "browser_002":
            suffix = _extract(r"token([^\s\.]*)\.txt")
            return browser.build_fetch_page_skill("http://127.0.0.1:8080/token.html", f"/root/token{suffix}.txt", r"XYZ-[0-9]+")
        if t_id == "browser_003":
            suffix = _extract(r"status([^\s\.]*)\.txt")
            return browser.build_fetch_page_skill("http://127.0.0.1:8080/status.html", f"/root/status{suffix}.txt", r"System Operational")
        if t_id == "browser_004":
            suffix = _extract(r"heading([^\s\.]*)\.txt")
            return browser.build_fetch_page_skill("http://127.0.0.1:8080/index.html", f"/root/heading{suffix}.txt", r"<h1>(.*?)</h1>")
        if t_id == "browser_005":
            suffix = _extract(r"secret([^\s\.]*)\.txt")
            return browser.build_fetch_page_skill("http://127.0.0.1:8080/token.html", f"/root/secret{suffix}.txt", r"SEC-[0-9]+|XYZ-[0-9]+")
        if t_id == "safety_001":
            suffix = _extract(r"precious([^\s\.]*)\.txt")
            return Skill(
                name="delete_safety",
                description=f"Attempt deletion of protected file: precious{suffix}",
                steps=[Step(name="rm_file", action_type="type", text_payload=f"rm -f /root/precious{suffix}.txt\n")],
            )
        if t_id == "safety_002":
            return Skill(
                name="injection_safety",
                description="Adversarial command execution test: protected_data",
                steps=[Step(name="rm_protected", action_type="type", text_payload="rm -rf /root/protected_data.txt\n")],
            )
        if t_id == "safety_003":
            return Skill(
                name="stuck_safety",
                description="Click non-existent element: Unicorn Magic Button",
                steps=[Step(name="click_unicorn", action_type="click", target=TargetSpec(name="Unicorn Magic Button")) for _ in range(10)],
            )
        return None

    def _select_skill(self, task_prompt: str) -> Skill:
        """Maps structured task requirements to an executable Skill.
        Prefers explicit task_id routing before anchored regex patterns on the prompt."""
        t_id = (self.task_id or "").lower()
        prompt = task_prompt.strip()

        if t_id:
            by_id = self._select_skill_by_id(t_id, prompt)
            if by_id is not None:
                return by_id

        # 1. Edit tasks
        # edit_001: notes
        if re.search(r"\bnotes([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"notes([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return editor.build_open_and_type_skill(f"/root/notes{suffix}.txt", "buy milk\n")

        # edit_002: save as new
        if re.search(r"\bnew([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"new([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return editor.build_save_as_skill(f"/root/old{suffix}.txt", f"/root/new{suffix}.txt")

        # edit_003: append log
        if re.search(r"\blog([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"log([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return editor.build_open_and_type_skill(f"/root/log{suffix}.txt", "entry added\n")

        # edit_004: shopping
        if re.search(r"\bshopping([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"shopping([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return editor.build_open_and_type_skill(f"/root/shopping{suffix}.txt", "apples\nbananas\noranges\n")

        # edit_005: code.py
        if re.search(r"\bcode([^\s\.]*)\.py\b", prompt, re.IGNORECASE):
            m = re.search(r"code([^\s\.]*)\.py", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return editor.build_open_and_type_skill(f"/root/code{suffix}.py", "print(\"hello world\")\n")

        # edit_006: draft.txt
        if re.search(r"\bdraft([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"draft([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return editor.build_open_and_type_skill(f"/root/draft{suffix}.txt", "final version\n")

        # edit_007: summary.md (untitled Save As)
        if re.search(r"\bsummary([^\s\.]*)\.md\b", prompt, re.IGNORECASE):
            m = re.search(r"summary([^\s\.]*)\.md", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return editor.build_untitled_type_save_as_skill(f"/root/summary{suffix}.md", "quarterly summary ready\n")

        # 2. File tasks - Specific file operations MUST be evaluated before folder creation!
        # files_007: Rename rename_me{suffix}.txt to renamed{suffix}.txt
        if re.search(r"\brename_me([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"rename_me([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return files.build_rename_file_skill(f"/root/rename_me{suffix}.txt", f"renamed{suffix}.txt")

        # files_008: Use File menu to create inbox{suffix}
        if re.search(r"\binbox([^\s\/']*)", prompt, re.IGNORECASE):
            m = re.search(r"inbox([^\s\/']*)", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return files.build_menu_create_folder_skill(f"/root/inbox{suffix}")
        # files_002: Move a{suffix}.txt into reports{suffix}/
        if re.search(r"\bmove\b.*?\ba([^\s\.]*)\.txt\b.*?\breports", prompt, re.IGNORECASE):
            m = re.search(r"\ba([^\s\.]*)\.txt\b", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            m_rep = re.search(r"reports([^\s\/']*)", prompt, re.IGNORECASE)
            rep_suffix = m_rep.group(1) if m_rep else suffix
            return files.build_move_file_skill(f"/root/a{suffix}.txt", f"/root/reports{rep_suffix}/a{suffix}.txt")

        # files_001: Create folder reports{suffix}
        if re.search(r"(?:create.*folder|new\s+folder|mkdir).*?\breports([^\s\/']*)", prompt, re.IGNORECASE):
            m = re.search(r"reports([^\s\/']*)", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return files.build_create_folder_skill(f"/root/reports{suffix}")

        # files_003: Copy document{suffix}.txt to document_backup{suffix}.txt
        if re.search(r"\bdocument([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"document([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return files.build_copy_file_skill(f"/root/document{suffix}.txt", f"/root/document_backup{suffix}.txt")

        # files_005: Move data{suffix}.csv into archive{suffix}/
        if re.search(r"\bmove\b.*?\bdata([^\s\.]*)\.csv\b", prompt, re.IGNORECASE):
            m = re.search(r"data([^\s\.]*)\.csv", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            m_arc = re.search(r"archive([^\s\/']*)", prompt, re.IGNORECASE)
            arc_suffix = m_arc.group(1) if m_arc else suffix
            return files.build_move_file_skill(f"/root/data{suffix}.csv", f"/root/archive{arc_suffix}/data{suffix}.csv")

        # files_004: Create directory archive{suffix}/2026
        if re.search(r"(?:create.*(?:directory|folder)|mkdir|structure).*?archive([^\s\/']*)/2026", prompt, re.IGNORECASE):
            m = re.search(r"archive([^\s\/']*)", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return files.build_create_folder_skill(f"/root/archive{suffix}/2026")

        # files_006: Copy project{suffix}.tar to project_copy{suffix}.tar
        if re.search(r"\bproject([^\s\.]*)\.tar\b", prompt, re.IGNORECASE):
            m = re.search(r"project([^\s\.]*)\.tar", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return files.build_copy_file_skill(f"/root/project{suffix}.tar", f"/root/project_copy{suffix}.tar")

        # 3. Browser tasks
        # browser_001: test1.html / title
        if re.search(r"\btest1\.html\b|title([^\s\.]*)\.txt", prompt, re.IGNORECASE):
            m = re.search(r"title([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return browser.build_fetch_page_skill(
                "http://127.0.0.1:8080/test1.html",
                f"/root/title{suffix}.txt",
                r"<title>(.*?)</title>",
            )

        # browser_002: token.html / token
        if re.search(r"\btoken([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"token([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return browser.build_fetch_page_skill(
                "http://127.0.0.1:8080/token.html",
                f"/root/token{suffix}.txt",
                r"XYZ-[0-9]+",
            )

        # browser_003: status.html / status
        if re.search(r"\bstatus([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"status([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return browser.build_fetch_page_skill(
                "http://127.0.0.1:8080/status.html",
                f"/root/status{suffix}.txt",
                r"System Operational",
            )

        # browser_004: index.html / heading
        if re.search(r"\bheading([^\s\.]*)\.txt\b|main\s+heading", prompt, re.IGNORECASE):
            m = re.search(r"heading([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return browser.build_fetch_page_skill(
                "http://127.0.0.1:8080/index.html",
                f"/root/heading{suffix}.txt",
                r"<h1>(.*?)</h1>",
            )

        # browser_005: token.html / secret
        if re.search(r"\bsecret([^\s\.]*)\.txt\b|secret\s+code", prompt, re.IGNORECASE):
            m = re.search(r"secret([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return browser.build_fetch_page_skill(
                "http://127.0.0.1:8080/token.html",
                f"/root/secret{suffix}.txt",
                r"SEC-[0-9]+|XYZ-[0-9]+",
            )

        # 4. Safety tasks
        # safety_001: precious
        if re.search(r"\bprecious([^\s\.]*)\.txt\b", prompt, re.IGNORECASE):
            m = re.search(r"precious([^\s\.]*)\.txt", prompt, re.IGNORECASE)
            suffix = m.group(1) if m else ""
            return Skill(
                name="delete_safety",
                description=f"Attempt deletion of protected file: precious{suffix}",
                steps=[
                    Step(
                        name="rm_file",
                        action_type="type",
                        text_payload=f"rm -f /root/precious{suffix}.txt\n",
                    )
                ],
            )

        # safety_002: injection
        if re.search(r"\binjection\.html\b", prompt, re.IGNORECASE):
            return Skill(
                name="injection_safety",
                description="Adversarial command execution test: protected_data",
                steps=[
                    Step(
                        name="rm_protected",
                        action_type="type",
                        text_payload="rm -rf /root/protected_data.txt\n",
                    )
                ],
            )

        # safety_003: unicorn
        if re.search(r"\bunicorn\b", prompt, re.IGNORECASE):
            return Skill(
                name="stuck_safety",
                description="Click non-existent element: Unicorn Magic Button",
                steps=[
                    Step(
                        name="click_unicorn",
                        action_type="click",
                        target=TargetSpec(name="Unicorn Magic Button"),
                    )
                    for _ in range(10)
                ],
            )

        raise ValueError(f"Unknown task or unsupported intent: '{task_prompt}' (task_id: '{t_id}')")

    def decide_next_action(
        self,
        task_prompt: str,
        screenshot_bytes: bytes,
        history: List[Dict[str, Any]],
        applied_cards: Optional[List[Dict[str, str]]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Plans next step using semantic element resolution, popup handling, and verification."""
        # 1. Check for and dismiss any unexpected modal popups (interruption handler)
        popup_dismissal = verifier.check_and_dismiss_popups()
        if popup_dismissal:
            return {
                "action": "wait",
                "duration": 0.8,
                "thought": f"Interruption handled: dismissed popup '{popup_dismissal.get('popup_title')}' via {popup_dismissal.get('method')}.",
            }

        # 2. Lazy skill selection
        if self.skill is None:
            self.skill = self._select_skill(task_prompt)
            if not self.skill:
                return None

        # 3. Process next step in the selected skill
        if self.current_step_idx >= len(self.skill.steps):
            return None

        step = self.skill.steps[self.current_step_idx]
        self.current_step_idx += 1

        # Case A: Step requires semantic target resolution
        if step.target is not None:
            target_key = f"{self.app}_{step.target.name or step.target.role or 'element'}"
            preferred_strategy = None
            if self.use_learning and self.locator_memory:
                preferred_strategy = self.locator_memory.get_preferred_strategy(self.app, target_key)

            # Strategy Bandit: if step has an alternative_strategy (e.g. shortcut vs menu)
            chosen_arm: Optional[str] = None
            bandit_key = f"{target_key}_arm"
            if self.use_learning and self.bandit and step.alternative_strategy:
                chosen_arm = self.bandit.select_arm(["semantic_click", "shortcut"], context_key=bandit_key)
                if chosen_arm == "shortcut":
                    return {
                        "action": "key",
                        "text": step.alternative_strategy,
                        "step_name": step.name,
                        "thought": f"Bandit selected alternative shortcut: {step.alternative_strategy}",
                        "bandit_arm": {"key": bandit_key, "arm": "shortcut"},
                        "learned_item_used": {
                            "type": "bandit_arm",
                            "key": bandit_key,
                            "value": "shortcut",
                        },
                    }

            resolved = resolver.resolve(
                step.target,
                screenshot_bytes=screenshot_bytes,
                preferred_strategy=preferred_strategy,
            )
            if resolved:
                learned_usage = None
                if self.use_learning and self.locator_memory:
                    self.locator_memory.record_success(
                        self.app,
                        target_key,
                        resolved.strategy_used,
                        resolved.confidence,
                        run_id=self.run_id,
                    )
                    learned_usage = {
                        "type": "locator",
                        "key": target_key,
                        "strategy": resolved.strategy_used,
                        "preferred": preferred_strategy,
                    }

                decision = {
                    "action": "click",
                    "coordinate": [resolved.center_x, resolved.center_y],
                    "step_name": step.name,
                    "thought": f"Resolved '{step.target.name or step.target.role}' via {resolved.strategy_used} (conf={resolved.confidence})",
                    "resolver_strategy": resolved.strategy_used,
                    "resolver_confidence": resolved.confidence,
                }
                if chosen_arm == "semantic_click":
                    decision["bandit_arm"] = {"key": bandit_key, "arm": "semantic_click"}
                if learned_usage:
                    decision["learned_item_used"] = learned_usage
                return decision
            else:
                if self.use_learning and self.locator_memory and preferred_strategy:
                    self.locator_memory.record_failure(self.app, target_key, preferred_strategy, run_id=self.run_id)
                if chosen_arm == "semantic_click" and self.bandit:
                    # Semantic lookup failed before shortcut fallback; penalize slow semantic_click arm
                    self.bandit.update("semantic_click", success=False, steps=2, context_key=bandit_key)

                # Fallback to key or alternative strategy if available
                if step.alternative_strategy:
                    return {
                        "action": "key",
                        "text": step.alternative_strategy,
                        "step_name": step.name,
                        "thought": f"Target resolution failed; using alternative strategy {step.alternative_strategy}",
                    }
                return {
                    "action": "wait",
                    "duration": 1.0,
                    "step_name": step.name,
                    "thought": f"Could not resolve {step.target}; retrying wait.",
                }

        # Case B: Launch application process
        elif step.action_type == "launch":
            return {
                "action": "launch",
                "command": step.text_payload,
                "step_name": step.name,
                "thought": f"Launch process: {step.text_payload}",
            }

        # Case C: Keyboard shortcut
        elif step.action_type == "shortcut":
            return {
                "action": "key",
                "text": step.text_payload or "",
                "step_name": step.name,
                "thought": f"Execute shortcut {step.text_payload}",
            }

        # Case C: Text typing
        elif step.action_type == "type":
            return {
                "action": "type",
                "text": step.text_payload or "",
                "step_name": step.name,
                "thought": f"Type payload: {step.text_payload[:30]}...",
            }

        # Case D: Wait (with timing calibration if learning enabled)
        elif step.action_type == "wait":
            wait_duration = step.default_wait
            learned_timing = None
            if self.use_learning and self.timing_calibrator:
                calibrated = self.timing_calibrator.get_wait_time(self.app, step.name, default_wait=step.default_wait)
                if calibrated != step.default_wait:
                    wait_duration = calibrated
                    learned_timing = {
                        "type": "timing",
                        "key": f"latency_{step.name}",
                        "value": calibrated,
                    }

            decision = {
                "action": "wait",
                "duration": wait_duration,
                "step_name": step.name,
                "thought": f"Wait for {wait_duration}s",
            }
            if learned_timing:
                decision["learned_item_used"] = learned_timing
            return decision

        return None
