#!/bin/bash
# run_evals.sh — Runs Phase 2 Evaluation Suite inside the container
set -e
cd /app
export DISPLAY=:1
python3 -m evals.run_suite --save-baseline
