#!/usr/bin/env bash
# verify_no_fabrication.sh — Strict verification gate that halts with non-zero exit on ANY data discrepancy.

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Determine python executable
if command -v python3 >/dev/null 2>&1 && python3 --version >/dev/null 2>&1; then
    PY_CMD="python3"
elif command -v python >/dev/null 2>&1; then
    PY_CMD="python"
else
    echo "Python not found in PATH" >&2
    exit 1
fi

"$PY_CMD" "$REPO_ROOT/scripts/verify_no_fabrication.py" "$@"
