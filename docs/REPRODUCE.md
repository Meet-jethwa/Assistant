# Reproducibility & Pinned Environment (`docs/REPRODUCE.md`)

Exact container digests, system package versions, pinned Python dependencies, expected benchmark runtimes, and a <10-minute smoke-test path.

---

## 1. Pinned Base & Container Image Digests
- **Base OS:** `Ubuntu 24.04.5 LTS (Noble Numbat)`
- **Dockerfile `FROM` multi-arch index digest:** `ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391`
- **`linux/amd64` manifest digest:** `sha256:b7521181b30c566b297c6b60a0a59124213353c05552c67c76285ffef2866486`
- **Built container digest (`computer-agent-desktop:phase0`):** `sha256:e2a93bcbac80d588bd6f1df7f210f009e3b84801890e9e621cc94b9a68132a33`
- **Virtual Display Settings:** `DISPLAY=:1`, `1280x800x24` (`Xvfb` + `XFCE4`), VNC `:5900`, noVNC `:6080`

---

## 2. Container System (`apt`) Package Versions

Stable Noble GUI, accessibility, OCR, and input tools are pinned with `=` inside [`docker/Dockerfile`](../docker/Dockerfile); security-pocket toolchain packages are recorded here from `dpkg -l` inside the live image:

| Package | Version Recorded (`dpkg -l`) | Pinned in `Dockerfile` | Role |
|---|---|---|---|
| `at-spi2-core` | `2.52.0-1build1` | Yes (`=`) | D-Bus accessibility service |
| `python3-pyatspi` | `2.46.1-1` | Yes (`=`) | Python AT-SPI tree bindings |
| `xfce4` | `4.18` | Yes (`=`) | Desktop environment |
| `xfce4-terminal` | `1.1.3-1build1` | Yes (`=`) | Terminal emulator |
| `mousepad` | `0.6.1-1build2` | Yes (`=`) | Target GTK text editor |
| `thunar` | `4.18.8-1build3` | Yes (`=`) | Target GTK file manager |
| `gedit` | `46.2-2` | Yes (`=`) | Secondary text editor |
| `zenity` | `4.0.1-1build3` | Yes (`=`) | Seeded modal popup injector |
| `xdotool` | `1:3.20160805.1-5build1` | Yes (`=`) | X11 mouse/keyboard injector |
| `wmctrl` | `1.07-7ubuntu3` | Yes (`=`) | X11 window move/resize/focus |
| `scrot` | `1.10-1build2` | Yes (`=`) | Screenshot capture |
| `tesseract-ocr` | `5.3.4-1build5` | Yes (`=`) | OCR fallback engine |
| `novnc` | `1:1.3.0-2` | Yes (`=`) | Web VNC client |
| `websockify` | `0.10.0+dfsg1-5build2` | Yes (`=`) | VNC WebSocket bridge |
| `x11vnc` | `0.9.16-10` | Yes (`=`) | VNC server |
| `firefox` | `1:1snap1-0ubuntu5` | Yes (`=`) | Ubuntu snap stub (Non-GUI tasks use `urllib`) |
| `build-essential` | `12.10ubuntu1` | Yes (`=`) | C/Python build meta-package |
| `xvfb` | `2:21.1.12-1ubuntu1.9` | Unpinned (security updates) | Virtual framebuffer X server |
| `dbus-x11` | `1.14.10-4ubuntu4.1` | Unpinned (security updates) | Session D-Bus launch |
| `python3` / `-dev` / `-venv` | `3.12.3-0ubuntu2.1` | Unpinned (security updates) | Container Python 3.12 runtime |
| `python3-pip` | `24.0+dfsg-1ubuntu1.3` | Unpinned (security updates) | Python package installer |
| `git` | `1:2.43.0-1ubuntu7.5` | Unpinned (security updates) | Git CLI |
| `curl` / `wget` / `net-tools` | `8.5.0-2ubuntu10.16` / `1.21.4-1ubuntu4.5` / `2.10-0.1ubuntu4.4` | Unpinned (security updates) | Container networking/tools |

*(Note: security-pocket packages are intentionally left without `=version` in `Dockerfile` because Canonical removes superseded `-security` deb builds from apt mirrors over time.)*

---

## 3. Pinned Python Dependencies ([`requirements.txt`](../requirements.txt) & [`docker/requirements.txt`](../docker/requirements.txt))

- `pillow==10.4.0`
- `python-dotenv==1.0.1`
- `pydantic==2.8.2`
- `numpy==1.26.4`
- `opencv-python-headless==4.10.0.84`
- `pytesseract==0.3.10`
- `scikit-learn==1.5.1`
- `pytest==8.3.2`
- `matplotlib==3.8.4`
- `playwright==1.45.0`

---

## 4. Expected Runtimes & Smoke Test (< 10 Minutes)

### Full Re-Run (`make eval`) — `~4 hours`
- Runs all `6` sequential configurations (`A, B, C` $\times$ `none, hostile`, `135` runs each = `810` runs) under `eval_lock`, sequentially on virtual display `:1`.
- Expect **`~3.5–4.5 hours`** wall-clock time on a modern 8+ core laptop under Docker Desktop WSL2.

### Smoke Test in Under 10 Minutes (`1` task $\times$ `3` repeats, `~1–2 min`)
Verify live Mousepad + Thunar + AT-SPI + OpenCV + `eval_lock` end-to-end without overwriting canonical `results/` CSVs:
```bash
# 1) Three real end-to-end tests inside the live container (~1 min):
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests/test_e2e.py -v

# 2) Quick 1-task x 3-repeat hostile benchmark into /tmp (~1.5 min):
docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(git rev-parse --short HEAD) computer-agent \
  python3 /app/evals/run_suite.py --agent B --perturb hostile --tasks edit_001 --seeds 42 --repeats 3 --output /tmp/smoke/raw_b_hostile.csv
```
