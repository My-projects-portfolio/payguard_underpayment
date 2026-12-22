# Step 2: Dev tooling and local quality gates

> **Goal:** make the machine check every change automatically: formatting, linting, types and tests, run on every commit.
> **Status in PayGuard:** ✅ done 2026-12-14 · merged in PR #1 (`ad04b08`)
> **Time:** about 1 hour the first time.

---

## 1. Concepts

### 1.1 Why automate quality?
People forget things and machines don't. Professional teams don't debate style in reviews or catch typos by eye: tools do it in seconds, every time, so reviews can focus on design and logic.

### 1.2 The four tools

| Tool | What it does | Example it catches |
|---|---|---|
| **Ruff format** | Rewrites code into one consistent style (like Black) | Mixed quotes, long lines, spacing |
| **Ruff check** (linter) | Finds bugs, bad patterns and insecure code | Unused imports, `except:` with no type, `assert` in production code, hard-coded passwords |
| **mypy** (type checker) | Verifies type hints before the code runs | Passing `"25"` (text) where `Decimal` (money) is expected |
| **pytest** + **pytest-cov** | Runs tests and reports which lines they cover | A function that returns the wrong value |

### 1.3 pre-commit
A framework that runs a list of checks ("hooks") automatically on `git commit`. If a hook fails, the commit is **blocked**. Some hooks fix files themselves (formatting, trailing spaces); you then re-add the files and commit again.

### 1.4 Dev dependencies vs runtime dependencies
- **Runtime** (`uv add x`): needed to *run* the app, e.g. pydantic, fastapi.
- **Dev** (`uv add --dev x`): needed only to *build and check* it, e.g. ruff, mypy, pytest. Kept out of production images, so they're smaller and safer.

### 1.5 Strict typing from day one
`mypy --strict` requires type hints everywhere. It's easy to switch on in an empty project and painful to retrofit later. For money and AI-output code, types are a cheap safety net.

### 1.6 Smoke test
The simplest possible test. It proves the test pipeline itself works before you write real tests.

### 1.7 "Local hooks" pinned by the lockfile
Our pre-commit hooks call `uv run ruff …` and `uv run mypy` instead of downloading separate copies. That means **the same versions** (from `uv.lock`) run in pre-commit, on the command line and in CI, so they can never disagree.

---

## 2. Implementation (clean version)

### 2.1 Branch
```powershell
git switch main
git pull
git switch -c chore/dev-tooling
```

### 2.2 Install the tools
```powershell
uv add --dev ruff mypy pytest pytest-cov pre-commit
uv run mypy --version
uv run pre-commit --version
```

### 2.3 Configure them in `pyproject.toml`
Append these sections. If a section already exists, **replace** it: TOML forbids duplicate sections.
```toml
[tool.ruff]
line-length = 100
target-version = "py312"
src = ["src", "tests"]

[tool.ruff.lint]
# E/W style, F bugs, I import order, B common bugs, UP modern syntax,
# N naming, S security, SIM simplify, RUF ruff-specific
select = ["E", "W", "F", "I", "B", "UP", "N", "S", "SIM", "RUF"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101"]  # assert is fine in tests

[tool.mypy]
python_version = "3.12"
strict = true
files = ["src", "tests"]
# plugins = ["pydantic.mypy"]   # added in Step 4

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra --strict-markers --cov=payguard --cov-report=term-missing"
```
What the pytest options mean: `-ra` prints a summary of skipped and failed tests; `--strict-markers` makes typos in `@pytest.mark.x` an error; `--cov` measures coverage of the `payguard` package.

### 2.4 First test: `tests/test_smoke.py`
```powershell
New-Item -ItemType Directory -Force tests
code tests\test_smoke.py
```
```python
import pytest

from payguard import main


def test_main_prints_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    assert "Hello from payguard" in capsys.readouterr().out
```
`capsys` is a pytest **fixture** (a helper pytest injects by parameter name) that captures printed output.

### 2.5 pre-commit config: `.pre-commit-config.yaml`
```powershell
code .pre-commit-config.yaml
```
```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0          # `pre-commit autoupdate` bumps this
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-toml
      - id: check-merge-conflict
      - id: check-added-large-files
        args: ["--maxkb=1000"]
  - repo: local
    hooks:
      - id: ruff-format
        name: ruff format
        entry: uv run ruff format
        language: system
        types: [python]
      - id: ruff-check
        name: ruff check
        entry: uv run ruff check --fix
        language: system
        types: [python]
      - id: mypy
        name: mypy
        entry: uv run mypy
        language: system
        types: [python]
        pass_filenames: false   # check the whole project, not just changed files
```

### 2.6 Optional: VS Code settings (`.vscode/settings.json`)
```json
{
  "files.insertFinalNewline": true,
  "files.trimTrailingWhitespace": true,
  "[python]": {
    "editor.defaultFormatter": "charliermarsh.ruff",
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": { "source.organizeImports": "explicit" }
  },
  "python.testing.pytestEnabled": true
}
```
`insertFinalNewline` and `trimTrailingWhitespace` stop the pre-commit fixers from blocking your commits.

### 2.7 Run everything once
```powershell
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest
uv run pre-commit install          # connect pre-commit to git (once per clone)
uv run pre-commit autoupdate       # latest hook versions
uv run pre-commit run --all-files  # repeat until all Passed
```

### 2.8 Commit
```powershell
git add .
git status        # no .coverage, no __pycache__!
git commit -m "chore: add ruff, mypy, pytest and pre-commit"
```
You'll see each hook print `Passed`. Pushing and the PR happen in Step 3.

---

## 3. Verify
```powershell
git branch --show-current          # chore/dev-tooling
git --no-pager log --oneline -3
git status                         # clean
uv run ruff check .                # All checks passed!
uv run mypy                        # Success: no issues found
uv run pytest                      # 1 passed + coverage table
uv run pre-commit run --all-files  # every hook Passed
```

---

## 4. Pitfalls we hit, and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `Failed to spawn: mypy — program not found` | Tool not installed in this project's environment | `uv add --dev mypy` (or `uv sync` if it's already in `pyproject.toml`) |
| `collected 0 items` | No `tests/` folder or no `test_*.py` files | Create `tests/test_smoke.py` |
| Hook says `files were modified by this hook` and the commit fails | A fixer (whitespace, end-of-file, ruff format) changed files | `git add .` then commit again. Enable `files.insertFinalNewline` in VS Code |
| `.coverage` and `.pyc` files ended up in the commit | `.gitignore` incomplete | Add them to `.gitignore`; `git rm -r --cached tests/__pycache__ .coverage`; `git commit --amend --no-edit` |
| Lines of a file run as commands in PowerShell | File content pasted into the terminal | Always create files with `code <path>` and paste in the editor |
| Amending runs hooks again and they fail | pre-commit also runs on `--amend` | Fix the issue, `git add .`, amend again |
| TOML error about a duplicate key or table | Section pasted twice in `pyproject.toml` | Keep one copy of each `[tool.x]` section |

Emergency bypass: `git commit --no-verify` skips hooks. Use it only to demonstrate CI catching problems; never as a habit.

---

## 5. Reuse in another project
1. `uv add --dev ruff mypy pytest pytest-cov pre-commit`
2. Copy the `[tool.*]` sections, `.pre-commit-config.yaml` and `.vscode/settings.json`, and change `--cov=payguard` to your package name.
3. Add a smoke test.
4. `uv run pre-commit install` in every fresh clone (it's a per-clone setting, not committed).
5. For a legacy codebase, start with `strict = false` and fewer Ruff rules, then tighten gradually.

## 6. Cheat sheet
```powershell
uv run ruff format .                # format
uv run ruff check . --fix           # lint + autofix
uv run mypy                         # types
uv run pytest -x -q                 # stop at first failure, quiet
uv run pytest -k payslip            # only tests whose name contains "payslip"
uv run pre-commit run --all-files   # all hooks on all files
```
