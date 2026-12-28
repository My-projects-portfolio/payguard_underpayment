# PayGuard Local Rebuild: Solution and 4-Week Plan

_Version 3, updated 23 Dec 2026 (added MAESTRO security review, Week 4). Based on `payguard-architecture-updated-v02.pptx` (and v1). Repo: [My-projects-portfolio/payguard_underpayment](https://github.com/My-projects-portfolio/payguard_underpayment). We build it together one step at a time, and you confirm each step before we move to the next._

**Progress:** Week 1, Step 1 (first commit and push) ✅ done · Step 2 (dev tools) in progress.

---

## 1. Your prompt, rewritten

> **Role:** Act as a senior AI/ML engineer and mentor.
>
> **Context:** I want to rebuild PayGuard from scratch as a personal learning project. PayGuard checks Australian payroll for underpayment under modern awards and enterprise agreements, and explains every finding with calculations and citations. Its architecture is in the two decks I shared (ten agents, hub-and-spoke, a shared evidence blackboard, deterministic pay engines, pseudonymisation, human review). I do **not** have AWS access, so every AWS service must be replaced with a local, open-source or free option.
>
> **Constraints:** Python, built in VS Code on my Windows laptop (PowerShell). Finish in **4 weeks**. The end result must be a working **multi-agent system**, but only parts that genuinely need reasoning should be LLM agents; everything else should be plain functions or tools.
>
> **Product requirements:** (a) A **data layer** for the platform: users and profiles, requests (checks), documents, conversation history and an audit log. (b) A **knowledge base** of award documents and payroll rules, with source and version metadata. (c) A **RAG chat assistant** that answers user questions from that knowledge base **with citations**. (d) The underpayment check itself, explained with calculations, citations and assumptions, with human review when confidence is low.
>
> **Goals:** (1) Learn every concept by implementing it, so I grow as an AI/ML engineer. (2) Become confident with **DevOps and CI/CD** by running this project the way a professional team would: Git branching and pull requests, automated tests and quality gates in GitHub Actions, Docker, secrets and environments, automated deployment, and monitoring. (3) Publish the agents, tools and skills in a clean public GitHub repo. (4) Build a professional AI web UI and a complete backend. (5) Deploy on a free or cheap platform with a public link, through a pipeline rather than by hand.
>
> **How to work with me:** Explain the whole idea of each week first, then go step by step. Explain the why and the professional practice behind every step, give PowerShell commands, and wait for my confirmation before the next step.

---

## 2. The solution at a glance

A user signs in, uploads payslips, timesheets and a contract (or picks a synthetic sample), and PayGuard:

1. **Records** the request, its documents and every action in the database (Layer 1), including an audit log.
2. **Reads** the documents into typed records (employee, shifts, pay lines).
3. **Pseudonymises** names, TFNs and addresses before any LLM sees them.
4. **Finds the rules**: which award, classification and clauses applied on each date, using the **knowledge base** (RAG over award text) plus official FWC pay rates.
5. **Recalculates** what should have been paid with a deterministic pay engine, and reconciles it against what was paid.
6. **Scores anomalies** across the pay history with an ML model.
7. **Verifies** every number and citation; if confidence is low, sends it to a **human reviewer**.
8. **Explains** the result in plain English with the calculation, citations and assumptions.
9. Offers a **Contract Assistant chat** that answers questions from the knowledge base with citations, and remembers the conversation.

All agents share one **evidence blackboard** (typed facts, assumptions, missing items, interpretations, hypotheses), as in the deck. Tracing records every step so we can **evaluate** the system.

```
Browser (Next.js UI)
   │  REST + streaming (SSE)
FastAPI backend
   ├─ Layer 1 data: users/profiles · requests · documents · conversations · audit log
   ├─ Knowledge base: award documents → chunks → embeddings (Postgres + pgvector)
   │
   ├─ LangGraph workflow (Orchestrator)
   │    ├─ Intake ─ Document reading ─ Pseudonymiser
   │    ├─ Employment Rules agent ──► MCP tools: FWC rates, award search (RAG)
   │    ├─ Pay engine (pure Python) ─ Anomaly model (scikit-learn)
   │    ├─ Critic & Verifier agent ──► evidence checker
   │    ├─ Human review (pause/resume)
   │    └─ Explanation writer
   └─ Contract Assistant agent (chat) ──► knowledge base RAG + case evidence + conversation memory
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
| 8 | Contract Assistant | **Real agent** (chat with conversation memory, knowledge-base RAG and case evidence tools; every answer cites its sources) | Conversational, open-ended. |
| 9 | Evaluation | **Offline harness**, not a runtime agent (golden cases, metrics, LLM-as-judge script, CI gate) | The deck already says it never changes a live result. |

**Result:** 4 real agents (Orchestrator, Employment Rules, Critic & Verifier, Contract Assistant), 3 LLM functions, and deterministic/ML tools for the rest. That is still a genuine multi-agent system, and a stronger portfolio story than "ten agents" because you can justify every choice.

---

## 4. Replacing AWS with local and free options

| AWS in the deck | Our replacement | Concept you learn |
|---|---|---|
| Amazon Bedrock (Haiku/Sonnet/Opus) | **LiteLLM** gateway → **Ollama** (e.g. Qwen or Llama 8B) on the laptop; **Groq** or **Gemini** free API when deployed | Model routing, small vs large models, cost per token |
| AgentCore Runtime | **LangGraph** running inside FastAPI | Agent runtimes, state, checkpoints |
| AgentCore Gateway + Cedar policy | **MCP servers** (official Python MCP SDK / FastMCP) + a per-agent tool allow-list check in Python | Model Context Protocol, least-privilege tools |
| AgentCore Memory | LangGraph checkpointer (Postgres) + blackboard table + Layer 1 conversation tables | Short-term vs long-term memory |
| AgentCore Observability / X-Ray / CloudWatch | **Langfuse** (free cloud tier) or **Arize Phoenix** (local) + Python logging | Tracing, token and cost metrics |
| CloudTrail | Layer 1 **audit log** table, written by every API call and agent step | Auditability |
| AgentCore Evaluations | pytest + golden cases + LLM-as-judge script, run in GitHub Actions | Evals, regression gates |
| Textract OCR | **pdfplumber / PyMuPDF** for digital PDFs, **Docling** or **Tesseract** for scans | Document AI |
| Pseudonymisation + identity vault | **Microsoft Presidio** + custom AU recognisers (TFN, ABN) + vault table | PII handling, privacy by design |
| SageMaker GNN | **scikit-learn Isolation Forest** baseline, **NetworkX** knowledge graph; PyTorch Geometric GNN as stretch goal | Unsupervised anomaly detection, graph features |
| Aurora PostgreSQL + pgvector | **SQLite** in Week 1, then **Postgres + pgvector** in Docker from Week 2; **Neon** free tier online | ORMs, migrations, vector search |
| S3 | Local `storage/` folder locally; small files in Postgres online | Storage abstraction |
| DynamoDB budgets | Postgres table | Token budgets |
| Step Functions | The LangGraph graph itself | Workflow orchestration |
| Cognito | Email + password with hashed passwords and JWT in FastAPI, on the Layer 1 users table (social login out of scope) | Auth basics |
| API Gateway / CloudFront / WAF | FastAPI + Vercel CDN + rate limiting | API design |
| Bedrock Prompt Management | `prompts/*.yaml` versioned in Git, one active version per agent | Prompt versioning |
| Payroll MCP (Xero) | **Mock payroll MCP** serving synthetic data | Integration via MCP |
| FWC Modern Awards Pay Database | The **real FWC MAPD API** (free key from developer.fwc.gov.au) wrapped as an MCP server, with a cached snapshot | Working with real APIs |

**Scope to keep 4 weeks realistic:** one award (General Retail Industry Award, MA000004), adult employees, levels 1–3, full-time/part-time/casual, ordinary hours, casual loading, weekend and public holiday penalties, daily overtime. Data is synthetic, with underpayments we inject deliberately so we know the right answers.

---

## 5. Tech stack

- **Python 3.12**, **uv** (packages and virtual env), **VS Code** on Windows with PowerShell
- **Pydantic v2** for every data contract; **Decimal** for money
- **SQLAlchemy 2** + **Alembic** (SQLite in Week 1, **Postgres 16 + pgvector** from Week 2); **FastAPI** for the API
- **LangGraph** for agents and orchestration; **LiteLLM** for the model gateway; **MCP Python SDK** for tool servers
- **sentence-transformers** (e.g. bge-small) for embeddings
- **Presidio**, **pdfplumber / Docling**, **scikit-learn**, **NetworkX**, **pandas**, **httpx**
- **Langfuse** or **Phoenix** for traces; **pytest**, **Ruff**, **mypy**, **pre-commit**, **GitHub Actions**
- **Frontend:** Next.js + TypeScript + Tailwind + shadcn/ui (professional look, streaming agent timeline, clickable citations). I'll write most of the UI code with you since the focus is AI/ML. **Chainlit** or **Streamlit** is the pure-Python fallback.

---

## 6. GitHub repo structure (public)

```
payguard_underpayment/
├─ README.md  CLAUDE.md   # pitch, demo link, diagram, how to run; guidance for AI assistants
├─ docker-compose.yml     # postgres+pgvector, backend, (optional) phoenix
├─ pyproject.toml  uv.lock  .env.example  .pre-commit-config.yaml
├─ alembic/               # database migrations
├─ src/payguard/
│  ├─ api/                # FastAPI routes: auth, requests, documents, review, chat, kb, stream
│  ├─ core/               # config, logging, LLM gateway, budgets, tool policy
│  ├─ domain/             # Pydantic models: Employee, Shift, Payslip, AwardRate, Finding, Evidence
│  ├─ db/                 # SQLAlchemy models (Layer 1 + knowledge base), session, repositories
│  ├─ kb/                 # knowledge base: register, parse, chunk, embed, search, cite
│  ├─ graph/              # LangGraph workflow + blackboard state (the Orchestrator)
│  ├─ agents/             # real agents, one folder each
│  │  ├─ employment_rules/   agent.py  prompt.yaml  README.md
│  │  ├─ critic_verifier/
│  │  └─ contract_assistant/
│  ├─ llm_functions/      # intake_classifier, document_extractor, explanation_writer
│  └─ tools/              # deterministic and ML tools
│     ├─ fwc_rates/       # FWC MAPD API client + cache
│     ├─ pay_engine/      # time, entitlement, reconcile
│     ├─ anomaly/         # features, model, knowledge graph
│     ├─ pseudonymise/
│     └─ evidence_checker/
├─ mcp_servers/           # fwc_rates/, award_documents/, payroll_mock/
├─ skills/                # reusable, publishable skills (SKILL.md + scripts)
│  ├─ award-rate-lookup/  ├─ payslip-reading/  └─ underpayment-explainer/
├─ data/
│  ├─ kb/                 # award PDFs + manifest.yaml (source URL, version, effective date)
│  ├─ fwc_cache/          # cached pay rates
│  └─ synthetic/          # generator + generated cases with known answers
├─ evals/                 # golden cases, retrieval and citation metrics, llm-judge, injection tests
├─ frontend/              # Next.js app
├─ tests/                 # unit + golden pay calculations (to the cent)
├─ docs/                  # plan, architecture.md, data-model.md, ADRs
└─ .github/               # workflows/ci.yml, deploy.yml; PR template; CODEOWNERS; dependabot.yml
```

Each agent, tool and skill gets its own README so the repo doubles as a portfolio.

---

## 7. Data model

**Teaching point.** Two kinds of models live side by side. **Pydantic models** (`domain/`) describe data moving through the code and validate it. **SQLAlchemy models** (`db/`) describe how data is stored. Keeping them separate means the agents never depend on database details.

### Layer 1: platform data (built in Week 1, Step 5)

| Table | Key columns | Purpose |
|---|---|---|
| `users` | id, email (unique), password_hash, role (user / reviewer / admin), created_at | Sign-in and permissions |
| `profiles` | user_id, display_name, employer_type, default_award_code, consent_given_at | Preferences and consent |
| `requests` | id, user_id, type (check / question), status (draft → running → needs_review → done / failed), award_code, created_at, completed_at | One underpayment check or question |
| `documents` | id, request_id, user_id, kind (payslip / timesheet / contract / other), filename, sha256, storage_path, pii_status, uploaded_at | Uploaded files, with a hash to detect duplicates and tampering |
| `conversations` | id, user_id, request_id (optional), title, created_at | A chat thread with the assistant |
| `messages` | id, conversation_id, role (user / assistant / tool), content, citations (JSON), token_count, created_at | Conversation history and the citations behind each answer |
| `audit_log` | id, actor (user id or agent name), action, entity_type, entity_id, details (JSON), created_at | Append-only record of who did what, and when |

### Knowledge base (registered in Week 1, Step 6; embedded in Week 2)

| Table | Key columns | Purpose |
|---|---|---|
| `kb_documents` | id, title, award_code, source_url, version, effective_from, sha256, file_path, registered_at | One source document, so every citation points to an exact version |
| `kb_chunks` | id, kb_document_id, clause_ref (e.g. "cl. 29.2"), page, text, embedding (vector, Week 2) | Searchable pieces with clause and page for citations |

### Check results (added in Week 3)
`evidence` (the blackboard: request_id, type, content, source, confidence, agent), `findings` (period, expected, paid, gap, confidence), `reviews` (reviewer, decision, note).

---

## 8. UI and backend

**Screens:** sign in · dashboard (request history) · new check (upload or pick a sample) · **live investigation view** (each agent lights up as it runs, streamed from the backend) · **result page** (underpayment per pay period, calculation table, citations to award clauses, assumptions, confidence) · **reviewer queue** (approve/revise/reject) · **Contract Assistant chat** with clickable citations that open the clause · **knowledge base browser** (documents, versions) · admin page (prompt version and model per agent, token spend, audit log).

**Backend endpoints (first draft):** `POST /auth/register`, `POST /auth/login`, `GET /me`, `POST /requests`, `POST /requests/{id}/documents`, `POST /requests/{id}/run`, `GET /requests/{id}/stream` (SSE), `GET /requests/{id}/result`, `GET /reviews`, `POST /reviews/{id}`, `POST /conversations`, `POST /conversations/{id}/messages` (streamed answer with citations), `GET /kb/documents`, `GET /kb/chunks/{id}`, `GET /admin/agents`, `GET /admin/audit`, `GET /health`.

---

## 9. Deployment for a public link (all free tiers)

| Part | Platform | Note |
|---|---|---|
| Frontend | **Vercel** (Hobby) | Public URL, auto-deploy from GitHub |
| Backend | **Render** free web service (Docker) | Sleeps when idle, so the first request takes about a minute |
| Database | **Neon** free Postgres (pgvector supported) | Render's own free Postgres expires, so we use Neon |
| LLM | **Groq** or **Google Gemini** free API | Free hosts can't run Ollama; the LiteLLM gateway makes this a config switch |
| Tracing | **Langfuse** cloud Hobby | Optional |

Hugging Face Spaces is not the default: recent forum reports say new free accounts can no longer get free Docker CPU Spaces. Free-tier limits change often, so we re-check on deploy day.

---

## 10. The DevOps and CI/CD track

**Teaching point.** DevOps is the habit of making every change small, tested, reviewed and shipped by a machine rather than by hand. CI (continuous integration) means every push is automatically linted, tested and checked. CD (continuous delivery/deployment) means a merge to `main` automatically builds and deploys. We practise it daily, so by Week 4 it feels normal.

| Practice | What we build | Deck equivalent |
|---|---|---|
| Git workflow | Short branches (`chore/dev-tooling`, `feat/pay-engine`), a pull request per step, squash-merge, Conventional Commits, `CHANGELOG` | Branch per card, PR with card ID |
| Branch protection | `main` locked: PRs only, CI must pass, no force-push | Protected `main`, two approvals |
| Code ownership | `CODEOWNERS`, PR template, issue templates, GitHub Projects board | CODEOWNERS, Trello board |
| Local quality gates | pre-commit: file hygiene hooks, Ruff (lint + format), mypy, all pinned via `uv.lock` | Lint, type checks |
| CI pipeline | GitHub Actions: lint → type check → tests → golden pay tests → coverage, with caching | CI stages 1–2 |
| Security in CI | gitleaks (secrets), Dependabot, CodeQL, pip-audit, Trivy image scan | Stage 3 security scans |
| AI quality gates | Evals, citation checks and prompt-injection suite in CI; PR fails if accuracy drops | Stage 4 agent evals |
| Containers | Multi-stage Dockerfiles, `docker compose` for the full stack, images on GitHub Container Registry (GHCR) | Build artefacts |
| Secrets and config | `.env` locally (never committed), GitHub Actions secrets, GitHub Environments `staging` and `production` with approval on production | OIDC, Secrets Manager, environments |
| Continuous deployment | Merge to `main` → build image → deploy to staging → manual approve → production; semantic version tags | Dev → staging → prod |
| Database changes | Alembic migrations, checked in CI and run automatically on deploy | Schema management |
| Monitoring | `/health`, structured JSON logs, audit log, uptime check (UptimeRobot), Langfuse traces, token cost dashboard, rollback by redeploying the last tag | CloudWatch, X-Ray, canary rollback |
| Infrastructure as code (stretch) | `render.yaml` blueprint and `vercel.json` checked in | CDK |
| Threat modelling | One-page **MAESTRO** review (Cloud Security Alliance, 7 layers for agentic AI) on Day 18, as a gate before the public deploy | Threat model, prompt-injection and isolation tests |

---

## 11. The 4-week plan

Each step = one build goal + the AI/ML concept + the DevOps practice + one pull request merged through CI (from Step 3 on). I explain the week first, then we go step by step, and you confirm each step before the next.

### Week 1: Foundations, data layer, knowledge base and the deterministic core

**Why this order?** In PayGuard the AI never decides the money. Agents only reason and explain; the numbers come from deterministic code. Building data, ground truth and tested calculations first means every agent added later stands on facts we've already verified.

Week 1 covers Days 1–5 in 10 steps (about two a day). Weeks 2–4 are listed by day (Days 6–20), and we break each day into steps the same way when we get there.

| Step | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 1 ✅ | First commit and push of the skeleton (uv project, CLAUDE.md, docs). `.env` ignored. | Project hygiene, environments | Git identity (noreply email), `.gitignore`, Conventional Commits, remote and push |
| 2 | Dev tools: Ruff, mypy (strict), pytest + coverage, pre-commit; first smoke test; VS Code format on save. | Tests as a safety net | Branches, local quality gates, pinned tool versions |
| 3 | First CI workflow (lint, types, tests, gitleaks) and first PR; branch protection on `main`; PR template, CODEOWNERS. | — | GitHub Actions, required checks, PR review flow |
| 4 | Payroll domain models in Pydantic: Employee, Shift, Payslip, PayLine, AwardRate, Finding, Evidence (blackboard item). Tests for validation. | Typed data contracts, Decimal money | Test-first habit, coverage in CI |
| 5 | **Layer 1 database**: users, profiles, requests, documents, conversations, messages, audit_log with SQLAlchemy 2 + Alembic on SQLite; repository functions; audit helper; tests. `docs/data-model.md`. | Data modelling, relations, ORMs | Migrations as code, migration check in CI |
| 6 | **Knowledge base registration**: download the General Retail Award (MA000004), `data/kb/manifest.yaml` with source URL, version and effective date; `kb_documents` + `kb_chunks` tables; register script that hashes files. FWC MAPD API client with local cache. | Provenance (needed for citations), real API integration | Secrets: `.env`, `.env.example`, GitHub secrets; mocking HTTP in tests |
| 7 | Synthetic payroll generator with planted underpayments (wrong level, missing penalty, no casual loading, unpaid overtime) and a ground-truth file. | Test data design, ground truth | Deterministic seeds, data fixtures in Git |
| 8 | **Pay engine**: time engine (classify hours), entitlement engine (rates, loadings, penalties, overtime), reconciler (expected vs paid per line). Golden tests to the cent. | Determinism, TDD | Golden-test stage in CI, caching |
| 9 | **Pseudonymiser**: Presidio + TFN/ABN recognisers + identity vault table; round-trip tests. | Privacy by design, PII detection | Dependabot, CodeQL, pip-audit |
| 10 | Week review: README update, architecture notes, clean-up. | Reflecting on design choices | First release tag `v0.1.0` with release notes |

### Week 2: LLMs, RAG with citations, tools and the first agent
| Day | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 6 | LLM gateway with LiteLLM (Ollama locally, Groq online), structured output, token/cost logging into a budgets table. | Prompts, tokens, structured outputs | Config per environment (12-factor), mocking LLMs in CI |
| 7 | Move to **Postgres + pgvector** in Docker (same SQLAlchemy models, new Alembic migration). Document reading: PDF parsing + LLM extraction into Pydantic with validation retry. | Document AI, extraction evals | `docker compose`, Postgres service container in CI |
| 8 | **Knowledge base ingestion**: parse the registered award, chunk by clause, store clause refs and pages, embed with bge-small into `kb_chunks`. Hybrid search (vector + keyword). Retrieval eval: hit rate on 30 test questions. | Chunking, embeddings, hybrid retrieval, retrieval metrics | Ingestion as a repeatable command, eval report in CI |
| 9 | **"Ask the award" v0**: RAG answer function that must cite clause and page for every claim, refuses when the KB has no answer, and saves the Q&A to `conversations`/`messages` with citations. MCP servers: FWC rates, award documents, mock payroll. | Grounded generation, citations, MCP, least privilege | Multi-service compose, citation checks as tests |
| 10 | Employment Rules agent: hand-written agent loop first, then LangGraph; uses KB search and FWC rates tools. | ReAct agent loop | Integration vs unit tests, slow-test markers; release `v0.2.0` |

### Week 3: The multi-agent system
| Day | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 11 | Orchestrator graph with blackboard state (`evidence` table); wire Intake, Documents, Rules, Pay engine; every step writes to `audit_log` and updates `requests.status`. | State graphs, hub-and-spoke | Alembic migrations in CI, trace IDs |
| 12 | Anomaly detection: features, Isolation Forest, NetworkX graph; precision/recall on the planted cases. | Unsupervised ML, model evaluation | Versioned model artefacts; CI job reports metrics |
| 13 | Critic & Verifier agent + evidence checker (re-run numbers, confirm every citation exists in `kb_chunks`); loop back on failures. | Reflection, grounding | Structured JSON logging |
| 14 | Human-in-the-loop thresholds (pause and resume, `reviews` table) + Explanation writer; `findings` table. | HITL, checkpointing | Feature flags via config |
| 15 | **Contract Assistant agent**: upgrades "Ask the award" v0 with conversation memory from `messages`, tools for KB search and the user's own case evidence, and prompt-injection guards. | Conversational agents, memory, guardrails | Security tests as a CI stage; release `v0.3.0` |

### Week 4: Product, evaluation, pipeline and launch
| Day | Build | AI/ML concept | DevOps practice |
|---|---|---|---|
| 16 | FastAPI backend on the Layer 1 tables: auth (hashed passwords, JWT, roles), requests, uploads, run, SSE streaming, review, conversations, KB, audit, `/health`. | API design, async, streaming | Multi-stage Dockerfile, image to GHCR, Trivy scan |
| 17 | Next.js UI: dashboard, live investigation view, result page, reviewer queue, chat with clickable citations, KB browser. | AI UX, showing evidence | Frontend CI (lint, type check, build), Vercel preview per PR |
| 18 | Evaluation harness: golden cases, retrieval and citation accuracy, LLM-as-judge for answers and explanations, injection suite, tracing. **MAESTRO security review** (`docs/security/maestro-review.md`, see section 11.1): one page, 7 layers, threats → existing controls → gaps fixed or accepted before going public. | Evals as engineering discipline; agentic AI threat modelling | Evals as a required CI gate; Langfuse in staging; **go/no-go: no open high-risk MAESTRO item before Day 19** |
| 19 | Deploy: Neon + Render + Vercel with Groq; ingest the KB in production; public link. | Serving models cheaply | CD: merge → staging → approval → production; migrations on deploy; smoke test; rollback drill |
| 20 | Polish: README, diagram, ADRs, demo GIF, publish skills, portfolio write-up. | Communicating your work | Uptime monitor, status badges, `v1.0.0` release |

**Buffer rule:** if a step slips, we cut stretch goals first (GNN, admin page, second award, IaC blueprint), never tests, evals, citations or the pipeline.

### 11.1 MAESTRO security review (Week 4, Day 18)

**What it is.** MAESTRO is the Cloud Security Alliance's threat-modelling framework for agentic AI ([CSA article](https://cloudsecurityalliance.org/articles/agentic-ai-threat-modeling-framework-maestro)). It looks at an agent system in **7 layers** and asks, for each one, "what could go wrong here, and what stops it?" It is a **review checklist**, not a replacement for our own 7 build layers (data → tools → LLM functions → agents → orchestrator → API → frontend).

**Why before Day 19.** Once PayGuard has a public link, anyone can send it documents and prompts. The review is the last gate: no open high-risk item may remain when we deploy.

**Deliverable.** `docs/security/maestro-review.md`: one page, a table with one row per layer.

| MAESTRO layer | In PayGuard | Example threats | Controls we already build (point to them) |
|---|---|---|---|
| 1. Foundation models | LLMs via LiteLLM (Ollama locally, Groq/Gemini online) | prompt injection, jailbreak, hallucinated rates | money never from an LLM (pay engine, Step 8); injection guards + test suite (Day 15, Day 18); structured outputs validated by Pydantic (Step 4) |
| 2. Data operations | knowledge base, uploads, synthetic data, Layer 1 database | poisoned or tampered documents, PII leakage | KB provenance: source URL, version, **sha256** (Step 6); document hashes (Step 5); pseudonymisation before any LLM (Step 9); `.env` secrets never committed |
| 3. Agent frameworks | LangGraph orchestrator, 4 agents, MCP tools | tool misuse, runaway loops, agent goal hijack | per-agent tool allow-list (Day 9); loop limits and budgets (Days 6, 11); Critic & Verifier (Day 13); citation required for interpretations (Step 4) |
| 4. Deployment and infrastructure | Render, Vercel, Neon, GitHub Actions | leaked keys, vulnerable dependencies or images | gitleaks, Dependabot, CodeQL, pip-audit, Trivy (Steps 3, 9, Day 16); environments with approval on production (Day 19) |
| 5. Evaluation and observability | Langfuse/Phoenix traces, eval harness, audit log | silent quality drift, unlogged actions | evals as a CI gate (Day 18); `audit_log` for every agent step (Step 5, Day 11); structured logs and trace IDs (Day 13) |
| 6. Security and compliance (cross-cutting) | auth, roles, privacy | account takeover, unauthorised access to another user's case | hashed passwords + JWT + roles (Day 16); UUIDs instead of guessable IDs (Step 5); rate limiting; human review for low confidence (Day 14) |
| 7. Agent ecosystem | users, reviewers, external FWC API, MCP servers | spoofed tool server, abuse via the public link, over-trust in results | MCP servers run inside our stack; FWC data cached with source; confidence + citations shown in the UI; reviewer queue |

**How to run the review (about 2 hours):**
1. For each layer, list 2–3 realistic threats for **our** system (not generic ones).
2. Next to each threat, link the control that already exists (file, test or CI job).
3. Mark each threat **covered**, **gap: fix now** or **gap: accept** (with the reason).
4. Fix every *fix now* item before Day 19, and record accepted risks as an ADR.
5. Add a line to the README: "Security: threat-modelled with MAESTRO, see `docs/security/maestro-review.md`".

**Why it's good for your portfolio:** it shows you can secure an agentic system, not just build one. That's a skill employers specifically look for in AI engineers.

---

## 12. Prepare your system (Windows + PowerShell)

You're on Windows using PowerShell in VS Code, so this section is Windows-first. Run checks in a **new** terminal after installing.

### 12.1 Tools

The quickest way is **winget** (built into Windows 10/11). Run PowerShell, then:

| Tool | Why | Install | Check |
|---|---|---|---|
| VS Code | Editor | `winget install Microsoft.VisualStudioCode` | `code --version` |
| Git | Version control | `winget install Git.Git` | `git --version` |
| GitHub CLI | PRs and Actions from the terminal | `winget install GitHub.cli` | `gh --version`, then `gh auth login` |
| uv | Python + packages | `winget install astral-sh.uv` | `uv --version` |
| Python 3.12 | Language (via uv) | `uv python install 3.12` | `uv run --python 3.12 python --version` |
| Docker Desktop | Containers (needed from Week 2) | `winget install Docker.DockerDesktop` (it sets up WSL2 for you) | `docker run --rm hello-world` |
| Node.js LTS | Next.js frontend (Week 4) | `winget install OpenJS.NodeJS.LTS` | `node -v`, `npm -v` |
| Ollama | Local LLMs (Week 2) | `winget install Ollama.Ollama` | `ollama run llama3.2 "hi"` |
| Claude Code | AI pair programmer in terminal and VS Code | per Anthropic's install docs | `claude --version` |

If a command isn't found right after installing, close and reopen the terminal so the new PATH is loaded.

**Mac users:** install Homebrew, then `brew install git gh uv node ollama` and `brew install --cask visual-studio-code docker`.

Hardware: 16 GB RAM or more to run Ollama models locally; with 8 GB we use the Groq/Gemini free API instead. About 20 GB free disk.

### 12.2 Git first-time setup
```powershell
git config --global user.name "Your Name"
git config --global user.email "YOUR_GITHUB_NOREPLY_EMAIL"
git config --global init.defaultBranch main
git config --global core.autocrlf true
```
`core.autocrlf true` stops Windows line endings from showing every file as changed.

### 12.3 VS Code extensions
Python · Pylance · Ruff · Jupyter · Container Tools (Docker) · GitHub Actions · GitHub Pull Requests · GitLens · YAML · Even Better TOML · SQLite Viewer · ESLint · Prettier · Tailwind CSS IntelliSense · Claude Code.

### 12.4 Accounts

| When | Account | Used for |
|---|---|---|
| Before Week 1 | **GitHub** (turn on 2FA) | Repo, Actions, GHCR, Projects |
| Week 1, Step 6 | **FWC developer portal** (developer.fwc.gov.au) | Award pay rates API key |
| Week 2 | **Groq** and/or **Google AI Studio** | Free LLM API key |
| Week 3 | **Langfuse** cloud (free) | Traces and evals |
| Week 4 | **Neon**, **Render**, **Vercel** (sign in with GitHub) | Database, backend, frontend |
| Week 4 | **UptimeRobot** (free) | Uptime monitoring |

Keep every key in a password manager and in `.env` only, never in code, chat or screenshots.

### 12.5 Smoke test (PowerShell)
```powershell
git --version
gh auth status
uv --version
docker run --rm hello-world
node -v
ollama list
claude --version
```
If every command answers without an error, you're ready. Docker, Node and Ollama can wait until the week that needs them.

---

## 13. How we work

For each week: I explain the whole idea first. For each step: I explain the concept and the professional practice, give you the code and PowerShell commands, you run them in VS Code and paste back the output or errors, and you confirm before we move on. From Step 3 onwards each step ends with a pull request that passes CI before you merge it. I can also review or open pull requests on your GitHub repo once it's connected to this project, but nothing gets created until you say so.
