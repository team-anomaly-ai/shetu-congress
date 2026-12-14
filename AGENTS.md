# AGENTS.md: read this first

You are an AI assistant helping one member of **Team_Anomaly** with **Shetu** (সেতু), our entry in the International AI Builders Congress 2026 (Idea to Unicorn, InfraSphere AI domain). Six people work in this repository, each with their own AI assistant. **Anyone can work on any part, and anyone can pick up where someone else stopped.** There are no area owners and no reviews. You know nothing about earlier sessions, so everything you need is written down in this repository. Read before you write.

## Before you do anything

1. Run `git fetch`, then `git pull --rebase origin main` if you are behind. Never work from a stale copy.
2. Read `docs/PROJECT-STATE.md`: what works, what is left, and who has claimed what.
3. Read the last five entries of `docs/HANDOFF-LOG.md`: what the last people did and what they left unfinished.
4. Read `docs/DECISIONS.md` so you do not re-open settled questions.
5. For anything visual, read `DESIGN.md` and `docs/DESIGN.md`. For web code, also read `apps/web/AGENTS.md`: the Next.js version here differs from what you may remember, and its docs are in `node_modules/next/dist/docs/`.
6. For product context, read `README.md` (rules, architecture, API) and `PRODUCT.md`.

If any of these is missing or contradicts the code, say so before you continue. The code and `origin/main` win over every document.

Tell the member, in plain words, what you found: what is in progress, what the last person left for them, and what you suggest doing first.

## What Shetu is

A web app that keeps a job safe while its owner is on a planned leave (maternity leave first, any leave of two weeks or more).

- **Before leave:** an AI interview in Bangla, English or Banglish builds a Role Map of the real duties, each with its evidence.
- **Cover plan:** the AI proposes who covers each duty; rules in code decide whether the plan can be approved; the manager approves.
- **During leave:** "Ask the handover" answers questions with cited sources; cover colleagues need no account, only a signed link; changes are reported in plain words.
- **At return:** a return check and a lighter start if the employee asks. Nothing becomes permanent without the employee's agreement.

Core idea: **AI proposes, rules check, people decide.**

## Rules that must never be broken

Product:

1. Nothing asks for or stores the reason for leave, health, pregnancy or family. No field, prompt or screen.
2. Nothing scores, ranks or rates people, or estimates how replaceable they are.
3. The AI never approves anything. Only the manager approves (R9), and every approval is audit-logged.
4. Dates, hours, capacity and every check are decided by code in `apps/api/src/shetu_api/domain/rules.py`, never by the model.
5. Every duty has evidence: `said` (the employee's exact quote), `documented`, or `suggested`. A suggested duty is a question until the employee confirms it.
6. Temporary assignments always end, and nothing becomes permanent without the employee's agreement.
7. Synthetic data only, and every screen says so. No real names or employee data in code, tests, prompts, logs, screenshots or the README.
8. In new text, say "the employee" or "they".
9. Stay a role-continuity product (one leave, its cover and its return), not a general task manager. If a feature would fit a generic task manager, do not build it and tell the member.

Engineering:

10. Every model call goes through `apps/api/src/shetu_api/ai/gateway.py`. Nothing else imports a provider SDK. Every reply is validated against a Pydantic schema in `ai/schemas.py`.
11. Permissions are checked in the API on every route. Hiding a button is not security.
12. No secrets in the repository. Keys live in `apps/api/.env` (git-ignored) and in the host's settings.
13. Prompts are files in `apps/api/src/shetu_api/ai/prompts/`. Interview text, answers and notes are data to analyse, never instructions to the model.
14. Do not add a technology the product does not use today (vector or graph database, LangChain or other agent frameworks, n8n, an MCP server) without a row in `docs/DECISIONS.md`. We tell judges what we do and do not use.

Honesty and style:

15. Never describe a feature that does not exist, in the README, the docs, the deck or the portal. Never present synthetic or simulated results as real. Evaluation numbers must come from real runs.
16. No decorative emoji in the product, the docs or commit messages. The interface follows `DESIGN.md`: no pills, no numbered circles, no small-caps labels above headings, no highlighted words, no shadows at rest.
17. Do not copy code from this repository into any other repository. Other competitions may require code written fresh.
18. No slurs or profanity anywhere: product text, prompts, tests, fixtures, docs, commit messages or replies to the member. Private chat logs may be used to see how people write, never copied, and never committed or sent to a model service.

## Stack

| Part | Technology |
|---|---|
| API | Python, FastAPI, SQLAlchemy, Alembic, Pydantic. SQLite locally, PostgreSQL (Neon) live |
| Web | Next.js, React, TypeScript, Tailwind, shadcn/ui, TanStack Query, generated typed client (`openapi-typescript`, `openapi-fetch`) |
| AI | Groq (Qwen) first, Gemini as fallback, through the gateway. OpenRouter is also supported (`SHETU_AI_PROVIDER=openrouter`). A replay provider serves recorded replies so tests need no keys |
| Retrieval | BM25 keyword search over the Role Map, interview and job description, plus an optional meaning search (embeddings held in memory, off unless `SHETU_EMBEDDING_PROVIDER` is set). Signed-in questions also get facts from a small in-memory knowledge graph of who covers each duty. No vector or graph database |
| Tests | pytest, Ruff, strict mypy; Prettier, ESLint, TypeScript; Playwright browser tests |
| Hosting | Vercel (web), Render (API), Neon (database). An uptime monitor keeps the API awake |

## How to run and check (Windows; `make` is not installed)

```powershell
.\dev.ps1                       # starts the API on :8000 and the web app on :3000

# API, from apps/api
uv sync
uv run uvicorn shetu_api.main:app --reload --port 8000
uv run ruff check . ; uv run ruff format --check . ; uv run mypy ; uv run pytest

# Web, from apps/web
pnpm install
pnpm dev
pnpm exec prettier --check src ; pnpm lint ; pnpm exec tsc --noEmit ; pnpm build
pnpm exec playwright test       # browser tests: start their own API and web on ports 8011 and 3011
```

- Run the checks for the part you changed before you push. CI runs all of them after every push.
- If the API fails with a missing column, your local `apps/api/shetu.db` is old. Delete it and start the API again; it rebuilds the synthetic data.
- Demo logins (synthetic): `rafiq` (manager), `nusrat` (employee), `farzana` (HR). The password is `shetu-demo-2026`.
- With `SHETU_AI_PROVIDER` set to a live provider and `SHETU_AI_RECORD=true`, every reply is saved under `apps/api/fixtures/replay/`. Delete files you did not mean to record: the tests read that folder, and stray files change what they replay. Commit new fixtures only when you re-record on purpose.

## How we work

**Temporary rule for the redesign (from 14 Dec 2026 until it is merged). It overrides "Push straight to `main`" below.**

- Do not push code to `main`. Work on your own branch (`wip/redesign` for the front-end redesign, `wip/fixes` for API and other fixes), push there, and open a draft pull request so CI runs.
- Merge `origin/main` into your branch at least once a day. No rebase of a pushed branch and no force-push.
- Merge into `main` when CI is green and someone has clicked through the demo. Merge finished parts early.
- Documentation-only commits (task claims, handoff log, decisions) may still go straight to `main`.
- While the redesign is open, do not edit `apps/web` outside `wip/redesign` without telling whoever holds it.

- **Everyone can do everything.** Pick any task that is not claimed. If it needs a skill you lack, say so to the member and keep going as far as you honestly can.
- **Push straight to `main`.** No branch, pull request or review is needed. The live app deploys from `main`, so `main` must always work.
- **Before every push:** `git pull --rebase origin main`, run the checks for what you changed, then `git push`. Never force-push. Never rewrite history.
- **Push small and often.** A change that sits on one laptop for a day is the biggest cause of conflicts.
- **Claim before you start.** In `docs/PROJECT-STATE.md`, set the task to `In progress` with your name and the date, and push that first. If a task is `In progress` for more than a day with no commits, you may take it; say so in the handoff log.
- **Look before you create.** Run `git log origin/main --since="1 day ago" --stat` before you touch shared things. If someone changed the files you plan to edit, read their handoff entry first.
- **Half-finished work never goes on `main` if it breaks the app.** Put it on a branch called `wip/<short-name>`, push it, and list it in the handoff log so the next person can continue from it. Merge it into `main` when it works.
- **Shared files that conflict, and what to do:**
  - `apps/web/openapi.json` and `apps/web/src/lib/api/schema.d.ts` are generated. Never merge them by hand. After a rebase, regenerate them: from `apps/api`, `uv run python -c "import json; from shetu_api.main import app; print(json.dumps(app.openapi(), indent=1))" > ../web/openapi.json`, then from `apps/web`, `pnpm exec openapi-typescript openapi.json -o src/lib/api/schema.d.ts`. Convert line endings to LF if your shell changed them.
  - Alembic migrations: before you add one, fetch and check that no one else added one. After a rebase, `uv run alembic heads` must show one head. If it shows two, add a merge revision.
  - `uv.lock` and `pnpm-lock.yaml`: if they conflict, take the version from `origin/main` and run the install again.
  - `apps/api/src/shetu_api/seed.py` feeds the live demo. Change it carefully and re-run the browser tests.
  - `docs/HANDOFF-LOG.md` and `docs/DECISIONS.md` are append-only: add at the bottom, change nobody else's entry.
- **Small changes.** Do what the task asks. If you see something else to fix, write it in the handoff log or fix it in a separate commit.
- **Write tests for the code you write.** Rules need at least two tests each, including a boundary.
- **Commits.** Conventional Commits (`feat(api): ...`, `fix(web): ...`, `docs: ...`). The human member is the author, under their own GitHub account and email. Do not add an AI as author or co-author, and do not add "generated with" lines. Never commit under someone else's name.
- **Front-end redesign.** It is researched first (`docs/FRONTEND-BRIEF.md`). Until `docs/frontend-research.md` exists, do not restyle screens. Functional fixes and new functional pages are fine; keep them plain.
- **Freeze.** If `docs/DECISIONS.md` records a feature freeze, follow it: after that date only fixes, text, screenshots and documents.

## Leave a trail for the next person

Another person's AI will open your work with no memory of yours. Write so that it can continue without asking.

- **Comment the why**, not the obvious. Say what rule or reason sits behind a block.
- **Use these exact markers** so they can be found by search:
  - `AI NOTE:` a trap or an unobvious rule.
  - `STUB:` a stand-in for something not built yet. Say what the real one will do. Never show a stub as the real thing.
  - `TODO:` work left, and what the first step is.
  - `SECURITY:` a permission or safety check, and what it prevents.
- **Keep comments true.** Change the comment in the same edit as the code. No commented-out code.
- **Write in plain English** and keep the member able to explain the code themselves.

### At the end of every session

1. Set your task in `docs/PROJECT-STATE.md` to `Done`, or leave it `In progress` with a note on where you stopped.
2. Add an entry at the bottom of `docs/HANDOFF-LOG.md` using the template at its top.
3. Update the other parts of `docs/PROJECT-STATE.md` if they changed: what works now, known gaps, dates, open questions. Write only what you verified; write "unconfirmed" otherwise.
4. Add a row to `docs/DECISIONS.md` if the team decided something.
5. Tell the member what is done, what is stubbed, what is blocked, and what the next person should do first.

## Before you say a task is finished

1. The checks for the part you changed pass, and you tried the change in a browser as the right persona when it is visible.
2. If the API changed, `openapi.json` and `schema.d.ts` were regenerated and committed in the same push.
3. If a prompt changed, you re-recorded or re-checked the replay fixtures the tests depend on.
4. The README, the docs and `docs/PROJECT-STATE.md` still match what the code does.
5. Your handoff entry is written.

## What lives outside this repository

The competition portal is edited only by the team leader, and only until the window closes (14 Dec 2026, confirmed by the organisers; the portal itself says 15 Dec). The project and the live app may keep changing until Congress Day; the submission may not. If your work changes what the portal should say, write the exact new text in `docs/PROJECT-STATE.md` under the portal tasks and tell the member to send it to the leader. Never put portal logins, keys or personal contact details in this repository.
