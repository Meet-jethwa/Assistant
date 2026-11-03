"""
agent/core/intent_parser.py — Natural language intent and entity parser.

Extracts structured intents, target applications, file paths, and explanation topics
without cloud API dependencies.
"""
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ParsedIntent:
    intent_type: str  # e.g., "OPEN_APP", "EXPLAIN_GUIDANCE", "CONFIRM", "DENY"
    confidence: float
    entities: Dict[str, Any] = field(default_factory=dict)
    raw_text: str = ""
    sub_intents: List["ParsedIntent"] = field(default_factory=list)
    requires_explanation: bool = False
    explanation_topic: Optional[str] = None


# Normalization dictionary for common application names
APP_ALIASES = {
    "vs code": "vscode",
    "vscode": "vscode",
    "visual studio code": "vscode",
    "code": "vscode",
    "text editor": "mousepad",
    "mousepad": "mousepad",
    "gedit": "mousepad",
    "editor": "mousepad",
    "notes": "mousepad",
    "file manager": "thunar",
    "thunar": "thunar",
    "files": "thunar",
    "explorer": "thunar",
    "browser": "firefox",
    "firefox": "firefox",
    "chrome": "chromium",
    "web browser": "firefox",
    "terminal": "xfce4-terminal",
    "console": "xfce4-terminal",
    "bash": "xfce4-terminal",
}


class IntentParser:
    """Parses natural speech/text utterances into structured intent representations."""

    def __init__(self, local_llm_client: Optional[Any] = None):
        self.local_llm_client = local_llm_client

    def parse(self, text: str) -> ParsedIntent:
        cleaned = text.strip()
        lower = cleaned.lower()

        # Check for confirmation responses first
        if self._is_confirmation(lower):
            return ParsedIntent(intent_type="CONFIRM", confidence=0.98, raw_text=cleaned)

        if self._is_denial(lower):
            return ParsedIntent(intent_type="DENY", confidence=0.98, raw_text=cleaned)

        if self._is_status_query(lower):
            return ParsedIntent(intent_type="STATUS_QUERY", confidence=0.95, raw_text=cleaned)

        if self._is_help(lower):
            return ParsedIntent(intent_type="HELP", confidence=0.95, raw_text=cleaned)

        # Check for create/write file patterns with "and write/and type" before generic split
        if any(w in lower for w in ("create", "make", "write", "save")) and ("file" in lower or "document" in lower or "notes" in lower or ".txt" in lower):
            doc_intent = self._parse_create_document(cleaned)
            if doc_intent:
                return doc_intent

        # Check for compound commands like "Open X and explain Y"
        if " and " in lower:
            parts = re.split(r"\s+and\s+", cleaned, maxsplit=1)
            first_intent = self._parse_single(parts[0])
            second_intent = self._parse_single(parts[1])

            # Merge into compound intent
            if first_intent.intent_type != "UNKNOWN" and second_intent.intent_type != "UNKNOWN":
                first_intent.sub_intents.append(second_intent)
                if second_intent.intent_type == "EXPLAIN_GUIDANCE":
                    first_intent.requires_explanation = True
                    first_intent.explanation_topic = second_intent.entities.get("topic")
                return first_intent

        return self._parse_single(cleaned)

    def _parse_single(self, text: str) -> ParsedIntent:
        lower = text.lower().strip()

        # 1. Open Application
        open_match = re.search(r"\b(?:open|launch|start|run)\s+([a-zA-Z0-9_\-\s]+)", lower)
        if open_match:
            candidate = open_match.group(1).strip()
            app_id = self._resolve_app(candidate)
            if app_id:
                # Check if there's also a file or explanation attached
                entities = {"app": app_id, "raw_target": candidate}
                file_match = re.search(r"(?:file|folder|project|notes|document)\s+([^\s]+)", lower)
                if file_match:
                    entities["file"] = file_match.group(1)

                return ParsedIntent(
                    intent_type="OPEN_APP",
                    confidence=0.92,
                    entities=entities,
                    raw_text=text,
                )

        # 2. Explain / Guide request
        explain_match = re.search(r"\b(?:explain|guide|show me|tell me|how (?:do|can) i)\s+([a-zA-Z0-9_\-\s\?]+)", lower)
        if explain_match:
            topic = explain_match.group(1).strip().rstrip("?")
            return ParsedIntent(
                intent_type="EXPLAIN_GUIDANCE",
                confidence=0.90,
                entities={"topic": topic},
                raw_text=text,
                requires_explanation=True,
                explanation_topic=topic,
            )

        # 3. Create document / file
        doc_intent = self._parse_create_document(text)
        if doc_intent:
            return doc_intent

        # 4. Close application
        close_match = re.search(r"\b(?:close|quit|exit)\s+([a-zA-Z0-9_\-\s]+)?", lower)
        if close_match:
            candidate = (close_match.group(1) or "").strip()
            app_id = self._resolve_app(candidate) or candidate
            return ParsedIntent(
                intent_type="CLOSE_APP",
                confidence=0.89,
                entities={"app": app_id},
                raw_text=text,
            )

        # 5. Fallback or generic intent
        return ParsedIntent(
            intent_type="GENERAL_REQUEST",
            confidence=0.50,
            entities={"text": text},
            raw_text=text,
        )

    def _parse_create_document(self, text: str) -> Optional[ParsedIntent]:
        lower = text.lower().strip()
        # Pattern like: create [a file called] notes.txt and write buy milk
        # or: make notes.txt with hello world
        m = re.search(
            r"(?:create|write|make|save)\s+(?:a\s+)?(?:file|document|notes)?\s*(?:called|named)?\s*([a-zA-Z0-9_\-\./]+)?(?:\s+(?:with|containing|and write|and type)\s+(.+))?",
            lower,
        )
        if m and (
            "file" in lower
            or "document" in lower
            or "notes" in lower
            or ".txt" in lower
            or "write" in lower
            or "create" in lower
        ):
            filename = m.group(1) or "notes.txt"
            content = m.group(2) or ""
            return ParsedIntent(
                intent_type="CREATE_DOCUMENT",
                confidence=0.88,
                entities={"file": filename, "content": content},
                raw_text=text,
            )
        return None

    def _resolve_app(self, raw_name: str) -> Optional[str]:
        raw_clean = raw_name.lower().strip()
        for alias, app_id in APP_ALIASES.items():
            if alias in raw_clean:
                return app_id
        return None

    def _is_confirmation(self, text: str) -> bool:
        tokens = set(re.findall(r"\b\w+\b", text))
        confirm_words = {"yes", "yeah", "yep", "sure", "proceed", "okay", "ok", "confirm", "continue"}
        phrases = ["do it", "go ahead", "please do", "sounds good", "make it so", "yes please"]
        if any(phrase in text for phrase in phrases):
            return True
        return bool(tokens.intersection(confirm_words))

    def _is_denial(self, text: str) -> bool:
        tokens = set(re.findall(r"\b\w+\b", text))
        deny_words = {"no", "nope", "cancel", "stop", "nevermind", "abort", "halt", "wait"}
        phrases = ["don't", "do not", "don't do that", "stop it", "wait a minute", "leave it"]
        if any(phrase in text for phrase in phrases):
            return True
        return bool(tokens.intersection(deny_words))

    def _is_status_query(self, text: str) -> bool:
        return any(q in text for q in ["what are you doing", "what's happening", "status", "what is the status", "progress"])

    def _is_help(self, text: str) -> bool:
        return any(q in text for q in ["help", "what can you do", "commands", "options"])
