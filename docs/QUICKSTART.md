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
- Unit test suite passes cleanly (`@pytest.mark.e2e` tests auto-skip when `DISPLAY` is absent; OS/display calls in unit tests are mocked).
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

### Run Real End-to-End Tests (`@pytest.mark.e2e`) Inside Docker (~1 min)
Runs 3 live GUI tasks (`Mousepad` create/save, `Mousepad` Save As under `hostile`, `Thunar` create folder under `hostile`) on virtual display `:1`:
```bash
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/test_e2e.py -v
```

> **WSL2 Note on Line Endings:** If editing shell scripts (`scripts/demo.sh`, `docker/start.sh`) on Windows, keep LF line endings (or run inside WSL2) so `bash scripts/demo.sh` executes cleanly.

---

## 3. Run Common Targets (`Makefile` or Direct `docker exec`)
Inside **WSL2 / Git Bash / Linux** (`make` targets — see [`docs/REPRODUCE.md`](REPRODUCE.md) for pinned image digests & package versions):
- `make test` — Run `pytest tests/ -v` + `scripts/verify_no_fabrication.py`
- `make demo` — Run `bash scripts/demo.sh` (Baseline A `hostile` vs Agent B `hostile` on `edit_001`)
- `make report` — Regenerate `results/summary.md`, `README.md`, `results/learning_curve.png`, `results/gui_success_chart.png`, and verify integrity
- `make eval` — Run the full sequential `810`-run matrix + learning + safety suite inside Docker (`~4 hours` sequentially under `eval_lock`)

In **Windows PowerShell** (without `make`):
```powershell
# Smoke test in under 10 minutes (1 task x 3 repeats, does not overwrite canonical results/):
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(git rev-parse --short HEAD) computer-agent `
  python3 /app/evals/run_suite.py --agent B --perturb hostile --tasks edit_001 --seeds 42 --repeats 3 --output /tmp/smoke/raw_b_hostile.csv

# Regenerate report + GUI chart + verify integrity:
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/make_report.py
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/plot_results.py
python scripts/verify_no_fabrication.py
```
