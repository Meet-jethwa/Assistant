"""
agent/windows_assistant/gmail_draft.py — Taint-safe draft-only Gmail composer (Stage 10).

Zero OAuth tokens, zero Gmail passwords, zero automatic sending.
Opens a strictly validated, URL-encoded compose draft tab at https://mail.google.com/mail/.
UNTRUSTED quotes (e.g. from doc_search.py) can ONLY appear in passive body text and can
never alter 'to', 'su', template selection, or control flow.
"""

from dataclasses import dataclass
import re
from typing import Any, Callable, Dict, Optional
import urllib.parse
import webbrowser

from agent.windows_assistant.memory import validate_email_address
from agent.windows_assistant.taint import Integrity, TaintedValue, require_trusted, untrusted_text

GMAIL_COMPOSE_BASE = "https://mail.google.com/mail/"
MAX_DRAFT_URL_LEN = 2000
MAX_SUBJECT_LEN = 160
_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

EMAIL_TEMPLATES: Dict[str, Dict[str, str]] = {
    "meeting": {
        "subject": "Meeting: {topic}",
        "body": "Hi {recipient},\n\nI would like to discuss {topic} ({date}).\n{points}\n\nBest regards,",
    },
    "leave": {
        "subject": "Leave Request: {topic}",
        "body": "Hi {recipient},\n\nI am writing to request leave regarding {topic} on {date}.\n{points}\n\nThank you,",
    },
    "update": {
        "subject": "Update: {topic}",
        "body": "Hi {recipient},\n\nHere is a quick update on {topic} ({date}).\n{points}\n\nRegards,",
    },
    "followup": {
        "subject": "Follow-up: {topic}",
        "body": "Hi {recipient},\n\nFollowing up on {topic} ({date}).\n{points}\n\nBest regards,",
    },
    "generic": {
        "subject": "{topic}",
        "body": "Hi {recipient},\n\nWriting regarding {topic} ({date}).\n{points}\n\nRegards,",
    },
}


@dataclass(frozen=True)
class GmailDraftResult:
    ok: bool
    url: str
    to: str
    subject: str
    body: str
    template: str
    truncated: bool = False
    has_untrusted_quote: bool = False
    error: Optional[str] = None


def infer_template_key(topic: str) -> str:
    low = (topic or "").lower()
    if any(k in low for k in ("leave", "absent", "sick", "vacation")):
        return "leave"
    if any(k in low for k in ("meeting", "call", "sync", "schedule")):
        return "meeting"
    if any(k in low for k in ("follow up", "followup", "reminder")):
        return "followup"
    if any(k in low for k in ("update", "status", "progress", "report")):
        return "update"
    return "generic"


def _reject_crlf_and_ctrl(val: str, field_name: str) -> str:
    if "\r" in val or "\n" in val or "\x00" in val:
        raise ValueError(f"Header injection / CRLF rejected in '{field_name}'.")
    return _CTRL_CHARS_RE.sub("", val).strip()


def _build_url(to_email: str, subject: str, body: str) -> str:
    params = {
        "view": "cm",
        "fs": "1",
        "to": to_email,
        "su": subject,
        "body": body,
    }
    return f"{GMAIL_COMPOSE_BASE}?{urllib.parse.urlencode(params, quote_via=urllib.parse.quote)}"


def compose_gmail_draft(
    *,
    to_email: Any,
    recipient_name: Any,
    topic: Any,
    template_key: Optional[Any] = None,
    date_text: Any = "soon",
    points: Any = "",
    doc_quote: Optional[Any] = None,
    max_url_len: int = MAX_DRAFT_URL_LEN,
) -> GmailDraftResult:
    """Builds a draft-only Gmail compose URL enforcing CaMeL/FIDES taint separation."""
    try:
        trusted_to = str(require_trusted(to_email, "gmail.to"))
        trusted_name = str(require_trusted(recipient_name, "gmail.recipient"))
        trusted_topic = str(require_trusted(topic, "gmail.topic"))
        trusted_date = str(require_trusted(date_text, "gmail.date"))
        trusted_points = str(require_trusted(points, "gmail.points"))
        tpl_raw = infer_template_key(trusted_topic) if template_key is None else str(require_trusted(template_key, "gmail.template"))
    except ValueError as e:
        return GmailDraftResult(ok=False, url="", to="", subject="", body="", template="", error=str(e))

    email_err = validate_email_address(trusted_to)
    if email_err:
        return GmailDraftResult(ok=False, url="", to="", subject="", body="", template=tpl_raw, error=email_err)

    try:
        clean_to = _reject_crlf_and_ctrl(trusted_to, "to")
        clean_topic = _reject_crlf_and_ctrl(trusted_topic, "topic")
        clean_name = _reject_crlf_and_ctrl(trusted_name, "recipient")
        clean_date = _reject_crlf_and_ctrl(trusted_date, "date")
    except ValueError as e:
        return GmailDraftResult(ok=False, url="", to="", subject="", body="", template=tpl_raw, error=str(e))

    tpl_key = tpl_raw if tpl_raw in EMAIL_TEMPLATES else "generic"
    tpl = EMAIL_TEMPLATES[tpl_key]
    subject = _reject_crlf_and_ctrl(tpl["subject"].format(topic=clean_topic), "su")[:MAX_SUBJECT_LEN]
    body_text = tpl["body"].format(
        recipient=clean_name or "there",
        topic=clean_topic,
        date=clean_date or "soon",
        points=_CTRL_CHARS_RE.sub("", trusted_points).strip(),
    ).strip()

    has_quote = False
    if doc_quote is not None:
        # Always treat quoted document/file/email content as UNTRUSTED passive data only.
        tainted_q = doc_quote if isinstance(doc_quote, TaintedValue) else untrusted_text(str(doc_quote), source="doc_quote")
        if tainted_q.integrity == Integrity.UNTRUSTED or str(tainted_q.value).strip():
            safe_quote = _CTRL_CHARS_RE.sub("", str(tainted_q.value)).strip()
            if safe_quote:
                has_quote = True
                body_text += f"\n\n--- Quoted Note (passive untrusted data) ---\n{safe_quote}"

    cap = max(256, int(max_url_len))
    url = _build_url(clean_to, subject, body_text)
    truncated = False
    if len(url) > cap:
        truncated = True
        suffix = "\n...[truncated]"
        lo, hi = 0, len(body_text)
        best_body = ""
        while lo <= hi:
            mid = (lo + hi) // 2
            cand_body = body_text[:mid] + suffix
            if len(_build_url(clean_to, subject, cand_body)) <= cap:
                best_body = cand_body
                lo = mid + 1
            else:
                hi = mid - 1
        body_text = best_body
        url = _build_url(clean_to, subject, body_text)

    if not url.startswith(GMAIL_COMPOSE_BASE + "?"):
        return GmailDraftResult(ok=False, url="", to="", subject="", body="", template=tpl_key, error="Unexpected Gmail URL generated.")

    return GmailDraftResult(
        ok=True,
        url=url,
        to=clean_to,
        subject=subject,
        body=body_text,
        template=tpl_key,
        truncated=truncated,
        has_untrusted_quote=has_quote,
    )


def open_gmail_draft(
    draft: GmailDraftResult,
    *,
    open_url_fn: Optional[Callable[[str, int], bool]] = None,
) -> bool:
    """Opens a verified draft-only Gmail compose URL in the default browser (never sends)."""
    if not draft.ok or not draft.url.startswith(GMAIL_COMPOSE_BASE + "?view=cm"):
        return False
    opener = open_url_fn or webbrowser.open
    return bool(opener(draft.url, 2))
