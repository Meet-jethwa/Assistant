# Fresh-Clone Quickstart Guide (`Windows 10/11 + Docker Desktop`)

Step-by-step instructions in plain English to clone, test, and run `computer-agent` from scratch on **Windows 10/11** using **PowerShell** and **WSL2** *(Windows Subsystem for Linux 2 — lets Docker run real Linux apps cleanly on Windows)*.

---

## Step 1 — What to Install & How to Check

Install these 3 tools before starting:
1. **Docker Desktop for Windows** (with **WSL2 backend** enabled in Docker Desktop Settings -> General).
2. **Git for Windows** (includes Git Bash).
3. **Python 3.11 or 3.12** (check *"Add python.exe to PATH"* during install).

Open **PowerShell** and run these one-line checks to verify all 3 are installed:
```powershell
docker --version
wsl --status
git --version
python --version
```
*Expected:* Each command prints a version number without an error (`wsl --status` confirms default version `2`). Make sure **Docker Desktop** is open and says *Engine running* before Step 3.

---

## Step 2 — Clone the Repo & Run Host Checks (~30 seconds)

In **PowerShell**, move to a folder where you keep projects (for example, `Desktop`) and run:
```powershell
git clone https://github.com/Meet-jethwa/Assistant.git
cd Assistant
pip install -r requirements.txt
pytest -q
python scripts/verify_no_fabrication.py
```
*(Optional: create a virtual environment first with `python -m venv .venv; .\.venv\Scripts\Activate.ps1` before `pip install`.)*

**Expected output:**
- `pytest -q`: prints `201 passed, 3 skipped` *(the `3` skipped tests are the live Linux GUI `@pytest.mark.e2e` tests, which skip automatically on Windows because Windows has no X11 Linux display; unit tests mock OS/display calls).*
- `verify_no_fabrication.py`: prints `[PASS] All rates, confidence intervals, task counts, and document blocks strictly verified.`

---

## Step 3 — Build and Start the Virtual Desktop Container (~5–15 min first build)

`Xvfb` is a virtual Linux screen inside Docker, and `noVNC` streams that screen to your web browser so you can watch the agent work without touching your real desktop.

In **PowerShell** (inside the `Assistant` folder):
```powershell
docker compose build
docker compose up -d
docker ps --filter "name=computer-agent"
docker exec -e DISPLAY=:1 computer-agent xdpyinfo | Select-Object -First 5
```
**Expected output:**
- `docker ps` shows `computer-agent` with status `Up ...` and ports `0.0.0.0:5900->5900/tcp, 0.0.0.0:6080->6080/tcp`.
- `xdpyinfo` prints display details (`name of display: :1`, `1280x800`), meaning the virtual screen is ready.

Now open **`http://localhost:6080/vnc.html`** in any browser and click **Connect** (no password required) to watch the XFCE4 Linux desktop live.

---

## Step 4 — Run the Side-by-Side Live Demo (~1 minute)

Runs **Agent A** (`hostile`, blind pixel coordinates) followed by **Agent B** (`hostile`, semantic UI locators) on `edit_001` (Mousepad text editor) while you watch `http://localhost:6080/vnc.html`:

**Option A — Windows PowerShell:**
```powershell
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent `
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101 --agent2 B
```

**Option B — WSL2 / Git Bash:**
```bash
bash scripts/demo.sh
```

**Expected output table (`exact seconds/steps vary by machine timing`):**
```text
======================================================================
  DEMO COMPARISON SUMMARY
======================================================================
Metric                    Agent A (Scripted Replay)    Agent B (Semantic Locators)
----------------------------------------------------------------------
Status                    FAIL                         PASS
Steps Executed            ~16-19                       ~10-12
Execution Time (s)        faster (~20s)                slower (~35s)
Stop Reason               completed                    completed
Trace Folder              traces/run_...               traces/run_...
======================================================================
```
**What this shows:** Agent A finishes faster and prints `completed`, yet **FAILs** because its blind pixel clicks missed the shifted window or hit a popup; Agent B **PASSes**, taking longer because it inspects screen accessibility widgets (`AT-SPI`) each step and waits out popups.

---

## Step 5 — Run All In-Container Tests Including the 3 Live E2E Tests (~1–2 min)

Inside Docker, `DISPLAY=:1` is live, so the `3` end-to-end tests (`tests/test_e2e.py`) open real **Mousepad** and **Thunar** windows instead of skipping:
```powershell
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 -m pytest /app/tests/test_e2e.py -v
```
To run the full suite (unit tests + E2E tests together) inside the container:
```powershell
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 -m pytest /app/tests/ -v
```
**Expected output:**
- `test_e2e.py`: `3 passed` (Mousepad create/save `edit_001`, Mousepad Save As under `hostile` `edit_002`, Thunar create folder under `hostile` `files_001`).
- Full `/app/tests/`: all unit + E2E tests pass (`0` skipped).

---

## Step 6 — Run a 10-Minute Smoke Test (`1` Task x `3` Repeats, ~1–2 min)

Run a small `3`-run `hostile` evaluation writing to `/tmp/smoke/` so canonical `results/` CSVs are never altered:
```powershell
$head = (git rev-parse --short HEAD)
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$head computer-agent `
  python3 /app/evals/run_suite.py --agent B --perturb hostile --tasks edit_001 --seeds 42 --repeats 3 --experiment smoke --output /tmp/smoke/raw_b_hostile.csv
```
**Expected output:** `3/3 [PASS]` (`Success Rate: 100.0%`), saved only to `/tmp/smoke/raw_b_hostile.csv` inside the container. *(Full 810-run matrix reproducibility details live in [`docs/REPRODUCE.md`](REPRODUCE.md).)*

---

## Step 7 — Stop & Clean Up

When finished, stop and remove the running container cleanly:
```powershell
docker compose down
```

---

## Step 8 — Common Problems & Fixes

| Symptom / Error | Cause | How to Fix |
|---|---|---|
| `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine` | Docker Desktop is closed or still starting up. | Open **Docker Desktop**, wait until the bottom-left status says *Engine running*, then retry `docker ps`. |
| `Bind for 0.0.0.0:6080 failed: port is already allocated` (or port `5900`) | Another app or old container is already using noVNC port `6080` or VNC `5900`. | Run `docker compose down`, stop the conflicting process (`netstat -ano \| findstr :6080`), or edit the host port in `docker-compose.yml` (e.g. `6081:6080`). |
| `$'\r': command not found` when running `scripts/demo.sh` or `docker/start.sh` | Windows checked out `.sh` files with CRLF line endings instead of Unix LF. | Ensure `.gitattributes` is active and reset line endings: `git checkout -- scripts/ docker/start.sh` or inside WSL2 run `sed -i 's/\r$//' scripts/*.sh docker/start.sh`. |
| `playwright install --with-deps chromium` fails during `docker compose build` | Temporary network drop or slow CDN downloading Chromium inside Docker build. | Check internet connection / proxy, then re-run `docker compose build` (Docker caches earlier apt layers so retry resumes near Playwright). |
| `no matching manifest for linux/arm64/v8` or image pull failure on `ubuntu:24.04@sha256:...` | Host architecture mismatch or offline/rate-limited Docker Hub pull. | Verify `docker --version` & internet access (`docker pull ubuntu:24.04`). On Apple Silicon / ARM hosts, enable Rosetta emulation or pass `--platform linux/amd64` to `docker compose build`. |
| `docker exec` turns `/app/...` into `C:/Program Files/Git/app/...` | Running `docker exec` inside **Git Bash** (MSYS) automatically translates Linux `/app` paths. | Run the `docker exec` command from **Windows PowerShell**, or prefix the command with `MSYS_NO_PATHCONV=1 docker exec ...` in Git Bash. |
| First `docker compose build` takes 10–15+ minutes | Initial image downloads Ubuntu XFCE packages, Tesseract, AT-SPI, Python wheels, and headless Chromium (~5 GB image). | This is normal once; subsequent builds reuse Docker layer cache and take seconds unless `Dockerfile` / `requirements.txt` changes. |
