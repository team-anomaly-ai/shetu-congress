# Architecture

## Request flow

```
Browser (Next.js client components)
  │  typed calls via openapi-fetch; signed session token as Authorization: Bearer
  ▼
FastAPI route (routes.py)  ── permission check
  ▼
Service (services.py)
  ├─ loads ORM objects (SQLAlchemy 2)
  ├─ calls an AI task (ai/tasks.py → ai/gateway.py), output validated by Pydantic
  ├─ turns rows into plain facts and runs the rules (domain/rules.py)
  ├─ saves results and writes an audit event
  ▼
PostgreSQL (SQLite locally and in tests)
```

## AI design

Seven narrow tasks, called by code rather than an agent framework:

| Used for | Tasks | Output schema |
|---|---|---|
| Interview | `next_question`, `extract_duties` | `NextQuestion`, `ExtractedDuties` |
| Cover plan and changes | `propose_cover`, `parse_change` | `CoverProposal`, `ParsedChange` |
| Return | `explain_return` | `ReturnExplanation` |
| Ask the handover | `answer_handover`, `contextualize` | see `ai/schemas.py` |

- **Grounding.** A duty marked "said" must carry the employee's exact words. A duty marked "documented" must carry words of the job description. R1 checks the quote against its source after Unicode normalization; a quote that is not found downgrades the duty to "suggested" and flags it.
- **References, not free text.** The planner refers to duties by short refs (D1, D2) and to people by known ids. Unknown ids are discarded, never trusted.
- **A change report is a suggestion until checked** (`changes.py`). A report that takes work off a colleague or changes how a duty is done cannot be approved until it names a duty of this leave, and, for lost cover, a colleague who holds it. The reporter can pick the duty, the manager can correct the reading, and the reported words are never edited. If no model answers, the report is kept as written for the manager to read.
- **Misspelled keys.** The open-weight model sometimes writes `"duty_ref "` for `duty_ref`. The gateway repairs such keys before validation, so a value is not silently dropped.
- **Validation and retry.** Every reply is parsed into a Pydantic model. An invalid reply moves to the next provider in the chain and the call is retried once; after that it returns a clear 502 instead of bad data.
- **Providers.** Groq, Gemini, Claude, OpenRouter and a local server sit behind one gateway, tried in the order set by `SHETU_AI_PROVIDER` and `SHETU_AI_FALLBACK`; each is asked for schema-constrained output. Replay serves recorded replies so tests and demos run without a network; Record saves live replies for later replay. Time is limited at three levels. One call to a provider has 20 s (a network timeout set on the SDK client; replies are not streamed, so in practice it is the wait for the reply). One gateway step, which is one task with its retry and backups, has 45 s in all. A user operation that needs several steps has its own budget, 80 s, shared by the steps (an interview reply reads the answer and then asks the next question, so it is two steps); a step is given only the time that is left and is not started when almost none is left. The browser gives up at 90 s. A provider that is out of time is skipped. None of the SDK clients (Groq and OpenRouter through the OpenAI client, Gemini, Claude) retries on its own: the next provider is the retry. `SHETU_AI_PAID_FALLBACK=false` drops a paid backup (`SHETU_AI_PAID_PROVIDERS`, default `anthropic`) from the chain, for a demonstration with no budget; a provider chosen as the main one is never dropped. The gateway notes who answered, and the API sends it in an `X-Shetu-AI` header (provider name, `; backup` if it was not the first). Replay can also hold `<task>/scripted.json`. For the two tasks that answer a sentence a person wrote (`answer_handover`, `parse_change`) an entry is used only when that sentence is the entry's `input` (case, spacing and Unicode form aside; the "written by" prefix of a change report is ignored) and every string in `when` is in the prompt, which pins the people, passages and duties it was prepared against. A prepared question with more words added is a different question and gets no prepared answer. With `SHETU_REPLAY_STRICT` the three tasks that answer a question (`answer_handover`, `explain_return`, `parse_change`) have no general default, which is how the offline demonstration (`demo.ps1`, `docs/demo.md`) avoids passing a canned answer off as an answer. A live reply that contains Hangul, kana or Chinese characters that were not in the input is asked for again (seen once in a Bangla explanation).
- **What the model never does.** It does not compute dates or hours, decide feasibility, approve anything, or see a reason for leave.

## Ask the handover

1. `retrieval.py` cuts the leave's Role Map, interview, job description and cover plan into passages and ranks them with BM25. Once per leave the model writes a line of context for each passage, which search reads with it (`SHETU_CONTEXTUAL_RETRIEVAL`). A meaning search with embeddings can run next to it and is off by default.
2. For signed-in viewers `handover_graph.py` builds a small graph in memory (person, assignment, duty, evidence) and adds who covers what.
3. The model answers from those passages only. An answer without a valid citation is refused, and the question is written to the audit log for the manager. There is no vector or graph database.

## Data model

`people`, `leaves`, `duties`, `transcript_turns`, `availability`, `assignments`, `change_requests`, `return_items`, `audit_events`. There is no column for the reason for leave and no score for any person.

## Rules

| Rule | Checks | Where |
|---|---|---|
| R1 | Quotes exist in the interview or the job description | `check_evidence`, applied during extraction |
| R2 | Suggested duties are confirmed before they count | `check_confirmation`, `duties_in_plan` |
| R3 | Every duty has an owner every day of the leave | `check_coverage` |
| R4 | No one exceeds their total spare hours on any day, counting cover on other leaves | `check_capacity` |
| R5 | Nothing is assigned to the person on leave | `check_no_work_to_absent` |
| R6 | Every assignment ends by return plus the handback window | `check_assignments_end` |
| R7 | Availability older than 30 days is asked again | `check_stale` |
| R8 | Nothing stays with cover for good, changes or comes back later without the employee's agreement, and a leave closes only once they are due back | `check_return`, `check_return_due` |
| R9 | Only the manager (or HR, for a plan) approves; every approval is logged | `routes.py`, `auth.py` |
| R10 | A signing duty goes only to someone allowed to sign that amount | `check_signing` |
| R11 | What returns on day one fits the employee's return needs | `check_return_fit`, `suggest_phasing` |
| R12 | Nobody who prepared a part of the plan since its last approval can approve it: proposing cover, changing an assignment or moving the last day | `services.py`, `routes.py` |

### The last days of a leave

Preparing the return (stage `returning`) runs next to the leave; it does not end it.

- **Until the leave closes** the cover plan can be changed and approved, changes can be reported and decided, and the last day can move. Each keeps the return check true (`return_items.py`): an approved change to a duty goes into its comparison and asks the employee again, a colleague who drops out no longer keeps the duty, and a moved last day withdraws later restarts, because their dates were agreed for the old day.
- **It can close** from the day after the last day, when every duty is settled and no change is undecided. For an early return the manager moves the last day first, so the page, the API, the audit log and capacity use one date.
- **Cover that was never approved** for some days is history once those days are over. It does not hold the return; the closing entry in the audit log names the duties.
- **The demo date** (`leaves.demo_today`) puts one leave on its return day. It decides only when that leave's own return opens and closes, the page says so, and it has no effect outside demo mode. Capacity (R4) and absence (R5) always use the real date: a leave closed on a simulated day keeps its colleagues busy and its employee away until its real last day.
- **A step that waited for a lock** reads the leave again and checks its stage after it has the lock (`services.lock_leave`). Calls to the model happen before the lock, with no transaction open.

## Authentication

The demo signs a visitor in as a synthetic persona with one shared demo password. `POST /api/v1/session` returns a token signed with HMAC-SHA256, every other request carries it as `Authorization: Bearer`, and every permission is checked on the server. Cover colleagues use a signed link instead. Replacing `auth.py` with an OIDC provider changes no service.
