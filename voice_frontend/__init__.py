"""
voice_frontend — Phase 8 host-side offline voice interface (zero LLM).

Strictly limited to a fixed 5-command desktop set:
  - create_folder (files_001)
  - move_file     (files_002)
  - write_note    (edit_001)
  - save_as       (edit_002)
  - rename_file   (files_007)
"""

from voice_frontend.intent_classifier import (
    COMMAND_SPECS,
    SUPPORTED_COMMANDS,
    ClassificationResult,
    FixedIntentClassifier,
    build_confirmation_prompt,
)

__all__ = [
    "COMMAND_SPECS",
    "SUPPORTED_COMMANDS",
    "ClassificationResult",
    "FixedIntentClassifier",
    "build_confirmation_prompt",
]
