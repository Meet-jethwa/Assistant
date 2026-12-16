# Guide: Filling In Your `README.md` Personal Placeholders (`docs/AUTHOR_NOTES_GUIDE.md`)

Use this guide to fill in the two `[I will write: ...]` placeholders inside the `## How this was built (AI-assisted)` section of [`README.md`](../README.md).

> [!WARNING]
> **Read This First:** Do **NOT** copy the example sentences below word-for-word. Replace them with short, plain sentences in your own words describing only what **you actually designed, checked, and ran**. In a technical interview, reviewers will ask **"what did YOU do?"** and expect you to explain every bullet out loud.

---

## Quick Plain-English Glossary
- **AT-SPI:** The Linux accessibility service that lets scripts read button and text-box positions by name instead of guessing screen pixels.
- **`Xvfb` / `noVNC`:** A fake screen (`Xvfb`) inside Docker that you can watch live in your browser (`http://localhost:6080/vnc.html`) using `noVNC`.
- **`Mousepad` & `Thunar`:** The two Linux desktop apps used in our tests (`Mousepad` = simple text editor; `Thunar` = folder/file manager).
- **`Baseline A`:** A brittle fixed-pixel replay script built intentionally as a floor to show what breaks when windows move.
- **`traces/`:** Folders saved after every run holding step-by-step screenshots (`step_*.png`) and action logs (`step_*.json`, `perturbation_audit.json`).
- **Regex safety policy:** Pattern-matching text rules (`agent/safety/policy.py`) that block obvious dangerous shell strings like `rm -rf`, though not a real security sandbox.

---

## Placeholder 1: What I Designed

### Why a Reviewer Cares
An interviewer knows AI tools can generate Python files fast. What they want to see here is **your engineering judgment**: why you set the rules of the project, why you built it this way, and what trade-offs *you* chose.

### Answer These 7 Questions in 1 Simple Sentence Each
1. **Why no LLM?** Why did you forbid OpenAI/Anthropic/Ollama LLMs inside the core desktop loop? *(Hint: cost, latency, offline reproducibility, testing deterministic UI signals vs AI guessing.)*
2. **Why Docker with a fake screen (`Xvfb`)?** Why isolate the agent inside Linux Docker instead of letting it click your real Windows desktop?
3. **How did you pick the 7 GUI tasks (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008`)?** Why use Mousepad (type/save, Save As) and Thunar (new folder, cut/paste move, F2 rename, menu click)?
4. **Why those 5 hostile perturbations?** Why test window movement/resize, startup delay, random modal popups, theme/font switches, and filename suffixes?
5. **Why is Baseline A fixed-coordinate on purpose?** What specific question does comparing `Baseline A` against `Agent B` answer (and why did you later add `A+` / `A-rel` / `A-rel+`)?
6. **What did you decide about safety?** Why keep a simple regex rule list (`ALLOW` / `CONFIRM` / `BLOCK`) inside a Docker sandbox instead of pretending regex is full OS security?
7. **What did you decide about reporting mistakes honestly?** Why separate GUI from Non-GUI tasks, report Agent C learning as `"no measurable effect"`, and run `verify_no_fabrication.py`?

### Fill-In Template (**EXAMPLE ONLY** — Rewrite in Your Own Words)

> **EXAMPLE ONLY — do NOT copy verbatim; keep only bullets you truly believe and can explain:**
>
> - **EXAMPLE ONLY:** I set the strict zero-LLM constraint because I wanted to see how far deterministic accessibility trees (`AT-SPI`), OCR, and OpenCV could handle shifting desktop UIs without network API cost or non-deterministic text generation.
> - **EXAMPLE ONLY:** I chose to run inside a Linux Docker container with a virtual screen (`Xvfb`) so runs stay repeatable and cannot click outside onto my real Windows desktop (knowing Docker limits the damage to the container and the mounted project folder).
> - **EXAMPLE ONLY:** I selected 7 concrete tasks across `Mousepad` and `Thunar` (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008`) to cover typing, file dialogs, folder creation, cut-and-paste, renaming, and menu clicks—and split out Non-GUI `urllib`/`cp` tasks so they could not inflate GUI scores.
> - **EXAMPLE ONLY:** I designed the 5 hostile perturbations (moved windows, launch delays, modal Zenity popups, theme/font changes, and random filename suffixes) to mimic real desktop instability that breaks blind pixel coordinates.
> - **EXAMPLE ONLY:** I built `Baseline A` as a rigid fixed-pixel floor on purpose to measure the gap against semantic UI locators, and later requested `A+`, `A-rel`, and `A-rel+` ablations when I realized a reviewer would ask for a fairer comparison.
> - **EXAMPLE ONLY:** For safety, I chose a simple three-way regex check (`ALLOW` / `CONFIRM` / `BLOCK`) for fast command screening, while making clear it is not a security boundary and Docker only limits damage to the container and the mounted project folder (`.:/app` is mounted read-write).
> - **EXAMPLE ONLY:** Whenever tests showed Agent C learning had no measurable effect (`+7.46%` vs `15%` goal) or `severe` runs were not statistically significant (`p = 0.4944`), I decided to report the negative findings plainly rather than tune metrics to look better.

---

## Placeholder 2: What I Verified Myself (And How)

### Why a Reviewer Cares
Reviewers get skeptical if an author lets an AI assistant write both the code and the "all tests pass" summary without looking inside. Showing **which files you read, what visual runs you watched, and what bugs or weak spots you caught yourself** proves real ownership.

### Answer These 7 Questions in 1 Simple Sentence Each
1. **Which test commands did you run yourself?** Did you run `pytest -q` and `python scripts/verify_no_fabrication.py` in your own PowerShell terminal and read the output?
2. **What did you watch live in `noVNC`?** When you opened `http://localhost:6080/vnc.html` during `bash scripts/demo.sh` or `run_demo.py`, what did you actually see Baseline A vs Agent B do?
3. **Which saved `traces/` did you inspect?** Which run folders or screenshots (`step_*.png`, `step_*_som.png`, `perturbation_audit.json`) did you open yourself?
4. **Which real bugs or failure modes do you now understand personally?** *(For example: stale `Thunar --daemon` windows filling the 120-node AT-SPI cap, `v0.4.0` missing per-run `window_moved` / `startup_delay` logs, or `A-rel+` losing focus when dismissing popups mid-menu).*
5. **What did the AI assistant get wrong or overstate that you caught/corrected?** *(Hint: voice/LLM code initially inside core, `safety_001` circular check, `"pre-registered"` wording before switching to self-committed wording, `A 0/105` needing `A-rel` context, `severe N=15` needing `N=45` + Fisher test, duplicate CSVs).*
6. **Which core source files did you read end-to-end?** Have you personally read `agent/core/loop.py` and `agent/core/resolver.py` so you can trace a step from screenshot to click?

### Fill-In Template (**EXAMPLE ONLY** — Rewrite Only What You Truly Did)

> **EXAMPLE ONLY — check the checklist at the bottom BEFORE writing any of these:**
>
> - **EXAMPLE ONLY:** I ran `pytest -q` (`199` mocked unit tests + `3` skipped E2E on Windows) and `python scripts/verify_no_fabrication.py` in PowerShell myself to verify all metrics in `README.md` match raw CSVs.
> - **EXAMPLE ONLY:** I watched a live side-by-side run in `noVNC` (`http://localhost:6080/vnc.html`) via `run_demo.py` and observed `Baseline A` missing the moved Mousepad window while `Agent B` dismissed the Zenity popup and typed the file correctly.
> - **EXAMPLE ONLY:** I opened 3 saved trace folders under `traces/` (inspecting `step_*.png`, `step_*_som.png`, and `perturbation_audit.json`) to confirm screenshots matched the logged clicks and popup dismissals.
> - **EXAMPLE ONLY:** I read `agent/core/loop.py` and `agent/core/resolver.py` to verify how the 6-step execution loop and 5-tier AT-SPI/OCR/OpenCV fallback work without any LLM calls.
> - **EXAMPLE ONLY:** During reviews, I pushed back on AI-generated defaults that were unfair or off-scope—such as removing leftover voice/LLM modules, auditing `v0.4.0` traces when startup-delay and window-move logs were missing, adding `A-rel`/`A-rel+` fairer baselines, and scaling `severe` to `N = 45` where Fisher's test confirmed `p = 0.4944` (not significant).

---

## Before-You-Claim Checklist (Complete This First!)

Do these 5 quick actions yourself before editing `README.md`:

- [ ] **1. Run unit tests & integrity check yourself** (PowerShell inside the repo root):
  ```powershell
  pytest -q
  python scripts/verify_no_fabrication.py
  ```
- [ ] **2. Read `agent/core/loop.py` and `agent/core/resolver.py` once** (takes ~5 minutes):
  ```powershell
  code agent/core/loop.py agent/core/resolver.py
  ```
- [ ] **3. Watch 1 live demo run in `noVNC`** (`docker compose up -d`, open `http://localhost:6080/vnc.html` -> click Connect, then run):
  ```powershell
  docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/run_demo.py --task edit_001 --perturb hostile --seed 101 --agent2 B
  ```
- [ ] **4. Open 3 saved trace folders** (`traces/run_*` screenshots + `perturbation_audit.json`), or view them with:
  ```powershell
  Get-ChildItem traces -Directory | Select-Object -First 3
  ```
  *(Open `step_1.png`, `step_2_som.png`, and `perturbation_audit.json` inside 3 trace folders, or open `traces/viewer.html` in your browser.)*
- [ ] **5. Replace both `[I will write: ...]` placeholders in [`README.md`](../README.md)** with your own honest answers (then update [`tests/test_doc_wording.py`](../tests/test_doc_wording.py) line 39 so tests check your filled section instead of `[I will write:`).
