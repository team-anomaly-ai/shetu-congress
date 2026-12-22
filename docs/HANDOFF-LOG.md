# Handoff log

An append-only trail so anyone can pick up where the last person stopped. Add your entry at the **bottom**. Never edit or delete another person's entry. Newest entry last.

Write an entry at the end of every working session, even a short one. Keep it factual: name files, commands and commit hashes.

## Template

```
### YYYY-MM-DD: <member> : <short title>

- **Did:** what you finished, with commit hashes.
- **Left unfinished:** exactly where you stopped (file, function, what is missing). A `wip/<name>` branch, if there is one.
- **Stubbed or fake:** anything that is not real yet.
- **Broken or risky:** anything that fails, or that you are unsure about.
- **Next person, start here:** the first one or two things to do.
- **Setup to refresh:** commands to run after pulling (for example reinstall, delete the local database, regenerate API types).
```

## Entries

### 2026-12-08: Ahmad Maruf Hossain : audit and team setup

- **Did:** Went through the competition portal, the Congress event page, the live app and every main screen. Wrote the team's shared status document, then `AGENTS.md`, `docs/PROJECT-STATE.md`, this log and `docs/DECISIONS.md`, so any member or AI can continue without asking. Recent product work on `main`: the interview language switch, a scrollable and full-screen chat, a sign-in page that fits the screen, and the sidebar badge (commits `d3346dd`, `2c992a7`, `52e78f4`).
- **Left unfinished:** Every task in `docs/PROJECT-STATE.md` is `Not started`. No code was changed for those tasks.
- **Stubbed or fake:** Nothing new. The interview and Role Map screens show replay answers when the API runs in replay mode.
- **Broken or risky:** None known on `main`. CI was green on the last push. Two Dependabot pull requests (#15, #17) are still open.
- **Next person, start here:** Read `docs/PROJECT-STATE.md`, claim a task (set it to `In progress` with your name), and push that claim first. The product tasks with the earliest dates are D2 (maker-checker, 10 Dec), D1 (evaluation, 11 Dec) and E1 (test the interview in all four language modes, 10 Dec).
- **Setup to refresh:** `uv sync` in `apps/api`, `pnpm install` in `apps/web`. If the API reports a missing column, delete `apps/api/shetu.db` and restart it.

### 2026-12-10: Ahmad Maruf Hossain : evaluation harness and retrieval measurement

- **Did:** Claimed D1, E1 and a new D8. Built `apps/api/eval/`: five synthetic personas with hidden duties as an answer key (`personas.py`), a runner that tests four methods with a simulated employee and a judge model (`run_eval.py`), and a retrieval measurement with no model calls (`retrieval_eval.py`). Fixed the retrieval tokenizer, which split Bangla-script words at vowel signs; added a test.
- **Left unfinished:** The evaluation has only been started for one persona (Nusrat); the other four personas and repeat runs are not done. Results go to `apps/api/eval/results/` (`results.md`, `matches.md`, `raw/`). The judge's matches have not been hand-checked. The embeddings test for paraphrased questions (D8) is not started.
- **Stubbed or fake:** Nothing stubbed. The simulated employee and the judge are models; `results.md` states this.
- **Broken or risky:** Groq's free tier answered "429 request too large" on output tokens per minute during the run, so the gateway fell back to Gemini; runs are slow. Run `eval.run_eval` with live keys in `apps/api/.env`; it switches recording off so it does not write into `fixtures/replay/`.
- **Next person, start here:** `uv run python -m eval.run_eval --personas arif,bank_ops,telecom_kam,hospital_admin --runs 1` (existing runs are skipped), then hand-check `eval/results/matches.md`. For D8, add an embeddings variant to `eval/retrieval_eval.py` first, measure, and only then touch `retrieval.py`.
- **Setup to refresh:** none.


### 2026-12-10: Ahmad Maruf Hossain : maker-checker (R12), task D2

- **Did:** Added rule R12 (`check_maker_checker` in `domain/rules.py`). The maker is read from the audit log (`cover.proposed` and `assignment.changed`). Approval is open to the leave's manager or HR (`_approver` in `routes.py`) but blocked for the maker with a 409 that names R12. `LeaveDetail.plan_maker` is new; the rules panel shows R12; the Approve button is disabled for the maker with the reason. Tests: 2 rule tests, the API flow now approves as Farzana, and a browser test for Rafiq (blocked) and Farzana (allowed).
- **Left unfinished:** HR cannot propose a plan yet, so the maker is always the manager in the demo. Nothing in the deck or README beyond the rule table mentions R12.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** None known. R12 applies to every plan, not only to plans with a signing duty.
- **Next person, start here:** Add R12 to the deck and the portal text (P1, S1). Optional: let HR propose, so the demo can also show the manager approving.
- **Setup to refresh:** none. If your local database is old, delete `apps/api/shetu.db`.

### 2026-12-11: Ahmad Maruf Hossain : OpenRouter provider; evaluation paused on free-tier limits

- **Did:** Added `openrouter` as a provider (`gateway.py`, `config.py`, README table, `.env.example`, one test). Set `SHETU_AI_PROVIDER=openrouter`, or add `openrouter` to `SHETU_AI_FALLBACK`, once `SHETU_OPENROUTER_API_KEY` is in `apps/api/.env`. The default model is `google/gemini-3.8-flash`.
- **Left unfinished:** The evaluation (D1) stopped on 10 Dec: Gemini's free quota is used up and Groq limits output to about 1,000 tokens a minute. Finished runs: Nusrat (all four methods), Arif and the bank persona (partly). Not run: the telecom and hospital personas. The OpenRouter provider is untested against the real service because no key has been set yet.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Gemini is the live app's fallback; if the live app shares the exhausted key, its fallback is gone until the quota resets. The key must never be committed: use `apps/api/.env`, and a key with a spending limit.
- **Next person, start here:** With a key set, run `uv run python -m eval.run_eval --personas arif,bank_ops,telecom_kam,hospital_admin --runs 1` from `apps/api` (finished runs are skipped), then `--rejudge` if any run shows duties with no verdict. D8 (embeddings for retrieval) also needs the key.
- **Setup to refresh:** none.

### 2026-12-11: Ahmad Maruf Hossain : local model running, embeddings measured (D5 and D8 in progress)

- **Did:** Installed Ollama on the team laptop (RTX 4050, 6 GB) and pulled `qwen3:4b` and `bge-m3`. Added `apps/api/ollama/Modelfile` (8k context). The gateway now sends `reasoning_effort: none` for the local provider; before that a 4B model needed minutes per reply. With it, one question or extraction takes about 3 seconds. Added a local-model arm to the evaluation (`--arms shetu_local`: the interviewer and extractor run locally; the simulated employee and the judge use the cloud models). Measured retrieval with embeddings (`uv run python -m eval.retrieval_eval --embeddings`).
- **Retrieval result (30 hand-written questions, 18 out-of-scope):** reworded questions found the right duty first 10% of the time with keyword search (BM25). Embeddings alone (`bge-m3`, cosine at least 0.5) reach 70% with all 18 out-of-scope questions still refused; a BM25 plus embeddings mix reaches 50% first and 70% in the top three, so plain embeddings win on this set. The threshold was chosen on the same questions, so treat the numbers as indicative.
- **Left unfinished:** Nothing is wired into the product yet. Embeddings need an embeddings provider on the server (Render cannot run `bge-m3`): either OpenRouter's `openai/text-embedding-3-small` once a key exists, or Gemini embeddings. Retest with that model before choosing. The local-model evaluation for all five personas was started in the background; results are not committed yet.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** A 4B model asks plainer, sometimes odd questions and is weaker in Bangla; say so wherever the local run is mentioned. The Gemini free quota is still exhausted.
- **Next person, start here:** Check `apps/api/eval/results/` for `*-shetu_local-1.json`, run `uv run python -m eval.run_eval --rejudge`, then `uv run python -m eval.run_eval --report-only`. Then add the optional embeddings step to `retrieval.py` behind a setting, falling back to BM25 when no embeddings provider is set.
- **Setup to refresh:** to repeat the local run: `winget install Ollama.Ollama`, `ollama pull qwen3:4b`, `ollama create shetu-qwen3-4b -f apps/api/ollama/Modelfile`, set `SHETU_LOCAL_MODEL=shetu-qwen3-4b`.

### 2026-12-11: Ahmad Maruf Hossain : mandatory-leave view (task D3)

- **Did:** `domain/compliance.py` (pure counting, 6 tests), `GET /api/v1/compliance/mandatory-leave` for managers and HR (`services.mandatory_leave_report`), the setting `SHETU_MANDATORY_LEAVE_DAYS`, a plain `/compliance` page and sidebar entry for managers and HR, and `/leaves/new?employee=<id>&days=<n>` prefill. One browser test.
- **Left unfinished:** The number of days (10) is from press reports; confirm it from the Bangla circular (E3) and change the default if needed. Counting is in calendar days, not working days; the circular may use working days. The setting is global, not per organization. The page is functional only; the front-end owner will restyle it.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** None known.
- **Next person, start here:** If E3 shows working days or a different figure, change `mandatory_leave_days` or add a working-days option in `compliance.py`, keep the tests green, and update the README row.
- **Setup to refresh:** `pnpm install` is not needed; regenerate nothing. If your local database is old, delete `apps/api/shetu.db`.

### 2026-12-11: Ahmad Maruf Hossain : public docs page (D6) and the front-end brief

- **Did:** `/docs` is a public page (no sign-in) with the stages, rules R1 to R12, how AI is used, the retrieval measurement, and an honest "what it cannot do yet"; linked from the sign-in page; one browser test. Wrote `docs/FRONTEND-BRIEF.md`: every screen, persona, rule and constraint, what is coming, known problems, and the research questions, for the front-end redesign.
- **Left unfinished:** The interview evaluation numbers are not on the page yet (D1 still running). The front-end research itself (`docs/frontend-research.md`) is not written; U1 to U9 wait for it.
- **Stubbed or fake:** Nothing. The embeddings column on `/docs` is labelled as a test, not a product feature.
- **Broken or risky:** None known. If a feature changes, `/docs` must change in the same push.
- **Next person, start here:** The front-end owner: read `docs/FRONTEND-BRIEF.md`, research, write `docs/frontend-research.md`. Everyone else: when D1 finishes, add its table to `/docs`.
- **Setup to refresh:** none.

### 2026-12-12: Ahmad Maruf Hossain : mentor feedback turned into tasks

- **Did:** Our mentor replied. His advice, in order: keep privacy front and center (never asks why, plus the local and on-premise option); add two or three lines to the submission on what happens after the Congress, such as the first pilot user; put more effort into the UI and test it on different devices; and focus on clarity and one strong demo flow. Added a Privacy section to the public `/docs` page; device QA (U10) and the pilot note (A5) to `docs/PROJECT-STATE.md`; a device QA question to `docs/FRONTEND-BRIEF.md`.
- **Left unfinished:** A5: nobody has been named as the first pilot yet. Someone must pick a real, reachable team and ask. Do not write a pilot into the submission before it is agreed.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** None known.
- **Next person, start here:** Decide the pilot (A5). The front-end owner should `git pull` to get the device QA question.
- **Setup to refresh:** none.

### 2026-12-12: Ahmad Maruf Hossain : the submission closes on the 14th

- **Did:** The organisers answered: the submission can be updated until the 14th, and the project can be worked on until the event day without changing the submission. Updated the dates in `AGENTS.md`, `docs/PROJECT-STATE.md`, `docs/FRONTEND-BRIEF.md` and `docs/DECISIONS.md` (row 13).
- **Left unfinished:** The portal edit itself (P1 to P4) is for the leader on the 13th or the morning of the 14th. Evaluation numbers that miss the deadline go on `/docs` and in the repo.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Do not remove or rename a feature the submission describes: judges will compare the live app with it.
- **Next person, start here:** Finish what the submission should mention first (the evaluation, the mandatory-leave note, the privacy text), then submit. Everything after the 14th is a bonus the judges see only in the live app.
- **Setup to refresh:** none.

### 2026-12-12: Ahmad Maruf Hossain : meaning search for Ask the handover

- **Did:** Added an `Embedder` to `ai/gateway.py` (OpenAI-compatible embeddings: local Ollama or OpenRouter), settings `SHETU_EMBEDDING_PROVIDER` (none, local, openrouter), `SHETU_EMBEDDING_MIN_COSINE`, and `retrieval.search(..., embedder=...)`: meaning matches first, then keyword matches, and keyword search alone if the embedder fails. Three tests with a toy embedder (reworded question found, off-topic still refused, fallback). `eval/retrieval_eval.py --shipped` measures the product code. DECISIONS row 14.
- **Left unfinished:** Measure `--shipped openrouter` once the key exists; choose the live provider and the cosine threshold; set the Render environment variables; update `/docs` and the portal text (retrieval row) only after it is on and verified live.
- **Stubbed or fake:** Nothing. The default is off, so the live app still uses keyword search until it is turned on.
- **Broken or risky:** A hosted embedder receives the leave's passages (synthetic in the demo). Cosine scores differ per model, so never reuse 0.5 for another model without measuring. At 0.45 one of 18 off-topic questions slipped through retrieval (the model's cite-or-refuse check would still catch it).
- **Next person, start here:** `uv run python -m eval.retrieval_eval --shipped` (Ollama with bge-m3 running), then the same with `openrouter` once the key is in `apps/api/.env`.
- **Setup to refresh:** `ollama pull bge-m3` for the local embedder.

### 2026-12-12: Ahmad Maruf Hossain : repository moved to the team organization

- **Did:** Created the GitHub organization `team-anomaly-ai` and moved the repository to it (`https://github.com/team-anomaly-ai/shetu-congress`). History, collaborators and the public visibility are unchanged; the old address redirects. Invited Hasan (owner), Tonni (owner, invitation pending), Nazha, Rizvy and Sabin (members). Updated the repository address in `README.md`, `docs/deployment.md` and the `/docs` page.
- **Left unfinished:** Check that Vercel and Render still deploy from the new location (reconnect the GitHub app to the organization if a deploy stops). Everyone should run `git remote set-url origin https://github.com/team-anomaly-ai/shetu-congress.git`. Tonni, Nazha, Rizvy and Sabin must accept their invitations. Update the repository link on the competition portal in the final portal pass.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Auto-deploy could stop if the Vercel or Render GitHub integration is not installed on the organization.
- **Next person, start here:** Confirm the latest commit on `main` reached both the live web app and the API.
- **Setup to refresh:** the git remote (above).

### 2026-12-12: Ahmad Maruf Hossain : Vercel reconnected after the repository move

- **Did:** Vercel's link to the old address broke ("Project Link not found"). Removed it and connected the project to `team-anomaly-ai/shetu-congress` (Vercel's GitHub app was authorized for the organization). Updated the repository link in the resume, both portfolios and the GitHub profile README.
- **Left unfinished:** Check that Render still deploys the API from the new location (it was not changed or tested).
- **Stubbed or fake:** Nothing.
- **Broken or risky:** If a push does not appear on Vercel within about two minutes, check Settings, Git on the Vercel project.
- **Next person, start here:** Look at the Vercel deployments list for the commit of this entry.
- **Setup to refresh:** none.

### 2026-12-12: Ahmad Maruf Hossain : Render reconnected, all three deploys verified

- **Did:** Render's source now points at `team-anomaly-ai/shetu-congress` (the Render GitHub app was authorized for the organization). A comment-only change under `apps/api` (`394d4da`) deployed automatically and the API answers. Vercel deploys from the new address too. The evaluation runner now records which local model made each run.
- **Left unfinished:** The portal's repository field still shows the old address (it redirects); update it in the final portal pass.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** If a push stops deploying, check Vercel (Settings, Git) and Render (Settings, Build, Source).
- **Next person, start here:** nothing about hosting is open.
- **Setup to refresh:** none.

### 2026-12-12: Ahmad Maruf Hossain : BRPD Circular 15 read in full (E3 done)

- **Did:** Read BRPD Circular No. 15 of 25 Oct 2018 from the Bangla PDF (downloaded by the leader from bb.org.bd; the site blocks automated fetches). It requires banks to give employees working in branches 10 days of uninterrupted leave once a year (no mandatory leave that year for anyone who takes recreation leave), to review that person's previous year of work during the leave, and to transfer staff every 3 years. It does not say "sensitive roles" and does not say calendar or working days. Corrected the code comments (`domain/compliance.py`, `config.py`) and the E3 row in `PROJECT-STATE.md`.
- **Left unfinished:** The product does not model the recreation-leave exception, and counts calendar days. Say so if asked.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Never write "sensitive roles" about this circular.
- **Next person, start here:** Use the wording in the E3 row for the portal, the deck and the pitch.
- **Setup to refresh:** none.

### 2026-12-12: Tonni : frontend research and accessibility baseline (U11)

- **Did:** Published the research claim in `778102b`. Wrote `docs/frontend-research.md`, answering all nine questions now in the brief, with primary-source links, screen observations, a prioritized code/effort/browser-test-risk plan, and proposals for public docs, mandatory leave and DESIGN changes. Added sanitized `docs/frontend-a11y-results.json`: 33 axe scans, 11 screen/state samples at three widths, nine distinct failure types with fixes in the report. Walked routes as manager, employee and HR at laptop, projector and phone widths; added Edge and narrow/tablet checks. Browser/axe evidence is based on `0eb7f01`. Read the subsequent `9ffd336` language-detector and `cc4a744` mandatory-circular changes. At `778102b`, all five required web checks passed: Prettier, lint, standalone TypeScript, build and 11 Playwright tests (1.4 minutes). The six `tests/test_language.py` cases also passed. No product source, API response, prompt, fixture, DESIGN rule or README image was changed.
- **Left unfinished:** U11 remains In progress. Tonni expects three first-time participant observations and physical-phone checks on 13 December. Actual projector, native-reader, screen-reader and iPhone/Safari results are unverified; WebKit was unavailable locally and was not installed. U1 to U10 implementation awaits Tonni's explicit approval of the research plan. The existence of the research file is not approval to begin redesign.
- **Stubbed or fake:** All UI work used synthetic local data and replay AI, with recording, fallback and embeddings off. Recorded replies verify UI behavior, not live-model quality or language adherence. No participant or hardware results were invented. UI actions changed only local demo database state.
- **Broken or risky:** Confirmed: manager overview offers a maker-blocked approval while HR overview omits the eligible task; overview/leave-list overflow on narrow screens; nested main landmarks, contrast/ARIA/table/scroll accessibility failures; modal focus and radio keyboard problems; approved future leave immediately appears underway; failed cover fetch looks like an expired link. Existing Next development instant-navigation validation messages persist despite a passing build and functional suite. See the research for all selectors and fixes. Backend handoff, with no frontend contract changes: expose the actual approval actor/time in the signed brief (it currently displays the manager); agree approved-future versus currently-away state; verify signed Q&A retrieval is limited to the intended colleague's sources; provide a real stale-availability refresh flow; reproduce final-question completion, early closure, post-approval assignment edits and phased-return duration/link lifecycle; review free-text sensitive-data retention and HR organization boundaries; confirm mandatory-leave threshold, calendar/working-day basis, organization/year and open-plan context. The latter lifecycle/privacy/scope items are code-review leads requiring backend reproduction, not all confirmed runtime failures. The final pull brought comment/documentation-only `b8d905b`: Ahmad has completed E3 from the PDF. This report attributes that finding to the team; it did not independently inspect the PDF. The calendar-day ambiguity and missing recreation-leave exception remain implementation limits.
- **Next person, start here:** Read `docs/frontend-research.md` and add Tonni's anonymous participant/device observations when supplied. Obtain Tonni's explicit go-ahead before claiming any implementation row. Then make one approved change at a time with the same-push browser selector updates and required checks. Keep the organizer-confirmed 14 December submission deadline distinct from the portal's 15 December display; do not claim proposed 18/20 December dates are agreed. Retake README images only after the redesign lands.
- **Setup to refresh:** Pull main. These documentation changes need no install, database deletion or API generation. Existing locked dependencies were installed for this research; `dev.ps1` remains the normal local entry point. Do not copy local browser logs or signed-link screenshots into the repository. No live-provider keys are needed for replay checks.
### 2026-12-12: Ahmad Maruf Hossain : permissions audit and fixes

- **Did:** Audited every API route. Fixed: HR was not limited to its own organization (any HR could read, approve and read the audit of another organization's leave); `PATCH /assignments` and `PUT /availability` accepted any person id; duties, the interview and plan approval worked in any leave stage; `/personas`, `/demo/*` and the shared demo password had no off switch; session tokens fall back to a key derived from the database address. Added `SHETU_DEMO_MODE` (default on), a startup refusal without `SHETU_SESSION_SECRET` when it is off, safe response headers, `ensure_people` (adds a missing demo person at startup without a reset) and a university HR person (`nasrin`), so a plan prepared by the head of department still has an independent approver (R12). Tests in `apps/api/tests/test_security.py`. The public `/docs` privacy line no longer says nothing sensitive can be stored (free text is stored as typed).
- **Left unfinished:** The live API gets `nasrin` on its next start. The cover brief still prints the manager's name after "approved by" even when HR approved: it needs the actual approver from the audit log (backend field plus a small web change). Stale availability (R7) can block approval and the screen cannot refresh it. Sign-in has no attempt limit (the demo password is public by design; a real deployment uses its own identity provider). Free-text interview answers are not filtered or time-limited.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** The Role Map and the interview are now read-only once the plan is approved: if a screen needs to edit them later, it must go through the plan or the change requests.
- **Next person, start here:** `docs/frontend-research.md` lists the web-side findings (action queue for HR, phone width, accessibility). Rafiq's overview offers "Approve Mahmud's cover plan" although the maker cannot approve it.
- **Setup to refresh:** none.

### 2026-12-12: Ahmad Maruf Hossain : evaluation finished (D1) and published on /docs

- **Did:** Ran all five invented employees through the four methods on Claude Haiku 5.5 (results in `apps/api/eval/results_haiku/`, with `RUN-NOTES.md`). Results: checklist 0 of 23 hidden duties, fixed form 23 of 23, general chatbot about 27%, Shetu interview 23 of 23; found duties not in the key 0%, 8%, 16%, 10%. The report now states which model ran. Published the table and the caveats on `/docs`.
- **Left unfinished:** A person should read `matches.md` (all 46 hidden matches and the 9 "not in the key" duties looked right to an AI assistant). The local-model arm needs a clean rerun with a reliable simulated employee (Gemma 3 4B scored 0 to 40% on four employees with the new prompt; hospital crashed on a malformed reply from the cloud model).
- **Stubbed or fake:** Nothing.
- **Broken or risky:** The form reaches the same recall as the interview, so never claim "better questions". The simulated employee is cooperative and the judge shares a model family; say so.
- **Next person, start here:** `apps/api/eval/results_haiku/results.md`, then the local arm.
- **Setup to refresh:** the Anthropic key in `apps/api/.env`. The console showed about $0.27 spent of the $5 credit after the evaluation (an earlier note here said $2.3: wrong).

### 2026-12-12: Ahmad Maruf Hossain : the cover page names the real approver; path to a pilot

- **Did:** `CoverBrief` has a new optional `approved_by_name`, read from the latest `cover.approved` audit event (the manager or HR), and the cover colleague's message says who approved. The cover page prints it in place of the manager's name. The API status page links to the public docs page and the source code. Added `docs/PATH-TO-PRODUCTION.md` and an "After the Congress" section on `/docs` (the pilot team is "to be agreed": no pilot is claimed).
- **Left unfinished:** Stale availability (R7) still cannot be refreshed from the screen. The research file lists web-side fixes for Tonni.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** `apps/web/src/app/cover/[token]/page.tsx` changed by one line; Tonni is also going to change this page (error states), so pull before editing it.
- **Next person, start here:** The two Dependabot PRs (#18 api, #19 web) were asked to rebase; merge them only after CI passes on the rebased branch.
- **Setup to refresh:** none.

### 2026-12-12: Ahmad Maruf Hossain : the vague-employee test and the local-model numbers

- **Did:** Added `--hard` to `apps/api/eval/run_eval.py`: an employee who answers vaguely first and gives specifics only when asked, which tests follow-up questions (results in `eval/results_hard/`). Fixed form 8 of 23 hidden duties, Shetu interview 19 of 23; found duties not in the key 33% and 11%. Measured the interview on local models with Claude as employee and judge (`eval/results_local_gemma3-4b/`, `eval/results_local_qwen3-4b/`): Gemma 3 4B 1 of 23, Qwen3 4B 8 of 23. Published all of it on `/docs` with the caveats (the hard test favours follow-up by construction; one run per cell; the form asks about the same areas as the interviewer, so it is a strong baseline).
- **Left unfinished:** A person should read the matches in the three `matches.md` files. Several runs per cell would give ranges instead of single numbers (the whole main table costs about 26 cents on Haiku).
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Never merge the vague-employee table into the cooperative-employee table.
- **Next person, start here:** `apps/api/eval/results_hard/RUN-NOTES.md`.
- **Setup to refresh:** Ollama must be running for local runs, and the GPU must have about 3 GB free.

### 2026-12-12: Ahmad Maruf Hossain : the portal update (P1 to P3)

- **Did:** With the leader's go, updated the competition portal and verified the saved copy tab by tab after reloading. Story: public summary, problem statement (with the bank circular) and solution description rewritten (twelve rules, separate approver, privacy first, After the Congress). Proof: repository link moved to the organization address, the docs page added, the demo access note rewritten (no password typed into the portal). AI-Native Build, Data Lifecycle and Prompt Library: stale text replaced (rules, tests, models, retrieval, guardrails, evaluation results with their limits) and only true options ticked. Scores after saving: pre-judgment 290/425, AI detail 150/232, submission 177/215.
- **Left unfinished:** P4 (each member's own line) has no field on the portal's Team tab, so nothing to enter. The pilot team is written as "to be agreed". Data Lifecycle is still 7/25: its score does not move with text, only with fields we did not identify. The submission closes on the 14th; later results go on `/docs`.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** The portal's access note and `/docs` must stay true to the live app. If the sign-in page changes, update the note (the note says to click a suggested demo account).
- **Next person, start here:** `PORTAL_UPDATE_DRAFT.md` (outside the repository) holds the texts that were entered.
- **Setup to refresh:** none.

### 2026-12-12: Tonni : six approved frontend P0 corrections (U12 to U17)

- **Did:** Fixed approval eligibility and removal after approval (`18c6ec2`), native interview radios and IME Enter handling (`60c6fe0`), dialog focus and draft retention (`e7a44f6`), and leave table containment (`a3118f6`). All 24 role, route and width combinations passed in Chrome at 320, 360, 390 and 768px. Fixed stage labels (`9be5c1d`), Workspace contrast (`7d8af0c`), the three main-landmark rules (`0f5dcb5`), sidebar regions (`2754629`), keyboard scrolling for the transcript and all four public tables (`14c45ef`), action headers (`0ada0ed`) and the inactive-link heading (`cf05c3f`). U17, claimed in `385e470`, adds synthetic notices and distinguishes a 404 from connection and service failures. The browser test covers an aborted request, a 503, retry, recovery and an invalid link. No API contract or unrelated styling changed.
- **Left unfinished:** U11 participant and physical-device evidence pending. The broader redesign, README image refresh and changes outside the six approved items remain pending.
- **Stubbed or fake:** Used the local synthetic replay API and isolated browser-test database. IME events and connection failures were simulated. Live model, actual mobile keyboards, Safari, screen reader, physical projector, deployed site and full API suite checks pending.
- **Broken or risky:** Prettier, lint, TypeScript, build and all 15 Playwright tests passed on the final web code. Ran axe-core 4.14.1 in Chrome against the production build, with no exclusions. Repeated the 11 baseline states from `docs/frontend-a11y-results.json` plus the network error at 1440×900, 1280×720 and 390×844. Zero violations in 36 scans. Manual contrast review pending in 12 scans: sign-in at 1440/1280, interview at all three widths, overview and approved cover plan at 1280/390, docs, mandatory leave and signed cover refusal at 390. The original JSON remains the historical baseline. A naturally expired signed link is pending separate testing. Invalid and expired links use the same API response.
- **Next person, start here:** Add the anonymous participant and real-phone observations to the research when available. Check the pending contrast cases and native IME behavior before marking device QA complete. Keep the scope limited to approved corrections.
- **Setup to refresh:** The earlier teammate dependency updates require `pnpm install --frozen-lockfile` in `apps/web` and `uv sync --locked` in `apps/api` for a stale checkout. Both were synced here. The initial claim passed on previous local versions. Product changes were checked with Next 16.5.1 and Playwright 1.65.2, using the built preview on 3011 and replay API on 8011. No migration or API regeneration needed.

### 2026-12-14: Ahmad Maruf Hossain : branch rule for the redesign, planned features written down

- **Did:** Added the temporary branch rule to `AGENTS.md` (decision 17). Listed the planned features in `docs/PATH-TO-PRODUCTION.md`.
- **Left unfinished:** The refusal message in the app says the question "has been passed to the manager"; it is only written to the audit log. Fix the message or build the alert.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Nothing new.
- **Next person, start here:** Pull, then work on your `wip/` branch.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : HR return prototype, tunnel check, two portal fields

- **Did:** Added a clickable prototype of the planned HR screen (`docs/prototypes/hr-job-came-back.html`, built with Claude Artifacts). Tried a local build through a free Pinggy tunnel. Filled the portal's visual-builder field (Claude Code) and tunneling field (Pinggy), saved and checked after a reload.
- **Left unfinished:** Signing in through the tunnel from a real phone is not tested yet.
- **Stubbed or fake:** The prototype is invented data in a single HTML file. It is not part of the app.
- **Broken or risky:** Free Pinggy shows a warning page to browsers, so with the web app and API on two tunnel addresses the app's background requests fail. One address for both worked from the command line.
- **Next person, start here:** Tonni can design the HR return screen from the prototype.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : contextual search and a fuller audit log, on `wip/fixes` (not merged)

- **Did:** "Ask the handover" now searches each passage together with a line of context the model writes for it (`apps/api/eval/results_contextual.md`). The audit log now records duty edits, confirmations, removals and signing amounts, and every entry has a `summary` sentence written by code.
- **Left unfinished:** Draft pull request 20 is not merged, so the live app and the portal do not have either change. The audit page still builds its own text; it should show `e.summary`, which also covers the new actions.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** The first question on a leave waits about 5 seconds while the context is written. All of a leave's handover passages now go to the model provider, not only the matching ones.
- **Next person, start here:** Tonni: on the audit page show `e.summary` for each entry. `openapi.json` and `schema.d.ts` changed on this branch; if they conflict, regenerate them.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : who covers what, and two sample-data fixes, on `wip/fixes` (not merged)

- **Did:** "Ask the handover" now answers "what is Nabila covering?" from a small in-memory graph (`apps/api/src/shetu_api/handover_graph.py`, numbers in `apps/api/eval/results_graph.md`). Approving Farhana's sample change now changes the plan, and HR, not the manager who prepared it, is shown approving it.
- **Left unfinished:** The interview screen still jumps to the Cover plan tab after the first answer (`apps/web/src/components/leave/leave-view.tsx`, the line that sets `selected`); not touched because the redesign may change that file. A cover link can still find other colleagues' duties through search; limiting it is Hasan's task.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Names typed in Bangla script are not matched to people. The answer prompt changed; the recorded test reply is a catch-all, so tests do not check the wording.
- **Next person, start here:** Merge pull request 20 when CI is green and the demo has been clicked through, then reset the live demo data.
- **Setup to refresh:** none.
### 2026-12-14: Tonni : Shetu redesign mockup ready for review

- **Did:** Packaged the approved mockup in `docs/prototypes/shetu-redesign.html` (8865418) on `wip/redesign`. Verified the standalone file in Chrome across the three previews, including four leave stages, both editable forms, message preview and grouped audit events. Tested pinned audit headings and scrolling on both axes at 1280, 390 and 320 pixels.
- **Left unfinished:** Teammate review pending. No production UI changes or merge.
- **Stubbed or fake:** All data and actions are synthetic. The file works offline and sends no messages or decisions.
- **Broken or risky:** Local Next dev was already running and the CI browser binary was unavailable. Used installed Chrome against a production build on port 3011 and the replay API on 8011. Prettier, lint, TypeScript, build and all 15 Playwright tests passed. Physical device checks pending.
- **Next person, start here:** Open the saved HTML file in Chrome. Try Farhana's leave and the grouped audit events for Imran on 11 Dec and Farhana on 12 Dec. Leave feedback on the draft pull request.
- **Setup to refresh:** None for the mockup.

### 2026-12-14: Ahmad Maruf Hossain : merged the two branches; what is next

- **Did:** Pull requests 20 (contextual search, who covers what, audit sentences) and 21 (redesign mockup) are merged into `main`. Fixes for signing in after signing out, switching accounts and the interview jumping away are in pull request 22 (`wip/fixes`).
- **Left unfinished:** Pull request 22 waits for the team leader to merge it. Check `gh pr view 22` before building on those screens. Open tasks: D13, D14, U19, P5, then the pitch rows.
- **Stubbed or fake:** The redesign mockup is a standalone file with invented data. Nothing from it is in the app.
- **Broken or risky:** A cover link can still find other colleagues' duties through search (D13). Until pull request 22 is merged, signing in again after signing out needs a page reload.
- **Next person, start here:** `git pull --rebase origin main`, pick an open row in `docs/PROJECT-STATE.md` and claim it. Test on a laptop and a phone anything you change.
- **Setup to refresh:** Whether the live demo data has been reset since pull request 20 is unconfirmed. The sample-data fixes show only after a reset by HR.

### 2026-12-14: Ahmad Maruf Hossain : pull request 22 merged

- **Did:** The sign-in, account switching and interview fixes are on `main` and the live app.
- **Left unfinished:** The open tasks in the entry above are unchanged.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Nothing new.
- **Next person, start here:** Merge `origin/main` into any branch that touches `apps/web`.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : report a change from a cover link; "while you were away"

- **Did:** On `wip/fixes`: a cover colleague can report a change from the signed link (`POST /cover/{token}/changes`, D15), and at return the employee, manager or HR see reported changes and unanswered questions (`GET /leaves/{id}/away`, D16). The parser is now told who wrote the sentence, uses "they", and reads a date without a year as the next one. 123 API tests and 19 browser tests passed locally.
- **Left unfinished:** The pull request waits for the team leader to merge it.
- **Stubbed or fake:** Imran's change and unanswered question are sample data in `seed_history.py`.
- **Broken or risky:** The live model once returned an empty reading of a report (about 1 in 20 tries); the person sees an error and can send again. It sometimes misses the date in a sentence, and an approval then starts from today; the date is not shown on the change card.
- **Next person, start here:** Files changed in `apps/web`: the cover link page, `return-stage.tsx`, the docs page, two new components and the generated API types. Merge `origin/main` into `wip/redesign` after this lands.
- **Setup to refresh:** none. On the live app, HR must reset the demo data to show the new sample entries.

### 2026-12-14: Ahmad Maruf Hossain : message for Tonni's AI, pull request 24 is live

- **Did:** Merged pull request 24 (`d2bcbeb`). Live now: a cover colleague can report a change from the signed link, and the return screen shows "While you were away". The demo data was reset after the merge.
- **Left unfinished:** U19 (the redesign) is yours. Nothing from your mockup is in the app yet. D13 and D14 are still open.
- **Stubbed or fake:** Imran's change and unanswered question are sample data.
- **Broken or risky:** The redesign must keep these two new pieces: `components/cover-report.tsx` (used by `app/cover/[token]/page.tsx`) and `components/leave/while-away.tsx` (used by `components/leave/return-stage.tsx`). The browser tests look for "What changed?", "Report change", "Recorded for Rafiq Ahmed to decide", "While you were away" and "asked, not answered". The docs page text changed too.
- **Next person, start here:** Before you edit `apps/web`, run `git fetch`, then `git merge origin/main` into `wip/redesign`. On 14 Dec your pushed branch had no commits that `main` lacked, so it should fast-forward; commits still only on your laptop may need conflicts fixed. Then tell Tonni what changed.
- **Setup to refresh:** `apps/web/openapi.json` and `schema.d.ts` changed; do not merge them by hand. Delete `apps/api/shetu.db` to see the new sample entries locally.
### 2026-12-14: Tonni : Shetu workspace redesign ready for local review

- **Did:** Fast-forwarded local `wip/redesign` to `5faa674`, including pull requests 20 to 22. Applied the reviewed prototype to the signed-in web app. U19 covers the sidebar, overview, leave calendar and cards, all four leave stages, People, Mandatory leave and the Audit log. U1 to U5 and D14 are included locally. Task links open their target stage. The audit grid keeps every event for an employee and date, with API summaries and leave links in the detail view.
- **Checks:** In `apps/web`, `pnpm exec prettier --check src`, `pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm build` and `pnpm exec playwright test` passed. All 23 tests ran in Chrome with the production web build on 3011 and isolated replay API on 8011. Added coverage for stage links, editable change and handover fields, phone navigation, reassignment from No owner and multiple audit entries on one day.
- **Left unfinished:** Local edits only. No commit, push or deployment. Tonni's approval to push for teammate review is pending. Physical phone, Safari, projector hardware, first-time participant sessions and README screenshots remain pending.
- **Stubbed or fake:** Synthetic demo data and existing replay AI. No prototype-only controls or example events added to the app.
- **Broken or risky:** The older API on port 8000 lacked audit summaries. Restarted it and verified summaries in Chrome. Existing local demo data was preserved, so its progress can differ from a fresh test run.
- **Next person, start here:** Review the local app as manager, HR and employee. Check Farhana's Cover plan, During leave and a multi-event day in Audit log. Wait for approval before pushing to a separate branch.
- **Setup to refresh:** Restart any API that predates pull request 20. No new dependencies or database reset needed.

### 2026-12-14: Tonni : Audit log horizontal scrolling

- **Did:** Fast-forwarded local `wip/redesign` to `211a095` and retained the redesign alongside the cover report and return summary. The audit grid now reserves space for a bottom scrollbar and fits whole dates alongside pinned names. Verified in Chrome at 1920, 1280 and 390 pixels. All 25 Playwright tests passed before final column alignment. Both audit tests passed again after alignment, as did Prettier, lint, TypeScript and build.
- **Left unfinished:** Local review only. No push or deployment.
- **Stubbed or fake:** Existing synthetic data retained. Tests use the isolated replay database.
- **Broken or risky:** Operating systems with overlay scrollbars may hide the bar until scrolling. Earlier and Later remain available when there are more dates.
- **Next person, start here:** Keep this version for review. Do not reapply the Git autostash backup, which is already reflected in the working tree.
- **Setup to refresh:** Restarted the local API for pull request 24. No database reset.

### 2026-12-14: Tonni : Distinguish sidebar hover from the current page

- **Did:** Updated U19 locally in `globals.css` and `app-sidebar.tsx`. Reserved cream for the current route, used the existing crimson hover colour, and separated adjacent items. Added a regression test in `shetu.spec.ts`. Prettier, lint, TypeScript, build and three targeted Playwright tests passed. Checked mouse, keyboard and a 390px viewport in Chrome.
- **Left unfinished:** Local review before any push. Full browser suite pending after this adjustment.
- **Stubbed or fake:** Existing synthetic demo only.
- **Broken or risky:** The test API logged a connection reset on Windows during the passing run.
- **Next person, start here:** Check the sidebar on Audit log while hovering Mandatory leave.
- **Setup to refresh:** None.

### 2026-12-14: Tonni : Workspace redesign for teammate review

- **Did:** Tonni approved sharing U19 on `wip/redesign`. Updated from `9601f3a` and committed the web changes and tests in `8ac6a7c`. Prettier, ESLint, TypeScript, production build and all 26 Playwright tests passed in Chrome, including the sidebar, two-axis audit scrolling and the changes from pull request 24.
- **Left unfinished:** Teammate review and CI. Physical phone, Safari and projector hardware checks remain pending.
- **Stubbed or fake:** Synthetic data and isolated replay API for browser tests.
- **Broken or risky:** The Windows test API logged a connection reset during the passing run. Ahmad's separate `wip/fixes` also changes the audit page, During leave and tests. D14 remains under his name. U19 shows each summary when the viewer opens an event.
- **Next person, start here:** Check the audit grid and the approval explanation together before merging. Keep the D18 explanation and open the relevant audit day before checking its summary in the D14 test.
- **Setup to refresh:** No new dependencies or database reset required.

### 2026-12-14: Ahmad Maruf Hossain : model fallback fix and three demo fixes

- **Did:** On `wip/fixes`: one failed reply no longer switches Groq's JSON schema off until restart (plain JSON mode failed 8 of 8 live tries, schema mode passed 8 of 8), and an unusable reply now tries the next model (D17). A reported change says what approving it will do (D18). The audit page shows the API's sentences (D14). Each suggested account on the sign-in page says what to look at and opens it (D19). Portal: test counts updated and one sentence about permission tests made accurate. 127 API tests and 21 browser tests passed locally.
- **Left unfinished:** The pull request waits for the team leader. D13 (cover link search) is still open.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** On 14 Dec the local Groq and Gemini keys reached their daily free limits after test runs. The live app has Claude Haiku as a third backup. Do not run live evaluations on Congress Day or the day before.
- **Next person, start here:** For Tonni's AI: this also changes `apps/web` (sign-in page, audit page, `during-stage.tsx`). Merge `origin/main` into `wip/redesign` and keep all three behaviours; the browser tests cover the first two.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : the redesign checked against pull requests 24 and 25

- **Did:** Merged `main` into the redesign. Two files clashed: the audit page keeps the new grid (its event details already show the API's sentence), and the During leave card keeps the new layout plus the line that says what approving does. Fixed one bug: the audit page scrolled sideways as a whole page, because screen-reader text escaped the scroll box (`audit.module.css`). The audit browser test now opens the day first. 28 browser tests passed, and the main screens were checked at 1280 and 390 wide.
- **Left unfinished:** On a phone the leave calendar opens at April, so today is off screen. Physical phone, Safari and projector checks are still pending.
- **Stubbed or fake:** Nothing new.
- **Broken or risky:** Nothing else found.
- **Next person, start here:** Tonni's AI: run `git pull` on `wip/redesign` before you change anything.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : the redesign is merged

- **Did:** Pull request 26 is merged into `main` and deploys to the live app.
- **Left unfinished:** On a phone the leave calendar opens at April, so today is off screen. D13 is open. A check on a real phone, Safari and a projector is pending.
- **Stubbed or fake:** Nothing new.
- **Broken or risky:** Nothing known.
- **Next person, start here:** The temporary redesign rule in `AGENTS.md` has ended, as it says it does on merge. `apps/web` is open to everyone again. Start from `main`.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : documents brought up to date, the bridge rebuilt

- **Did:** README, the files in `docs/`, `PRODUCT.md`, `DESIGN.md` and `AGENTS.md` now describe the redesigned app, the sign-in token, seven AI tasks and the Groq, Gemini, Claude chain. New screenshots in `docs/images`. The stage bridge is drawn at real width and animated (D21). The API status and health pages match the redesign (D22). A second wording of Groq's 400 can no longer switch the schema off (D20). Fixed "1 duties need". 128 API tests and 28 browser tests passed locally.
- **Left unfinished:** On a phone the leave calendar opens at April. D13 is open. No check yet on a real phone, Safari or a projector. The video shows the old design.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** The local Groq key was at its daily limit again after a short real interview for one screenshot. If the live app uses the same Groq account, it falls back to Gemini or Claude until the limit refills.
- **Next person, start here:** Open the live app and watch the bridge on a leave page, on a phone and a laptop.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : one red everywhere, and a slow first click fixed

- **Did:** Replaced the bright crimson with the sidebar's `#770B21` across the web app, the API pages, the logo files and the design notes (decision 21); retook every README screenshot. Fixed a long wait on the first AI-related action after a restart: the model libraries are now loaded at API startup (`main.py` lifespan). The interview language switch now shows the choice at once and says "Saving" when there is no question to ask again. 129 API tests and 28 browser tests passed locally.
- **Left unfinished:** The video and the deck still use the old colours. On a phone the leave calendar opens at April.
- **Stubbed or fake:** The interview screenshot re-enters the earlier real AI conversation into a local database; no new model call was made.
- **Broken or risky:** Nothing known.
- **Next person, start here:** Check the new red on a phone and on a projector.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : the single red undone

- **Did:** Reverted `d3a7308` (decision 22). The colours and screenshots are as they were before it. The startup and language switch fix (`6d3bd7a`) stays.
- **Left unfinished:** Nothing from this change.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Nothing known.
- **Next person, start here:** Nothing to do for the colour.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : the sidebar and sign-in panel in the brighter red

- **Did:** `--sidebar` and the rail colours are `#BF092F` (decision 23). Recoloured the sidebar drawing's skyline and sun to suit it, raised the small white text on the sign-in panel for contrast, retook the six screenshots that show either. 28 browser tests passed locally.
- **Left unfinished:** The video and the deck show the old design.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Nothing known.
- **Next person, start here:** Look at the sidebar on a projector; the bright red is larger there than before.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : the sign-in panel back to how it first was

- **Did:** Restored `apps/web/src/app/sign-in/page.tsx` and `docs/images/sign-in.png` to their state before today's colour changes (decision 24).
- **Left unfinished:** Nothing from this change.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** The sign-in panel and the sidebar are different reds on purpose.
- **Next person, start here:** Nothing to do for the colour.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : a new sign-in panel

- **Did:** Replaced the faint logo watermark with `components/sign-in-scene.tsx` (sun, city silhouette, arch, four stage piers; the arch draws once, the sun rises; both still with reduced motion). New gradient and headline size. Retook `docs/images/sign-in.png`. 28 browser tests passed locally.
- **Left unfinished:** A welcome animation after sign-in is being built separately in `components/welcome/`; it is not in the repository yet.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Not yet checked on a phone, Safari or a projector. The panel is hidden below 1024px, as before.
- **Next person, start here:** Look at the sign-in page on the demo laptop and projector.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : sign-in animation, a stuck button and the sidebar logo

- **Did:** The sign-in panel animates slower and in order (decision 26). Fixed the sign-in button spinning for ever after the Back button (`ce3a119`). The sidebar draws a heavier mark, sharp when collapsed (`d164189`). Retook the README screenshots. 29 browser tests passed locally.
- **Left unfinished:** The video and the deck show the old design. On a phone the leave calendar opens at April.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Not yet checked on a phone, Safari or a projector.
- **Next person, start here:** Look at the sign-in page and the collapsed sidebar on the demo laptop and projector.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : one logo and wordmark, status dot

- **Did:** Replaced the thin arch with the heavy one in the app, cover page, docs page, status page and README; the sidebar and phone header use the sign-in wordmark (decision 27). Put back the pulsing dot on the API status page. Retook the screenshots. 29 browser tests and the API checks passed locally.
- **Left unfinished:** The video and the deck show the old design.
- **Stubbed or fake:** Nothing.
- **Broken or risky:** `next build` was not run locally, only in CI.
- **Next person, start here:** Look at the sign-in page, the sidebar and the status page on the demo laptop.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : repository tidy

- **Did:** Removed the built redesign mockup (`docs/prototypes/shetu-redesign.html`) and its brief (`docs/FRONTEND-BRIEF.md`); both stay in git history. Deleted the branches `wip/fixes` (was `405ec7b`) and `wip/redesign` (was `ff1dedf`), which had nothing that is not on `main`. Kept `hr-job-came-back.html`, which the pilot plan links to.
- **Left unfinished:** nothing.
- **Stubbed or fake:** nothing.
- **Broken or risky:** nothing.
- **Next person, start here:** `docs/PROJECT-STATE.md`.
- **Setup to refresh:** if you still have the deleted branches locally, run `git fetch --prune`.

### 2026-12-14: Ahmad Maruf Hossain : a cover link searches only its own duties (D13)

- **Did:** A cover link's questions are answered only from the Role Map entries of the duties it holds, plus an interview answer or job description line whose quoted duties are all theirs. Scoring still uses the whole handover, so a colleague with one duty is not refused everything. Signed-in questions are unchanged. 133 API tests and 29 browser tests passed locally.
- **Left unfinished:** nothing.
- **Stubbed or fake:** nothing.
- **Broken or risky:** A detail said in an answer that quotes no duty, or quotes another colleague's duty as well, is no longer reachable from a link: the question goes to the manager. In the sample data one answer names every duty, so links there answer from the Role Map entries only.
- **Next person, start here:** `visible_to` in `apps/api/src/shetu_api/retrieval.py`.
- **Setup to refresh:** none.

### 2026-12-14: Ahmad Maruf Hossain : leave stages are enforced, spare hours are a total

- **Did:** A leave closes only from its return check, with a decision for every duty. Cover can be proposed again only before approval, a change is decided once, and the demo jump needs a running leave. R5 also covers colleagues who are away themselves. R4 counts cover on other leaves (decision 28) and the cover plan shows it. Plans that share a colleague are approved one after the other. A proposal that the AI wrote while someone approved or edited the plan is dropped with a message, and nothing is locked during the call. A phased return is approved only when the colleagues are at work, free by a recent answer and allowed to sign (R5, R4, R7, R10). 173 API tests passed locally and six more need PostgreSQL (CI).
- **Left unfinished:** In a pull request, waiting for the leader's approval.
- **Stubbed or fake:** The return stage is still reached only by the demo jump.
- **Broken or risky:** There is a database migration. The live demo data keeps its old answers until HR resets the demo.
- **Next person, start here:** `check_capacity` and `busiest` in `apps/api/src/shetu_api/domain/rules.py`.
- **Setup to refresh:** delete your local `apps/api/shetu.db` and `apps/api/e2e.db`; they are created again on the next start.

### 2026-12-14: Ahmad Maruf Hossain : the return works without the demo jump, written duties quote their line

- **Did:** Pull request 27 is merged and live (checked on the live app with synthetic data, then the demo was reset). On `feat/return-lifecycle`: the manager opens the return check in the last 14 days of a leave and proposes per duty (unchanged, changed, later, with a colleague); the employee agrees, takes it back or disputes it; the demo jump uses the same steps. A "documented" duty must quote a real line of the job description (R1). An approval counts only for the plan version that was read. An answer is kept when the AI step fails. The last day of a leave can move, and added days need approval. Equal-question evaluation run and published, with the results that do not favour us. 210 API tests and 32 browser tests passed locally; eight API tests need PostgreSQL (CI).
- **Left unfinished:** The branch is a pull request for review. Do not merge it before the leader says so.
- **Stubbed or fake:** The demo jump still plays scripted answers; the audit log says so.
- **Broken or risky:** One more migration (two columns with defaults and one unique constraint on `return_items`). R1 proves that a quote exists, not that it fits the duty. A leave that starts after a colleague's cover was approved shows on that plan as R5, but nobody is told. After a duty moves to a colleague for good, their old answer about spare hours is out of date.
- **Next person, start here:** `apps/api/src/shetu_api/returns.py` and `apps/api/tests/test_returns.py`. For a rollback, read the end of `docs/deployment.md`.
- **Setup to refresh:** delete your local `apps/api/shetu.db` and `apps/api/e2e.db`.

### 2026-12-15: Ahmad Maruf Hossain : review of pull request 28, six fixes

- **Did:** On `feat/return-lifecycle`: a leave closes only once the employee is due back (decision 29); cover, changes and the last day stay open while the return is prepared; return steps and approvals check the stage again after they have the lock; moving the last day counts as preparing cover (R12), and so does every edit since the last approval; the migration stops on two different return decisions instead of choosing one; a change approved in the last days goes into the return check and asks the employee again. 245 API tests and 33 browser tests passed locally; 28 API tests need PostgreSQL (CI).
- **Left unfinished:** The pull request waits for its second review. Do not merge it before the leader says so.
- **Stubbed or fake:** The demo jump puts one leave on a simulated day and plays scripted answers. The page and the audit log say so.
- **Broken or risky:** The server's day is UTC, so "due back" starts at 06:00 in Dhaka. A signing amount cannot change after the plan is approved.
- **Next person, start here:** "The last days of a leave" in `docs/architecture.md`, then `apps/api/tests/test_last_days.py`.
- **Setup to refresh:** delete your local `apps/api/shetu.db` and `apps/api/e2e.db` (the migration has one more column).

### 2026-12-15: Ahmad Maruf Hossain : pull request 28 released and checked live

- **Did:** Merged pull request 28 into `main` (`878e617`); CI on `main` passed. The migration ran and the new API was serving about 90 seconds after the push. Checked on the live app with synthetic data: health and database; sign-in for five demo accounts; cover proposal, a manual reassignment, capacity rules, maker-checker and approval; the return check opened without the demo jump; early close blocked in the page; dispute, new proposal and agreement; an extension that needed spare hours and HR's approval; an early return and close; the demo jump and Return Guard on a simulated day; closing Imran's sample leave; the audit log.
- **Not checked live:** the server's own refusal of an early close (the button is disabled; a test covers it), an approved change reaching the return check (see below), a wrong password, a cover colleague's link, the interview and "Ask the handover".
- **Broken or risky:** typed change reports may not be linked to a duty on the live model. This and smaller findings are under "Known gaps" in `docs/PROJECT-STATE.md`.
- **Left unfinished:** the live demo still holds the changes from these checks (three closed leaves). HR resets it: sign in as `farzana`, Leaves, "Reset demo data".
- **Next person, start here:** `ParsedChange` in `apps/api/src/shetu_api/ai/schemas.py` and `ai/prompts/change_parser.md`.
- **Setup to refresh:** none.

### 2026-12-15: Ahmad Maruf Hossain : change reports link to a duty, audit headings, pronouns

- **Did:** On `fix/change-report-resolution`. Cause of the live failure, confirmed by reading raw replies: the Groq model writes keys such as `"duty_ref "` or `"duty_ref null"`, the field was optional and unknown keys are ignored. The gateway now repairs keys, the prompt has multilingual examples and is given duty details, and `changes.py` blocks approval of an unlinked duty change (decision 30). The reporter can pick a duty; the manager can correct a waiting report (`PATCH /changes/{id}`); a report survives a model failure. Every audit action has a heading (a test keeps it so). Live models get `ai/prompts/house_rules.md` (no he or she).
- **Left unfinished:** Pull request for review; do not merge before the leader says so. The live checklist in `docs/change-report-checks.md` has not been run on the live app.
- **Stubbed or fake:** Nothing new. Replay still returns one fixed reading for any change report.
- **Broken or risky:** No migration. A change approved by an older client without `revision` is refused if the report was corrected.
- **Next person, start here:** `apps/api/src/shetu_api/changes.py` and `apps/api/tests/test_change_resolution.py`.
- **Setup to refresh:** none.

### 2026-12-15: Ahmad Maruf Hossain : demonstration reliability and AI transparency

- **Did:** On `feat/demo-reliability`, on top of `fix/change-report-resolution`. Model calls have a 20 s limit each and 45 s per step; providers are skipped when time is up; the API names who answered (`X-Shetu-AI`) and the header of the app shows "Prepared replies, not live AI" or the last provider. The web client waits at most 90 s, explains a sleeping server after 5 s, retries reads (not refusals, never writes), shows a retry button if the list of accounts cannot load, and keeps unsent text in the interview, change report and handover question. `demo.ps1` starts the whole app offline with prepared replies; `docs/demo.md` has the script and the recovery table; a test plays the script against strict replay. The explanation of a return is refused when there is no return yet (it said "nothing changed"). A stray Hangul, kana or Chinese character in a live reply is asked for again. The health page lists no backup in replay mode.
- **Left unfinished:** Pull request for review. `demo.ps1` has not been run with the network off. The Bangla of the prepared replies was corrected by hand where the model made mistakes (for example quarterly written as four-monthly); a Bangla reader should read them.
- **Stubbed or fake:** Prepared replies, by design and labelled. Imran's explanation does not mention the change to his sub-grantee duty because the seed data does not put it in his return items; see the judge experience work.
- **Broken or risky:** `max_retries` is zero now, so a rate-limited Groq moves to the next provider at once.
- **Next person, start here:** `apps/api/tests/test_reliability.py` and `docs/demo.md`.
- **Setup to refresh:** none.

### 2026-12-15: Ahmad Maruf Hossain : review findings on pull requests 29 and 30

- **Did:** An independent review of both pull requests raised six findings; each was checked before changing code. Pull request 29 (commit `1257bcf`): (1) confirmed. The duty a change report was linked to was checked before the model read the sentence, and after the lock only "holds at least one duty" was checked, so a cover-link report could stay attached to a duty that had moved to someone else. The duty is now looked at again after the lock; if it moved, the words are kept, the link is dropped and the report says the plan changed while it was read. (2) confirmed. A "cover unavailable" report that named nobody withdrew every return arrangement for the duty, including one agreed with a different colleague. Approving now resolves the colleague once (the one named, or the only holder) and uses them for the plan, the return check and the audit record. Pull request 30: (3) confirmed. Prepared replies matched on substrings, so a scripted question with more words got its prepared answer; entries for `answer_handover` and `parse_change` now carry an `input` that must equal the sentence asked (case and spacing aside) alongside the `when` scenario strings. (4) partly confirmed. No SDK retries anywhere (Gemini is now explicit); the 45 s applied per gateway step, so an interview reply (two steps) could take 90 s, the browser's limit; a user operation now shares an 80 s budget. The 20 s is a network timeout on the SDK client, not a wall clock. (5) added `SHETU_AI_PAID_FALLBACK` and `SHETU_AI_PAID_PROVIDERS`; the Render settings were not touched. (6) The Bangla of the prepared return explanations was reworded with the phrasing asked for.
- **Left unfinished:** The Bangla has been reviewed by an AI assistant only. A Bangla reader on the team must read it before anyone calls it validated. Pull requests are unmerged.
- **Stubbed or fake:** Nothing new.
- **Broken or risky:** A prepared reply now needs the exact sentence of `docs/demo.md`; a typo gets "no prepared reply" in the offline demonstration.
- **Next person, start here:** `apps/api/tests/test_change_resolution.py` (end of file) and `apps/api/tests/test_reliability.py`.
- **Setup to refresh:** none.

### 2026-12-15: Ahmad Maruf Hossain : the judge experience (phase 4)

- **Did:** On `feat/judge-experience`, on top of `feat/demo-reliability`. A 90-second guided tour over the real screens (`lib/tour.ts`, `components/tour.tsx`): eight steps, account switching, "Type it for me", hide, Escape, survives a reload. A Return Guard panel at the top of the return stage shows each waiting duty as Then / Now / Held by with the decision needed (`components/leave/return-guard.tsx`), or a green "nothing is waiting". Disabled buttons say why (`why` on `Button`, `Why` note). The phone calendar opens with today in view. Imran's seed now carries the 5th-not-1st change into his return note, the prepared explanation and a test. The cover plan shows each assignment's dates, so an extension is told apart from the first row. Browser tests for all of it, including 1280x720, 1366x768 and 1920x1080.
- **Left unfinished:** Pull request for review; not merged, not deployed. The deployed demo keeps the old Imran note until HR presses "Reset demo data". Phase 5 (evaluation, latency and cost, pitch, questions) is not started.
- **Stubbed or fake:** The tour uses prepared replies and says so in the header; nothing in it is live AI. The Bangla of the prepared explanations is not validated by a Bangla reader.
- **Broken or risky:** The tour signs in with the public demo password, so it works only where the demo accounts exist.
- **Next person, start here:** `apps/web/src/lib/tour.ts` and the Return Guard test in `apps/web/e2e/shetu.spec.ts`.
- **Setup to refresh:** delete your local `apps/api/shetu.db` and `apps/api/e2e.db` (the seed changed).

### 2026-12-15: Ahmad Maruf Hossain : the tour on shared data, live or prepared AI, and its timing

- **Did:** On `feat/judge-experience`, after pull requests 29 and 30 were merged into `main`. The tour no longer assumes a fresh scenario. `lib/tour-guide.ts` words each step from the leave as it is now (it reads the leave every few seconds): an interview another visitor started, a plan that fails differently than the recorded one, a plan already approved (the cover steps then open Mahmud Hasan's leave), a change left waiting, a Return Guard already resolved, a closed leave. It never resets data and never presses a button; HR's "Reset demo data" stays a human decision and the bar says so. The bar always says which AI is running (prepared replies or live); the live wording describes the actual plan and findings instead of naming Karim and Tanvir. "90-second" is gone from the product and the docs: nobody has timed a walkthrough, so it is the "quick guided tour"; `docs/demo.md` has a timing log to fill in and a one-minute presenter sequence. "Start again" is now "Back to step 1" with a note that it does not restore data.
- **Left unfinished:** Pull request 31 for review; not merged. A person has not timed a walkthrough. The live-AI wording was checked with a mocked health response, not against a live model. The shared live demo is already used (Farhana, Imran and Shirin are closed), so the handover and return steps will say "already done" there until HR resets it.
- **Stubbed or fake:** Prepared replies, labelled. Nothing new.
- **Broken or risky:** Two leaves can show the same step (Nusrat or Mahmud for cover and approval, Nusrat or Farhana for the Return Guard); a visitor who switches accounts by hand can land on a leave their account may not read, and the bar then falls back to plain words.
- **Next person, start here:** `apps/web/src/lib/tour-guide.ts` and `apps/web/e2e/tour-states.spec.ts`.
- **Setup to refresh:** none.

### 2026-12-15: Ahmad Maruf Hossain : release of pull requests 29 to 31, portal note, documents

- **Did:** Merged pull requests 29 (`13b3c62`), 30 (`196b9b7`) and 31 (`df8437f`) into `main` with merge commits, in that order, each after CI was green on the reviewed commit; checked the API, database and web app after each deploy with synthetic requests only. After pull request 31 the shared demo was reset once by HR, with the leader's yes, after checking that no teammate had added anything: Shirin closed, Imran returning, Farhana on leave with one change waiting, Nusrat planning (interview not started), Mahmud planning (ready for approval). Saved the judge access note on the portal (Proof tab, 7:30 PM) and checked it after a reload. This entry and `docs/PROJECT-STATE.md` and the README test counts were brought in line with the code (337 API tests: 309 passed and 28 skipped locally; 83 browser tests).
- **Left unfinished:** Development is paused on purpose to conserve the usage allowance. The non-critical tour issues under Known gaps are not fixed. No person has timed the tour (`docs/demo.md`). The final submission video waits for the voice recordings and the maximum length.
- **Stubbed or fake:** Prepared replies, labelled. Nothing new.
- **Broken or risky:** The sample dates count from the reset day, so the demo needs another HR reset on 25 or 26 Dec; do not reset without the leader's yes.
- **Next person, start here:** `docs/PROJECT-STATE.md` (Known gaps), then `docs/demo.md` for the timing log. Do not start new work before the leader lifts the pause.
- **Setup to refresh:** none.

### 2026-12-15: Ahmad Maruf Hossain : final video uploaded

- **Did:** The final video (2:59, for the 3:01 limit) is on YouTube: https://youtu.be/Ci3E9ws1YRg. Hasan recorded both parts of the voice. The README, the `/docs` page and `docs/PROJECT-STATE.md` (S3) now link to it. The video project lives outside this repository.
- **Left unfinished:** The thumbnail is still the November one. Whether the portal's video field should point to the new link is the leader's call.
- **Stubbed or fake:** The screens in the video come from the offline build with prepared replies; the video says so.
- **Broken or risky:** none.
- **Next person, start here:** nothing; development stays paused.
- **Setup to refresh:** none.

### 2026-12-16: Ahmad Maruf Hossain : copy and email buttons for cover links

- **Did:** On the cover plan screen, each cover colleague's message now has the full private link in it, a Copy link button and an Open in email button (a `mailto:` with subject and message, no address), and a line saying anyone with the link can open it. `components/leave/outbox.tsx`; assertions added to the cover-link test. No API change.
- **Left unfinished:** Nothing. Real email sending is not built and was deliberately left for a pilot (needs a mail service, addresses on people and a key on the server).
- **Stubbed or fake:** Nothing.
- **Broken or risky:** Two account-switching browser tests are unreliable against `next dev` (see Known gaps).
- **Next person, start here:** nothing; development stays paused apart from what the leader asks for.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : local calendar preview (U21)

- **Did:** Compared the original Overview with a rose notebook header and ruled calendar on local main at `ed1adb4`. Used Playwright in Chrome as the synthetic manager at 1440, 1280, 390 and 320 px. The preview file `apps/web/public/out/leave-calendar.html` is local and Git-ignored. No commits or pushes.
- **Left unfinished:** Visual review and real device checks pending. Shared development remains paused.
- **Stubbed or fake:** Local synthetic records and prepared replies. The preview styles the running Overview.
- **Broken or risky:** Next dev logged an instant navigation validation error on the original Overview and in the preview. Narrow screens scroll sideways for additional dates.
- **Next person, start here:** On this machine open `/out/leave-calendar.html?v=journal` and compare Original and Notebook on Overview.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : local Overview card colors (U22)

- **Did:** Added Overview → Card colors with 40 soft and 48 core swatches in 14 families. Preview, save or reset each summary or leave card and the attention, calendar and held duties headers. Existing calendar bars, progress and badges keep their status colors. All 87 Playwright tests passed on a production build with a separate test database. Checked employee and cover views on the local dev server too. Prettier, ESLint, TypeScript and build passed.
- **Left unfinished:** Local review pending. Shared development remains paused. No commit, push or deployment.
- **Stubbed or fake:** Synthetic demo records and prepared AI replies. Color preferences use browser storage per account and do not sync between devices.
- **Broken or risky:** Next dev's existing instant navigation warning can obstruct the account switcher. Keyboard activation worked. Blocked browser storage limits saved choices to the current view.
- **Next person, start here:** Open Overview → Card colors. Try a dark color on one leave, save, reload and check the status and progress. Use Reset card and Save colors to restore the default. The U21 notebook preview was dropped.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : dashboard palette extension design (U23)

- **Did:** Reviewed the four workspace pages. Tonni selected coordinated defaults with personal overrides. Saved the proposed design in local commit `915ba61` on `codex/dashboard-colors`.
- **Left unfinished:** Short design approval, implementation and testing. No push or deployment.
- **Stubbed or fake:** No new interface or data in this step.
- **Broken or risky:** The existing U22 picker is in the working tree and is outside the design commit.
- **Next person, start here:** Read `docs/superpowers/specs/2026-12-16-dashboard-colors-design.md`. After design approval, plan the work around the U22 picker.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : shared dashboard colors (U23)

- **Did:** Applied the approved design on local `codex/dashboard-colors`. Overview and Leaves share stable leave colors. People, Mandatory leave and Audit log each have editable headers and name columns. The palette supports all 88 swatches, preview, reset and separate account choices. Protected neutral badges and unrelated edits from other tabs. Checked the synthetic manager at desktop and phone widths. Prettier, ESLint, TypeScript, production build and all 92 Playwright tests passed with an isolated test API.
- **Left unfinished:** Local visual review. No push, deployment or change to main.
- **Stubbed or fake:** Tests use synthetic data and replay. Preferences stay in this browser.
- **Broken or risky:** The existing Next dev instant navigation warning still appears. Real phone checks remain open.
- **Next person, start here:** Change a leave on Overview and open Leaves. Check Card colors on People, Mandatory leave and Audit log. Include the new palette, picker and tests when packaging U22 and U23.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : fixed leave status colors (U24)

- **Did:** Removed the picker and saved color overrides across the workspace at Tonni's request. Both leave lists use green for Closed, gold for Returning, rose for On leave and orange for Planning, with lighter stage panels. Preserved the reviewed Overview metrics, calendar, People, Mandatory leave and Audit log colors. Prettier, ESLint, TypeScript, build and all three targeted browser checks passed.
- **Left unfinished:** Local review. No push or deployment.
- **Stubbed or fake:** Synthetic manager data and prepared replies.
- **Broken or risky:** Previous browser color settings are ignored. The existing Next dev Insight badge remains.
- **Next person, start here:** Review both Planning cards on /leaves and the pinned employee column on /audit. U24 supersedes the earlier picker design and plan.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : softer leave cards (U25)

- **Did:** Lightened the four status pairs in the shared leave list and updated browser expectations. Reviewed all four colors as the synthetic manager. Three focused Playwright checks, formatting, lint and production build passed.
- **Left unfinished:** Local visual review. No push or deployment.
- **Stubbed or fake:** Synthetic data with prepared replies.
- **Broken or risky:** No new issues observed.
- **Next person, start here:** Compare Leaves with the same cards below the Overview calendar.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : Leaves view switch (U26)

- **Did:** Added compact Tiles and a switch back to detailed Cards on Leaves only. Both use the same filtered rows, colors, stage bridge and leave links. Reviewed both views as the synthetic manager. All five demo leaves fit in the preview at 965 by 747. Four targeted browser tests passed along with formatting, lint and the production build.
- **Left unfinished:** Local review only. No push or deployment.
- **Stubbed or fake:** Synthetic data and prepared replies.
- **Broken or risky:** A fresh page load starts in Tiles. Narrow screens and longer lists may require scrolling.
- **Next person, start here:** Choose Planning on /leaves, switch to Cards and back, then select a tile to open the leave.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : Leaves list (U27)

- **Did:** Replaced Tiles with List after Tonni clarified the reference. One linked row per leave, with employee, status, dates, current stage, bridge and manager. The same information stacks within rows on small screens. Verified the synthetic manager view and the List and Cards switch. Four focused Playwright tests, formatting, lint and production build passed.
- **Left unfinished:** Local review. No push or deployment.
- **Stubbed or fake:** Synthetic data and prepared replies.
- **Broken or risky:** No new issues observed. Phone layout checked with browser emulation.
- **Next person, start here:** Open /leaves, filter to Planning, switch views and open a row. Overview still shows cards.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : Leaves list spacing (U28)

- **Did:** Reduced vertical padding to 6px and desktop column padding to 12px in List only. Kept narrower table cells at 8px horizontally. Reviewed the local manager screen. The focused Playwright test checked desktop and phone padding, filters, view switching and opening a row. Formatting, lint and production build passed.
- **Left unfinished:** Local review only. No push or deployment.
- **Stubbed or fake:** Synthetic demo records.
- **Broken or risky:** No new issues observed.
- **Next person, start here:** Check the row spacing on /leaves at the intended display width.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : Overview card details (U29)

- **Did:** Made the four manager and HR totals keyboard-accessible buttons. Each opens the records counted, with dates and direct links to the leave or cover plan. Rebalanced the illustrations in square frames. Checked the local manager view and ran six focused browser tests, lint, formatting and a production build.
- **Left unfinished:** Local review only. No push or deployment.
- **Stubbed or fake:** Synthetic demo records. The zero-count browser test supplies an empty list.
- **Broken or risky:** Kept the existing counting rules. Duties count assigned cover on active leaves, including proposals. Each entry shows whether it is proposed or approved.
- **Next person, start here:** Open Overview as a manager or HR and select Plans awaiting approval or Duties held by cover.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : Overview attention color (U30)

- **Did:** Changed the attention header to #F1C9A7 with a matching border, dividers and hover tint. Reviewed the manager view. Both Overview browser tests, lint and formatting passed.
- **Left unfinished:** Local review only. No push or deployment.
- **Stubbed or fake:** Synthetic demo records.
- **Broken or risky:** No issues observed.
- **Next person, start here:** Check the warm header alongside the four summary cards on Overview.
- **Setup to refresh:** none.

### 2026-12-16: Tonni : workspace review (U31)

- **Did:** Aligned Overview labels, the 60-day window, approval counts and leave status colors. Checked sidebar destinations and compared List and Cards links with the API for manager, HR, employee and cover accounts at 320, 768 and 1440 px. All four external links on the documentation page returned HTTP 200 after redirects. Integrated d94f243 without editing the cover message component. Prettier, ESLint, TypeScript, the production build and 91 Playwright checks passed.
- **Left unfinished:** Teammate review and merge of wip/redesign. No production deployment.
- **Stubbed or fake:** Synthetic records, isolated test database and replay AI. No email sent.
- **Broken or risky:** The responsive checks used Chrome viewport sizes. Physical devices remain unverified.
- **Next person, start here:** Compare wip/redesign with main, open the four Overview totals and follow a leave from both List and Cards.
- **Setup to refresh:** none.

### 2026-12-16: Ahmad Maruf Hossain : merged the workspace branch

- **Did:** Reviewed `wip/redesign` (`3b4ed85`, Tonni's four commits): front end only. Formatting, lint, types, production build and all 91 browser tests passed; checked Overview, Leaves, People and Audit log on desktop and phone width. Merged into `main` by fast-forward.
- **Left unfinished:** README screenshots and `DESIGN.md` still show the earlier look. No check on a real phone.
- **Stubbed or fake:** Nothing new.
- **Broken or risky:** On People, cover hours add up assignments from every plan the viewer can see, including past ones (the page now says so).
- **Next person, start here:** nothing; development stays paused apart from what the leader asks for.
- **Setup to refresh:** none.

### 2026-12-16: Ahmad Maruf Hossain : cover hours, sideways shift, README pictures (U32 to U34)

- **Did:** People "Cover hours" now counts only approved cover running today, plus duties kept in a phased return (`apps/web/src/lib/cover-hours.ts`, three tests). Fixed the page moving 15px sideways when the Cards view brought a scrollbar (`globals.css`). Retook seven README pictures from a local run with prepared replies and recorded the status and table colors in `DESIGN.md`. Formatting, lint, types, production build and all 94 browser tests passed.
- **Left unfinished:** The video still shows the earlier look. No check on a real phone.
- **Stubbed or fake:** Nothing new.
- **Broken or risky:** With a pop-up open on a wide screen, the reserved scrollbar space stays undimmed (a thin strip on the right).
- **Next person, start here:** nothing; development stays paused apart from what the leader asks for.
- **Setup to refresh:** none.

### 2026-12-16: Guided tour navigation and hints

- **Did:** Prepared a local patch against 099faea. Added a guided simulation over the workspace components at `/tour`. The separate live path is labelled Practice on shared data. Added step selection, role and progress cues, links back to prerequisites, and “Show me where” on the real leave screens. Sample text respects existing drafts. Removed guesses about who created shared records. See docs/demo.md.
- **Left unfinished:** No deployment. Check the live walkthrough after release.
- **Stubbed or fake:** The simulation uses scripted choices and outcomes. Local browser tests use prepared replies. The live-mode test mocks the health response.
- **Broken or risky:** The guide can lag a shared change by six seconds. Mobile checks use an emulated viewport.
- **Next person, start here:** Try skipping the interview, going back from cover, and jumping to Farhana’s handover on a phone. Do not reset the shared demo.
- **Setup to refresh:** No database or environment changes.

### 2026-12-16: Ahmad Maruf Hossain : guided tour reviewed, pull request opened

- **Did:** Applied the patch above on `feat/in-app-tour` from `099faea` with no conflicts. Fixed two things found in review: the shared practice bar stayed on "Opening this step" after signing in as another account (test added), and new tour text used gendered pronouns (AGENTS.md rule 8). Prettier, ESLint, TypeScript, the build and 100 browser tests pass. All 15 simulation steps were checked at 1440 and 390 pixels with no API request or page error.
- **Left unfinished:** Not merged. Set D25 to Done after the merge.
- **Stubbed or fake:** As in the entry above: the simulation is scripted.
- **Broken or risky:** On a phone the highlight overlay stops the visitor scrolling, so the bottom of a tall panel can stay behind the guide card. The judge note saved on the portal mentions the quick guided tour; after the merge the sign-in button with that wording opens the simulation, not the live app. The root `Suspense` in `layout.tsx` is required for the build (`/cover/[token]` fails without it).
- **Next person, start here:** The leader reviews the pull request. Try the tour on a real phone.
- **Setup to refresh:** none.

### 2026-12-16: Ahmad Maruf Hossain : demo entry and the tour on phones

- **Did:** On `feat/in-app-tour` (pull request 32). Sign-in now offers **Take the guided tour** and **Try the live app**, each with a sentence on how they differ; the tour's last step offers the live app too. The highlight now lives inside a scrolling layer, so it can be swiped or wheeled while the workspace stays inert, and the guide docks at the bottom where it cannot sit beside the highlight. 108 browser tests pass, covering 320x568, 360x800, 390x844, 768x1024, 1366x768 and 1920x1080.
- **Left unfinished:** Not merged. Retake `docs/images/sign-in.png` from the live site after the merge.
- **Stubbed or fake:** The simulation is scripted.
- **Broken or risky:** Touch scrolling was tested with emulated finger events, not on a real phone. The sidebar inside the app still says "Practice on shared data", on purpose.
- **Next person, start here:** The leader reviews the pull request and tries the tour on a real phone.
- **Setup to refresh:** none.

### 2026-12-17: Ahmad Maruf Hossain : pull request 32 merged and checked on the live site

- **Did:** Merged pull request 32 into `main` (`fc9001f`, same tree as the reviewed head `5512d1d`); CI passed on `main` and Vercel deployed it. The API has no change and did not restart. Checked on https://shetu-congress.vercel.app: API health (database and AI providers ok); both ways in; all 15 steps and three endings at six screen sizes; Return Guard blocks at step 13, clears after returning or keeping the duty and stays blocked after a dispute; swipe, tap, Hide, Show, Restart and Exit at 320 and 390 wide. The simulation sent no API request, signed out or signed in, and the audit log read the same before and after. No demo reset and no model call; the only write requests were the demo sign-ins behind **Try the live app**.
- **Left unfinished:** `docs/images/sign-in.png` still shows the old sign-in page.
- **Stubbed or fake:** The simulation is scripted.
- **Broken or risky:** Not tried on a real phone. Starting practice from the sidebar can show "Press Continue as Rafiq" for a moment while the sign-in answers.
- **Next person, start here:** Try `/tour` on a real phone.
- **Setup to refresh:** none.

### 2026-12-21: Ahmad Maruf Hossain : sign-in page had two scrollbars

- **Did:** On wide screens shorter than about 870 pixels, the sign-in page showed two scrollbars, and scrolling the outer one moved the crimson panel and left a blank strip. The people search has a visually hidden label positioned absolutely; the right-hand `main` was not a positioning container, so the label was placed against the page and made it taller than the screen (26 px at 1366x768, 194 px at 1024x600). `main` is now `relative`. Checked on the live page by adding the class in a browser: the overflow went to 0 at 1024x600, 1280x650, 1366x768 and 1918x870. Prettier, ESLint and TypeScript pass.
- **Left unfinished:** none.
- **Stubbed or fake:** none.
- **Broken or risky:** none known.
- **Next person, start here:** nothing for this.
- **Setup to refresh:** none.

### 2026-12-21: Ahmad Maruf Hossain : employee pickers grouped by team, New leave picker searchable

- **Did:** `PersonSelect` now groups people under a team heading (teams and names in alphabetical order; no heading when everyone is in one team). This is an ordering only, never a ranking. On **New leave**, "Who is going on leave" is now a searchable list (Popover and Command, the same parts as the account menu): it searches by name, job title or team. The cover and return pickers keep the plain menu, now grouped. The New leave browser test searches before choosing. 108 browser tests pass against a production build (`next start`); Prettier, ESLint, TypeScript and the build pass.
- **Left unfinished:** People still come only from the seed. Adding people by hand or importing them from a CSV or an HR system is the next step after Congress, not before.
- **Stubbed or fake:** none.
- **Broken or risky:** With the local dev server (`next dev`), "the account menu switches demo account in one step" can fail because the Next.js error overlay for the "instant navigation" dev warning on `/` sits over the account button. It passes against the production build, which is what CI uses.
- **Next person, start here:** nothing for this.
- **Setup to refresh:** none.

### 2026-12-21: Ahmad Maruf Hossain : docs page says "built for a pilot", not "ready for a pilot"

- **Did:** The docs page described the product as "A prototype ready for a pilot". Real sign-in and data deletion are not built, so real data cannot be used yet; it now says "A prototype built for a pilot, not a production service." One line of text, no logic change.
- **Left unfinished:** none.
- **Stubbed or fake:** none.
- **Broken or risky:** none known.
- **Next person, start here:** nothing for this.
- **Setup to refresh:** none.

### 2026-12-21: Mohammad Mahadi Hasan : market research

- **Did:** Wrote `docs/MARKET-RESEARCH.md`: competitors and alternatives, target segment, market size (TAM, SAM, SOM), pricing options, laws, a second country (India), running the AI on an organisation's own server, risks, and a source table with a link and date for every figure. It combines desk research with combined findings from the four interviews at three workplaces. Updated the README roadmap (interviews started; a yearly fee per employee instead of per-leave pricing) and `docs/PROJECT-STATE.md` (E2 in progress, new task M1 done, known gaps).
- **Left unfinished:** The number of long leaves a year, willingness to pay and who holds the budget are unknown; only a buyer can answer them. The official gazette text of the 2026 Labour Act was not read.
- **Stubbed or fake:** Nothing. The price (Tk 30 per employee per month) is an assumption and is marked so. The market figures are ceilings, not forecasts. No SOM figure is given on purpose.
- **Broken or risky:** The interview records are private. Never add names, workplaces, sectors or individual answers to this repository; `docs/MARKET-RESEARCH.md` holds combined findings only. Do not say 2,588 women left banks because of maternity: reporting links part of that fall to board restructuring.
- **Next person, start here:** For the pitch, take facts only from the sources table in `docs/MARKET-RESEARCH.md`. For S1, the competitor table there names the rival handover tools.
- **Setup to refresh:** none.

### 2026-12-22: Ahmad Maruf Hossain : live demo outage (Neon compute hours), new liveness route

- **Did:** The live demo was down because the Neon project had used its 100 free compute hours for the month. Ahmad pointed `SHETU_DATABASE_URL` at a new Neon project; the API migrated and seeded it on start. The cause: monitors and Render's health check call `/healthz`, which queries the database, so Neon never slept. Added `/livez`, which never opens the database (with a test), and moved the keep-alive workflow, the Docker health check, `render.yaml` and the deployment guide to it. `/healthz` is unchanged.
- **Left unfinished:** Two settings live outside this repository and must be changed by hand to `/livez`: the Health Check Path in the Render dashboard and the address in the uptime monitor. Until both are done the new database will not sleep either.
- **Stubbed or fake:** none.
- **Broken or risky:** GitHub runs the keep-alive workflow only about every six hours, not every ten minutes, so the uptime monitor is what really keeps the API awake. Do not pause it before Congress Day. The first request after the database has slept is slightly slower.
- **Next person, start here:** Check the compute hours in the Neon console a day after both settings are changed; they should have almost stopped rising.
- **Setup to refresh:** none.

### 2026-12-22: Ahmad Maruf Hossain : correction to the outage entry above

- **Did:** Read the Render logs and settings. The Health Check Path in the Render dashboard is empty, so Render was not calling `/healthz`. The caller is the outside uptime monitor: about every five minutes it sends `HEAD /healthz`, gets 405, then sends `GET /healthz`, which queries Neon. `/livez` is live and accepts both `HEAD` and `GET`. CI passed on `577f875`.
- **Left unfinished:** One setting, not two: change the uptime monitor's address to `https://shetu-api.onrender.com/livez`. Leave the Render setting empty.
- **Stubbed or fake:** none.
- **Broken or risky:** Until the monitor is changed, the new Neon project keeps using compute hours at the old rate. Do not pause the monitor; it keeps the API awake.
- **Next person, start here:** nothing else for this.
- **Setup to refresh:** none.
