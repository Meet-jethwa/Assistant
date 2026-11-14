"""
agent/core/response_generator.py — Natural spoken and textual response generator.

Provides:
1. Intent acknowledgments and roadmap explanations.
2. Pre-action intent statements ("I am now opening...").
3. Post-action verification reports ("VS Code is open. Verification succeeded.").
4. Interactive guidance explanations ("To run your project, you can use...").
5. Confirmation prompts ("Would you like me to do that?").
"""
from typing import Any, Dict, List, Optional
from agent.core.intent_parser import ParsedIntent


class ResponseGenerator:
    """Generates natural language spoken/textual feedback for the conversational loop."""

    def greet(self) -> str:
        return "Hello! I'm your desktop assistant. You can speak to me or type commands, and I'll explain what I'm doing as we work."

    def explain_intent_ack(self, intent: ParsedIntent, plan_descriptions: List[str]) -> str:
        """Generates initial acknowledgment explaining what the agent understood and will do."""
        app = intent.entities.get("app")
        app_name = "VS Code" if app == "vscode" else (app.capitalize() if app else "the application")

        if intent.intent_type == "OPEN_APP":
            if intent.requires_explanation:
                topic = intent.explanation_topic or "how to run your project"
                return (
                    f"Sure. I'm opening {app_name}. Once it's open, I'll help you locate "
                    f"the project folder and explain {topic}."
                )
            return f"Understood. Opening {app_name} now."

        elif intent.intent_type == "EXPLAIN_GUIDANCE":
            topic = intent.entities.get("topic", "your project")
            return f"I can help with that. Let's look at {topic} together."

        elif intent.intent_type == "CREATE_DOCUMENT":
            filename = intent.entities.get("file", "document")
            return f"Understood. I will create {filename} and write the content for you."

        elif intent.intent_type == "CLOSE_APP":
            return f"Closing {app_name} now."

        elif intent.intent_type == "STATUS_QUERY":
            return "I am currently monitoring the desktop and ready for the next action."

        elif intent.intent_type == "HELP":
            return (
                "I can launch applications, edit files, manage folders, and walk you "
                "through running code while explaining each step. What would you like to do?"
            )

        return f"Understood. Starting: {intent.raw_text}"

    def explain_pre_action(self, step_description: str, reason: Optional[str] = None) -> str:
        if reason:
            return f"I am now going to {step_description} in order to {reason}."
        return f"Now: {step_description}."

    def explain_post_action(self, step_description: str, success: bool, next_action_prompt: Optional[str] = None) -> str:
        status_word = "completed successfully" if success else "encountered an issue"
        base_msg = f"{step_description} {status_word}."
        if next_action_prompt:
            return f"{base_msg} {next_action_prompt}"
        return base_msg

    def ask_confirmation(self, proposed_action: str) -> str:
        """Formulates an explicit confirmation question before risky or milestone actions."""
        return f"{proposed_action}. Would you like me to do that?"

    def explain_guidance(self, topic: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Provides spoken educational explanation for a requested topic."""
        topic_lower = topic.lower()
        if "run" in topic_lower or "project" in topic_lower:
            return (
                "To run your project, you can open the built-in terminal using Ctrl+tilde (`), "
                "ensure your virtual environment is active, and execute the run command or entry script."
            )
        elif "dependencies" in topic_lower or "install" in topic_lower:
            return "Dependencies can be verified by checking requirements.txt or package.json in your workspace root."
        elif "test" in topic_lower:
            return "You can run your automated test suite by executing 'pytest' in the project directory."

        return f"Here is how you handle {topic}: verify prerequisites, open the relevant workspace, and follow the project README guidelines."

    def explain_recovery(self, tier: str, details: Optional[str] = None) -> str:
        return f"The window state was unresponsive. Applying recovery tier: {tier} to reset input focus."

    def explain_completion(self, summary: str) -> str:
        return f"All steps finished. {summary}"

