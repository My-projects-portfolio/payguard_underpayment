# PayGuard progress log (done.md)

> Read this first whenever you come back: it says where we are, what's done and what to do next.
> Lives in the repo at `docs/done.md`. Updated at the end of every step. Full plan: `docs/payguard-4-week-plan.md`.

## 📍 Where we are now

- **Week:** 1 (foundations, data layer, knowledge base, deterministic core)
- **Current step:** Step 7: Synthetic payroll data with planted underpayments
- **Next action:** start Step 7 on a new branch from `main`
- **`main` is at:** `662fd81` (Step 6, PR #4)
- **Tests:** 33 passing (13 domain, 8 database, 6 knowledge base, 5 FWC client, 1 smoke)
- **Last updated:** 2026-12-30

## ✅ Completed steps

| Step | What we did | Why it matters | Date | Proof |
|---|---|---|---|---|
| 0 | Laptop prepared: VS Code, Git, uv, Python 3.12 (Windows + PowerShell) | One reproducible toolchain | 2026-12-10 | `uv --version`, `git --version` work |
| 1 | Project created with `uv init --package`; skeleton, `CLAUDE.md`, `docs/`; pushed to GitHub | Version control + a public portfolio from day one | 2026-12-12 | `3f757a0 chore: project skeleton` |
| 2 | Dev tools: Ruff (lint + format), strict mypy, pytest + coverage, pre-commit (9 hooks), first smoke test; `.gitignore` fixed; Git identity set and history re-authored | The machine checks every commit, not your memory | 2026-12-14 | All hooks Passed; included in `ad04b08` |
| 3 | GitHub Actions CI (job 1: lint, types, tests; job 2: gitleaks secret scan), PR template, CODEOWNERS, `protect-main` ruleset, squash-merge only, auto-delete branches | Every change is tested on a clean Linux machine and nothing reaches `main` without passing | 2026-12-14 | PR #1 merged with 2 green checks → `ad04b08` |
| 4 | Payroll domain models in `src/payguard/domain/` (types, enums, base, payroll, award, evidence), 13 tests, ADR 0001 (Decimal + Pydantic) | Every layer above shares one validated language; bad data and ungrounded claims are rejected at creation | 2026-12-22 | Step 4 PR merged with green CI; 14 tests passing |
| 5 | Layer 1 database: 7 tables (SQLAlchemy), Alembic migrations, `session.py`, `repository.py` with an audit log, `scripts/demo_mia.py`, 8 tests, ADR 0002, `docs/data-model.md` | PayGuard can remember users, checks and documents, and the database itself refuses bad data | 2026-12-28 | PR #3 merged with 2 green checks → `6f06d69`; 22 tests passing |
| 6 | Knowledge base tables, award MA000004 registered with its sha256, FWC API client with pages, retries and a 24-hour cache, 11 tests | Every result can use an official rate and name the exact award version | 2026-12-30 | PR #4 merged → `662fd81`; 33 tests passing |

## 🗺️ Week 1 roadmap

| Step | Goal | Status |
|---|---|---|
| 1 | First commit and push to GitHub | ✅ Done |
| 2 | Dev tools: Ruff, mypy, pytest, pre-commit, first test | ✅ Done |
| 3 | CI pipeline, first PR, branch protection | ✅ Done |
| 4 | Payroll domain models (Pydantic) + first ADR | ✅ Done |
| 5 | Layer 1 database: users, profiles, requests, documents, conversations, messages, audit log | ✅ Done |
| 6 | Knowledge base registration (General Retail Award) + FWC pay rates client | ✅ Done |
| 7 | Synthetic payroll data with planted underpayments | 🔄 Next |
| 8 | Pay engine with golden tests | ⏳ |
| 9 | Pseudonymiser | ⏳ |
| 10 | Week review and `v0.1.0` release | ⏳ |

Weeks 2–4 (Days 6–20) are in the full plan.

## 🗂️ Repo structure today

```
payguard_underpayment/
├─ .github/
│  ├─ workflows/ci.yml          # CI: quality job + secret-scan job on every PR and push to main
│  ├─ pull_request_template.md  # What / Why / How tested, pre-filled in every PR
│  └─ CODEOWNERS                # who owns which files (you, for now)
├─ docs/
│  ├─ done.md                   # this file: progress log
│  ├─ payguard-4-week-plan.md   # the full plan
│  ├─ steps/                    # one reference guide per finished step (step-01-…, step-02-…)
│  └─ plan.md, START-HERE.md    # earlier notes
├─ src/payguard/__init__.py     # the package (src layout); main() prints a greeting
├─ src/payguard/domain/         # Step 4: types, enums, base, payroll, award, evidence (+ __init__)
├─ src/payguard/config.py       # Step 5: settings, including the database address
├─ src/payguard/db/             # Step 5: base, models (7 tables), session, repository
├─ src/payguard/kb/             # Step 6: registers official documents
├─ src/payguard/fwc/            # Step 6: FWC API client
├─ data/kb/                     # Step 6: manifest.yaml (the PDF stays on your laptop)
├─ scripts/register_kb.py, fetch_rates.py  # Step 6: start buttons
├─ migrations/, alembic.ini     # Step 5: scripts that build and change the tables
├─ scripts/demo_mia.py          # Step 5: saves Mia and reads her back
├─ docs/adr/                    # decisions: 0001 Decimal + Pydantic, 0002 SQLite then Postgres
├─ docs/data-model.md           # Step 5: the 7 tables and how they link
├─ tests/test_smoke.py          # first test: proves the test pipeline works
├─ tests/test_domain_models.py  # Step 4: 13 tests, bad data rejected, good data accepted
├─ tests/test_database.py       # Step 5: 8 tests, each on a temporary database
├─ .env.example                 # which settings PayGuard needs (no real secrets)
├─ .gitignore                   # keeps .venv, caches, coverage and .env out of Git
├─ .pre-commit-config.yaml      # checks run on every git commit
├─ .python-version              # pins Python 3.12 for you, CI and servers
├─ pyproject.toml               # project ID card: deps + Ruff/mypy/pytest settings
├─ uv.lock                      # exact versions of every package (reproducible builds)
├─ CLAUDE.md, README.md
└─ .venv/                       # local virtual environment (ignored, never committed)
```

**Coming next:** `data/synthetic/` (Step 7), `src/payguard/tools/pay_engine/` (Step 8), `src/payguard/tools/pseudonymise/` (Step 9).

## 🔁 How our CI/CD works

```
 You edit code
     │
     ▼
 git commit ──► LAYER 1: pre-commit (your laptop, seconds)
     │           whitespace · end-of-file · YAML/TOML · large files · ruff format · ruff check · mypy
     │           ✗ fails → commit blocked, fix and retry
     ▼
 git push (branch) ──► open PR
     │
     ▼
 LAYER 2: GitHub Actions CI (clean Linux runner, ~1 min, two jobs in parallel)
     ├─ Lint, types, tests: uv sync --locked → ruff format --check → ruff check → mypy → pytest
     └─ Secret scan: gitleaks over the full history
     │
     ▼
 LAYER 3: protect-main ruleset
     PR required · both checks green · no force-push · no deletion
     │
     ▼
 Squash and merge ──► one clean commit on main ──► branch auto-deleted
     │
     ▼
 LAYER 4 (Week 4, CD): build Docker image → deploy to staging → approve → production → smoke test
```

**Still to add:** Dependabot, CodeQL and pip-audit (Step 9) · Postgres service container (Week 2) · evals and prompt-injection gate (Weeks 3–4) · Docker image + GHCR + Trivy, staging/production environments and auto-deploy (Week 4).

## 📝 Lessons learned

- Read `git status` before every commit: generated files (`__pycache__`, `.coverage`) never belong in Git.
- Set Git identity explicitly (`git config --global user.name / user.email`); otherwise Git guesses from your Windows login.
- PowerShell 5 can save files as UTF-16, which Git treats as binary. Create and edit files in VS Code (`code <path>`), or pass `-Encoding utf8`.
- Never paste file contents into PowerShell: it runs each line as a command.
- Git's pager shows `(END)`: press `q` to quit, or use `git --no-pager ...`. Typing commands inside the pager creates junk files.
- If the end-of-file or whitespace hooks say "files were modified", run `git add .` and commit again. Turn on VS Code **Files: Insert Final Newline** to avoid it.
- Ruff W292 "No newline at end of file": run `uv run ruff check . --fix`; turn on VS Code **Files: Insert Final Newline**.
- Read the coverage `Missing` column, not just the %: it showed 3 untested rules in `payroll.py`. Test that good data is accepted, not only that bad data is refused.
- Big picture of the whole system: `docs/system-explained.md` (layers, agents, blackboard, datasets, frontend ↔ backend).
- After a squash merge, delete the local branch with `git branch -D` (Git can't see the commits were merged, because they were squashed into one).
- Changing `models.py` doesn't change the database. Create a migration, read it, then run `alembic upgrade head`.
- `payguard.db` is only on your laptop and stays out of Git. Run commands from the `payguard` folder, or SQLite makes a new empty file elsewhere.
- Check that a document was really committed: ADR 0001 was written up in Step 4 but wasn't in `main`, so it was added in Step 5.
- Code goes in `src\payguard\kb`; documents go in `data\kb`.
- Read a Python error from the last line: it names the problem, the file and the line.
- Before Step 8: read clause 17 (changed 1 Dec 2026) and confirm the FWC employee types.

## ▶️ Workflow for every change (from Step 3 on)

```powershell
git switch main; git pull                 # start from the latest main
git switch -c feat/<short-name>           # new branch
# ...edit, then:
uv run pytest                             # check locally
git add . ; git status                    # review what you're committing
git commit -m "feat: ..."                 # pre-commit runs here
git push -u origin feat/<short-name>      # then open the PR on GitHub
# after green checks + squash merge:
git switch main; git pull; git branch -D feat/<short-name>
```

## ▶️ How to resume after a break

```powershell
cd ~\projects\payguard
.venv\Scripts\Activate.ps1
git status
git branch --show-current
git --no-pager log --oneline -5
uv sync
uv run pytest
```
Then read **Where we are now** above and continue with the **Next action**.

Repo: https://github.com/My-projects-portfolio/payguard_underpayment
