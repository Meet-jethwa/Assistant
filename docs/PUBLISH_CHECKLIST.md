# Safe Publish, Tag & Undo Checklist (`docs/PUBLISH_CHECKLIST.md`)

A beginner-friendly step-by-step checklist to verify your repo cleanly, commit your author notes, push `main` safely, tag **`v0.4.1`** without disturbing **`v0.4.0` (`1698880`)**, and undo any mistake without rewriting shared git history.

---

## Step 1 — Before Pushing: Verify Clean Git State & Passing Tests

Run all 4 commands in **PowerShell** (from the `Assistant` repo folder):
```powershell
git status
git log --oneline -5
pytest -q
python scripts/verify_no_fabrication.py
```
**What each command does:**
- `git status`: confirms there are no untracked scratch files or half-finished edits (`nothing to commit, working tree clean`).
- `git log --oneline -5`: shows the latest 5 commits so you know exactly what you are about to push.
- `pytest -q`: runs all mocked unit tests (E2E tests auto-skip on Windows without Linux X11); must finish with `0` failures.
- `python scripts/verify_no_fabrication.py`: recomputes every metric in `README.md` from raw CSVs; must print `[PASS] All rates, confidence intervals, task counts, and document blocks strictly verified.`

---

## Step 2 — Confirm Nothing Private Is Committed

Run these exact searches to make sure zero `.env` files, personal Windows user paths (`C:\Users\...`), or secret API tokens exist in tracked git files:

**In Windows PowerShell:**
```powershell
# 1) Check no .env file is tracked by git (only .env.example should appear):
git ls-files | findstr /i ".env"

# 2) Confirm .gitignore ignores .env, traces/, __pycache__/, and .pytest_cache/:
Get-Content .gitignore

# 3) Search tracked files for personal Windows home paths (expect zero leaks; ignore example docs):
git grep -n "C:\\Users"

# 4) Search tracked files for common API token prefixes (expect NO output):
git grep -nE "sk-[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9\-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|BEGIN PRIVATE KEY"
```

**In WSL2 / Linux / Git Bash:**
```bash
git ls-files | grep -i "\.env"
cat .gitignore
git grep -n 'C:\\Users'
git grep -nE 'sk-[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9\-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|BEGIN PRIVATE KEY'
```
*(In item 3, only the example string in this checklist doc itself should appear — no real local paths.)*

---

## Step 3 — Commit Your `README.md` Author Notes (After Filling Placeholders)

Once you fill in `[I will write: ...]` in [`README.md`](../README.md) (following [`docs/AUTHOR_NOTES_GUIDE.md`](AUTHOR_NOTES_GUIDE.md)) and update line 39 of `tests/test_doc_wording.py` (so tests check your filled section instead of `[I will write:`), re-run Step 1 tests and commit:
```powershell
pytest -q
python scripts/verify_no_fabrication.py
git add README.md docs/ tests/test_doc_wording.py
git commit -m "docs: add author design and verification notes"
```
**What this does:** Packages your personal edits cleanly into one tracked commit on `main`. *(If you only edited `README.md` and `docs/`, run `git add README.md docs/` after keeping or adjusting the test.)*

---

## Step 4 — Push `main` Safely to GitHub

```powershell
git push origin main
```
**What this does:** Uploads all local commits on `main` to GitHub (`origin`).

**If `git push origin main` is rejected (`[rejected] main -> main (non-fast-forward)` / `fetch first`):**
Someone else (or an edit made directly in the GitHub web UI) added a commit on GitHub that you don't have yet. **Never force-push (`--force`).** Instead run:
```powershell
git pull --rebase origin main
pytest -q
python scripts/verify_no_fabrication.py
git push origin main
```

---

## Step 5 — Tag `v0.4.1` (Keep `v0.4.0` Untouched!)

Tag **`v0.4.0`** points to commit **`1698880`** — the exact commit that executed the `810`-run canonical matrix. **Never move, overwrite, or delete `v0.4.0`.**

Create and push a **new** annotated tag `v0.4.1` for the publish-ready documentation and credibility fixes:
```powershell
git tag -a v0.4.1 -m "Publish-ready: credibility audit, ablations, e2e tests, streamlined docs"
git push origin v0.4.1
```
**What this does:** Saves an immutable version bookmark `v0.4.1` at your latest `main` commit while preserving `v0.4.0` at `1698880`.

---

## Step 6 — Visual Verification Checklist on GitHub (`github.com`)

Open your repository page (`https://github.com/Meet-jethwa/Assistant`) in your browser and check all 5 items:
1. **README renders cleanly:** Tables, code blocks, and Claim-to-Evidence table look clean with zero broken links.
2. **Both charts appear:** `results/gui_success_chart.png` and `results/learning_curve.png` display inside the Results section.
3. **Actions tab is green:** Click **Actions** -> confirm the latest **Unit Tests** workflow passed (`pytest tests/ -v` + `verify_no_fabrication.py`).
4. **Sidebar "About" box:** Click the gear icon next to **About** and set a crisp one-line description plus these 5 topics:
   - `desktop-automation`, `accessibility`, `at-spi`, `evaluation`, `no-llm`
5. **Tag check:** Under **Releases / Tags**, confirm both `v0.4.0` (`1698880`) and `v0.4.1` exist.

---

## Step 7 — Optional: Create a GitHub Release From `v0.4.1`

On GitHub -> **Releases** -> **Draft a new release** -> choose tag **`v0.4.1`**, title `v0.4.1 — Credibility Audit, Ablations & Publish Packaging`, and paste an honest summary:
- **What it is:** Zero-LLM Linux desktop agent prototype inside Docker (`Xvfb` + `XFCE4` + `AT-SPI` + `OpenCV` + `Tesseract OCR`).
- **What it proves:** On two GTK apps (`Mousepad`, `Thunar`), semantic-locator agents survive window displacement, launch delays, modal popups, and changed filenames across `7` authored tasks (`105/105`) where fixed-pixel replay (`Baseline A`: `0/105`, deliberate floor) does not. Includes per-run perturbation telemetry (`N=45`/agent), `A-rel`/`A-rel+` ablations, and `3` live X11 `@pytest.mark.e2e` tests.
- **What it does NOT prove:** Adaptive learning (`Agent C`) had **no measurable effect** overall (`N=200`, `+7.46%` speedup < `15%` threshold); exploratory `severe_n45` difference between B (`45/45`) and C (`43/45`) was not statistically significant (`p = 0.4944`); regex safety policy is not a hard security boundary.

---

## Step 8 — How to Undo a Mistake Safely (Never Force-Push `main`!)

- **Undo a bad commit already pushed to `main`** (creates a clean compensating undo commit while preserving history):
  ```powershell
  git log --oneline -5          # copy the bad commit hash, e.g. abc1234
  git revert abc1234
  git push origin main
  ```
- **Delete a wrongly pushed new tag** *(only for a mistake on a newly created tag like `v0.4.1` — **NEVER delete `v0.4.0`**)*:
  ```powershell
  git tag -d v0.4.1
  git push origin --delete v0.4.1
  ```

---

## Step 9 — What NOT to Push to `main` (Experimental Branches)

Do **NOT** merge **`feat/phase8-voice`** or **`feat/phase8-windows`** into `main` (they contain un-benchmarked host voice and Windows UIA experiments kept intentionally separate from the verified Linux core).

- You can leave them local, or push them explicitly by name as clearly labeled **experimental** branches (completely separate from `main`):
  ```powershell
  git push origin feat/phase8-voice
  git push origin feat/phase8-windows
  ```
- Verify you stay on `main` afterwards (`git checkout main` and check `* main` via `git branch`).
