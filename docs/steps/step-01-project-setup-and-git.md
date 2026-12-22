# Step 1: Project setup, Git and GitHub

> **Goal:** turn an empty folder into a reproducible Python project under version control, published on GitHub.
> **Status in PayGuard:** ✅ done 2026-12-12 · commit `3f757a0 chore: project skeleton`
> **Time:** about 45 minutes the first time, 5 minutes once you know it.

---

## 1. Concepts

### 1.1 What uv is
**uv** is a single tool that manages Python for a project. It replaces four older tools:

| Job | Old way | uv |
|---|---|---|
| Install Python itself | python.org installer, pyenv | `uv python install 3.12` |
| Create an isolated environment | `python -m venv .venv` | automatic (`.venv/`) |
| Install packages | `pip install x` | `uv add x` (also records it in `pyproject.toml`) |
| Pin exact versions | `pip freeze > requirements.txt` | `uv.lock`, automatic |

`uv run <cmd>` runs a command **inside** the project's environment, so you don't need to remember to activate it.

### 1.2 Virtual environment
A private folder of packages (`.venv/`) for one project only. Two projects can then use different versions of the same library without conflict. When your prompt shows `(payguard)`, that environment is active.

### 1.3 `pyproject.toml` and `uv.lock`
- **`pyproject.toml`** is the project's ID card: name, version, Python version, dependencies and tool settings. Humans edit it.
- **`uv.lock`** records the exact version of every package, including sub-dependencies. Machines write it. Commit it, because it's what makes builds **reproducible**: your laptop, CI and the server install identical packages.
- **`.python-version`** pins the Python version (3.12) for everyone.

### 1.4 The src layout
Code lives in `src/payguard/`, not in the project root. Tests then import the **installed** package, the same way production does. That catches packaging mistakes (a missing file, a wrong import) on your laptop instead of on the server.

### 1.5 Git basics
- **Repository:** the project plus its full history (the hidden `.git/` folder).
- **Commit:** a saved snapshot, with a message explaining *why* it changed.
- **Staging (`git add`):** choosing which changes go into the next commit.
- **Remote (`origin`):** the copy on GitHub. **Push** sends commits there; **pull** brings commits down.
- **Branch:** a separate line of work. `main` is the default branch.

### 1.6 Conventional Commits
Commit messages start with a type, which makes the history readable and lets tools build changelogs automatically:

| Prefix | Use for |
|---|---|
| `feat:` | new feature |
| `fix:` | bug fix |
| `docs:` | documentation only |
| `test:` | adding or changing tests |
| `chore:` | tooling, config, housekeeping |
| `ci:` | CI pipeline changes |
| `refactor:` | code change with no behaviour change |

Optional scope: `feat(domain): add Payslip model`.

---

## 2. Implementation (clean version)

All commands are for **PowerShell in VS Code on Windows**.

### 2.1 Prerequisites (once per laptop)
```powershell
winget install Git.Git
winget install astral-sh.uv
winget install Microsoft.VisualStudioCode
```
Close and reopen the terminal, then check:
```powershell
git --version
uv --version
```

### 2.2 Git identity (once per laptop)
On GitHub: **Settings → Emails** → tick **Keep my email addresses private** and copy your `…@users.noreply.github.com` address.
```powershell
git config --global user.name "Your Name"
git config --global user.email "YOUR_NOREPLY_EMAIL"
git config --global init.defaultBranch main
git config --global core.autocrlf true
git config --global --list
```
- Without an explicit identity, Git guesses one from your Windows login and work email, and every public commit then shows it.
- `core.autocrlf true` converts Windows line endings (CRLF) to LF in the repo, so files don't show as "changed" on Linux CI.

### 2.3 Create the project
```powershell
mkdir ~\projects\payguard
cd ~\projects\payguard
uv init --package --name payguard --python 3.12
uv sync
uv run payguard          # prints: Hello from payguard!
```
This creates:
```
payguard/
├─ src/payguard/__init__.py   # package, with a main() function
├─ pyproject.toml
├─ .python-version
├─ README.md
├─ .gitignore
├─ uv.lock                    # after uv sync
├─ .venv/                     # after uv sync (never committed)
└─ .git/                      # uv runs git init for you
```

### 2.4 A correct `.gitignore`
Create or replace it **in VS Code** (`code .gitignore`). Don't use PowerShell `Set-Content`/`>` without `-Encoding utf8`, because PowerShell 5 may save UTF-16, which Git treats as binary.
```gitignore
# environment
.venv/
.env
.env.*
!.env.example

# Python and tool caches
__pycache__/
*.py[cod]
build/
dist/
wheels/
*.egg-info
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
.coverage.*
htmlcov/
```
Rule: **commit source, never output.** Caches, coverage reports and environments are generated and differ per machine.

### 2.5 Project docs
- `CLAUDE.md`: guidance for AI coding assistants (project purpose, conventions, commands).
- `docs/`: the plan, `done.md` (progress log) and later ADRs and step guides.

### 2.6 First commit
```powershell
git status               # read it: .venv and caches must NOT be listed
git add .
git status
git commit -m "chore: project skeleton"
```

### 2.7 Publish to GitHub
On github.com: **New repository** → name it (here `payguard_underpayment`), **Public**, and **don't** tick "Add a README" (an empty repo avoids a merge conflict on the first push). Then:
```powershell
git branch -M main
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main
```
`-u` remembers the link, so from now on `git push` and `git pull` are enough.

---

## 3. Verify
```powershell
git --no-pager log --oneline      # one commit
git status                        # "nothing to commit, working tree clean"
git remote -v                     # origin → your GitHub URL
uv run payguard                   # Hello from payguard!
```
Refresh the repo page on GitHub: your files are there.

---

## 4. Pitfalls we hit, and fixes

| Symptom | Cause | Fix |
|---|---|---|
| Commit shows a work email or `Your name and email address were configured automatically` | No Git identity set | Do 2.2, then `git commit --amend --reset-author --no-edit` (only if not pushed yet) |
| `.pyc` or `__pycache__` files committed | `.gitignore` missing entries | Fix `.gitignore`, then `git rm -r --cached <path>` and commit |
| `.gitignore` shows as `Bin` in diffs | Saved as UTF-16 by PowerShell | Re-create it in VS Code (UTF-8) |
| Push rejected: "fetch first" | GitHub repo was created with a README | `git pull origin main --allow-unrelated-histories`, then push |
| Screen shows `(END)` and commands don't work | Git opened a pager | Press `q`; use `git --no-pager log` |
| Odd new files like `tatus` appear | Commands typed while the pager was open | Delete them: `Remove-Item <name>` |

### Rewriting author on already-pushed commits (only for solo, brand-new repos)
```powershell
git switch main
git rebase -r --root --exec "git commit --amend --no-edit --reset-author"
git push --force-with-lease origin main
```
Never do this on a shared branch: it rewrites history that others may have built on.

---

## 5. Reuse in another project
1. `uv init --package --name <name> --python 3.12`
2. Copy the `.gitignore` above.
3. Add `CLAUDE.md`, `README.md` and `docs/`.
4. First commit → empty GitHub repo → `git remote add origin …` → `git push -u origin main`.
5. Go straight on to Step 2 (dev tools) and Step 3 (CI) before writing features.

## 6. Cheat sheet
```powershell
uv add <pkg>            # runtime dependency
uv add --dev <pkg>      # dev-only dependency
uv sync                 # install exactly what uv.lock says
uv run <cmd>            # run inside the environment
git status | git add . | git commit -m "type: why" | git push
git --no-pager log --oneline -5
```
