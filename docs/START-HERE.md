# Start a work session

1. Open VS Code: Windows key, type "VS Code", press Enter.
2. File > Open Recent > payguard (or File > Open Folder >
C:\Users\e9405349\projects\payguard>
3. Open the terminal: press Ctrl + ` (PowerShell opens inside the project).
cd C:\Users\e9405349\projects\payguard>
4. Sync and check:
   git status
   uv sync
   uv run pytest
5. Read CLAUDE.md and docs/payguard-4-week-plan.md to find today's step.
6. Optional: run `claude` in the terminal, or click the Claude icon in the sidebar.
7. When you finish:
   git add .
   git commit -m "feat: <what you did>"
   git push
