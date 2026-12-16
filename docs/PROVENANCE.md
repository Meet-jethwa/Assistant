# Empirical Provenance & Pre-Registration Timeline (`docs/PROVENANCE.md`)

> Verified strictly from immutable `git log` history, `results/*/manifest.json`, and raw CSV timestamps without altering git history.

---

## 1. Key Commit & Execution Timeline

| Milestone | Commit Hash | Full Hash | Timestamp (Commit / Execution) | Role in Study |
|---|---|---|---|---|
| **Pre-Registration (`docs/HYPOTHESES.md`)** | `301702b` | `301702b92193f489541198d49d5ad63b43755b88` | `2026-12-01 02:36:06 +0530` (`2026-11-30T21:06:06Z`) | Committed Hypothesis 1 (learning thresholds: `>= +10.0` pts or `>= 15.0%` speedup) and Hypothesis 2 (hostile matrix criteria) **before** executing experiments |
| **Learning Code Snapshot** | `b8a86c6` | *(prior to `f23eda8`)* | `2026-12-01 11:25:26 +0530` (`2026-12-01T05:55:26Z`) | Popup focus adjustment (`wmctrl -i -a`) & per-round CSV flush used for the 200-run learning benchmark |
| **Phase 4 Learning Runs (`N=200`)** | `b8a86c6` *(in CSV `commit_hash`)* | — | `2026-12-01T05:56:48Z` $\to$ `2026-12-01T07:51:05Z` | Executed all 100 Learning ON + 100 Control OFF runs (`results/experiment_learning_runs.csv`, `experiment_control_runs.csv`) |
| **Learning Outcome Committed** | `f23eda8` | `f23eda8e2e67f0fee01aa65f4247284138553f0e` | `2026-12-01 13:24:02 +0530` (`2026-12-01T07:54:02Z`) | Recorded honest null learning outcome (`+0.0` pts; `+7.46%` Rounds 4–5 speedup < `15.0%`) |
| **Release Tag `v0.4.0` (Matrix Code)** | `1698880` | `16988809a9fa06c329435e7f697f632af127adbf` | `2026-12-01 13:26:34 +0530` (`2026-12-01T07:56:34Z`) | Clean tree tagged `v0.4.0` with empty `{}` cold-start store prior to running the 6-config benchmark matrix |
| **Phase 5 Matrix Runs (`N=810`)** | `1698880` *(all 6 manifests & CSVs)* | `16988809a9fa06c329435e7f697f632af127adbf` | `2026-12-01T07:57:03Z` $\to$ `2026-12-01T12:53:29Z` | Ran `A/B/C` $\times$ `none/hostile` (`135` rows each) sequentially under `eval_lock` |
| **Matrix Results Committed** | `be0bd05` | `be0bd057b3270473bb7479a32ea1a0e2301c4d9d` | `2026-12-01 18:25:15 +0530` (`2026-12-01T12:55:15Z`) | Committed verified `results/run_20261201_*`, `results/summary.md`, `results/policy_unit_tests.json`, and updated `HYPOTHESES.md` |

---

## 2. Plain Pre-Registration Statement

- **Hypothesis 1 & Hypothesis 2 in [`docs/HYPOTHESES.md`](HYPOTHESES.md) (`301702b`, `2026-11-30T21:06:06Z`) were committed BEFORE both the Phase 4 learning runs (`2026-12-01T05:56:48Z` on commit `b8a86c6`) and the Phase 5 matrix runs (`2026-12-01T07:57:03Z` on tag `v0.4.0` / commit `1698880`).**
- All 6 main matrix manifests (`results/run_20261201_*/manifest.json`) and all 810 CSV rows record the uniform run commit **`1698880`** (`v0.4.0`), matching the header `Runs executed at: 1698880` audited by `scripts/verify_no_fabrication.py`.
- Subsequent commits after `be0bd05` (`89c67d5` packaging, provenance header/verifier fixes, label fixes, perturbation audit/severe/ablation follow-ups) did not modify `results/run_20261201_*` or `by_round.csv`; isolated post-`v0.4.0` side experiments (`results/severe_*`, `results/ablation_a_plus`) sit in separate directories outside the main headline tables.
- `v0.4.1` = docs, ablations, e2e tests and audits added after the canonical matrix; the 810 matrix runs still come from `v0.4.0` (commit `1698880`), unchanged.

## 3. Reproducible Verification Commands

```bash
git log --date=iso --format="%h %ai %s" -- docs/HYPOTHESES.md
git show v0.4.0 --no-patch --format="%h %ai %s"
python scripts/verify_no_fabrication.py
```
