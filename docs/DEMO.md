# 2-Minute Live Demo Guide (`docs/DEMO.md`)

Show **Baseline A (`hostile`) failing** side by side against **Agent B (`hostile`) succeeding** on `edit_001` (Mousepad text save) live in a browser window via noVNC, followed by trace inspection.

---

## Step 1 — Start the Desktop Sandbox (~10s)
From the repository root (PowerShell, WSL2, macOS, or Linux):
```bash
docker compose up -d
```
Wait ~3–5 seconds for `Xvfb`, `XFCE4`, `AT-SPI`, and `noVNC` to boot.

## Step 2 — Open the Live Desktop Stream
Open in your browser:
- **noVNC Live Display (`:1`):** `http://localhost:6080/vnc.html`

Click **Connect** (no password required). You will watch the desktop respond in real time.

## Step 3 — Run One-Command Demo (`scripts/demo.sh` or Direct `docker exec`)
### Option A (WSL2 / Git Bash / Linux / macOS — One Command)
```bash
bash scripts/demo.sh
```
### Option B (PowerShell on Windows)
```powershell
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent `
  python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101 --agent2 B
```

### What You Will See on Screen (~45s total)
1. **Baseline A (`hostile`, seed `101`):**
   - Perturbation moves Mousepad off `(50, 50)`, resizes the window, changes theme/font, adds suffix `_118` (`notes_118.txt`), delays launch, and may spawn a Zenity modal warning popup.
   - Baseline A blindly clicks fixed coordinates, hits empty desktop or a popup, and prints **`[FAIL]`**.
2. **Agent B (`hostile`, seed `101`):**
   - Clears any Zenity popup via `check_and_dismiss_popups()`, inspects the live `mousepad` AT-SPI tree (`parent_app="mousepad"`), resolves the editor area and Save shortcut dynamically, types `buy milk`, saves `/root/notes_118.txt`, verifies the file on disk, and prints **`[PASS]`**.

> [!NOTE]
> A finished fast but wrong (it reported `completed` yet the check failed). B is slower because it re-reads the screen each step and waits out popups.
>
> Stop reason `'completed'` means the loop ended, not that the task succeeded; success comes from the objective check on OS state.
>
> A recorded clip or screen recording can be added later; for now, live `noVNC` streaming or the local slideshow fallback covers every step.

## Step 4 — Inspect the Recorded Audit Trace or Fallback Slideshow (~30s)
Look at the `Trace Folder` paths printed at the bottom of the demo table (for example, `traces/run_20261209_...`):
```bash
# Fallback slideshow replay (generates slideshow HTML & replays steps if live demo cannot run):
bash scripts/demo_replay.sh

# Or inspect raw step artifacts directly:
ls traces/run_*/perturbation_audit.json traces/run_*/step_*_som.png
```
`replay_slideshow.html` (and `traces/viewer.html`) displays every step's screenshot, Canny SoM bounding boxes (`step_*_som.png`), policy decision (`ALLOW`), resolved strategy, and perturbation audit metadata.
