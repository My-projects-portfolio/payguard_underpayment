# Step 3: CI/CD with GitHub Actions and a protected `main`

> **Goal:** every change is automatically tested on a clean machine, scanned for secrets, and can only reach `main` through a pull request with green checks.
> **Status in PayGuard:** ✅ done 2026-12-14 · PR #1 squash-merged → `ad04b08`
> **Time:** about 1 hour the first time.

---

## 1. Concepts

### 1.1 What CI/CD is
- **CI, continuous integration:** every push is automatically built and tested on a fresh server. It answers "does this change break anything?" within minutes, on a machine that isn't yours, so "works on my machine" problems surface early.
- **CD, continuous delivery / deployment:** after a merge, the pipeline automatically packages the app (e.g. a Docker image) and releases it. *Delivery* means it's ready to deploy at the press of a button; *deployment* means it goes live automatically.
- **DevOps:** the culture behind both. Small changes, automated checks, fast feedback, and repeatable releases by machines rather than by hand.

In PayGuard: **CI is in place now (Step 3); CD comes in Week 4.**

### 1.2 GitHub Actions vocabulary

| Term | Meaning | In our `ci.yml` |
|---|---|---|
| **Workflow** | A YAML file in `.github/workflows/` describing automation | `CI` |
| **Trigger (`on:`)** | The events that start it | every `pull_request`, and `push` to `main` |
| **Job** | A group of steps on one fresh machine; jobs run in parallel by default | `quality`, `secrets` |
| **Runner** | The virtual machine that runs a job | `ubuntu-latest` |
| **Step** | One command (`run:`) or one reusable action (`uses:`) | `uv run pytest` |
| **Action** | A published, reusable step | `actions/checkout`, `astral-sh/setup-uv`, `gitleaks/gitleaks-action` |
| **Status check** | The pass/fail result GitHub shows on a PR | "Lint, types, tests", "Secret scan" |

### 1.3 Pull requests
A PR asks to merge a branch into `main`. It's where CI results, review and discussion live, and it doubles as the project's diary of *what* changed and *why*.

### 1.4 Branch protection (rulesets)
Rules attached to `main`: changes only via PR, required checks must pass, no force-push, no deletion. Rulesets are GitHub's newer, more flexible version of "branch protection rules".

### 1.5 Merge strategies
- **Merge commit:** keeps every branch commit plus a merge commit (noisy history).
- **Squash and merge:** combines the PR into **one** commit on `main` (what we use: a clean, changelog-like history).
- **Rebase and merge:** replays each commit onto `main` (linear, but keeps every small commit).

### 1.6 Secret scanning
**gitleaks** searches code and full Git history for API keys, tokens and passwords. Public repos are scraped by bots within minutes, so a leaked key must be treated as compromised, rotated, not just deleted.

### 1.7 Least privilege
`permissions: contents: read` gives the workflow's token read-only access. If a step were ever compromised, it couldn't push code or change settings.

### 1.8 The four layers of protection
```
commit ─► [1] pre-commit on your laptop (seconds)
push   ─► [2] GitHub Actions CI on a clean Linux runner (~1 min)
              ├─ Lint, types, tests
              └─ Secret scan (gitleaks)
PR     ─► [3] protect-main ruleset: PR required + both checks green
merge  ─► squash into one clean commit on main
later  ─► [4] CD (Week 4): Docker image → staging → approval → production
```
Layer 1 is fast feedback but can be skipped (`--no-verify`); layer 2 can't be skipped and proves the code runs off your laptop; layer 3 makes layer 2 mandatory.

---

## 2. Implementation (clean version)

Continue on the Step 2 branch (`chore/dev-tooling`), or create a new one.

### 2.1 Workflow: `.github/workflows/ci.yml`
```powershell
New-Item -ItemType Directory -Force .github\workflows
code .github\workflows\ci.yml
```
```yaml
name: CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read          # least privilege: CI can read code, not change it

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true   # a new push cancels the old run on the same branch

jobs:
  quality:
    name: Lint, types, tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: astral-sh/setup-uv@v7
        with:
          enable-cache: true
      - name: Install dependencies
        run: uv sync --locked
      - name: Ruff format check
        run: uv run ruff format --check .
      - name: Ruff lint
        run: uv run ruff check .
      - name: Type check
        run: uv run mypy
      - name: Tests
        run: uv run pytest

  secrets:
    name: Secret scan
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: read
    steps:
      - uses: actions/checkout@v6
        with:
          fetch-depth: 0       # full history, so old commits get scanned too
      - uses: gitleaks/gitleaks-action@v2
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```
Key design choices:
- `uv sync --locked` fails if `uv.lock` is out of date, so a forgotten lockfile can't slip through.
- `ruff format --check` only reports. CI must never silently change code.
- `setup-uv` reads `.python-version`, so CI uses the same Python as your laptop.
- `enable-cache` re-uses downloaded packages, which makes later runs faster.
- `concurrency` saves runner minutes when you push several times quickly.
- Action versions are pinned to major tags (`@v6`); Dependabot will propose updates (Step 9). The most security-conscious teams pin to full commit SHAs.

### 2.2 PR template: `.github/pull_request_template.md`
```markdown
## What
<!-- One or two sentences: what does this PR change? -->

## Why
<!-- The reason, or the plan step it belongs to -->

## How I tested it
- [ ] `uv run pytest` passes
- [ ] pre-commit passes

## Notes
<!-- Anything a reviewer should know -->
```

### 2.3 Code owners: `.github/CODEOWNERS`
```
* @My-projects-portfolio
```
Later, per area: `/src/payguard/agents/ @ai-owner`. With "Require review from Code Owners" turned on, the owner must approve changes to their files.

### 2.4 Commit, push, open the PR
```powershell
git add .github
git status
git commit -m "ci: add GitHub Actions workflow, PR template and CODEOWNERS"
git push -u origin chore/dev-tooling
```
On GitHub: **Compare & pull request** → fill in the template → **Create pull request** → **Checks** tab → open each job and read its log.

### 2.5 Protect `main` (after the checks have run once, so their names exist)
**Settings → Rules → Rulesets → New ruleset → New branch ruleset:**
- Name `protect-main`, Enforcement **Active**
- Target: **Include default branch**
- ✅ Restrict deletions · ✅ Block force pushes
- ✅ Require a pull request before merging (approvals: **0** when solo, since you can't approve your own PR; 1–2 in a team)
- ✅ Require status checks to pass → add **Lint, types, tests** and **Secret scan**
- Bypass list: **empty** (rules apply to admins too)

**Settings → General → Pull Requests:** only **Allow squash merging** ticked · ✅ **Automatically delete head branches**.

### 2.6 Merge and sync
When both checks are green → **Squash and merge**. Then:
```powershell
git switch main
git pull
git branch -D chore/dev-tooling   # -D: after a squash Git can't see the commits were merged
git --no-pager log --oneline -3
```

---

## 3. Verify
- The PR shows ✅ **Lint, types, tests** and ✅ **Secret scan**.
- **Settings → Rules** shows `protect-main` as Active.
- `git push origin main` from your laptop is now **rejected**, which proves the protection works.
- Optional red test: on a branch, add `x: int = "hello"`, commit with `--no-verify`, push and open a PR. CI fails and the **Merge** button is blocked. Close the PR afterwards.

---

## 4. Pitfalls and troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `uv sync --locked` fails in CI | `uv.lock` doesn't match `pyproject.toml` | Run `uv lock` locally, commit `uv.lock` |
| `ruff format --check` fails in CI but not locally | Formatting not run before commit (hook skipped) | `uv run ruff format .`, commit, push |
| Required checks can't be selected in the ruleset | They've never run yet | Open a PR first, then create the ruleset |
| PR stuck on "Expected — waiting for status" | Check names in the ruleset don't match job `name:` values | Make the names identical, or re-select them |
| gitleaks flags a real key | A secret was committed | **Rotate the key at its provider first**, then remove it from code (and from history if needed) |
| gitleaks flags a fake/test value | False positive | Add a `.gitleaks.toml` allowlist for that path or pattern |
| Can't merge your own PR (approval required) | Approvals set to 1 while solo | Set required approvals to 0 |
| `git branch -d` says "not fully merged" | Squash merge created a new commit | Use `git branch -D` once the PR shows as merged |

How to read a failed run: **Checks** tab → the red job → expand the red step. The real error is usually in the **last 20 lines**. Reproduce it locally with the same command (`uv run …`).

---

## 5. What CD will add (Week 4 preview)
```
merge to main
  → build multi-stage Docker image → scan with Trivy → push to GHCR
  → deploy to staging (Render + Vercel preview) → smoke test /health
  → manual approval (GitHub Environment "production")
  → deploy to production → smoke test → tag release vX.Y.Z
  → rollback = redeploy the previous tag
```
Plus secrets in **GitHub Environments**, Alembic migrations on deploy, uptime monitoring, and AI eval gates.

---

## 6. Reuse in another project
1. Copy `.github/` (workflow, PR template, CODEOWNERS), and change the owner handle.
2. Change commands if the project isn't uv-based (e.g. `npm ci && npm test`).
3. Open a PR so the checks run once, then create the ruleset.
4. Turn on squash-only merging and auto-delete branches.
5. Add Dependabot (`.github/dependabot.yml`) for `pip`/`uv` and `github-actions`.

## 7. Daily workflow (from now on)
```powershell
git switch main; git pull
git switch -c feat/<short-name>
# edit, then:
uv run pytest
git add . ; git status
git commit -m "feat: ..."
git push -u origin feat/<short-name>
# open PR → green checks → Squash and merge
git switch main; git pull; git branch -D feat/<short-name>
```
