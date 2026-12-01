# Fresh-Clone Quickstart (Windows Docker Desktop + WSL2)

Verified commands to clone, run the unit/integrity gates on Windows or WSL2, start the Linux X11 desktop container, and run demos or full benchmarks.

---

## Prerequisites
1. **Docker Desktop for Windows** with the **WSL2 backend** enabled (running).
2. **Git** and **Python 3.11 or 3.12** (for running host-side unit tests and integrity checks; the GUI container ships its own Python 3.12 + Ubuntu 24.04 + XFCE4 environment).

---

## 1. Clone & Verify Unit Tests + Anti-Fabrication Audit (~20s)
In PowerShell or WSL2 Ubuntu:
```powershell
git clone https://github.com/Meet-jethwa/Assistant.git
cd Assistant
pip install -r requirements.txt
pytest tests/ -q
python scripts/verify_no_fabrication.py
```
Expected result:
- `172 passed` (no GUI display needed; OS/display calls are cleanly unit-mocked).
- `[PASS] All rates, confidence intervals, task counts, and document blocks strictly verified.`

---

## 2. Build & Boot the Containerized Linux Desktop
```bash
docker compose build
docker compose up -d
```
Verify the container is healthy and the virtual X11 screen (`:1`) is active:
```bash
docker exec -e DISPLAY=:1 computer-agent xdpyinfo >/dev/null && echo "Desktop :1 ready"
```
Watch live via browser at: `http://localhost:6080/vnc.html`

> **WSL2 Note on Line Endings:** If editing shell scripts (`scripts/demo.sh`, `docker/start.sh`) on Windows, keep LF line endings (or run inside WSL2) so `bash scripts/demo.sh` executes cleanly.

---

## 3. Run Common Targets (`Makefile` or Direct `docker exec`)
Inside **WSL2 / Git Bash / Linux** (`make` targets):
- `make test` — Run `pytest tests/ -v` + `scripts/verify_no_fabrication.py`
- `make demo` — Run `bash scripts/demo.sh` (Baseline A `hostile` vs Agent B `hostile` on `edit_001`)
- `make report` — Regenerate `results/summary.md`, `README.md`, `results/learning_curve.png`, `results/gui_success_chart.png`, and verify integrity
- `make eval` — Run the full sequential `810`-run matrix + learning + safety suite inside Docker (`~3–4` hours sequentially under `eval_lock`)

In **Windows PowerShell** (without `make`):
```powershell
# Side-by-side live demo (A vs B on hostile edit_001):
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent `
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101 --agent2 B

# Quick single-task diagnostic run (does not touch results/raw_*.csv):
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent `
  python3 /app/evals/run_suite.py --agent B --perturb hostile --tasks edit_001 --seeds 42 --repeats 3 --output /tmp/diag.csv

# Regenerate report + GUI chart + verify integrity:
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/make_report.py
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/plot_results.py
python scripts/verify_no_fabrication.py
```
