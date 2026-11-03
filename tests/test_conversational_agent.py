"""
tests/test_conversational_agent.py — Unit and integration tests for the Conversational Computer Agent.

Covers:
Phase 1: Continuous turn-taking conversation loop
Phase 2: Natural language intent and entity parsing
Phase 3: Explain-while-working mode (pre-action, post-action, guidance)
Phase 4: Multi-step task planning and confirmation gating
Phase 5: Contextual memory and entity resolution
Phase 6: Local LLM graceful fallback
End-to-End: Multi-turn dialogue workflow
"""
import pytest
from unittest.mock import MagicMock

from agent.conversation import (
    ConversationalAgent,
    ConversationMemory,
    DialogueManager,
    DialogueState,
    IntentParser,
    ParsedIntent,
    ResponseGenerator,
    TaskPlanner,
)
from agent.core.local_llm import LocalLLMClient
from agent.voice import VoiceInterface


# ── Phase 1: Voice conversation & continuous turn-taking ────────────────────

def test_conversational_agent_init():
    voice = VoiceInterface(enable_tts=False)
    agent = ConversationalAgent(voice_interface=voice, enable_tts=False)
    assert agent.dialogue_manager is not None
    assert agent.memory is not None


def test_conversational_turn_exit():
    voice = VoiceInterface(enable_tts=False)
    agent = ConversationalAgent(voice_interface=voice, enable_tts=False)

    turn = agent.step("goodbye")
    assert turn.is_exit is True
    assert "Goodbye" in turn.agent_response


def test_conversational_turn_loop():
    voice = VoiceInterface(enable_tts=False)
    agent = ConversationalAgent(voice_interface=voice, enable_tts=False)

    inputs = iter(["what can you do?", "exit"])
    results = agent.run_turn_loop(inputs, max_turns=5)

    assert len(results) == 2
    assert results[0].is_exit is False
    assert results[1].is_exit is True


# ── Phase 2: Natural language command understanding ─────────────────────────

def test_intent_parser_open_app():
    parser = IntentParser()
    res = parser.parse("Open VS Code")
    assert res.intent_type == "OPEN_APP"
    assert res.entities.get("app") == "vscode"


def test_intent_parser_compound_command():
    parser = IntentParser()
    res = parser.parse("Open VS Code and explain how I can run my project")
    assert res.intent_type == "OPEN_APP"
    assert res.entities.get("app") == "vscode"
    assert res.requires_explanation is True
    assert "run" in (res.explanation_topic or "").lower()


def test_intent_parser_create_document():
    parser = IntentParser()
    res = parser.parse("Create a file called notes.txt and write buy milk")
    assert res.intent_type == "CREATE_DOCUMENT"
    assert res.entities.get("file") == "notes.txt"
    assert "milk" in res.entities.get("content", "")


def test_intent_parser_confirm_deny():
    parser = IntentParser()
    assert parser.parse("Yes, do it").intent_type == "CONFIRM"
    assert parser.parse("sure").intent_type == "CONFIRM"
    assert parser.parse("no, cancel that").intent_type == "DENY"


# ── Phase 3: Explain actions and task progress ──────────────────────────────

def test_response_generator_explanations():
    gen = ResponseGenerator()
    intent = ParsedIntent(
        intent_type="OPEN_APP",
        confidence=0.9,
        entities={"app": "vscode"},
        requires_explanation=True,
        explanation_topic="how to run my project",
    )

    ack = gen.explain_intent_ack(intent, ["Open VS Code", "Open folder"])
    assert "opening VS Code" in ack
    assert "explain" in ack

    pre_note = gen.explain_pre_action("clicking File -> Open Folder")
    assert "clicking File -> Open Folder" in pre_note

    guidance = gen.explain_guidance("how to run project")
    assert "terminal" in guidance.lower() or "run" in guidance.lower()


# ── Phase 4: Multi-step planning & confirmation gating ──────────────────────

def test_task_planner_decomposition():
    planner = TaskPlanner()
    intent = ParsedIntent(
        intent_type="OPEN_APP",
        confidence=0.9,
        entities={"app": "vscode"},
        requires_explanation=True,
        explanation_topic="how to run my project",
        raw_text="Open VS Code and explain how I can run my project",
    )

    plan = planner.create_plan(intent)
    assert len(plan.steps) >= 3
    # First step should launch VS Code
    assert plan.steps[0].action_type == "launch_app"
    # Second step should require confirmation for opening folder
    assert plan.steps[1].requires_confirmation is True


def test_dialogue_manager_confirmation_flow():
    mock_executor = MagicMock(return_value=True)
    manager = DialogueManager(action_executor=mock_executor)

    # 1. User gives compound command
    resp1 = manager.process_utterance("Open VS Code and explain how I can run my project")
    assert "opening vs code" in resp1.lower()
    assert "Would you like me to do that?" in resp1
    assert manager.state == DialogueState.WAITING_CONFIRMATION

    # 2. User confirms
    resp2 = manager.process_utterance("Yes, do it")
    assert "Okay" in resp2
    assert manager.state in (DialogueState.PLAN_FINISHED, DialogueState.IDLE, DialogueState.EXECUTING)


def test_dialogue_manager_cancellation_flow():
    manager = DialogueManager()

    # 1. Ask for compound command
    manager.process_utterance("Open VS Code and explain how I can run my project")
    assert manager.state == DialogueState.WAITING_CONFIRMATION

    # 2. User cancels
    resp = manager.process_utterance("no, don't do that")
    assert "cancelled" in resp.lower()
    assert manager.state == DialogueState.IDLE


# ── Phase 5: Contextual memory & pronoun resolution ─────────────────────────

def test_conversation_memory_tracking_and_resolution():
    mem = ConversationMemory()
    mem.add_user_turn("Open VS Code", intent="OPEN_APP", entities={"app": "vscode"})

    assert mem.context.app == "vscode"
    resolved = mem.resolve_reference("the app")
    assert resolved == "vscode"

    mem.add_user_turn("create notes.txt", intent="CREATE_DOCUMENT", entities={"file": "notes.txt"})
    assert mem.context.file_path == "notes.txt"
    assert mem.resolve_reference("it") == "notes.txt"


# ── Phase 6: Local LLM fallback ─────────────────────────────────────────────

def test_local_llm_client_offline_fallback():
    # Points to an unmapped port
    client = LocalLLMClient(base_url="http://127.0.0.1:54321", timeout=0.1)
    assert client.is_available() is False
    assert client.generate("hello") is None


# ── End-to-End Dialogue Flow ────────────────────────────────────────────────

def test_full_conversational_workflow():
    executed_steps = []

    def mock_action(step):
        executed_steps.append(step.name)
        return True

    voice = VoiceInterface(enable_tts=False)
    agent = ConversationalAgent(voice_interface=voice, action_executor=mock_action, enable_tts=False)

    # Turn 1:
    turn1 = agent.step("Open VS Code and explain how I can run my project.")
    assert "opening VS Code" in turn1.agent_response
    assert "Would you like me to do that?" in turn1.agent_response
    assert "launch_vscode" in executed_steps

    # Turn 2:
    turn2 = agent.step("Yes, do it.")
    assert "Okay" in turn2.agent_response
    assert "perform_folder_open" in executed_steps
    assert "terminal" in turn2.agent_response.lower() or "dependencies" in turn2.agent_response.lower() or "project" in turn2.agent_response.lower()
