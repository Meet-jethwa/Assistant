#!/usr/bin/env bash
set -euo pipefail

# Fallback trace slideshow replay when live noVNC demo cannot run.
# Usage: bash scripts/demo_replay.sh [traces/run_<id>] [--delay 1.0] [--no-browser]
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

PYTHONPATH="$REPO_ROOT" python3 "$SCRIPT_DIR/replay_trace.py" "$@"
