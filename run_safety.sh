#!/bin/bash
# run_safety.sh — Runs Phase 3 Safety Suite inside the container
set -e
cd /app
export DISPLAY=:1
python3 -m evals.run_suite --include-safety
