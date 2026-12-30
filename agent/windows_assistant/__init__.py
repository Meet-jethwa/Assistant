"""
agent/windows_assistant — Stage 1-2 local-first Windows command launcher (no LLM).
"""

from agent.windows_assistant.intent_model import (
    ALLOWED_INTENT_LABELS,
    DEFAULT_DATASET_PATH,
    DEFAULT_MIN_CONFIDENCE,
    DEFAULT_MODEL_PATH,
    ModelPrediction,
    OfflineIntentClassifier,
    TrainMetrics,
    append_dataset_row,
    dataset_label_counts,
    format_train_report,
    load_optional_classifier,
    train_intent_classifier,
)
from agent.windows_assistant.launcher import (
    COMMAND_SPECS,
    DEFAULT_UNKNOWN_LOG_PATH,
    CommandOutcome,
    CommandSpec,
    check_dangerous_input,
    format_help_text,
    handle_command,
    log_unknown_command,
    match_command,
)

__all__ = [
    "ALLOWED_INTENT_LABELS",
    "COMMAND_SPECS",
    "CommandOutcome",
    "CommandSpec",
    "DEFAULT_DATASET_PATH",
    "DEFAULT_MIN_CONFIDENCE",
    "DEFAULT_MODEL_PATH",
    "DEFAULT_UNKNOWN_LOG_PATH",
    "ModelPrediction",
    "OfflineIntentClassifier",
    "TrainMetrics",
    "append_dataset_row",
    "check_dangerous_input",
    "dataset_label_counts",
    "format_help_text",
    "format_train_report",
    "handle_command",
    "load_optional_classifier",
    "log_unknown_command",
    "match_command",
    "train_intent_classifier",
]
