# PayGuard Local Rebuild: Solution and 4-Week Plan

_Prepared 10 Dec 2026. Based on `payguard-architecture-updated-v02.pptx` (and v1). No code yet: this is the map we follow together, one step at a time._

---

## 1. Your prompt, rewritten

> **Role:** Act as a senior AI/ML engineer and mentor.
>
> **Context:** I want to rebuild PayGuard from scratch as a personal learning project. PayGuard checks Australian payroll for underpayment under modern awards and enterprise agreements, and explains every finding with calculations and citations. Its architecture is in the two decks I shared (ten agents, hub-and-spoke, a shared evidence blackboard, deterministic pay engines, pseudonymisation, human review). I do **not** have AWS access, so every AWS service must be replaced with a local, open-source or free option.
>
> **Constraints:** Python, built in VS Code on my laptop. Finish in **4 weeks**. The end result must be a working **multi-agent system**, but only parts that genuinely need reasoning should be LLM agents; everything else should be plain functions or tools.
>
> **Goals:** (1) Learn every concept by implementing it, so I grow as an AI/ML engineer. (2) Become confident with **DevOps and CI/CD** by running this project the way a professional team would: Git branching and pull requests, automated tests and quality gates in GitHub Actions, Docker, secrets and environments, automated deployment, and monitoring. (3) Publish the agents, tools and skills in a clean public GitHub repo. (4) Build a professional AI web UI and a complete backend. (5) Deploy on a free or cheap platform with a public link, through a pipeline rather than by hand.
>
> **What I want first:** Review the architecture and give me (a) a high-level solution, (b) which deck agents stay agents and which become functions or tools, (c) local replacements for each AWS service, (d) the tech stack, repo structure, UI/backend design and deployment choice, (e) a day-by-day 4-week plan with the AI/ML concept **and** the DevOps practice I learn each day, and (f) a checklist to prepare my laptop (Windows or Mac) and the accounts I need. Explain like a teacher. Don't write code yet: we'll build it together step by step afterwards.

---

## 2. The solution at a glance

A user uploads payslips, timesheets and a contract (or picks a synthetic sample). PayGuard:

1. **Reads** the documents into typed records (employee, shifts, pay lines).
2. **Pseudonymises** names, TFNs, addresses before any LLM sees them.
3. **Finds the rules**: which award, classification and clauses applied on each date (RAG over the award text plus official FWC pay rates).
4. **Recalculates** what should have been paid using a deterministic pay engine, and reconciles against what was paid.
5. **Scores anomalies** across the pay history with an ML model.
6. **Verifies** every number and citation; if confidence is low, sends it to a **human reviewer**.
7. **Explains** the result in plain English with the calculation, citations and assumptions.
8. Offers a **Contract Assistant chat** that answers pay questions with citations.

All agents share one **evidence blackboard** (typed facts, assumptions, missing items, interpretations, hypotheses), exactly as in the deck. A tracing tool records every step so we can **evaluate** the system.

```
Browser (Next.js UI)
   │  REST + streaming (SSE)
FastAPI backend ── Postgres + pgvector (cases, blackboard, award chunks, users)
   │
LangGraph workflow (Orchestrator)
   ├─ Intake ─ Document reading ─ Pseudonymiser
   ├─ Employment Rules agent ──► MCP tools: FWC rates, award documents (RAG)
   ├─ Pay engine (pure Python) ─ Anomaly model (scikit-learn)
   ├─ Critic & Verifier agent ──► evidence checker
   ├─ Human review (pause/resume)
   └─ Explanation writer
Contract Assistant agent (chat) ──► same RAG + case evidence
LLM gateway (LiteLLM) ──► Ollama on laptop | Groq or Gemini free API online
Tracing + evals (Langfuse or Arize Phoenix)
```

---

## 3. Agents vs functions vs tools (the key design lesson)

**Teaching point.** There are three kinds of building block, and good AI engineers pick the cheapest one that works:

| Kind | What it is | When to use |
|---|---|---|
| **Deterministic tool** | Plain Python. Same input, same output. Testable to the cent. | Maths, rules, lookups, validation, anything legally checkable. |
| **LLM function** | One LLM call with a fixed prompt and a structured (Pydantic) output. No loop. | Reading messy text, classifying, writing prose. |
| **Agent** | An LLM in a loop that **chooses** which tools to call, observes results and decides when to stop. | Open-ended reasoning where the steps aren't known in advance. |

Agents are slower, cost more and are harder to test, so we only use them where judgement is needed.

| # | Deck agent | In our build | Why |
|---|---|---|---|
| 0 | Orchestrator | **Agent-lite**: a LangGraph state machine with fixed routes, plus a small LLM router only for ambiguous cases and budget/stop rules | Most routing is predictable; a graph is safer and testable. You still learn supervisor patterns. |
| 1 | Intake & Triage | **Deterministic tool + LLM function** (rules for quota/consent/file checks, one LLM call to classify the request) | No multi-step reasoning needed. |
| 2 | Document Intelligence | **Tool + LLM function** (PDF/OCR parser, then LLM extraction into a Pydantic schema with validation retry) | Extraction is a single structured call. |
| 3 | Employment Rules | **Real agent** (tools: FWC rates MCP, award search RAG, classification lookup) | Must reason about which award, level and clauses apply per date. |
| 4 | Pay Calculation | **Deterministic tool** (time engine, entitlement engine, reconciler) | Money must never come from an LLM. |
| 5 | Anomaly Detection | **ML tool** (feature pipeline + Isolation Forest; optional graph model later) with an LLM sentence describing likely causes | This is classic ML, a great skill to show. |
| 6 | Critic & Verifier | **Real agent** + deterministic evidence checker | Checking numbers is code; challenging reasoning needs an LLM. |
| 7 | Explanation | **LLM function** | One well-prompted writing call, grounded in the blackboard. |
| 8 | Contract Assistant | **Real agent** (chat with memory, RAG and case evidence tools) | Conversational, open-ended. |
| 9 | Evaluation | **Offline harness**, not a runtime agent (golden cases, metrics, LLM-as-judge script, CI gate) | The deck already says it never changes a live result. |

**Result:** 4 real agents (Orchestrator, Employment Rules, Critic & Verifier, Contract Assistant), 3 LLM functions, and deterministic/ML tools for the rest. That is still a genuine multi-agent system, and a stronger portfolio story than "ten agents" because you can justify every choice.

---

## 4. Replacing AWS with local and free options

| AWS in the deck | Our replacement | Concept you learn |
|---|---|---|
| Amazon Bedrock (Haiku/Sonnet/Opus) | **LiteLLM** gateway → **Ollama** (e.g. Qwen or Llama 8B) on the laptop; **Groq** or **Gemini** free API when deployed | Model routing, small vs large models, cost per token |
| AgentCore Runtime | **LangGraph** running inside FastAPI | Agent runtimes, state, checkpoints |
| AgentCore Gateway + Cedar policy | **MCP servers** (official Python MCP SDK / FastMCP) + a per-agent tool allow-list check in Python | Model Context Protocol, least-privilege tools |
| AgentCore Memory | LangGraph checkpointer (Postgres) + blackboard table + chat history table | Short-term vs long-term memory |
| AgentCore Observability / X-Ray / CloudWatch | **Langfuse** (free cloud tier) or **Arize Phoenix** (local) + Python logging | Tracing, token and cost metrics |
| AgentCore Evaluations | pytest + golden cases + LLM-as-judge script, run in GitHub Actions | Evals, regression gates |
| Textract OCR | **pdfplumber / PyMuPDF** for digital PDFs, **Docling** or **Tesseract** for scans | Document AI |
| Pseudonymisation + identity vault | **Microsoft Presidio** + custom AU recognisers (TFN, ABN) + vault table | PII handling, privacy by design |
| SageMaker GNN | **scikit-learn Isolation Forest** baseline, **NetworkX** knowledge graph; PyTorch Geometric GNN as stretch goal | Unsupervised anomaly detection, graph features |
| Aurora PostgreSQL + pgvector | **Postgres + pgvector** in Docker locally, **Neon** free tier online | Vector search, hybrid retrieval |
| S3 | Local `storage/` folder locally; small files in Postgres online | Storage abstraction |
| DynamoDB budgets | Postgres table | Token budgets |
| Step Functions | The LangGraph graph itself | Workflow orchestration |
| Cognito | Email + password with JWT in FastAPI (social login out of scope for 4 weeks) | Auth basics |
| API Gateway / CloudFront / WAF | FastAPI + Vercel CDN + rate limiting | API design |
| Bedrock Prompt Management | `prompts/*.yaml` versioned in Git, one active version per agent | Prompt versioning |
| Payroll MCP (Xero) | **Mock payroll MCP** serving synthetic data | Integration via MCP |
| FWC Modern Awards Pay Database | The **real FWC MAPD API** (free key from developer.fwc.gov.au) wrapped as an MCP server, with a cached snapshot | Working with real APIs |

**Scope to keep 4 weeks realistic:** one award (General Retail Industry Award, MA000004), adult employees, levels 1–3, full-time/part-time/casual, ordinary hours, casual loading, weekend and public holiday penalties, daily overtime. Data is synthetic, with underpayments we inject deliberately so we know the right answers.

---

## 5. Tech stack

- **Python 3.12**, **uv** (packages and virtual env), **VS Code** with Python, Ruff and Docker extensions
- **Pydantic v2** for every data contract; **Decimal** for money
- **FastAPI** + **SQLAlchemy** + **Alembic**; **Postgres 16 + pgvector** (Docker Compose)
- **LangGraph** for agents and orchestration; **LiteLLM** for the model gateway; **MCP Python SDK** for tool servers
- **sentence-transformers** (e.g. bge-small) for embeddings
- **Presidio**, **pdfplumber / Docling**, **scikit-learn**, **NetworkX**, **pandas**
- **Langfuse** or **Phoenix** for traces; **pytest**, **Ruff**, **mypy**, **pre-commit**, **GitHub Actions**
- **Frontend:** Next.js + TypeScript + Tailwind + shadcn/ui (professional look, streaming agent timeline). I'll write most of the UI code with you since the focus is AI/ML. If you prefer pure Python, **Chainlit** or **Streamlit** is the fallback, but it looks less like a product.

---

## 6. GitHub repo structure (public)

```
payguard/
├─ README.md              # pitch, demo link, architecture diagram, how to run
├─ docker-compose.yml     # postgres+pgvector, backend, (optional) phoenix
├─ pyproject.toml  .env.example  Makefile
├─ src/payguard/
│  ├─ api/                # FastAPI routes: auth, cases, uploads, review, chat, stream
│  ├─ core/               # config, logging, LLM gateway, budgets, tool policy
│  ├─ domain/             # Pydantic models: Employee, Shift, Payslip, Rule, Finding, Evidence
│  ├─ db/                 # SQLAlchemy models, migrations
│  ├─ graph/              # LangGraph workflow + blackboard state (the Orchestrator)
│  ├─ agents/             # real agents, one folder each
│  │  ├─ employment_rules/   agent.py  prompt.yaml  README.md
│  │  ├─ critic_verifier/
│  │  └─ contract_assistant/
│  ├─ llm_functions/      # intake_classifier, document_extractor, explanation_writer
│  └─ tools/              # deterministic and ML tools
│     ├─ pay_engine/      # time, entitlement, reconcile
│     ├─ anomaly/         # features, model, knowledge graph
│     ├─ pseudonymise/
│     ├─ evidence_checker/
│     └─ rag/             # chunking, embeddings, hybrid search
├─ mcp_servers/           # fwc_rates/, award_documents/, payroll_mock/
├─ skills/                # reusable, publishable skills (SKILL.md + scripts)
│  ├─ award-rate-lookup/  ├─ payslip-reading/  └─ underpayment-explainer/
├─ data/                  # synthetic generator, award text, cached FWC rates
├─ evals/                 # golden cases, metrics, llm-judge, injection tests
├─ frontend/              # Next.js app
├─ tests/                 # unit + golden pay calculations (to the cent)
├─ docs/                  # architecture.md, ADRs (one per design decision)
└─ .github/workflows/     # ci.yml (lint, tests, evals), deploy.yml
```

Each agent, tool and skill gets its own README so the repo doubles as a portfolio.

---

## 7. UI and backend

**Screens:** sign in · dashboard (case history) · new check (upload or pick a sample) · **live investigation view** (each agent lights up as it runs, streamed from the backend) · **result page** (underpayment per pay period, calculation table, citations to award clauses, assumptions, confidence) · **reviewer queue** (approve/revise/reject low-confidence cases) · **Contract Assistant chat** · admin page (prompt version and model per agent, token spend).

**Backend endpoints (first draft):** `POST /auth/*`, `POST /cases`, `POST /cases/{id}/documents`, `POST /cases/{id}/run`, `GET /cases/{id}/stream` (SSE), `GET /cases/{id}/result`, `GET /reviews`, `POST /reviews/{id}`, `POST /chat`, `GET /admin/agents`.

---

## 8. Deployment for a public link (all free tiers)

| Part | Platform | Note |
|---|---|---|
| Frontend | **Vercel** (Hobby) | Public URL, auto-deploy from GitHub |
| Backend | **Render** free web service (Docker) | Sleeps when idle, so the first request takes about a minute |
| Database | **Neon** free Postgres (pgvector supported) | Render's own free Postgres expires, so we use Neon |
| LLM | **Groq** or **Google Gemini** free API | Free hosts can't run Ollama; the LiteLLM gateway makes this a config switch |
| Tracing | **Langfuse** cloud Hobby | Optional |

I checked Hugging Face Spaces too: recent forum reports say new free accounts can no longer get free Docker CPU Spaces, so it's not the default. Free-tier limits change often; I'll re-check on deploy day.

---

## 9. The DevOps and CI/CD track

**Teaching point.** DevOps is the habit of making every change small, tested, reviewed and shipped by a machine rather than by hand. CI (continuous integration) means every push is automatically linted, tested and checked. CD (continuous delivery/deployment) means a merge to `main` automatically builds and deploys. We'll practise it daily instead of saving it for the end, so by Week 4 it feels normal.

What you'll set up and own, mapped to what the deck's team planned on AWS:

| Practice | What we build | Deck equivalent |
|---|---|---|
| Git workflow | Trunk-based: short branches `feat/D04-pay-engine`, a pull request per day, squash-merge, Conventional Commits, `CHANGELOG` | Branch per card, PR with card ID |
| Branch protection | `main` locked: PRs only, CI must pass, no force-push | Protected `main`, two approvals |
| Code ownership | `CODEOWNERS`, PR template, issue templates, GitHub Projects board for the 20 days | CODEOWNERS, Trello board |
| Local quality gates | pre-commit hooks: Ruff (lint + format), mypy, secret scan (gitleaks) | Lint, type checks |
| CI pipeline | GitHub Actions: lint → type check → unit tests → golden pay tests → coverage report, with caching and a test matrix | CI stages 1–2 |
| Security in CI | Dependabot, CodeQL, pip-audit, gitleaks, Trivy image scan | Stage 3 security scans |
| AI quality gates | Evals and prompt-injection suite run in CI; PR fails if accuracy drops | Stage 4 agent evals |
| Containers | Multi-stage Dockerfiles, `docker compose` for the full stack, images pushed to GitHub Container Registry (GHCR) | Build artefacts |
| Secrets and config | `.env` locally (never committed), GitHub Actions secrets, GitHub Environments `staging` and `production` with an approval on production | OIDC, Secrets Manager, environments |
| Continuous deployment | Merge to `main` → build image → deploy to staging (Render preview + Vercel preview) → manual approve → production; tagged releases with semantic versions | Dev → staging → prod |
| Database changes | Alembic migrations run automatically on deploy | IaC / schema management |
| Monitoring | `/health` endpoint, structured JSON logs, uptime check (UptimeRobot free), Langfuse traces, token cost dashboard, rollback by redeploying the last tag | CloudWatch, X-Ray, canary rollback |
| Infrastructure as code (stretch) | `render.yaml` blueprint and `vercel.json` checked in, so the whole deploy is described in code | CDK |

---

## 10. The 4-week plan (about 5 working days a week)

Each day = one build goal + the AI/ML concept + the DevOps practice + one pull request merged through CI.

### Week 1: Foundations, the deterministic core, and your first pipeline
| Day | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 1 | Repo skeleton, uv project, pre-commit, first "hello" test. | Project hygiene, environments | Git basics, branch → PR → merge, first GitHub Actions workflow, branch protection |
| 2 | Domain models (Employee, Shift, Payslip, AwardRule, Finding, Evidence) and blackboard schema. | Typed data contracts | Conventional Commits, PR template, CODEOWNERS, Projects board |
| 3 | FWC MAPD API client + cached rates. Synthetic data generator with injected underpayments. | Real API integration, test data design | Secrets: `.env`, `.env.example`, GitHub secrets, gitleaks |
| 4 | Pay engine: time, entitlements, reconciler. Golden tests to the cent. | Determinism, TDD, Decimal money | Test stages in CI, coverage report, caching, matrix builds |
| 5 | Pseudonymiser (Presidio + TFN/ABN recognisers + vault). Week review. | Privacy by design | Dependabot, CodeQL, pip-audit; first release tag `v0.1.0` |

### Week 2: LLMs, tools, RAG and the first agent
| Day | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 6 | LLM gateway with LiteLLM (Ollama locally, Groq online), structured output, token/cost logging, budgets. | Prompts, tokens, structured outputs | Config per environment (12-factor), mocking LLMs in CI so tests are free and repeatable |
| 7 | Document reading: PDF parsing + LLM extraction into Pydantic with validation retry. | Document AI, extraction evals | Test fixtures and data versioning in Git |
| 8 | RAG over the award: chunking, embeddings, pgvector, hybrid search, citations. | Embeddings, retrieval metrics | Docker and `docker compose` for Postgres; service containers in GitHub Actions |
| 9 | MCP servers: FWC rates, award documents, mock payroll. Per-agent tool allow-list. | Tool calling, MCP, least privilege | Multi-service compose, Dockerfiles for each server |
| 10 | Employment Rules agent: hand-written loop, then LangGraph. | ReAct agent loop | Integration tests vs unit tests, marking slow tests; release `v0.2.0` |

### Week 3: The multi-agent system
| Day | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 11 | Orchestrator graph with blackboard state; wire Intake, Documents, Rules, Pay engine. | State graphs, hub-and-spoke | Database migrations with Alembic, run in CI |
| 12 | Anomaly detection: features, Isolation Forest, NetworkX graph; precision/recall. | Unsupervised ML, model evaluation | Saving models as versioned artefacts; CI job that retrains and reports metrics |
| 13 | Critic & Verifier agent + evidence checker; loop back on failed checks. | Reflection, grounding | Structured JSON logging, trace IDs |
| 14 | Human-in-the-loop thresholds + Explanation writer. | HITL, checkpointing | Feature flags via config (thresholds without redeploying) |
| 15 | Contract Assistant chat with memory and citations; prompt-injection guards. | Conversational agents, guardrails | Security tests as a CI stage; release `v0.3.0` |

### Week 4: Product, evaluation, pipeline and launch
| Day | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 16 | FastAPI backend: auth, cases, uploads, run, SSE streaming, review, chat. `/health` endpoint. | API design, async, streaming | Multi-stage Dockerfile, image to GHCR, Trivy scan |
| 17 | Next.js UI: dashboard, live investigation view, result page, reviewer queue, chat. | AI UX, showing evidence | Frontend CI (lint, type check, build), Vercel preview deploy per PR |
| 18 | Evaluation harness: golden cases, LLM-as-judge, injection suite, tracing. | Evals as engineering discipline | Evals as a required CI gate; Langfuse in staging |
| 19 | Deploy: Neon + Render + Vercel with Groq; public link. | Serving models cheaply | CD pipeline: merge → staging → approval → production; smoke test after deploy; rollback drill |
| 20 | Polish: README, diagram, ADRs, demo GIF, publish skills, portfolio write-up. | Communicating your work | Uptime monitor, status badges, `v1.0.0` release with notes |

**Buffer rule:** if a day slips, we cut stretch goals first (GNN, admin page, second award, IaC blueprint), never tests, evals or the pipeline.

---

## 11. Prepare your system

Do this before Day 1. It takes about 1–2 hours. Each item has a command to check it worked; run the checks in a **new** terminal after installing.

### 11.1 Choose your working environment
- **Windows:** install **WSL2 with Ubuntu** and do all project work inside it (VS Code connects to it with the WSL extension). Real servers run Linux, so this is the single best DevOps habit to build. In PowerShell as admin: `wsl --install -d Ubuntu`, restart, then create your Linux user. Check: `wsl -l -v` shows Ubuntu, version 2.
- **Mac:** install **Homebrew** from brew.sh. Check: `brew --version`.

Hardware: 16 GB RAM or more to run Ollama models locally; with 8 GB we'll use the Groq/Gemini free API instead. About 20 GB free disk.

### 11.2 Tools to install

On **Windows**, install the apps marked (W) on Windows itself and everything else inside Ubuntu (WSL). On **Mac**, use `brew install …` unless noted.

| Tool | Why | Windows | Mac | Check |
|---|---|---|---|---|
| VS Code | Editor | (W) code.visualstudio.com | `brew install --cask visual-studio-code` | `code --version` |
| Git | Version control | in Ubuntu: `sudo apt install git` | `brew install git` | `git --version` |
| GitHub CLI | PRs, Actions from terminal | in Ubuntu: see cli.github.com install steps | `brew install gh` | `gh --version`, then `gh auth login` |
| uv | Python + packages | in Ubuntu: `curl -LsSf https://astral.sh/uv/install.sh \| sh` | `brew install uv` | `uv --version` |
| Python 3.12 | Language (via uv) | `uv python install 3.12` | same | `uv run --python 3.12 python --version` |
| Docker Desktop | Containers | (W) docker.com, enable "WSL 2 integration" for Ubuntu | `brew install --cask docker` | `docker run hello-world` |
| Node.js LTS | Next.js frontend | in Ubuntu: install `nvm`, then `nvm install --lts` | `brew install node` | `node -v`, `npm -v` |
| Ollama | Local LLMs | (W) ollama.com Windows app | `brew install ollama` | `ollama run llama3.2 "hi"` |
| Claude Code | Your AI pair programmer in terminal and VS Code | install inside Ubuntu so it sees your project | per Anthropic docs | `claude --version` |
| make (optional) | Short commands | `sudo apt install make` | already on Mac | `make --version` |

First-time Git setup (both): `git config --global user.name "Your Name"`, `git config --global user.email "<your GitHub noreply email>"`, `git config --global init.defaultBranch main`. Then create an SSH key with `ssh-keygen -t ed25519` and add it with `gh ssh-key add`. Check: `ssh -T git@github.com`.

### 11.3 VS Code extensions
WSL (Windows only) · Python · Pylance · Ruff · Jupyter · Container Tools (Docker) · GitHub Actions · GitHub Pull Requests · GitLens · YAML · Even Better TOML · ESLint · Prettier · Tailwind CSS IntelliSense · Claude Code.

Check: open the Extensions panel; on Windows, make sure they're installed in "WSL: Ubuntu" (bottom-left shows the green WSL badge).

### 11.4 Accounts

| When | Account | Used for |
|---|---|---|
| Before Day 1 | **GitHub** (turn on 2FA) | Repo, Actions, GHCR, Projects |
| Before Day 1 | **Groq** and/or **Google AI Studio** | Free LLM API key |
| Day 3 | **FWC developer portal** (developer.fwc.gov.au) | Award pay rates API key |
| Week 3 | **Langfuse** cloud (free) | Traces and evals |
| Week 4 | **Neon**, **Render**, **Vercel** (sign in with GitHub) | Database, backend, frontend |
| Week 4 | **UptimeRobot** (free) | Uptime monitoring |

Keep every key in a password manager and in `.env` files only, never in code, chat or screenshots.

### 11.5 Final smoke test
In one terminal: `git --version && gh auth status && uv --version && docker run --rm hello-world && node -v && ollama list && claude --version`. If every command answers without an error, your system is ready for Day 1.

---

## 12. How we'll work

Each session: I explain the concept, give you the code for that step with comments, you run it in VS Code and paste back errors or results, then you open a PR, watch CI go green and merge. I can also review or open pull requests on your GitHub repo once you connect it here, but nothing gets created until you say so.
