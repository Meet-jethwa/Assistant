#!/usr/bin/env bash
set -euo pipefail

echo "===================================================================="
echo "  Computer-Agent Live Demo (Baseline A vs Agent B on hostile edit_001)"
echo "===================================================================="

if ! docker inspect -f '{{.State.Running}}' computer-agent 2>/dev/null | grep -q "true"; then
  echo "[Demo] Starting Docker desktop container..."
  docker compose up -d
  sleep 4
fi

echo "[Demo] Live desktop viewer (noVNC): http://localhost:6080/vnc.html"
echo "[Demo] Running Baseline A (hostile) vs Agent B (hostile) on edit_001 (seed=101)..."
echo ""

docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101 --agent2 B

echo ""
echo "=== What you just saw ==="
echo "- A finished fast but wrong (it reported completed yet the check failed)."
echo "- B is slower because it re-reads the screen each step and waits out popups."
echo "- Stop reason 'completed' means the loop ended, not that the task succeeded; success comes from the objective check on OS state."
echo ""
echo "[Demo] Step-by-step screenshots and logs saved under traces/."
echo "[Demo] Open traces/viewer.html in your browser, or run fallback slideshow: bash scripts/demo_replay.sh"
