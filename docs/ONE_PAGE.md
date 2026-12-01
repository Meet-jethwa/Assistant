# Computer Agent — One-Page Technical Summary (`v0.4.0`)

**An offline-oriented, zero-LLM Linux desktop automation prototype evaluated under seeded hostile GUI perturbations.**

---

## 1. Problem & Approach
- **Problem:** Scripted pixel-coordinate GUI automation breaks immediately when windows move, dark/high-contrast themes load, startup latency spikes, or modal dialogs appear—while per-step cloud LLM/VLM calls add API cost, latency, and privacy risk.
- **Approach:** Replace fixed coordinates with a deterministic closed loop (`look -> guard -> think -> policy gate -> act -> record`) combining Linux **AT-SPI** accessibility inspection, **Tesseract OCR**, **OpenCV** multi-scale templates/Canny SoM, normalized `[0, 1000]` `xdotool` input, bounded 3-tier recovery (`StuckDetector`), and word-boundary safety rules inside an isolated Docker `Xvfb` + `XFCE4` container.

## 2. Three Agents Compared
| Variant | Grounding & Control Mechanism | Hostile Adaptation |
|---|---|---|
| **Baseline A** (`agent/baselines/scripted_replay.py`) | Hardcoded pixel clicks + static `time.sleep` delays | None (intentional control baseline) |
| **Agent B** (`SemanticSkillAgent`, `use_learning=False`) | Layered resolver (`atspi_exact -> atspi_fuzzy -> atspi_role_label -> ocr -> template`), `parent_app` filtering, popup dismissal, 3-tier recovery | Re-resolves shifted widgets & dismisses popups live |
| **Agent C** (`SemanticSkillAgent`, `use_learning=True`) | Extends Agent B with persistent `KnowledgeStore`, UCB1 `StrategyBandit`, `LocatorMemory`, and p90 `TimingCalibrator` | Records & reuses winning arms/timings across runs |

## 3. Verified GUI Results (`v0.4.0`, Commit `1698880`)
Evaluated sequentially under `eval_lock` across **`7` real GUI tasks** (`edit_001`, `edit_002`, `edit_007`, `files_001`, `files_002`, `files_007`, `files_008`; `N = 105` GUI runs per configuration = **`630` GUI runs** total; Non-GUI & Policy Unit Tests reported separately):

- **Baseline A:** `none` = **`100.0%`** (`15.02s`) $\to$ `hostile` = **`0.0%`** (`0/105`, CI `[0.0%, 3.5%]`)
- **Agent B:** `none` = **`100.0%`** (`18.48s`) $\to$ `hostile` = **`100.0%`** (`105/105`, CI `[96.5%, 100.0%]`, `33.35s`)
- **Agent C:** `none` = **`100.0%`** (`19.07s`) $\to$ `hostile` = **`100.0%`** (`105/105`, CI `[96.5%, 100.0%]`, `38.29s`)
- **Separate Checks:** Non-GUI (`browser_001`, `files_003`, `30`/config): A `60.0%` $\to$ `0.0%`, B & C `100.0%`. Standalone Policy Unit Suite (`evals/run_safety_suite.py`): **`16/16 (100.0%)`**. Learning (`N = 200`, 5 rounds): **no measurable effect** under pre-registered criteria (`+0.0` pts accuracy; `+7.46%` Rounds 4–5 speedup < `15.0%` threshold).

![GUI Success Rate Chart](../results/gui_success_chart.png)

## 4. Honest Limitations & Next Steps
- **Limits:** Regex safety policy is one defensive layer (not a hard security sandbox); Linux Docker X11 only; pre-authored app skills rather than open-ended planning; B/C are slower than A due to live perception, and C `hostile` (`38.29s`) is slower than B (`33.35s`) due to conservative `TimingCalibrator` waits; `browser_001`–`005` stay Non-GUI `urllib`.
- **Next:** (1) Host-side offline voice front end + fixed intent classifier sending structured JSON (zero LLM); (2) Windows UI Automation backend (`pywinauto` + `mss` + `pyautogui`) off `main`; (3) Permit-by-default structured action allowlist safety gate.
