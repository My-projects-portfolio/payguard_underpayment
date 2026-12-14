# PayGuard progress log (done.md)

> Read this first whenever you come back. It says where we are and what to do next.
> Updated at the end of every step. Full plan: `docs/` (payguard-4-week-plan.md).

## 📍 Where we are now

- **Week:** 1 (foundations, data layer, knowledge base, deterministic core)
- **Current step:** Step 2: Dev tools (Ruff, mypy, pytest, pre-commit), **in progress**
- **Next action:** do sub-steps 2.0 → 2g from the Step 2 guide, then run the Step 2 check and paste the output
- **Branch to work on:** `chore/dev-tooling` (created in 2a)
- **Last updated:** 2026-12-13

## ✅ Completed steps

| Step | What we did | Date | Proof |
|---|---|---|---|
| 0 | Laptop prepared: VS Code, Git, uv, Python 3.12 (Windows + PowerShell) | 2026-12-10 | `uv --version`, `git --version` work |
| 1 | Project created with `uv init`, skeleton + CLAUDE.md, first commit pushed to GitHub | 2026-12-12 | Commit `9b1a7d3 chore: project skeleton` on `origin/main` |

## 🗺️ Week 1 roadmap

| Step | Goal | Status |
|---|---|---|
| 1 | First commit and push to GitHub | ✅ Done |
| 2 | Dev tools: Ruff, mypy, pytest, pre-commit, first test | 🔄 In progress |
| 3 | First CI pipeline (GitHub Actions), first PR, branch protection | ⏳ Next |
| 4 | Payroll domain models (Pydantic) + first ADR | ⏳ |
| 5 | Layer 1 database: users, profiles, requests, documents, conversations, messages, audit log | ⏳ |
| 6 | Knowledge base registration (General Retail Award) + FWC pay rates client | ⏳ |
| 7 | Synthetic payroll data with planted underpayments | ⏳ |
| 8 | Pay engine with golden tests | ⏳ |
| 9 | Pseudonymiser | ⏳ |
| 10 | Week review and `v0.1.0` release | ⏳ |

Weeks 2–4 (Days 6–20) are in the full plan.

## 📝 Notes and decisions

- 2026-12-13: Step 2 check showed mypy/pre-commit not installed and `docs/` untracked → restarting Step 2 from 2.0.
- Repo: https://github.com/My-projects-portfolio/payguard_underpayment

## ▶️ How to resume after a break

```powershell
cd ~\projects\payguard
git status                 # what's changed and which branch you're on
git branch --show-current
git log --oneline -5       # last 5 commits
uv sync                    # make sure the environment is up to date
uv run pytest              # everything still passing?
```
Then open this file, read **Where we are now**, and continue with the **Next action**.
