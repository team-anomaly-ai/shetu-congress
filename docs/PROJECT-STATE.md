# Project state

The first file every person and every AI assistant reads. If it disagrees with the code or with `origin/main`, the code wins: fix this file.

Last updated: 2026-12-17 (Ahmad: the guided tour and the two ways in are live, pull request 32).

A readable copy of this status for the team lives in the team's shared document. This file is the source of truth for AI assistants; when you change a task here, tell the member so the shared document can follow.

## In one paragraph

Shetu is live and works end to end. The competition's update window for our submission closed on 14 Dec 2026 (the portal itself showed 15 Dec, and the leader still saved the judge access note there on the evening of 15 Dec). Congress Day is Saturday 26 Dec 2026. The evaluation, the portal text, the front-end redesign, the Return Guard, the repeatable quick guided tour and the offline demonstration are done and live on `main`. Development is paused on purpose to conserve the AI usage allowance: only documents and fixes the leader asks for. Four interviews at three workplaces are done and the market research is in `docs/MARKET-RESEARCH.md` (21 Dec). What is left is: more interviews (a covering colleague, a corporate office, a bank), a check on real devices, a human timing of the tour, the final submission video, the 3-minute pitch, and a demo reset on 25 Dec.

## Key dates

| Date | What |
|---|---|
| 7 to 14 Dec 2026 | Finalist update window. The organisers confirmed it closes on the 14th, even though the portal shows the 15th. Only the team leader can save portal changes |
| 15 to 26 Dec 2026 | The organisers said we may keep working on the project until the event day without changing the submission. They did not mention a separate 24 Dec package, so treat it as not existing unless it is announced |
| 26 Dec 2026 | Congress Day, Daffodil International University, Ashulia. A 3-minute pitch, 1 minute to move in, 1 minute for scoring |

Judging criteria: Innovation 20, Technical execution 20, Business model and global readiness 20, Real-world impact and ethical AI 20, Scalability and NRB collaboration 10, Presentation 10.

## Live

- Web: https://shetu-congress.vercel.app
- API: https://shetu-api.onrender.com (reference at `/docs`, health at `/healthz`)
- Video (final, 15 Dec, 2:59): https://youtu.be/Ci3E9ws1YRg (the November pitch video was https://youtu.be/XpyHd9gYYn0)

## What works now

- Interview in Bangla, English or Banglish, with a switch for the language Shetu asks in (Match me, English, Bangla, Banglish; stored per leave). The chat scrolls inside the window and has a full-screen button.
- Role Map: every duty with its evidence; suggested duties wait for the employee.
- Cover plan: the AI proposes; rules R1 to R12 decide whether it can be approved, including signing limits (R10) and maker-checker (R12); a "Why this person" with facts and no score on every cover choice.
- During leave: "Ask the handover" (BM25 with Contextual Retrieval and a small knowledge graph; cited answers or a refusal logged for the manager); changes in plain words; cover colleagues get a signed link, need no account, and can ask and report from it.
- Return: "While you were away" from the records, the return check and a lighter start (R11). The manager opens it in the last days of the leave and proposes what happens to each duty; the employee agrees, takes it back or disputes it; cover, changes and the last day stay open until the leave closes, and it cannot close until everything is settled and the employee is due back.
- Front end: the redesigned workspace, with the stage bridge drawn and animated in the page, an audit activity grid and a status page for the API in the same style.
- Safety: sign-in with signed sessions, AI call limits per person, an audit log, synthetic data labelled on every screen.
- Return Guard (R8): the return stage opens with a panel that shows what blocks closing a leave and what the employee must still answer; the manager cannot close a leave while a decision is open.
- Guided simulation: 15 highlights on the workspace screens at `/tour`, using sample data and prepared replies. No API calls or stored responses. Highlights scroll and the guide docks at the bottom on narrow screens. See `docs/demo.md`.
- Practice on shared data: a short bar over the real screens (eight steps, started by **Try the live app** on the sign-in page or from the sidebar). It words each step from the leave's current state, switches demo accounts for the visitor, never resets data, and can go back to step 1. HR's "Reset demo data" is the only restore. The header says whether the AI is live or "Prepared replies, not live AI". Notes and the state table are in `docs/demo.md`.
- Quality: on 15 Dec, 309 API tests passed and 28 were skipped locally (the 28 need PostgreSQL and run in CI; 337 in all), and on 17 Dec 108 browser tests passed on `main` (Playwright, six spec files, including 30 tour-wording unit tests, 3 cover-hour unit tests, 11 shared-practice tests that drive the real API and 11 tests of the simulation and the two ways in). CI runs on every push and was green on `main` at `fc9001f`.
- The API is kept awake by an uptime monitor. It must call `/livez`, not `/healthz`, or the database never sleeps.

## Tasks

Anyone can take any row. Set a row to `In progress` with your name and the date before you start, and to `Done` when it is finished. Status words: `Not started`, `In progress`, `Done`. Task IDs are stable; never reuse one.

The redesign (U12 to U19) is merged and live. See the 12 Dec handoff for the P0 verification limits.

| ID | Area | Task | Needed by | Status | Claimed by | Notes |
|---|---|---|---|---|---|---|
| P1 | Portal | Draft the new problem, solution, AI and rules text for everything built since 20 Nov, and the judge test logins. Write it in this file; the leader enters it | 13 Dec | Done | Ahmad, 12 Dec | Entered on the portal and saved on 12 Dec (Story, Proof, AI-Native Build, Data Lifecycle and Prompt Library tabs). Scores after the save: pre-judgment 290/425, AI detail 150/232, submission 177/215 (Master). The access note says to click a suggested demo account; the demo password was not typed into the portal |
| P2 | Portal | Correct what is now untrue: "RAG not used" (we use BM25 keyword retrieval, no vector database) and "rules R1 to R9" (now R1 to R11) | 13 Dec | Done | Ahmad, 12 Dec | Done in the same pass: twelve rules, 81 API tests and 11 browser tests, BM25 plus an optional embeddings search (off in the live demo), the new repository address, the circular wording |
| P3 | Portal | Decide which empty technology boxes are honestly true now (see open questions) | 13 Dec | Done | Ahmad, 12 Dec | Ticked only what is true: Ollama, Hybrid Search (built, measured, off in the live demo), models Claude, ChatGPT, Gemini, Qwen and custom Gemma, Qwen3 4B, Gemma 3 4B, automation tools GitHub Actions, Dependabot, UptimeRobot, auto-deploy. Not ticked: vector database, fine-tuning, n8n, agent frameworks, MCP servers built |
| P4 | Portal | Each member writes one honest line about their own contribution, for the team roles. The member working from Austria also adds what they did across borders (the NRB collaboration point) | 12 Dec | Not started | | |
| P5 | Portal | Add Contextual Retrieval and the knowledge graph, both now live (`apps/api/eval/results_contextual.md`, `results_graph.md`). Describe the graph as small: who covers what. Do not call it full GraphRAG | 14 Dec | Done | Ahmad, 14 Dec | Saved on the portal 14 Dec 1:01 PM: Contextual RAG, Knowledge Graph and Graph RAG ticked, with a description of the small graph we built. Pre-judgment 345/425 |
| P6 | Portal | Judge access note: the two demo routes, the live or prepared AI label and the free server's wake-up time | 15 Dec | Done | Ahmad, 15 Dec | Saved on the Proof tab (Demo / Live Links, Access note) at 7:30 PM on 15 Dec and checked after a reload; the External APIs box and the data sources sentence were saved at 6:18 PM. No login, password or key is on the portal; Test credentials stays at zero. The note points to the sign-in page's demo account picker and the quick guided tour |
| D1 | Product | Evaluation: run 5 synthetic personas through Shetu, a fixed form, a plain checklist and a general chatbot; publish the table labelled synthetic. Harness in `apps/api/eval/` | 11 Dec | Done | Ahmad, 12 Dec | Five employees, four methods, one model (Claude Haiku 5.5), one run each, in `apps/api/eval/results_haiku/` (see `RUN-NOTES.md`). Checklist 0 of 23 hidden duties, fixed form 23 of 23, chatbot about 27%, Shetu interview 23 of 23. The form matches Shetu on recall, so the case for Shetu is the evidence, the rules and the audit trail. Matches looked over by an AI assistant, not yet a person (Hasan: read `matches.md`). Published on `/docs`. Vague-employee test (`results_hard/`): form 8 of 23, Shetu 19 of 23. Local models (`results_local_*/`): Qwen3 4B 8 of 23, Gemma 3 4B 1 of 23 |
| D2 | Product | Maker-checker approval (R12): the person who proposes the cover cannot also approve it | 10 Dec | Done | Ahmad, 10 Dec | The maker is whoever last proposed the plan or changed an assignment. The manager or HR may approve, never the maker. Seeded: Rafiq prepared Mahmud's plan, so Farzana (HR) approves it. HR cannot propose yet |
| D3 | Product | Mandatory-leave mode for banks (BRPD Circular 15) | 12 Dec | Done | Ahmad, 11 Dec | Managers and HR see who has scheduled one block of `SHETU_MANDATORY_LEAVE_DAYS` (default 10) this year; a manager can start a prefilled leave from a row. The number of days is unconfirmed until E3 is done. The page is plain on purpose; the front-end redesign is separate |
| D4 | Product | "Found while away" feature from the novelty plan; scope still to be agreed | 12 Dec | Not started | | |
| D5 | Product | Run the interview once on a local model (Ollama, Qwen) and record it | 12 Dec | Not started | | |
| D6 | Product | A `/docs` page in the app: pitch, architecture, rules, evaluation, status | 13 Dec | Done | Ahmad, 11 Dec | Public page at `/docs` (no sign-in), linked from the sign-in page. It shows the retrieval measurement and says the interview evaluation is still running: add those numbers when D1 finishes. Keep every claim true |
| D7 | Product | Merge or close the two open Dependabot pull requests (#15, #17) | 12 Dec | Not started | | |
| D8 | Product | Measure "Ask the handover" retrieval (BM25) on questions in English, Banglish and Bangla script; if it misses paraphrases or other scripts, try a hybrid with embeddings in memory (no vector database) and report before and after | 13 Dec | In progress | Ahmad, 10 Dec | Measured with `eval/retrieval_eval.py`. Bangla-script tokenizer fixed (out-of-scope questions refused 18 of 18, was 16). Same-word questions hit 100%; paraphrases hit only 10%. Embeddings are now built (gateway `Embedder`, `retrieval.search(..., embedder=...)`, keyword search stays as the fallback). Measured on local bge-m3 with the shipped code: reworded questions found first 70% (was 10%), top three 70%, off-topic questions refused 18 of 18, same-word questions still 100%. Default is off (`SHETU_EMBEDDING_PROVIDER=none`). To do: measure the OpenRouter embedding model (`--shipped openrouter`), choose the live provider and `SHETU_EMBEDDING_MIN_COSINE`, turn it on in Render, then update `/docs` and the portal text |
| D10 | Product | Contextual Retrieval for "Ask the handover" | 14 Dec | Done | Ahmad, 14 Dec | Merged into `main` 14 Dec; numbers in `apps/api/eval/results_contextual.md` |
| D11 | Product | Audit log: record duty edits and removals, and give every entry a sentence written in code | 14 Dec | Done | Ahmad, 14 Dec | Merged into `main` 14 Dec. The audit page does not show `summary` yet |
| D12 | Product | Knowledge graph for "Ask the handover" (who covers what), and two sample-data fixes: Farhana's change points at its duty, HR approves Farhana's plan | 14 Dec | Done | Ahmad, 14 Dec | Merged into `main` 14 Dec; numbers in `apps/api/eval/results_graph.md`. The live data picks up the sample fixes only after a demo reset |
| D13 | Product | Limit what a cover link can search to the duties it holds (and what they need): today its questions can find other colleagues' duties | Before 26 Dec | Done | Ahmad, 14 Dec | A link now searches only the Role Map entries of its duties, plus an interview answer or job description line when every duty quoted in it is one of them (`visible_to` in `retrieval.py`, tests in `test_cover_search.py`) |
| D14 | Product | Audit page: show each entry's `summary` sentence instead of building text in the web app | Before 26 Dec | Done | Ahmad, 14 Dec | Merged in pull request 25. Fits the redesign's audit screen |
| D15 | Product | A cover colleague can report a change from their signed link, without an account. It waits for the manager's decision like any other change | Before 26 Dec | Done | Ahmad, 14 Dec | Merged in pull request 24 |
| D16 | Product | "While you were away": at return the employee sees, in plain sentences, what changed during the leave. Built by code from the leave's records, no model | Before 26 Dec | Done | Ahmad, 14 Dec | Merged in pull request 24. The live demo shows Imran's sample entries only after HR resets the data |
| D17 | Product | Model gateway: one failed reply must not switch off the main model; try the next model when a reply is unusable | Before 26 Dec | Done | Ahmad, 14 Dec | Merged in pull request 25 |
| D18 | Product | A reported change says what approving it will do, and from which date | Before 26 Dec | Done | Ahmad, 14 Dec | Merged in pull request 25 |
| D19 | Product | Point a first-time visitor to the three screens that show Shetu best | Before 26 Dec | Done | Ahmad, 14 Dec | Merged in pull request 25 |
| D20 | Product | Gateway: a 400 worded differently must not switch the schema off either | Before 26 Dec | Done | Ahmad, 14 Dec | The schema is now dropped only after plain JSON mode has worked; the server's message is logged |
| D21 | Front end | Stage bridge: drawn at the card's real width, arch from first stage to last, animated, clickable piers | Before 26 Dec | Done | Ahmad, 14 Dec | It was a stretched picture: ovals for circles and nothing moved |
| D22 | Front end | API status and health pages in the redesign's style | Before 26 Dec | Done | Ahmad, 14 Dec | The API reference, sign-in, cover link and `/docs` pages already matched |
| D23 | Product | Return Guard: a panel that shows what blocks closing a leave and what is still open; R8 enforced in the API | Before 26 Dec | Done | Ahmad, 15 Dec | Merged in pull requests 29 and 30 (`13b3c62`, `196b9b7`) and live. Checks on the live app were synthetic only |
| D24 | Product | Offline demonstration with prepared replies, a repeatable quick guided tour on shared data, and honest labels for live or prepared AI | Before 26 Dec | Done | Ahmad, 15 Dec | Merged in pull request 31 (`df8437f`) and live. Demo data was reset by HR once afterwards with the leader's yes. No person has timed the tour yet; the log is in `docs/demo.md` |
| D25 | Product | Clarify the tour and locate actions | Requested 16 Dec | Done | Ahmad, 17 Dec | Merged in pull request 32 (`fc9001f`) and live. Checked on the live site at six screen sizes with emulated touch, not on a real phone. See `docs/demo.md` for the controls. |
| D26 | Product | Cover messages: Copy link and Open in email on the cover plan screen | Before 26 Dec | Done | Ahmad, 16 Dec | The manager sends it from their own mail app; Shetu sends no email and stores no address. The full link is now part of the message |
| E1 | Evidence | Test the interview in all four language modes and log every failure; this feeds D1 | 10 Dec | In progress | Ahmad, 10 Dec | Done through D1's persona runs in a first pass; a hand test is still welcome |
| E2 | Evidence | 5 to 8 interviews (HR, managers, people who returned from leave) with consent, no names and no medical details; make one product change because of them | 14 Dec | In progress | Team, 21 Dec | Four interviews at three workplaces so far (one employee back from leave, one manager, two HR professionals). Records are private and never go in this repository; combined findings only in `docs/MARKET-RESEARCH.md`. No product change yet: the code is frozen, and the first candidate is an approver the organisation names, keeping a second check |
| E3 | Evidence | Confirm the 10-day figure in BRPD Circular 15 from the Bangla PDF before we quote it | 11 Dec | Done | Ahmad, 12 Dec | Confirmed on bb.org.bd (12 Dec): BRPD Circular No. 15, 25 Oct 2018, "Regarding Employee Transfer and Mandatory Annual Leave", Bangla only. A news report says 10 days and a transfer every 3 years. Read in full from the Bangla PDF (12 Dec): 10 days of uninterrupted leave once a year for employees working in branches of every scheduled bank (not only sensitive roles); no mandatory leave that year for anyone who takes recreation leave; the branch reviews that person's previous year of work during the leave; transfer every 3 years for branch and head-office staff (MD, deputy MDs and specialists excepted). It does not say calendar or working days. An earlier 2004 letter had said at least 15 days; the 2018 circular is the current one. Public wording: "Bangladesh Bank requires banks to give branch staff 10 uninterrupted days of mandatory leave a year". Never say "sensitive roles" |
| E4 | Evidence | A Bangla speaker rates and corrects the 21 draft interview questions in `apps/api/eval/style_questions.md` (1 to 5, with a better version when below 4). The AI wrote them; they need a native ear | 13 Dec | Not started | | Needs someone who reads Bangla well. Nothing from private chats goes in |
| U1 | Front end | Empty states: show the next step, or let the panels shrink (new leave before the interview) | 12 Dec | Done | Tonni, 14 Dec | Included in U19. The interview and Role Map are compact before the first message and explain how to start. |
| U2 | Front end | A clear locked style for "Propose cover" and "Approve plan", with the reason beside the button | 12 Dec | Done | Tonni, 14 Dec | Included in U19. The cover header shows locked actions with the reason, including maker and checker. |
| U3 | Front end | Leave calendar: hide the label on short bars (it shows "Pla..."), show it on hover | 12 Dec | Done | Tonni, 14 Dec | Included in U19. Short bars show the full label beside the bar. Hover or focus for dates. |
| U4 | Front end | Phone top bar: shorten the organisation name and the synthetic-data note so they do not wrap | 12 Dec | Done | Tonni, 14 Dec | Included in U19. The mobile bar keeps the synthetic notice visible and shows the organisation below. |
| U5 | Front end | Remove the faint resting shadow from the shared Panel component (`DESIGN.md` forbids it) | 12 Dec | Done | Tonni, 14 Dec | Included in U19. Removed the resting shadow from shared panels. |
| U6 | Front end | Check every demo screen at 1280 by 720 and on a phone, including the cover link page and its Bangla text | 12 Dec | Not started | | |
| U7 | Front end | Retake the screenshots in `docs/images` (they date from 19 Nov); then make the README match | 13 Dec | Done | Ahmad, 14 Dec | Eight pictures of the redesigned app, taken locally on synthetic data; the README says so |
| U8 | Front end | Rewrite small texts in plain words: empty states, button labels, errors, Bangla strings | 13 Dec | Not started | | |
| U9 | Front end | Three five-minute sessions with people who have never seen Shetu; note where they hesitate (also evidence for E2) | 14 Dec | Not started | | |
| U10 | Front end | Device QA: test the interview, cover plan and the cover colleague page on a laptop, a projector size, a tablet and two real phones (Android and iPhone), in Chrome, Edge and Safari; list and fix what breaks | 16 Dec | Not started | | Our mentor asked for this specifically |
| U11 | Front end | Research the redesign before implementation; audit the screens and accessibility, and write `docs/frontend-research.md` | 13 Dec | In progress | Tonni, 12 Dec | Research and original 33-scan baseline published. P0 follow-up in U12 to U17. Participant sessions and physical-phone observations expected 13 Dec. Safari and actual projector checks pending. |
| U12 | Front end | Overview approval queue and R12 | P0 | Done | Tonni, 12 Dec | R12 checked as Rafiq and Farzana, including removal after approval. All five checks passed, 11 browser tests. |
| U13 | Front end | Interview language keyboard controls and IME submission | P0 | Done | Tonni, 12 Dec | All five checks passed. Arrow keys, simulated IME Enter, Shift+Enter and plain Enter covered. Physical IME pending. |
| U14 | Front end | Full-screen interview focus containment and restoration | P0 | Done | Tonni, 12 Dec | Shared dialog tested for initial focus, Tab, Shift+Tab, Escape, close button and draft retention. All five checks passed, 12 browser tests. |
| U15 | Front end | Overview and leaves width at 320, 360, 390 and 768px | P0 | Done | Tonni, 12 Dec | All five checks passed, 15 browser tests. Both routes fit at all four widths as Rafiq, Nusrat and Farzana in Chrome. Physical devices pending. |
| U16 | Front end | Nine axe findings in the frontend baseline | P0 | Done | Tonni, 12 Dec | Nine rules addressed. Repeat axe on 11 states at 1440, 1280 and 390px found zero violations in 33 scans. Manual contrast checks pending in 12 scans. All five web checks passed. |
| U17 | Front end | Cover link errors and synthetic notice | P0 | Done | Tonni, 12 Dec | Inactive links have a heading and synthetic notice. Network and 503 failures offer retry. All five checks passed, 15 browser tests. Final axe run found zero violations in 36 scans. Manual contrast review pending. |
| U18 | Front end | Package the approved interactive mockup for review | 14 Dec | Done | Tonni, 14 Dec | The mockup is in git history (removed 14 Dec once built). The prototype merged in pull request 21. All interactions use synthetic examples. The live app is unchanged. |
| U19 | Front end | Build the redesign mockup into the real screens, after teammate review. Merge `origin/main` first | Before 26 Dec | Done | Tonni, 14 Dec | Merged in pull request 26 and live on 14 Dec. Audit log has bottom scrolling and pinned names and dates. Only the current sidebar page has a cream highlight. Keeps the account switch, interview stage pinning and sign-in fixes from pull request 22. |
| U21 | Front end | Preview notebook styling on the Overview leave calendar locally | Local review | Done | Tonni, 16 Dec | Dropped after local review. The shared app keeps the calendar layout. |
| U22 | Front end | Local Overview card color picker with 88 colors | Local review | Done | Tonni, 16 Dec | Superseded by U24. Overview retains its default colors. |
| U23 | Front end | Carry Overview colors into Leaves, People, Mandatory leave and Audit log | Local review | Done | Tonni, 16 Dec | U24 keeps the reviewed table colors and removes customization. |
| U24 | Front end | Fix leave card colors by status and remove color customization everywhere | Local review | Done | Tonni, 16 Dec | Fixed pairs on Overview and Leaves. Preserved all three table palettes. Three targeted browser checks and production build passed. Local only. |
| U25 | Front end | Soften the four leave status pairs on Overview and Leaves | Local review | Done | Tonni, 16 Dec | Muted sage, gold, rose and peach with lighter stage panels. Local only. |
| U26 | Front end | Compact tiles and detailed card view on Leaves | Local review | Done | Tonni, 16 Dec | Tile grid superseded by U27. |
| U27 | Front end | Replace the tile grid with a compact List on Leaves | Local review | Done | Tonni, 16 Dec | List is the default on Leaves. Switching to Cards retains the filter. Overview stays on cards. Local only. |
| U28 | Front end | Tighten Leaves List padding | Local review | Done | Tonni, 16 Dec | Rows and headers use 6px vertical padding. Desktop columns use 12px horizontal padding. Local only. |
| U29 | Front end | Open the records behind Overview totals and refine the four illustrations | Local review | Done | Tonni, 16 Dec | All four cards open matching records with links to the leave or cover plan. Counts and colors preserved. Local only. |
| U30 | Front end | Warm the Overview attention panel | Local review | Done | Tonni, 16 Dec | Soft tangerine header, warm border and white body. Local only. |
| U31 | Front end | Verify and share the reviewed dashboard and workspace changes | Branch review | Done | Tonni, 16 Dec | Reviewed U21–U30 for wip/redesign. Production build, 91 Playwright checks and four role checks passed. Ahmad reviewed, ran the 91 again and merged into `main` on 16 Dec. |
| U32 | Front end | Count only running cover in People "Cover hours" | 16 Dec | Done | Ahmad, 16 Dec | `lib/cover-hours.ts`, same rule as the API: approved, running today, plus duties kept in a phased return. |
| U33 | Front end | Stop the page moving sideways when a view grows (Leaves, List to Cards) | 16 Dec | Done | Ahmad, 16 Dec | The scrollbar's space is always reserved. Measured in Chrome with visible scrollbars. |
| U34 | Docs | Retake the README pictures and record the new colors in `DESIGN.md` | 16 Dec | Done | Ahmad, 16 Dec | Seven pictures retaken; the interview picture (real AI run, 14 Dec) kept. |
| A5 | Pitch | Name the first pilot after the Congress, honestly: one team to approach (a university department, an NGO finance team or one bank branch), who asked, when, and what was agreed. Do not claim a pilot that is not agreed | 14 Dec | Not started | | Our mentor asked for 2 to 3 lines on this in the submission |
| M1 | Evidence | Desk market research: competitors, target segment, market size (TAM, SAM, SOM), pricing, laws, a second country, local AI | 24 Dec | Done | Hasan, 21 Dec | `docs/MARKET-RESEARCH.md`. Market figures are ceilings at an assumed price; no buyer has confirmed anything |
| S1 | Pitch | Rebuild the deck around what is new (rules, maker-checker, return guard) and name the rival handover tools | 14 Dec | Not started | | |
| S2 | Pitch | Write the 3-minute pitch, choose the presenter and the Bangla and English mix, rehearse | 24 Dec | Not started | | |
| S3 | Pitch | Refresh the pitch video and thumbnail with the new features | 20 Dec | Done | Ahmad, 15 Dec | New video uploaded 15 Dec (https://youtu.be/Ci3E9ws1YRg), 2:59 for the 3:01 limit, voice by Hasan, screens from the offline build with prepared replies (said in the video). The thumbnail is still the November one with the older design |
| A1 | Admin | Join one finalist WhatsApp group; pick a free-transport boarding station on the dashboard if you want to ride | This week | Not started | | Per person |
| A2 | Admin | Email the mentor: ask what to strengthen and whether a 24 Dec package exists | Today | Not started | | |
| A3 | Admin | Ask the organisers whether a remote member can take part on Congress Day | This week | Not started | | |
| A4 | Admin | On 25 Dec: reset the demo data, wake the API, rehearse | 25 Dec | Not started | | |

## Known gaps

- The video does not show the 16 Dec workspace changes (status colors, List view on Leaves, clickable Overview totals).
- Shetu sends no email. The manager copies a cover link or sends the message from their own mail app; anyone who has the link can open it until it expires.
- Two browser tests of account switching (`shetu.spec.ts`, "signing out and in" and "the account menu switches") sometimes time out against `next dev` on a laptop, with and without recent changes; all 94 tests passed against a production build on 16 Dec.
- Change reports: a local run on 15 Dec read nine of nine checklist sentences as expected on the free Groq model, once each. Run `docs/change-report-checks.md` on the live app after release. A wrong match is possible; it is shown on the card and the manager can correct it. A report approved before this fix with no duty stays a record only.
- A title match works only when the duty title is written out in full.
- The server's day is UTC, so a leave is due back from 06:00 in Dhaka. There is no organization time zone.
- Saving spare hours locks the colleague, not the leave, unlike other plan edits.
- A newly reported duty or date change is recorded only; the manager is not led to the next step.
- A written duty's quote is checked to exist, not to support that duty.
- When a colleague's new leave conflicts with cover they already hold, rule R5 shows it on that plan, but nobody is told.
- A signing limit cannot be revised after the plan is approved.
- The scripted replies of the offline demonstration (`fixtures/replay/*/scripted.json`) cover only the steps of `docs/demo.md`; they were recorded from the free Groq model on 15 Dec with a few wrong words corrected by hand, and the files say so. `demo.ps1` has been run on this laptop with a network; run it with the network off before Congress Day.
- With `max_retries` at zero a rate-limited Groq now moves on to the next provider instead of waiting, so a second failure reaches Claude (paid) sooner.
- The browser keeps unsent text for the interview, change reports and handover questions in the tab's session storage; it is removed on sign-out. A request is given up after 90 seconds with a message that says the text is still there.
- Practice on shared data (`apps/web/src/lib/tour.ts`, `tour-guide.ts`, `components/tour.tsx`) signs in as demo accounts with the public demo password, so it works only where the demo accounts exist. The Bangla of the prepared return explanations is not validated by a Bangla reader, nor is the Bangla in `fixtures/replay/*/scripted.json`.
- Shared practice limitations: the guide polls every six seconds. The example can change between stages on shared data. Automated live-mode coverage uses a mocked health response. No timed user study yet.
- "Reset demo data" is HR-only and restores everything at once. The sample dates count from the day of the reset, so the demo needs another reset on 25 or 26 Dec, with the leader's yes. Do not reset it without that.
- `demo.ps1 -SkipBuild` has not been run with the network off.
- Only four interviews at three workplaces (E2), none in a bank, NGO, microfinance institution or university, and no covering colleague. In all three workplaces one senior person approves, while Shetu needs a second approver. The evaluation (D1) is on synthetic employees only, and its matches have not been checked by a person.
- Local models were measured (D1) and are much weaker than the hosted one; none has been used in the demo (D5).
- The video thumbnail still shows the November design.
- Free AI tiers have daily limits: heavy testing on 14 Dec used up the local Groq and Gemini keys. Do not run live evaluations on the demo's keys near Congress Day.
- On a phone the leave calendar opens at April, so today is off screen.
- The redesign has not been checked on a real phone, Safari or a projector (U6, U10).
- Some replay fixtures still say "her" (for example a bank-contact duty). New text uses "the employee" or "they"; fix old text when you touch it.
- The local development database can be older than the code; delete `apps/api/shetu.db` if the API reports a missing column.

## Open questions

Nobody on the team knows these yet. Write the answer under the question when you learn it.

- Is there still a separate final package on 24 Dec? Answered in part: the organisers said the submission can be updated until the 14th and the project can continue until the event day without changing it. Nothing was said about 24 Dec, so treat it as not existing.
- How long is the pitch? The event page says 3 minutes; earlier guidance said 5.
- Which judging group are we in, and are panels grouped by domain? The event page lists 11 domains; its awards FAQ says 10.
- Can a remote member take part on Congress Day?
- Who presents, and in which mix of Bangla and English?
- Is it fine to run the interview once on a local model, and whose laptop can run it?
- What is the feature freeze date? Until one is recorded in `docs/DECISIONS.md`, there is none.
