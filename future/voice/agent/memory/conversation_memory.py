"""
agent/memory/conversation_memory.py — Multi-turn dialogue context and entity tracking.

Tracks:
1. Turn history (user utterances, agent responses, actions taken).
2. Active focus (current application, active document/file, project path).
3. Pending actions requiring user confirmation or clarification.
4. Pronoun and entity resolution ("it", "that", "the project").
"""
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class DialogueTurn:
    turn_id: int
    speaker: str  # "user" | "agent"
    text: str
    intent: Optional[str] = None
    entities: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    action_executed: Optional[str] = None
    step_success: Optional[bool] = None


@dataclass
class ActiveContext:
    app: Optional[str] = None
    window_title: Optional[str] = None
    file_path: Optional[str] = None
    project_path: Optional[str] = None
    last_topic: Optional[str] = None
    last_action_description: Optional[str] = None


class ConversationMemory:
    """Stores conversational history, active entities, and pending confirmations."""

    def __init__(self, max_turns: int = 50):
        self.max_turns = max_turns
        self.turns: List[DialogueTurn] = []
        self.context = ActiveContext()
        self.pending_confirmation: Optional[Dict[str, Any]] = None
        self.turn_counter = 0

    def add_user_turn(self, text: str, intent: Optional[str] = None, entities: Optional[Dict[str, Any]] = None) -> DialogueTurn:
        self.turn_counter += 1
        turn = DialogueTurn(
            turn_id=self.turn_counter,
            speaker="user",
            text=text,
            intent=intent,
            entities=entities or {},
        )
        self.turns.append(turn)
        if len(self.turns) > self.max_turns:
            self.turns.pop(0)

        # Update context based on extracted entities
        if entities:
            if "app" in entities and entities["app"]:
                self.context.app = entities["app"]
            if "file" in entities and entities["file"]:
                self.context.file_path = entities["file"]
            if "project" in entities and entities["project"]:
                self.context.project_path = entities["project"]
            if "topic" in entities and entities["topic"]:
                self.context.last_topic = entities["topic"]

        return turn

    def add_agent_turn(self, text: str, action_executed: Optional[str] = None, step_success: Optional[bool] = None) -> DialogueTurn:
        self.turn_counter += 1
        turn = DialogueTurn(
            turn_id=self.turn_counter,
            speaker="agent",
            text=text,
            action_executed=action_executed,
            step_success=step_success,
        )
        self.turns.append(turn)
        if len(self.turns) > self.max_turns:
            self.turns.pop(0)
        return turn

    def set_pending_confirmation(self, action_data: Dict[str, Any]):
        """Sets an action waiting for user confirmation (e.g. 'Would you like me to do that?')."""
        self.pending_confirmation = action_data

    def get_pending_confirmation(self) -> Optional[Dict[str, Any]]:
        return self.pending_confirmation

    def clear_pending_confirmation(self) -> Optional[Dict[str, Any]]:
        pending = self.pending_confirmation
        self.pending_confirmation = None
        return pending

    def resolve_reference(self, reference_word: str) -> Optional[str]:
        """Resolves pronouns like 'it', 'that', 'the file', 'the app' to contextual entities."""
        ref = reference_word.lower().strip()
        if ref in ("it", "that", "this"):
            # Check most recent contextual entity
            if self.context.file_path:
                return self.context.file_path
            if self.context.app:
                return self.context.app
            if self.context.project_path:
                return self.context.project_path
        elif ref in ("app", "the app", "the application"):
            return self.context.app
        elif ref in ("file", "the file", "the document"):
            return self.context.file_path
        elif ref in ("project", "the project", "folder", "the folder"):
            return self.context.project_path or self.context.file_path

        return None

    def get_recent_history(self, n: int = 5) -> List[DialogueTurn]:
        return self.turns[-n:]

    def reset(self):
        self.turns.clear()
        self.context = ActiveContext()
        self.pending_confirmation = None
        self.turn_counter = 0

