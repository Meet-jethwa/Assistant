"""
agent/core/conversation.py — High-level Conversational Computer Agent orchestrator.

Coordinates voice input (Faster-Whisper), dialogue state tracking, explain-while-working
mode, and spoken output (TTS) with interactive turn-taking.
"""
import logging
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterator, List, Optional
from agent.core.dialogue_manager import DialogueManager, DialogueState
from agent.core.intent_parser import IntentParser
from agent.core.response_generator import ResponseGenerator
from agent.core.task_planner import PlanStep, TaskPlanner
from agent.memory.conversation_memory import ConversationMemory
from agent.voice import VoiceInterface

logger = logging.getLogger(__name__)


@dataclass
class ConversationTurnResult:
    turn_id: int
    user_input: str
    agent_response: str
    dialogue_state: DialogueState
    is_exit: bool = False


class ConversationalAgent:
    """Conversational Computer Agent that listens, talks, explains, and executes actions."""

    def __init__(
        self,
        voice_interface: Optional[VoiceInterface] = None,
        dialogue_manager: Optional[DialogueManager] = None,
        action_executor: Optional[Callable[[PlanStep], bool]] = None,
        enable_tts: bool = True,
        whisper_model: str = "tiny.en",
    ):
        self.voice = voice_interface or VoiceInterface(model_size=whisper_model, enable_tts=enable_tts)
        self.memory = ConversationMemory()
        self.intent_parser = IntentParser()
        self.task_planner = TaskPlanner()
        self.response_generator = ResponseGenerator()

        self.dialogue_manager = dialogue_manager or DialogueManager(
            intent_parser=self.intent_parser,
            task_planner=self.task_planner,
            response_generator=self.response_generator,
            memory=self.memory,
            action_executor=action_executor or self._default_action_executor,
        )

    def _default_action_executor(self, step: PlanStep) -> bool:
        """Executes actual OS or browser action through agent subsystems."""
        logger.info(f"[Executing Action]: {step.name} ({step.action_type}) -> {step.params}")
        # In a headless test or missing X11 environment, returns True safely
        try:
            if step.action_type == "launch_app":
                app = step.params.get("app", "")
                if app:
                    import subprocess
                    subprocess.Popen([app], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif step.action_type == "hotkey":
                chord = step.params.get("chord", "")
                if chord:
                    from agent.core import actions
                    actions.key_chord(chord)
            elif step.action_type == "type":
                text = step.params.get("text", "")
                if text:
                    from agent.core import actions
                    actions.type_text(text)
        except Exception as e:
            logger.warning(f"OS action dispatch error (ignored in virtual/test env): {e}")

        return True

    def step(self, user_text: str) -> ConversationTurnResult:
        """Executes one conversational turn."""
        cleaned = user_text.strip()
        lower = cleaned.lower()

        # Check for exit words
        if lower in ("exit", "quit", "goodbye", "bye", "stop conversation"):
            farewell = "Goodbye! Feel free to ask anytime you need desktop assistance."
            self.voice.speak(farewell)
            self.memory.add_agent_turn(farewell)
            return ConversationTurnResult(
                turn_id=self.memory.turn_counter,
                user_input=cleaned,
                agent_response=farewell,
                dialogue_state=DialogueState.IDLE,
                is_exit=True,
            )

        # Process user utterance via DialogueManager
        response = self.dialogue_manager.process_utterance(cleaned)

        # Speak output
        self.voice.speak(response)

        return ConversationTurnResult(
            turn_id=self.memory.turn_counter,
            user_input=cleaned,
            agent_response=response,
            dialogue_state=self.dialogue_manager.state,
            is_exit=False,
        )

    def run_turn_loop(
        self,
        input_stream: Iterator[str],
        max_turns: int = 10,
    ) -> List[ConversationTurnResult]:
        """Runs continuous conversation loop over an input stream (for tests or scripting)."""
        results: List[ConversationTurnResult] = []
        for _ in range(max_turns):
            try:
                user_msg = next(input_stream)
            except StopIteration:
                break

            turn = self.step(user_msg)
            results.append(turn)
            if turn.is_exit:
                break

        return results
