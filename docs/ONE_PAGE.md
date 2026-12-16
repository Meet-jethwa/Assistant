# Computer Agent — One-Page Technical Summary (`v0.4.0`)

**An offline-oriented, zero-LLM Linux desktop automation prototype evaluated under seeded hostile GUI perturbations.**

---

## 1. Problem & Approach
- **Problem:** Scripted pixel-coordinate GUI automation breaks immediately when windows move, dark/high-contrast themes load, startup latency spikes, or modal dialogs appear—while per-step cloud LLM/VLM calls add API cost, latency, and privacy risk.
- **Approach:** Replace fixed coordinates with a deterministic closed loop (`look -> guard -> think -> policy gate -> act -> record`) combining Linux **AT-SPI** accessibility inspection, **Tesseract OCR**, **OpenCV** multi-scale templates/Canny SoM, normalized `[0, 1000]` `xdotool` input, bounded 3-tier recovery (`StuckDetector`), and word-boundary safety rules inside an isolated Docker `Xvfb` + `XFCE4` container.
- **Scope Claim:** On two GTK apps (Mousepad, Thunar), semantic-locator agents survive window displacement, launch delays, popups and changed filenames on 7 authored tasks where a fixed-pixel replay does not.

## 2. Three Agents Compared
| Variant | Grounding & Control Mechanism | Hostile Adaptation |
|---|---|---|
| **Baseline A** (`agent/baselines/scripted_replay.py`) | Hardcoded pixel clicks + static `time.sleep` delays | None (intentional control baseline) |
| **Agent B** (`SemanticSkillAgent`, `use_learning=False`) | Layered resolver (`atspi_exact -> atspi_fuzzy -> atspi_role_label -> ocr -> template`), `parent_app` filtering, popup dismissal, 3-tier recovery | Re-resolves shifted widgets & dismisses popups live |
| **Agent C** (`SemanticSkillAgent`, `use_learning=True`) | Extends Agent B with persistent `KnowledgeStore`, UCB1 `StrategyBandit`, `LocatorMemory`, and p90 `TimingCalibrator` | Records & reuses winning arms/timings across runs |

## 3. Verified GUI Results (`v0.4.0`, Commit `1698880`)
- **Methodology & Authorship Note:** All evaluation hypotheses were committed to git before the runs (self-committed, not independently timestamped). The hostile perturbation, tasks and checks were written by the author and tuned during development. B/C execute pre-authored per-task skills; they are not open-ended planners.
- Evaluated sequentially under `eval_lock` across **`7` real GUI tasks** (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008`; `N = 105` GUI runs per configuration = **`630` GUI runs** total; Non-GUI & Policy Unit Tests reported separately):

- **GUI-Only Hostile Leaders:** **Agent B** = **`100.0%`** (`105/105`, CI `[96.5%, 100.0%]`, `33.35s`; `none` = `100.0%`, `18.48s`); **Agent C** = **`100.0%`** (`105/105`, CI `[96.5%, 100.0%]`, `38.29s`; `none` = `100.0%`, `19.07s`).
- **Deliberate Floor Comparison:** **Baseline A** is a deliberate rigid floor (fixed pixels, static sleeps, hardcoded filenames, zero popup dismissal) — under `none` it hits `100.0%` (`15.02s`), and under `hostile` it drops to **`0.0%` (`0/105`**, CI `[0.0%, 3.5%]`) vs `Agent B 105/105` (`100.0%`). Adding relative coordinates and popup dismissal alone (`A-rel`: `0/45`, `A-rel+`: `0/45`) closes `0` percentage points because dynamic filename suffixes and panel launch timing still block execution.
- **Severe Condition (Exploratory, Not Significant):** Under `results/severe_n45/` (`N = 45`/agent), Agent A = `0/45` (`0.0%`), Agent B = `45/45` (`100.0%`), Agent C = `43/45` (`95.6%`, two-sided Fisher exact `p = 0.4944 > 0.05`).
- **Separate Checks:** Non-GUI (`browser_001`, `files_003`, `30`/config): A `60.0%` $\to$ `0.0%`, B & C `100.0%`. Standalone Policy Unit Suite (`evals/run_safety_suite.py`): **`16/16 (100.0%)`**. Learning (`N = 200`, 5 rounds): **no measurable effect** under hypotheses committed to git before the runs (self-committed, not independently timestamped) (`+0.0` pts accuracy; `+7.46%` Rounds 4–5 speedup < `15.0%` threshold).

![GUI Success Rate Chart](../results/gui_success_chart.png)

## 4. Honest Limitations & Next Steps
- **Limits:** Regex safety policy is one defensive layer (not a hard security sandbox); Linux Docker X11 only; pre-authored app skills rather than open-ended planning; B/C are slower than A due to live perception, and C `hostile` (`38.29s`) is slower than B (`33.35s`) due to conservative `TimingCalibrator` waits; `browser_001`–`005` stay Non-GUI `urllib`.
- **Next:** (1) Host-side offline voice front end + fixed intent classifier sending structured JSON (zero LLM); (2) Windows UI Automation backend (`pywinauto` + `mss` + `pyautogui`) off `main`; (3) Permit-by-default structured action allowlist safety gate.
