# How PayGuard works: the big picture

_A mentor's walkthrough of the whole multi-agent system before we build more of it. Keep it in the repo as `docs/system-explained.md` and come back to it whenever a step feels disconnected._

---

## 1. The product in one story

**Mia** is a casual retail worker. She suspects she's been underpaid for Sunday shifts.

1. She signs in to the PayGuard web app and uploads 4 payslips and her roster.
2. A live screen shows each part of the system working: *reading documents… finding award rules… recalculating pay… checking…*
3. The result page says: **"You were underpaid $186.40 over 4 weeks"**, with a table per shift, the award clause behind every rate (*General Retail Industry Award, cl. 29.4*), the assumptions made and a confidence score.
4. Because the amount is high, a **human reviewer** confirmed the result before Mia saw it.
5. She asks the chat assistant *"Do I get paid extra for public holidays?"* and gets an answer with clickable citations to the award.

Everything we build serves this story.

---

## 2. The system in layers

Think of PayGuard as a building. We build from the foundation up, because each floor stands on the one below.

```
┌──────────────────────────────────────────────────────────────────┐
│ 7. FRONTEND (Next.js)          what Mia sees in her browser       │  Week 4
├──────────────────────────────────────────────────────────────────┤
│ 6. BACKEND API (FastAPI)       the door into the system           │  Week 4
├──────────────────────────────────────────────────────────────────┤
│ 5. ORCHESTRATOR (LangGraph)    runs the agents in the right order  │  Week 3
├──────────────────────────────────────────────────────────────────┤
│ 4. AGENTS                      LLMs that reason and choose tools   │  Weeks 2–3
├──────────────────────────────────────────────────────────────────┤
│ 3. LLM FUNCTIONS               single LLM calls: read, classify,   │  Week 2
│                                write explanations                  │
├──────────────────────────────────────────────────────────────────┤
│ 2. TOOLS (plain Python)        pay engine, FWC rates, award search,│  Weeks 1–2
│                                pseudonymiser, anomaly model         │
├──────────────────────────────────────────────────────────────────┤
│ 1. DATA                        domain models, database,            │  Week 1
│                                knowledge base, synthetic datasets  │
└──────────────────────────────────────────────────────────────────┘
         CI/CD + tests + evals run underneath all of it (from Step 3)
```

**Why bottom-up?** An agent is only as good as its tools, and a tool is only as good as its data. If the pay engine is wrong, the smartest agent will confidently explain a wrong number. So we make the deterministic foundation correct and tested first (Week 1), then add intelligence on top (Weeks 2–3), then the product shell (Week 4).

**Where Step 4 fits:** the domain models are the "nouns" of layer 1. Every layer above passes Payslips, Shifts, Evidence and Findings around, so they come first.

---

## 3. Agent, LLM function or tool?

| | Tool | LLM function | Agent |
|---|---|---|---|
| What it is | Plain Python | One LLM call with a fixed prompt and a structured output | An LLM in a **loop**: think → pick a tool → read the result → repeat → stop |
| Decides its own steps? | No | No | **Yes** |
| Same input, same output? | Always | Mostly | Not guaranteed |
| Example | `calculate_pay(shifts, rates)` | "Extract this payslip into JSON" | "Work out which award clauses apply to this employee" |
| Cost and speed | Free, instant | One call | Several calls |

**Rule:** use the simplest one that works. Money is **never** calculated by an LLM.

---

## 4. The cast: every component and its job

| # | Component | Kind | Input → Output | Tools it may use | Built |
|---|---|---|---|---|---|
| 1 | **Intake** | Tool + LLM function | Request + files → type of request, checks passed | file checks | Week 3, Day 11 |
| 2 | **Document reader** | Tool + LLM function | PDF payslip → `Payslip` object (validated by Step 4 models) | PDF parser | Week 2, Day 7 |
| 3 | **Pseudonymiser** | Tool | Real names, TFNs → `E001`, `[TFN]` | Presidio | Week 1, Step 9 |
| 4 | **Employment Rules agent** | **Agent** | Employee + dates → which award, level and clauses apply, as cited Evidence | award search (RAG), FWC rates, classification lookup | Week 2, Day 10 |
| 5 | **Pay engine** | Tool | Shifts + rates + rules → expected pay per line, gaps | none (pure maths) | Week 1, Step 8 |
| 6 | **Anomaly detector** | ML tool | Pay history → anomaly scores ("this pattern looks unusual") | scikit-learn model | Week 3, Day 12 |
| 7 | **Critic & Verifier agent** | **Agent** | All evidence + findings → "approved" or "problems found, go back" | re-run pay engine, check citations exist | Week 3, Day 13 |
| 8 | **Human review** | Person | Low-confidence or large findings → confirm / revise / reject | reviewer screen | Week 3, Day 14 |
| 9 | **Explanation writer** | LLM function | Verified findings → plain-English report with citations | none | Week 3, Day 14 |
| 10 | **Contract Assistant agent** | **Agent** | User question + chat history → cited answer | award search (RAG), the user's case evidence | Week 2 Day 9 (v0), Week 3 Day 15 |
| 11 | **Orchestrator** | Graph (+ small LLM router) | Runs 1→9 in order, loops back when the critic objects, pauses for humans | all of the above | Week 3, Day 11 |
| 12 | **Evaluation harness** | Offline tests | Golden cases → accuracy, citation and safety scores | runs the whole system | Week 4, Day 18 |

So there are **4 real agents** (Employment Rules, Critic & Verifier, Contract Assistant, plus the Orchestrator's router), and everything else is functions and tools. That's still a genuine multi-agent system, and every choice can be justified.

---

## 5. How the agents communicate

### 5.1 The blackboard: a shared board, not phone calls
Agents **don't** call each other directly. They all read from and write to one shared **blackboard**: a list of `Evidence` items (the model you're building in Step 4), stored in the database.

```
                 ┌──────────────── BLACKBOARD (request R-102) ────────────────┐
                 │ FACT        "Shift 3 was on Sunday 7 Dec, 8.0 h"   doc_reader │
Agents write ──► │ FACT        "Paid $25.65/h for shift 3"            doc_reader │ ◄── Agents read
                 │ INTERPRET.  "Sunday rate is 150% for casuals"      rules  📎cl.29.4│
                 │ FACT        "Expected $38.48/h, paid $25.65/h"     pay_engine│
                 │ ASSUMPTION  "Employee is Level 1 (not stated)"     rules     │
                 │ MISSING     "No roster for week 3"                 intake    │
                 └────────────────────────────────────────────────────────────┘
```
_(The numbers above are illustrative, not real award rates.)_

**Why a blackboard?**
- **Traceability:** every claim in the final report links back to who said it and on what source.
- **Loose coupling:** you can replace or add an agent without changing the others.
- **Verification:** the Critic reads the whole board and challenges anything weak.

### 5.2 The orchestrator: a flowchart that runs itself (LangGraph)
LangGraph lets us draw the workflow as a **graph**: nodes are steps, edges are "what happens next", and some edges are **conditional**.

```
 START
   │
   ▼
 Intake ──(bad files)──► END with message
   │
   ▼
 Document reader ─► Pseudonymiser
   │
   ▼
 Employment Rules agent ◄─────────────┐
   │                                   │
   ▼                                   │
 Pay engine ─► Anomaly detector        │ (critic says "rules unclear,
   │                                   │  try again", max 2 times)
   ▼                                   │
 Critic & Verifier agent ──(problems)──┘
   │ (ok)
   ▼
 confidence < 0.70  OR  amount > limit ?
   ├── yes ─► ⏸ PAUSE for human reviewer ─► resumes when reviewed
   └── no ──────────────┐
                        ▼
                 Explanation writer
                        │
                        ▼
                       END ─► result saved, user notified
```
LangGraph passes a **state** object from node to node: the request ID, the documents, the blackboard and the findings. Each node reads the state, does its job, adds to it and hands it on. LangGraph can also **save** the state (checkpointing), so a run can pause for a human for hours and resume exactly where it stopped.

### 5.3 How an agent talks to its tools
Inside one agent, the LLM never touches the database or does maths itself. It **asks** for a tool, our code runs it, and the result goes back to the LLM:

```
LLM:   "I need the casual Level 1 rate on 7 Dec 2026."   → tool call: get_award_rate(MA000004, 1, casual, 2026-12-07)
Code:  runs the FWC rates tool                           → returns AwardRate(hourly_rate=…, source="FWC MAPD API")
LLM:   "Now I need the Sunday penalty clause."           → tool call: search_award("Sunday penalty casual")
Code:  searches the knowledge base                       → returns clause 29.4 text + page
LLM:   "Done."                                           → writes INTERPRETATION evidence with a citation
```
This is the **ReAct loop** (reason + act). In Week 2 you'll write it by hand first (about 40 lines of Python) so you really understand it, and then switch to LangGraph's version. Tools are exposed through **MCP servers**, a standard protocol, so the same tools could be used by any agent or by Claude itself.

### 5.4 The Contract Assistant: a different conversation
The chat assistant isn't part of the check pipeline. It runs on its own whenever Mia asks a question:
```
question + chat history (from the messages table)
   → search the knowledge base for relevant award clauses
   → optionally read Mia's case evidence
   → answer ONLY from what was retrieved, with citations
   → if nothing relevant was found: "I can't find that in the award"
   → save question, answer and citations to the messages table
```
That's **RAG** (retrieval-augmented generation). The LLM answers from documents we give it, not from memory.

---

## 6. When and how the datasets are created

We have no real payroll data, and shouldn't use any. So we create data whose **correct answers we know**. That's what lets us measure accuracy.

| Dataset | What it is | How we get it | When |
|---|---|---|---|
| **Award documents** | General Retail Industry Award (MA000004) text | Download from the Fair Work Commission; register with source URL, version and date | Step 6 |
| **Award pay rates** | Official hourly rates by level and employment type | FWC Modern Awards Pay Database API (free key), cached locally | Step 6 |
| **Synthetic payroll** | 20–50 fake employees with shifts and payslips | A Python generator. Most are paid correctly, and we deliberately plant errors: wrong level, missing Sunday penalty, no casual loading, unpaid overtime | Step 7 |
| **Ground truth** | For every planted error: which shift, how much, why | Written by the generator alongside the data | Step 7 |
| **Golden pay cases** | 10–20 hand-checked calculations, exact to the cent | You work them out by hand from the award (a great learning exercise), then they become tests | Step 8 |
| **Synthetic payslip PDFs** | The synthetic payslips rendered as PDFs | Generated from the synthetic data, so we can test the document reader | Week 2, Day 7 |
| **RAG question set** | ~30 questions with the clause that answers each | Written by hand from the award | Week 2, Day 8 |
| **Anomaly training data** | Features computed from the synthetic pay history | Derived from the Step 7 data | Week 3, Day 12 |
| **Evaluation suite** | Full end-to-end cases + prompt-injection attacks | Built from all of the above | Week 4, Day 18 |

---

## 7. Backend and frontend: when and how they connect

### 7.1 When
Week 4: the **backend API on Day 16** and the **frontend on Day 17**. They come last because they're the "shell" around the engine. Building screens before the engine works means rebuilding them every time the engine changes. (We do decide the screens and data now, which is why Layer 1 already has tables for users, requests, documents and conversations.)

### 7.2 How they connect
```
 BROWSER (Next.js, on Vercel)                     SERVER (FastAPI, on Render)
 ─────────────────────────────                    ───────────────────────────
 Sign-in page      ── POST /auth/login ─────────►  check password → return a token (JWT)
 Upload page       ── POST /requests (+ files) ──►  save to database → return request id
                   ── POST /requests/{id}/run ──►  start the LangGraph workflow
 Live progress     ◄═ GET /requests/{id}/stream ═  Server-Sent Events: "rules agent started"…
 Result page       ── GET /requests/{id}/result ►  findings + citations as JSON
 Chat panel        ── POST /conversations/{id}/messages ─► Contract Assistant
                   ◄═ answer streamed word by word ═
 Reviewer queue    ── GET /reviews, POST /reviews/{id} ─► resume the paused workflow
```
- **REST + JSON:** the browser sends HTTP requests; the server answers with JSON. FastAPI builds the JSON from the **same Pydantic models** you're writing in Step 4, and it auto-generates API documentation (`/docs`).
- **JWT token:** after login, the browser sends the token with every request, so the server knows who's asking.
- **SSE (Server-Sent Events):** a one-way live stream from server to browser. It's how the progress screen and the word-by-word chat answers work.
- **CORS:** a server setting that allows the Vercel website to call the Render API (they're on different domains).
- **Typed client:** the frontend generates TypeScript types from FastAPI's OpenAPI schema, so both sides agree on the data shape.

### 7.3 Deployment (Week 4, Day 19)
```
GitHub (merge to main) ─► CI ─► build Docker image ─► Render (backend) ─► Neon (Postgres)
                               └─────────────────────► Vercel (frontend) ─► public link
LLM calls ─► Groq / Gemini free API (the laptop uses Ollama locally)
```

---

## 8. What you can demo at the end of each week

| End of | You can show… |
|---|---|
| **Week 1** | `uv run pytest`: the pay engine finds every planted underpayment to the cent, from the command line. A database with Layer 1 tables. The award registered in the knowledge base. Personal data hidden. |
| **Week 2** | Ask the award a question in the terminal and get a cited answer. Extract a payslip PDF into a validated object. The Employment Rules agent working out the clauses for an employee. |
| **Week 3** | `run_check(request)`: the full multi-agent pipeline end to end in the terminal, including the critic looping back and the pause for human review. The chat assistant with memory. |
| **Week 4** | The web app at a public link: sign in, upload, watch the agents work live, read the explained result, chat with the assistant. CI/CD deploying on every merge. |

---

## 9. How every step will be taught from now on

Each step will start with the same short briefing **before any code**:

1. **Where we are:** which layer and which part of Mia's story it serves.
2. **Why it's needed:** what would break without it.
3. **What we'll build:** the files and what each one does.
4. **How it connects:** what uses it later, and when.
5. **Concepts you'll learn.**

Then the code, a check, and the step guide for `docs/steps/`.

---

## 10. Where you are right now

**Week 1, Step 4 (layer 1, data):** defining the nouns. You've written `base.py`, `enums.py`, `payroll.py` and `types.py`. Next come `award.py`, `evidence.py` (the blackboard item from section 5.1) and `__init__.py`, then the tests.

**Then:**
- Step 5 creates the database tables (users, requests, documents, conversations, audit log) that the API will use in Week 4.
- Step 6 brings in the award documents and official rates.
- Step 7 creates the synthetic dataset.
- Step 8 builds the pay engine that the agents will rely on.
