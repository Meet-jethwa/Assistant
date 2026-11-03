"""
agent/core/dialogue_manager.py — State machine managing turn-taking, confirmation, and plan execution.

Controls dialogue transitions, ensures confirmation is received before risky actions,
and coordinates with the task planner and response generator.
"""
from enum import Enum
from typing import Any, Callable, Dict, List, Optional
from agent.core.intent_parser import IntentParser, ParsedIntent
from agent.core.response_generator import ResponseGenerator
from agent.core.task_planner import PlanStep, TaskPlan, TaskPlanner
from agent.memory.conversation_memory import ConversationMemory


class DialogueState(str, Enum):
    IDLE = "IDLE"
    WAITING_CONFIRMATION = "WAITING_CONFIRMATION"
    EXECUTING = "EXECUTING"
    EXPLAINING = "EXPLAINING"
    PLAN_FINISHED = "PLAN_FINISHED"


class DialogueManager:
    """Coordinates conversational turn-taking, confirmation gates, and plan progression."""

    def __init__(
        self,
        intent_parser: Optional[IntentParser] = None,
        task_planner: Optional[TaskPlanner] = None,
        response_generator: Optional[ResponseGenerator] = None,
        memory: Optional[ConversationMemory] = None,
        action_executor: Optional[Callable[[PlanStep], bool]] = None,
    ):
        self.intent_parser = intent_parser or IntentParser()
        self.task_planner = task_planner or TaskPlanner()
        self.response_generator = response_generator or ResponseGenerator()
        self.memory = memory or ConversationMemory()
        self.action_executor = action_executor or (lambda step: True)

        self.state = DialogueState.IDLE
        self.current_plan: Optional[TaskPlan] = None

    def process_utterance(self, user_text: str) -> str:
        """Processes a single user utterance and produces the appropriate spoken agent response."""
        parsed_intent = self.intent_parser.parse(user_text)
        self.memory.add_user_turn(user_text, intent=parsed_intent.intent_type, entities=parsed_intent.entities)

        # 1. Handle confirmation state if waiting for user confirmation
        if self.state == DialogueState.WAITING_CONFIRMATION:
            return self._handle_confirmation_response(parsed_intent)

        # 2. General Intent / Status handling
        if parsed_intent.intent_type == "CONFIRM":
            return "There is currently no pending action awaiting confirmation. What would you like me to do?"

        if parsed_intent.intent_type == "DENY":
            self.state = DialogueState.IDLE
            self.current_plan = None
            return "Understood. Standing by for your next instruction."

        if parsed_intent.intent_type in ("STATUS_QUERY", "HELP"):
            response = self.response_generator.explain_intent_ack(parsed_intent, [])
            self.memory.add_agent_turn(response)
            return response

        # 3. Create and start executing a new TaskPlan
        self.current_plan = self.task_planner.create_plan(parsed_intent)
        if not self.current_plan.steps:
            response = self.response_generator.explain_intent_ack(parsed_intent, [])
            self.memory.add_agent_turn(response)
            return response

        # Initial acknowledgment explaining plan
        ack_text = self.response_generator.explain_intent_ack(
            parsed_intent, [s.description for s in self.current_plan.steps]
        )

        # Execute first step or prompt
        progress_text = self._advance_plan()
        full_response = f"{ack_text} {progress_text}".strip()
        self.memory.add_agent_turn(full_response)
        return full_response

    def _handle_confirmation_response(self, intent: ParsedIntent) -> str:
        pending = self.memory.get_pending_confirmation()

        if intent.intent_type == "CONFIRM":
            self.memory.clear_pending_confirmation()
            self.state = DialogueState.EXECUTING

            # Advance past the confirmation prompt step
            if self.current_plan and not self.current_plan.is_finished:
                current_step = self.current_plan.get_current_step()
                if current_step and current_step.action_type == "confirm_prompt":
                    self.current_plan.advance()

            # Execute the confirmed action
            progress_text = self._advance_plan()
            response = f"Okay. {progress_text}".strip()
            self.memory.add_agent_turn(response)
            return response

        elif intent.intent_type == "DENY":
            self.memory.clear_pending_confirmation()
            self.state = DialogueState.IDLE
            self.current_plan = None
            response = "Okay, cancelled that step. What would you like to do instead?"
            self.memory.add_agent_turn(response)
            return response

        else:
            # Ambiguous input while awaiting confirmation
            prompt = pending.get("prompt", "Proceed?") if pending else "Should I proceed?"
            response = f"I'm waiting to know whether to proceed with: {prompt}. Please answer yes or no."
            self.memory.add_agent_turn(response)
            return response

    def _advance_plan(self) -> str:
        """Executes plan steps sequentially until complete or confirmation required."""
        if not self.current_plan or self.current_plan.is_finished:
            self.state = DialogueState.PLAN_FINISHED
            return "All tasks are complete."

        responses: List[str] = []

        while not self.current_plan.is_finished:
            step = self.current_plan.get_current_step()
            if not step:
                break

            # If step requires confirmation, prompt user and pause execution
            if step.requires_confirmation or step.action_type == "confirm_prompt":
                self.state = DialogueState.WAITING_CONFIRMATION
                prompt_text = step.confirmation_prompt or step.description
                self.memory.set_pending_confirmation({"step_id": step.step_id, "prompt": prompt_text})
                question = self.response_generator.ask_confirmation(prompt_text)
                responses.append(question)
                break

            # Explain pre-action & execute step
            if step.action_type == "explain":
                topic = step.params.get("topic", "your project")
                explanation = self.response_generator.explain_guidance(topic)
                responses.append(explanation)
                step.is_executed = True
                step.success = True
                self.current_plan.advance()
                continue

            # Execute real/mock action
            self.state = DialogueState.EXECUTING
            pre_note = self.response_generator.explain_pre_action(step.description)
            responses.append(pre_note)

            success = self.action_executor(step)
            step.is_executed = True
            step.success = success

            post_note = self.response_generator.explain_post_action(step.description, success)
            responses.append(post_note)

            self.current_plan.advance()

            # If the next step requires confirmation, stop here to ask the user
            next_step = self.current_plan.get_current_step()
            if next_step and (next_step.requires_confirmation or next_step.action_type == "confirm_prompt"):
                self.state = DialogueState.WAITING_CONFIRMATION
                next_prompt = next_step.confirmation_prompt or next_step.description
                self.memory.set_pending_confirmation({"step_id": next_step.step_id, "prompt": next_prompt})
                question = self.response_generator.ask_confirmation(next_prompt)
                responses.append(question)
                break

        if self.current_plan.is_finished:
            self.state = DialogueState.PLAN_FINISHED

        return " ".join(responses)
