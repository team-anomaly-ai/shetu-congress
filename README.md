<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/shetu-logo-dark.svg">
    <img src="apps/web/public/shetu-logo.svg" alt="Shetu logo: a crimson arch bridge" width="160">
  </picture>
</p>

<h1 align="center">Shetu (সেতু)</h1>

<p align="center">
  <b>Map the job. Hold the role. Guard the return.</b><br>
  Shetu keeps a job safe while its owner is on leave.
</p>

<p align="center">
  <a href="https://github.com/team-anomaly-ai/shetu-congress/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/team-anomaly-ai/shetu-congress/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white">
  <img alt="Next.js 16" src="https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white">
  <img alt="Data: synthetic" src="https://img.shields.io/badge/data-synthetic-D99A1E">
</p>

<p align="center">
  Team_Anomaly · United International University and Johannes Kepler University Linz · International AI Builders Congress 2026 (Idea to Unicorn)<br>
  Domain: InfraSphere · Challenge: Human+AI
</p>

<p align="center">
  <a href="https://shetu-congress.vercel.app"><b>Live app</b></a> ·
  <a href="https://youtu.be/Ci3E9ws1YRg">Video (3 min)</a> ·
  <a href="https://shetu-api.onrender.com">API status</a> ·
  <a href="https://shetu-api.onrender.com/docs">API reference</a> ·
  <a href="#using-the-demo">Demo guide</a>
</p>

---

## Table of contents

- [Live demo](#live-demo)
- [Overview](#overview)
- [The problem](#the-problem)
- [How Shetu works](#how-shetu-works)
- [Screenshots](#screenshots)
- [Features](#features)
- [The rules engine](#the-rules-engine)
- [How the AI is used](#how-the-ai-is-used)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Choosing an AI provider](#choosing-an-ai-provider)
- [Using the demo](#using-the-demo)
- [Project structure](#project-structure)
- [API reference](#api-reference)
- [Data model](#data-model)
- [Testing and quality](#testing-and-quality)
- [Deployment](#deployment)
- [Privacy, safety and ethics](#privacy-safety-and-ethics)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Team](#team)
- [AI and data disclosure](#ai-and-data-disclosure)
- [License](#license)

---

## Live demo

| | Link | Notes |
|---|---|---|
| **App** | https://shetu-congress.vercel.app | Pick a demo account on the sign-in page. Start with **Rafiq Ahmed** (manager) or **Nusrat Jahan** (employee) |
| **API status** | https://shetu-api.onrender.com | Branded status page: live database and AI checks, version, uptime |
| **API reference** | https://shetu-api.onrender.com/docs | Interactive API reference (Scalar) generated from the OpenAPI spec |
| **Health** | https://shetu-api.onrender.com/healthz | A page in the browser, JSON for monitors (same URL, content negotiation) |

The API runs on a free instance that sleeps after about 15 minutes without traffic. If the app looks empty at first, open the API status link, wait for it to load (up to a minute), then refresh the app. All data in the demo is synthetic.

---

## Overview

Every long leave creates two worries. The employee worries that their job will not be theirs when they come back. Their manager worries that the work will not get done while they are away. Today the usual answer is a handover document and hope.

**Shetu** turns a planned leave into one shared, checked plan that runs from the first day of planning to the day the leave closes:

1. **Before leave**, an AI interview in Bangla, English or Banglish finds the work nobody wrote down and builds a **Role Map**: every duty with its evidence.
2. **During leave**, a **cover plan** gives every duty an owner for every day. The AI proposes it, deterministic rules check it, and the manager approves it.
3. **At return**, a **return check** shows what goes back to the employee, what changed during the leave, and blocks the leave from closing while anything has moved to someone else for good without the employee's agreement.

Shetu is designed around maternity leave, the longest and highest-stakes planned leave, and works for any planned leave of two weeks or more. **It never asks why someone is away**: there is no field for the reason, health or family, so the software cannot tell and does not need to.

> **AI proposes, rules check, people decide.** The model reads, asks and drafts. Code decides dates, hours, coverage and capacity. A person approves.

---

## The problem

| What goes wrong today | Who pays for it |
|---|---|
| Duties that live only in someone's head are never handed over: a monthly reconciliation for one donor, an approval only one person gives, the bank contact who calls only them | The organization, through missed deadlines and audit findings |
| Cover plans are made in a meeting and nobody checks whether the people covering actually have the time | Colleagues, who quietly absorb the overload |
| Temporary cover slowly becomes permanent, and the person returns to a smaller job | The employee, most often a mother returning from maternity leave |
| Nobody keeps a record of who agreed to what | HR, when a dispute or audit arrives |

Shetu does not manage day-to-day work and is not a workload balancer. It manages **what happens to a job while its owner is away, and how that job comes back.**

---

## How Shetu works

```mermaid
flowchart LR
    A["Before leave<br/><b>Map the job</b><br/>AI interview builds the Role Map"] --> B["Cover plan<br/><b>Hold the role</b><br/>AI proposes, rules check, manager approves"]
    B --> C["During leave<br/><b>Hold the plan</b><br/>Ask the handover; report a change in one sentence"]
    C --> D["At return<br/><b>Guard the return</b><br/>Return check; R8 blocks silent reassignment"]
```

| Stage | Who acts | What the AI does | What the code decides |
|---|---|---|---|
| Before leave | Employee | Asks one question at a time; extracts duties with exact quotes | R1 quote check, R2 employee confirmation |
| Cover plan | Manager | Proposes a colleague for each duty, with a reason | R3 coverage, R4 capacity, R5 nothing sent during leave, R6 every assignment ends, R7 fresh facts |
| During leave | Manager, covering colleagues | Answers handover questions with cited sources; turns a one-sentence report into a structured change | Refuses an answer with no valid citation; re-checks the plan; the manager approves or rejects |
| At return | Employee, manager | Explains the comparison in Bangla and English | Lists what changed and what went unanswered, from the records; R8 and R11 decide whether the leave can close |

Three roles are always named in the same order: **the employee is the person Shetu protects, the manager is the person who uses it most, and the organization is the customer.**

---

## Screenshots

> Captured on 16 December 2026 from the app running locally with replies prepared in advance. The interview and Role Map picture was captured on 14 December and shows a real AI run. All people, organizations and figures are synthetic.

**Sign in.** Demo accounts, each seeing only what its role allows.
![Sign-in page with suggested demo accounts and a searchable list](docs/images/sign-in.png?v=12)

**Manager overview.** What needs a decision, the team's leave calendar and every leave's stage.
![Overview with the attention list, four summary figures and the leave calendar](docs/images/overview.png?v=12)

**Interview and Role Map.** A Banglish interview; each duty shows its evidence, and a suggestion waits for the employee's answer.
![Interview transcript beside a Role Map with documented, said and suggested duties](docs/images/interview.png?v=10)

| Cover plan with rule checks | During leave: a change waiting for a decision |
|---|---|
| ![Cover plan grouped by colleague, with load bars and the maker-checker notice](docs/images/cover-plan.png?v=12) | ![Leave workspace with the bridge, an open change, the report box and Ask the handover](docs/images/leave-during.png?v=12) |

| At return: while you were away, and the return check | Audit log: who did what, day by day |
|---|---|
| ![Changes and unanswered questions from the leave, above the return check](docs/images/return-check.png?v=12) | ![Audit activity grid by employee and date](docs/images/audit.png?v=12) |

**Cover link.** A colleague's phone page, with no account: their own duties, the handover and a change report.

<img src="docs/images/cover-link.png?v=12" alt="Phone page listing a cover colleague's duty, with Ask the handover and Report a change" width="320">

---

## Features

**For the employee**
- Interview in Bangla, English or Banglish; one question at a time, about 15 minutes
- Role Map where every duty shows its evidence: *said* (with their exact words), *documented* (from the job description) or *suggested* (a question until they answer)
- Confirms or removes each duty; nothing suggested counts until they say so
- Is never contacted during leave
- At return, sees **While you were away**: reported changes and questions the handover could not answer, built from the records without AI
- Decides whether a duty stays with a colleague or comes back, with an explanation in both languages, and can ask for a lighter start

**For the manager**
- Overview with the team's leave calendar, a "needs your attention" queue and every leave's stage
- One-click cover proposal with a reason for each assignment
- One-tap availability questions, asked only about the people proposed and only when planning
- A live rules inspector; approval unlocks only when every rule passes
- Load bars showing each person's weekly cover hours against their total spare hours, with the cover they already hold on other leaves
- Changes during leave reported in one sentence and decided in one click
- Each cover colleague's private link can be copied, or opened as a ready message in the manager's own mail app; Shetu emails nothing itself

**For cover colleagues**
- A signed link to a phone page with their own duties and the employee's words about them; no account needed
- **Ask the handover:** answers that cite their sources, or an honest refusal that goes to the manager, never to the person on leave. A link searches only what the handover says about its own duties
- Report a change to their own duties from the same page

**For HR and the organization**
- An audit log of every proposal, answer, approval and decision, in plain sentences and as a day-by-day activity grid
- Mandatory annual leave: who has scheduled one unbroken block of leave this year, who is short, who has none, and whether a cover plan exists. The number of days is a setting (`SHETU_MANDATORY_LEAVE_DAYS`, default 10; banks follow the central bank's circular, so confirm the figure). Counts days only; never why
- People directory showing cover held, never a score or ranking
- One engine for every planned leave and every team

**Platform**
- Role-based access checked on the server for every request
- Pluggable AI: Groq, Gemini, Claude, OpenRouter or a **local model** so company data never leaves the organization's machines
- Replay mode with recorded AI replies, for tests and offline demos
- Typed end to end: the web client's types are generated from the API's OpenAPI spec

---

## The rules engine

Every rule is a pure Python function in [`apps/api/src/shetu_api/domain/rules.py`](apps/api/src/shetu_api/domain/rules.py) with unit tests for passing, failing and boundary cases. The model never decides any of them.

| Rule | Name | Checks |
|---|---|---|
| **R1** | Quote check | A duty marked "said" quotes the interview and one marked "documented" quotes the job description, word for word (after Unicode normalization). Otherwise it is downgraded to "suggested" and flagged, so the employee is asked |
| **R2** | Employee confirmation | Suggested duties count only after the employee confirms them |
| **R3** | Full coverage | Every confirmed duty has an approved owner for every day of the leave; gaps are reported by date |
| **R4** | Capacity | No cover person carries more weekly hours than they said they can spare in total. Approved cover and phased returns on other leaves count first, compared day by day |
| **R5** | Nothing sent during leave | Nothing is assigned to someone while they are away: the person on leave, or a colleague whose own leave overlaps the cover |
| **R6** | Every assignment ends | Temporary assignments end by the return date plus a handback window (14 days by default) |
| **R7** | Fresh facts | Availability answers older than 30 days must be asked again before a plan that uses them is approved |
| **R8** | Return guard | A duty that stays with a colleague, changed, or comes back later blocks the leave from closing until the employee agrees, and so does a disputed duty or one with no return decision. A leave closes only once the employee is due back; for an earlier return the manager moves the last day first |
| **R9** | Approval | Only the leave's manager (or HR, for a plan) can approve; every approval is written to the audit log |
| **R10** | Signing authority | A duty that needs a signature (for example approving payments up to Tk 2,00,000) goes only to someone allowed to sign that amount |
| **R11** | Return fit | At return the employee may ask for a lighter start (hours, weeks, no travel). What comes back on day one must fit; Shetu suggests which duties stay with their cover colleague a few weeks longer, the employee accepts and the manager approves. The colleagues must be at work on those days, have the hours by a recent answer and be allowed to sign (R4, R5, R7, R10). Never asks why |
| **R12** | Maker and checker | Anyone who prepared the cover that waits for approval (proposed it, changed an assignment or moved the last day, which proposes cover for the added days) cannot approve it. A different person, the manager or HR, must |

---

## How the AI is used

The model does seven narrow jobs, called by ordinary code rather than an agent framework:

| Task | Input | Validated output |
|---|---|---|
| `next_question` | Transcript, duties so far, job description | One question and the area it covers |
| `extract_duties` | Transcript, job description | Duties with frequency, hours, evidence and exact quote |
| `propose_cover` | Confirmed duties (as D1, D2…), candidates and their spare hours | One cover person per duty, with a reason |
| `parse_change` | One sentence in any of the three languages, the duties and the team | Kind of change, duty, person, effective date, summary. A suggestion: code checks it and the manager can correct it |
| `explain_return` | The return comparison computed by code | A summary in English and in Bangla |
| `answer_handover` | A question and the passages search found | An answer with the passages it cites, or "not answerable" |
| `contextualize` | The leave's passages, once per leave | One line of context per passage, to help search |

**Retrieval for Ask the handover.** Code, not the model, finds the passages: BM25 keyword search over the leave's Role Map, interview, job description and cover plan, helped by the context lines above (Contextual Retrieval). For signed-in users a small knowledge graph, built in memory from the leave's own records, adds who covers each duty. A meaning search with embeddings can be switched on; it is off by default. There is no vector or graph database.

- **Schema-constrained output.** Every reply must validate against a Pydantic model in [`ai/schemas.py`](apps/api/src/shetu_api/ai/schemas.py). An invalid reply moves to the next model in the chain, and the call is retried once; after that it returns a clear error, never bad data.
- **Grounding.** "Said" duties must carry the employee's exact words and "documented" duties the line of the job description. R1 verifies that the words exist; whether they describe the duty is for the people who see them side by side.
- **Cited or refused.** A handover answer must cite a passage that was really retrieved, or it is refused and recorded for the manager.
- **References, not free text.** The planner refers to duties by short refs and to people by known ids; unknown ids are discarded.
- **Automatic fallback, with a time limit.** If the main provider is overloaded, rate-limited or down, the gateway tries the next one in `SHETU_AI_FALLBACK`, so a live demo survives an outage. One call may take 20 seconds and a whole step 45 (`SHETU_AI_TIMEOUT_SECONDS`, `SHETU_AI_TOTAL_SECONDS`); the SDKs do not retry on their own, so the next provider is the retry. Each API reply carries an `X-Shetu-AI` header naming who wrote it (and `backup` if it was not the first provider), and the app shows the last one.
- **Live or prepared, always said.** With `replay` as provider the app says "Prepared replies, not live AI" in the header. The offline demonstration ([docs/demo.md](docs/demo.md), `demo.ps1`) answers only the steps of its script and refuses anything else instead of improvising.
- **One gateway.** [`ai/gateway.py`](apps/api/src/shetu_api/ai/gateway.py) is the only module that talks to a model. Swapping provider is a configuration change.
- **A prompt library.** Prompts are reviewed files in [`ai/prompts/`](apps/api/src/shetu_api/ai/prompts), not strings scattered through code.
- **Out of the model's hands.** It never computes dates or hours, never decides feasibility, never approves anything, and never sees a reason for leave.

---

## Architecture

```mermaid
flowchart TB
    subgraph Browser
      W["Next.js 16 app<br/>React 19 · shadcn/ui · TanStack Query"]
    end
    subgraph API["FastAPI service"]
      R["routes.py<br/>auth and permissions (R9)"]
      S["services.py and retrieval.py<br/>use cases, search and audit"]
      D["domain/rules.py<br/>R1 to R12, pure functions"]
      G["ai/gateway.py<br/>the only model client"]
    end
    DB[("PostgreSQL<br/>SQLite locally")]
    subgraph Models["AI providers"]
      GM[Gemini]
      CL[Claude]
      GQ[Groq]
      OR[OpenRouter]
      LO["Local model<br/>Ollama · LM Studio · vLLM"]
      RP[Replay fixtures]
    end
    W -- "typed client generated from OpenAPI" --> R
    R --> S
    S --> D
    S --> G
    S --> DB
    G --> GQ & GM & CL & OR & LO & RP
```

A request flows through a route (permission check), a service (load data, call the AI where needed, run the rules, save, write an audit event) and back as a typed response. The rules never touch the database or the network, so they are fast and fully testable. More detail is in [docs/architecture.md](docs/architecture.md), and the stack decision is recorded in [docs/adr/0001-stack.md](docs/adr/0001-stack.md).

---

## Tech stack

| Layer | Technology |
|---|---|
| Web | Next.js 16 (App Router), React 19, TypeScript (strict), Tailwind CSS 4, shadcn/ui on Radix, TanStack Query, Lucide icons |
| API client | `openapi-typescript` types generated from the FastAPI spec, `openapi-fetch` |
| API | Python 3.12, FastAPI, Pydantic v2, pydantic-settings, structlog |
| Data | SQLAlchemy 2, Alembic migrations, PostgreSQL in production, SQLite locally and in tests |
| AI | `google-genai`, `anthropic`, and `openai` (for Groq, OpenRouter and local OpenAI-compatible servers) |
| Retrieval | BM25 in plain Python, Contextual Retrieval, optional embeddings, in-memory knowledge graph |
| Tooling | uv, pnpm, Ruff, mypy (strict), pytest, ESLint, Prettier, Playwright |
| API docs | OpenAPI 3.1, Scalar API reference, branded status and health pages |
| Delivery | Docker, GitHub Actions CI, Dependabot, Vercel (web), Render (API), Neon (Postgres) |

---

## Getting started

### Prerequisites

| Tool | Version | Install |
|---|---|---|
| Python | 3.12+ | managed automatically by uv |
| [uv](https://docs.astral.sh/uv/) | 0.5+ | `pip install uv` or the official installer |
| Node.js | 24 LTS | [nodejs.org](https://nodejs.org) |
| pnpm | 10+ | `npm install -g pnpm` |
| Docker | optional | only for a local Postgres |

### Quick start

```bash
git clone https://github.com/team-anomaly-ai/shetu-congress.git
cd shetu-congress

# Configure (the defaults work with no API key, using recorded AI replies)
cp apps/api/.env.example apps/api/.env
cp apps/web/.env.example apps/web/.env.local

# Install everything
make setup
```

Then start the two services:

```bash
make api    # http://localhost:8000  (interactive docs at /docs)
make web    # http://localhost:3000
```

On Windows, one command starts both in their own windows and opens the browser:

```powershell
.\dev.ps1
```

The API creates and seeds a SQLite database on first start. To reset the demo, stop the API, delete `apps/api/shetu.db` and start it again.

---

## Configuration

API settings are environment variables prefixed with `SHETU_`, read from `apps/api/.env`. The full template is [`apps/api/.env.example`](apps/api/.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `SHETU_ENVIRONMENT` | `local` | `local`, `test` or `production` (production runs Alembic migrations instead of creating tables) |
| `SHETU_DATABASE_URL` | SQLite file | Any PostgreSQL URL; `postgres://` URLs from managed providers are accepted |
| `SHETU_CORS_ORIGINS` | `["http://localhost:3000"]` | Origins allowed to call the API |
| `SHETU_MANDATORY_LEAVE_DAYS` | `10` | Days of one unbroken leave each person must take per year (mandatory leave view) |
| `SHETU_AI_PROVIDER` | `replay` | `groq`, `gemini`, `anthropic`, `openrouter`, `local` or `replay` |
| `SHETU_AI_FALLBACK` | empty | Comma-separated providers to try in order if the main one fails, e.g. `gemini,anthropic` |
| `SHETU_AI_RECORD` | `false` | Save every live reply under `fixtures/replay` for later replay |
| `SHETU_AI_TIMEOUT_SECONDS` / `SHETU_AI_TOTAL_SECONDS` | `20` / `45` | Longest one model call, and longest one step with its retry and backups |
| `SHETU_REPLAY_STRICT` | `false` | With `replay`: a question, change report or return explanation without a prepared reply fails instead of getting a general one (the offline demonstration) |
| `SHETU_GEMINI_API_KEY` / `SHETU_GEMINI_MODEL` | – / `gemini-3.5-flash` | Google Gemini |
| `SHETU_ANTHROPIC_API_KEY` / `SHETU_ANTHROPIC_MODEL` | – / `claude-sonnet-5-5` | Anthropic Claude |
| `SHETU_GROQ_API_KEY` / `SHETU_GROQ_MODEL` | – / `qwen/qwen3.8-27b` | Groq |
| `SHETU_OPENROUTER_API_KEY` / `SHETU_OPENROUTER_MODEL` | – / `google/gemini-3.8-flash` | OpenRouter: one key, many models |
| `SHETU_LOCAL_BASE_URL` / `SHETU_LOCAL_MODEL` | `http://localhost:11434/v1` / `qwen3:4b` | Any local OpenAI-compatible server |
| `SHETU_SEED_ON_STARTUP` | `true` | Insert the synthetic demo data into an empty database |
| `SHETU_CONTEXTUAL_RETRIEVAL` | `true` | Let the model write a context line for each passage, to help search |
| `SHETU_EMBEDDING_PROVIDER` / `SHETU_EMBEDDING_MIN_COSINE` | `none` / `0.5` | Optional meaning search: `local` or `openrouter` |
| `SHETU_APP_URL` | the live web app | Linked from the API's status page |
| `SHETU_SESSION_SECRET` / `SHETU_SESSION_HOURS` | derived / `12` | Signs session tokens and sets how long they last |
| `SHETU_DEMO_MODE` / `SHETU_DEMO_PASSWORD` | `true` / shown on the sign-in page | Demo accounts and demo actions; turn off for a real deployment |

The web app needs one variable, in `apps/web/.env.local`:

| Variable | Example | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Where the browser reaches the API |

Never commit `.env` files. They are listed in `.gitignore`.

---

## Choosing an AI provider

| Provider | Best for | Data leaves the organization? | Setup |
|---|---|---|---|
| `groq` | Fast replies; first in the live demo | Yes, to Groq | Key from [console.groq.com](https://console.groq.com) |
| `gemini` | Strong Bangla and Banglish; second in the live demo | Yes, to Google | Key from [Google AI Studio](https://aistudio.google.com) |
| `anthropic` | Planning and explanations; third in the live demo | Yes, to Anthropic | Key from the Anthropic Console |
| `openrouter` | One key for many models | Yes, to OpenRouter and the model's host | Key from [openrouter.ai](https://openrouter.ai) |
| `local` | Organizations that require data to stay on their own machines | **No** | Run a local server (below) |
| `replay` | Tests, CI and offline demos | No network at all | Nothing |

**Running a local model with Ollama**

```bash
# Windows: winget install Ollama.Ollama   ·   macOS: brew install ollama
ollama pull qwen3:4b
ollama create shetu-qwen3-4b -f apps/api/ollama/Modelfile   # an 8k context window
```

Then set `SHETU_AI_PROVIDER=local` and `SHETU_LOCAL_MODEL=shetu-qwen3-4b` and restart the API. The gateway tells Ollama not to "think" out loud (`reasoning_effort: none`): with thinking on, a 4B model needed minutes per reply on a laptop GPU, and with it off a question or an extraction takes about 3 seconds. A 3 to 4 billion parameter model runs on a laptop GPU with 6 GB of memory. Larger models (7B to 14B) give better Bangla and are the intended choice for an organization's own server. The same setting works with LM Studio, llama.cpp's server or vLLM by changing `SHETU_LOCAL_BASE_URL`.

---

## Using the demo

Choose **Take the guided tour** on sign-in or in the sidebar to explore the Shetu workspace at `/tour` with sample data. It uses prepared replies, not live AI, and needs no sign-in: each step advances a prepared example and nothing is saved. **Try the live app** opens the shared workspace, which supports live AI and saves changes that other visitors see. It signs in as a demo manager with a short guide that can be closed.

The app opens on a sign-in page with synthetic demo accounts. Every permission is still checked on the server.

| Account | Role | Try this |
|---|---|---|
| **Rafiq Ahmed** | Manager, Shapla Development Foundation | Overview, leave calendar and attention queue; approve Mahmud's cover plan; decide the change during Farhana's leave; close Imran's leave |
| **Nusrat Jahan** | Employee | Start the interview, answer in Banglish, confirm the Role Map |
| **Karim Hossain**, **Sumaiya Akter**, **Tanvir Rahman** | Cover colleagues | See duties held; ask the handover; report a change during a leave |
| **Imran Kabir** | Employee back from leave | While you were away, then the return check |
| **Farzana Haque** | HR | Read every leave and the audit log; approve a plan the manager prepared; reset the demo |
| **Dr. Selina Kabir**, **Arif Hasan** | Manager and employee, Meghna University | The same engine on a 6-week study leave |

A suggested walkthrough for the full lifecycle:

1. As **Nusrat**, open her leave and run the interview. Confirm the suggested duties.
2. As **Rafiq**, open Nusrat's leave, choose **Propose cover**, answer the availability question, and watch the capacity rule (R4) fail. Move one duty to a colleague with spare time. Because Rafiq prepared the plan, R12 asks someone else: approve it as **Farzana**.
3. As **Karim**, report a change in one sentence, signed in or from the signed cover link. As **Rafiq**, approve it and see the plan re-checked.
4. As **Rafiq**, open **At return** and jump to the return day (demo). One duty has stayed with a colleague without Nusrat's agreement, so R8 blocks closing.
5. As **Nusrat**, take the duty back or agree it stays, and read the explanation in Bangla and English. **Imran**, already returning, also sees what changed while they were away. As **Rafiq**, close the leave.

---

## Project structure

```
shetu-congress/
├── apps/
│   ├── api/                         FastAPI service
│   │   ├── src/shetu_api/
│   │   │   ├── ai/
│   │   │   │   ├── gateway.py       Providers, fallback chain, replay and record
│   │   │   │   ├── prompts/         Prompt library (one file per prompt)
│   │   │   │   ├── schemas.py       Typed outputs for every AI task
│   │   │   │   └── tasks.py         The seven AI tasks
│   │   │   ├── domain/rules.py      R1 to R12, pure functions
│   │   │   ├── auth.py              Demo sign-in and permission helpers
│   │   │   ├── cover_links.py       Signed links for cover colleagues
│   │   │   ├── retrieval.py         Keyword and meaning search for Ask the handover
│   │   │   ├── handover_graph.py    Who covers what, built in memory
│   │   │   ├── audit_text.py        Plain sentences for audit events
│   │   │   ├── quota.py             Limit on AI calls per person
│   │   │   ├── config.py            Settings from SHETU_* environment variables
│   │   │   ├── models.py            SQLAlchemy models
│   │   │   ├── routes.py            HTTP API (v1) and permissions
│   │   │   ├── services.py          Use cases
│   │   │   ├── returns.py           The return: open, propose, answer, close
│   │   │   ├── return_items.py      Keeps the return decisions true when the leave changes
│   │   │   ├── status_page.py       Status and health pages for browsers
│   │   │   ├── seed.py              Synthetic people and leaves
│   │   │   └── seed_history.py      Synthetic history for the manager view
│   │   ├── eval/                    Evaluation cases and scripts
│   │   ├── migrations/              Alembic
│   │   ├── fixtures/replay/         Recorded AI replies
│   │   ├── tests/                   Rules unit tests and API end-to-end tests
│   │   └── Dockerfile
│   └── web/                         Next.js app
│       ├── src/app/                 Sign-in, workspace, cover link and docs pages
│       ├── src/components/          App shell, bridge, stage panels, shadcn/ui
│       ├── src/lib/api/             Generated API types and typed client
│       ├── e2e/                     Playwright browser tests
│       └── openapi.json             The API contract, checked in CI
├── docs/                            Architecture, ADRs, deployment, disclosure, images
├── .github/                         CI workflow, Dependabot, templates
├── DESIGN.md                        Design system
├── PRODUCT.md                       Product principles
├── Makefile · dev.ps1               Developer commands
├── docker-compose.yml               Local Postgres and API
└── render.yaml                      Render blueprint for the API
```

---

## API reference

All routes are under `/api/v1`. Sign in with `POST /session` (in the demo, a persona and the shared demo password) and send the returned signed token as `Authorization: Bearer <token>`. The `/cover/{token}` routes need no account: the signed link is the credential. An interactive reference (Scalar) is served at `/docs`, and the raw spec at `/openapi.json`. The root `/` serves a status page.

| Method | Path | Who | Purpose |
|---|---|---|---|
| `GET` | `/personas` | anyone (demo mode) | Demo accounts |
| `POST` | `/session` | anyone | Sign in; returns a signed token |
| `GET` | `/leaves` | signed in | Leaves the caller is part of |
| `POST` | `/leaves` | manager | Start a leave for someone in the team; no reason is asked |
| `GET` | `/leaves/{id}` | participants, HR | Full leave with duties, assignments and rule findings |
| `GET` | `/leaves/{id}/audit` | manager, HR | Audit log with a sentence for each event |
| `GET` | `/compliance/mandatory-leave` | manager, HR | Who has scheduled the year's mandatory leave (`?year=`) |
| `POST` | `/leaves/{id}/interview/start` | employee | First interview question |
| `POST` | `/leaves/{id}/interview/reply` | employee | Answer; updates the Role Map and asks the next question |
| `PUT` | `/leaves/{id}/interview/language` | employee | Choose the language Shetu asks in |
| `PATCH` / `DELETE` | `/duties/{id}` | employee (manager for the signing amount) | Confirm, edit or remove a duty |
| `POST` | `/leaves/{id}/cover/propose` | manager | AI cover proposal |
| `PUT` | `/leaves/{id}/availability/{person}` | manager | Record spare hours |
| `PATCH` | `/assignments/{id}` | manager | Change who holds a duty |
| `POST` | `/leaves/{id}/cover/approve` | manager or HR, not the preparer | Approve the plan that was read (`plan_version`); `409` if it changed since, or with the failing rules |
| `PUT` | `/leaves/{id}/end` | manager | Move the last day until the leave closes (for an early return: yesterday at the earliest); added days wait for approval with the same colleague proposed, and later restarts are agreed again |
| `GET` | `/leaves/{id}/outbox` | manager, HR | The messages cover colleagues would be sent, with their links |
| `POST` | `/leaves/{id}/ask` | participants, HR | Ask the handover |
| `GET` / `POST` | `/leaves/{id}/changes` | participants to read; manager or cover to report | List or report a change, from the approval of the plan until the leave closes. The reporter may name the duty (`duty_id`) |
| `PATCH` | `/changes/{id}` | manager | Correct what a waiting report is about; the reported words are kept |
| `POST` | `/changes/{id}/decision` | manager | Approve or reject a change; `409` if it moves work or changes a duty but names none. An approved change to a duty also updates the return check and asks the employee |
| `GET` | `/leaves/{id}/away` | employee, manager, HR | Changes and unanswered questions, once the leave is over |
| `GET` | `/leaves/{id}/return` | participants, HR | Return check, R8 and R11 results |
| `POST` | `/leaves/{id}/return/explain` | employee | Explanation in English and Bangla |
| `POST` | `/leaves/{id}/return/open` | manager | Open the return check in the last days of the leave; `409` earlier or with undecided changes |
| `POST` | `/return-items/{id}/proposal` | manager | Propose what happens to a duty: unchanged, changed, later, or with a colleague |
| `POST` | `/return-items/{id}/decision` | employee | Agree, take the duty back, or dispute the proposal |
| `PUT` | `/leaves/{id}/return/needs` | employee | Hours, weeks and travel for a lighter start |
| `POST` | `/leaves/{id}/return/phase` | employee | Accept the suggested phased return |
| `POST` | `/leaves/{id}/return/phase/approve` | manager | Approve the phased return |
| `POST` | `/leaves/{id}/close` | manager | Close; `409` before the employee is due back, while the return guard fails or while a change is undecided |
| `GET` | `/cover/{token}` | signed cover link | The colleague's own duties |
| `POST` | `/cover/{token}/ask` | signed cover link | Ask the handover |
| `POST` | `/cover/{token}/changes` | signed cover link | Report a change to their own duties |
| `POST` | `/leaves/{id}/demo/fast-forward` | manager (demo mode) | Put this one leave on its return day, marked as a demo date; opens the return with scripted proposals if it is not open yet |
| `POST` | `/demo/reset` | HR (demo mode) | Restore the synthetic demo data |
| `GET` | `/livez` | anyone, outside `/api/v1` | The process is up; never opens the database. For uptime monitors and the host's health check |
| `GET` | `/healthz` | anyone, outside `/api/v1` | Database and AI checks, version, uptime. HTML for browsers, JSON otherwise (`503` when degraded) |

---

## Data model

```mermaid
erDiagram
    PEOPLE ||--o{ LEAVES : "takes / manages"
    LEAVES ||--o{ DUTIES : has
    LEAVES ||--o{ TRANSCRIPT_TURNS : has
    LEAVES ||--o{ AVAILABILITY : records
    DUTIES ||--o{ ASSIGNMENTS : "held by"
    LEAVES ||--o{ CHANGE_REQUESTS : has
    LEAVES ||--o{ RETURN_ITEMS : has
    LEAVES ||--o{ AUDIT_EVENTS : logs
```

There is deliberately no column for the reason for leave, health, pregnancy or family, and no score or ranking of any person.

---

## Testing and quality

```bash
make check        # everything CI runs
make api-check    # Ruff, Ruff format, strict mypy, pytest
make web-check    # Prettier, ESLint, TypeScript, production build
make api-types    # regenerate the web client after an API change
```

Continuous integration runs on every push and pull request:

- **API:** lint, format check, strict type check, unit and end-to-end tests, a clean Alembic migration, and a contract check that fails if `apps/web/openapi.json` no longer matches the API.
- **Web:** format check, lint, type check and a production build.
- **Browser tests:** Playwright drives the built app against the API with recorded AI replies.

On 16 December 2026 there are 337 API tests (on 15 December, 309 passed and 28 were skipped locally) and 108 browser tests. The 28 skipped API tests need PostgreSQL (people who act on one leave at the same moment, and the migration of return decisions); they run in CI and are skipped locally unless `SHETU_TEST_POSTGRES_URL` is set. Evaluation scripts and their synthetic cases are in [`apps/api/eval`](apps/api/eval). With the same number of questions, a fixed form matched the interview when the simulated employee was cooperative (23 and 22 of 23 hidden duties) and fell behind when the answers were vague (9 and 15): one run each, synthetic, see [the notes](apps/api/eval/results_equal/RUN-NOTES.md).

The rules have at least two tests each, including boundaries such as an assignment ending exactly on the last handback day and an availability answer exactly 30 days old. The end-to-end test drives the full lifecycle in replay mode, including permission failures.

---

## Deployment

The live demo runs on three managed services, all on free plans:

| Component | Service | Region | How it is configured |
|---|---|---|---|
| Database | [Neon](https://neon.tech) serverless PostgreSQL | Singapore | One project, database `neondb`, pooled connection string |
| API | [Render](https://render.com) web service | Singapore | Docker build from `apps/api` ([`Dockerfile`](apps/api/Dockerfile), blueprint in [`render.yaml`](render.yaml)); runs `alembic upgrade head` and seeds an empty database on start; health check `/livez` |
| Web | [Vercel](https://vercel.com) | Global edge | Next.js project rooted at `apps/web`; redeploys on every push to `main` |

**API environment on Render**

| Variable | Value |
|---|---|
| `SHETU_DATABASE_URL` | the Neon connection string |
| `SHETU_CORS_ORIGINS` | `["https://shetu-congress.vercel.app","https://shetu-delta.vercel.app","http://localhost:3000"]` |
| `SHETU_AI_PROVIDER` / `SHETU_AI_FALLBACK` | `groq` / `gemini,anthropic` |
| `SHETU_GROQ_API_KEY`, `SHETU_GROQ_MODEL` | key, `qwen/qwen3.8-27b` |
| `SHETU_GEMINI_API_KEY`, `SHETU_GEMINI_MODEL` | key, `gemini-3.5-flash` |
| `SHETU_ANTHROPIC_API_KEY` | key |

**Web environment on Vercel:** `NEXT_PUBLIC_API_URL=https://shetu-api.onrender.com`.

**Resetting the demo data.** Sign in as HR (Farzana Haque), open **Leaves** and press **Reset demo data**. If the app cannot be used, run the statement below in the Neon SQL editor and restart the Render service; it reseeds on startup.

```sql
TRUNCATE people, leaves, duties, assignments, availability, transcript_turns,
         change_requests, return_items, audit_events CASCADE;
```

Full step-by-step instructions, including first-time setup, are in [docs/deployment.md](docs/deployment.md).

---

## Privacy, safety and ethics

- **No reason for leave.** Shetu never asks or stores why someone is away. Maternity is a design focus, never a data field, and Shetu is never how a pregnancy becomes known.
- **Their map, their confirmation.** Suggested duties are questions until the employee answers them, and they see everything recorded about their job.
- **No scoring of people.** Nothing ranks, rates or estimates how replaceable anyone is. Cover load is shown only so that no colleague is overloaded.
- **Temporary means temporary.** Every assignment has an end date, and nothing becomes permanent without the employee's agreement (R8).
- **Nothing sent during leave.** The person on leave is never assigned work or asked to act while they are away (R5).
- **People decide.** The AI proposes; only a person approves, and every approval is audited.
- **Data residency.** The `local` provider keeps all interview text and plans on the organization's own machines.
- **Synthetic data only.** This repository contains no real personal data.

---

## Roadmap

| Horizon | Item |
|---|---|
| Final round (Dec 2026) | Done: deployed demo with live AI, and a comparison against a plain checklist and a general chatbot on synthetic cases. Started: four interviews at three workplaces and desk market research, in [docs/MARKET-RESEARCH.md](docs/MARKET-RESEARCH.md). No customer, pilot or confirmed price yet |
| Next | Real sign-in (OIDC) and organization accounts; email and calendar import for duties; Bangla voice input |
| Sector packs | Garments (skill-matrix import and maternity-benefit compliance checks), hospitals (rosters), schools (timetables) |
| Country packs | Leave rules per country, starting with Bangladesh and the ILO baseline |
| Scale | Organization-hosted local models; HRIS integrations; a yearly fee per employee (an assumption, untested) and free pilots first |

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md). In short: anyone can work on any part; pick a task in [docs/PROJECT-STATE.md](docs/PROJECT-STATE.md); [Conventional Commits](https://www.conventionalcommits.org/); run the checks, then push straight to `main`; leave a note in [docs/HANDOFF-LOG.md](docs/HANDOFF-LOG.md); and the product rules above are never broken.

The design system for the interface is documented in [DESIGN.md](DESIGN.md).

---

## Team

**Team_Anomaly**: five members from the Department of Computer Science and Engineering, United International University, Dhaka, and one from Johannes Kepler University Linz, Austria.

| Member | University | GitHub |
|---|---|---|
| Sadia Noman Tonni | United International University, Dhaka | [@tonni19](https://github.com/tonni19) |
| Ahmad Maruf Hossain | United International University, Dhaka | [@SpicyFalcon619](https://github.com/SpicyFalcon619) |
| Mohammad Mahadi Hasan | United International University, Dhaka | [@HasanGMS0047](https://github.com/HasanGMS0047) |
| Nazha Tarannum Roza | United International University, Dhaka | [@NazhaTarannum](https://github.com/NazhaTarannum) |
| Rowshonur Rahman Rizvy | United International University, Dhaka | [@rizvy-7](https://github.com/rizvy-7) |
| Ali Emam Shahriar | Johannes Kepler University Linz, Austria | [@sabin324](https://github.com/sabin324) |

Built for the **International AI Builders Congress 2026** (Idea to Unicorn), organized by CloudCamp Bangladesh with Daffodil International University.

---

## AI and data disclosure

All data in this repository and in the demo is synthetic. AI assistants were used during development to help write code, tests and documentation; every change was reviewed by the team. The product itself uses AI as described in [How the AI is used](#how-the-ai-is-used). Details are in [docs/ai-and-data-disclosure.md](docs/ai-and-data-disclosure.md).

---

## License

No license has been chosen yet. Until one is added, all rights are reserved by the authors. If you would like to use this work, please open an issue.
