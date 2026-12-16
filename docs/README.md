# Documentation Index (`docs/README.md`)

All technical, evaluation, reproducibility, and walkthrough documentation for `computer-agent`. Start from the root [`README.md`](../README.md) or browse by topic below.

---

## Executive & Reviewer Guides
- [`ONE_PAGE.md`](ONE_PAGE.md) — Single-page executive summary, agent tiers, chart, and honest limits
- [`AUTHOR_NOTES_GUIDE.md`](AUTHOR_NOTES_GUIDE.md) — Plain-English template & checklist for filling your personal `README.md` author placeholders
- [`WALKTHROUGH_5MIN.md`](WALKTHROUGH_5MIN.md) — 5-minute spoken walkthrough script + 10 hardest reviewer questions answered honestly
- [`EXPLAIN.md`](EXPLAIN.md) — Architecture & methodology walkthrough (look -> guard -> think -> policy gate -> act -> record)
- [`FAQ.md`](FAQ.md) — Concise reviewer FAQ (timings, null learning result, safety limits)
- [`DEMO.md`](DEMO.md) — Exact 2-minute live `noVNC` side-by-side demo instructions & fallback slideshow replay

## Evaluation, Provenance & Methodology
- [`EVALUATION.md`](EVALUATION.md) — Full `v0.4.0` matrix analysis, per-run hostile perturbation audit, `A+`/`A-rel`/`A-rel+` ablations, and exploratory `severe` / `severe_n45` Fisher exact analysis
- [`HYPOTHESES.md`](HYPOTHESES.md) — Empirical hypotheses committed to git before the Phase 4 & Phase 5 runs (`301702b`), decision criteria, and outcomes
- [`PROVENANCE.md`](PROVENANCE.md) — Verified `git log` commit timeline proving when `HYPOTHESES.md`, learning runs, `v0.4.0`, and matrix runs occurred
- [`TASKS.md`](TASKS.md) — Complete 23-task catalogue (`13` GUI, `7` Non-GUI, `3` safety fixtures) with static `gui` flags and OS state checks
- [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) — Historical Phase 2 trace root-cause analyses and runtime caveats (browser snap stub, timeouts)

## Setup, Architecture & Compliance
- [`QUICKSTART.md`](QUICKSTART.md) — Fresh-clone 8-step setup for Windows 10/11 + Docker Desktop (WSL2), E2E run command, and common problems table
- [`PUBLISH_CHECKLIST.md`](PUBLISH_CHECKLIST.md) — Step-by-step beginner guide to safely check secrets, commit author notes, push `main`, and tag `v0.4.1`
- [`REPRODUCE.md`](REPRODUCE.md) — Pinned `ubuntu:24.04` SHA-256 digest, `apt` package snapshot, pinned `pip` packages, and expected runtimes
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — Subsystem internals (AT-SPI daemon filtering, layered 5-tier resolver, UCB1 bandit, `StuckDetector`)
- [`SAFETY.md`](SAFETY.md) — Threat model, regex policy rules, and why the policy gate is not a hard security boundary
- [`THIRD_PARTY.md`](THIRD_PARTY.md) — Repository MIT license and third-party Python + Ubuntu container dependency licenses
- [`CHANGELOG_CLEANUP.md`](CHANGELOG_CLEANUP.md) — Plain-language cleanup log across development phases
