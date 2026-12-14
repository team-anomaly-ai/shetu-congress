# Front-end brief: what Shetu does, what it will do, and what to research

Written 11 Dec 2026 for whoever takes the front-end redesign, and for the AI assistant they use. Read it completely, then research, then change anything. Everything here was checked against the code and the screens on 8 to 11 Dec; if the code disagrees, the code wins and this file needs fixing.

## How to use this brief

1. Read this file, `AGENTS.md`, `DESIGN.md` and `docs/DESIGN.md`. Run the app (`.\dev.ps1`) and use every screen as each persona below.
2. Do the research in "Research to do". Write it up in `docs/frontend-research.md`: what you found, what you recommend, in priority order, with sources.
3. Turn the recommendations into rows in `docs/PROJECT-STATE.md` (the `U` rows already hold what we found; add your own), claim them, and change the code in small pushes.
4. Do not restyle screens before the research is written. Small functional fixes are fine.

Dates (see `docs/PROJECT-STATE.md` for the live version): the competition submission closes on 14 Dec (the organisers confirmed it; the project and live app can keep improving until Congress Day), Congress Day is 26 Dec, and a feature freeze date is still undecided (20 Dec is suggested). Screenshots in the README and the deck must be retaken after the redesign lands, so aim to land the redesign before the freeze.

## The product in one minute

Shetu keeps a job safe while its owner is on a planned leave. It was built for maternity leave and works for any leave of two weeks or more. It never asks why anyone is away. There is no field for the reason.

The core idea is **AI proposes, rules check, people decide.**

- **Before leave.** An AI interview in Bangla, English or Banglish finds the work nobody wrote down and builds a Role Map: every duty with its evidence (the employee's exact words, the job description, or a suggestion that stays a question until the employee confirms it).
- **Cover plan.** The AI proposes who covers each duty. Twelve rules written as code decide whether the plan may be approved: full coverage every day, weekly capacity, signing limits in taka, nothing sent to the person on leave, every assignment ends, and a different person approves than the one who prepared the plan. The manager or HR approves.
- **During leave.** Cover colleagues need no account: each gets a signed link to a phone page with only their own duties and an "Ask the handover" box that answers with cited sources or refuses and tells the manager. Changes are reported in one plain sentence.
- **At return.** A return check; the employee can ask for a lighter start (fewer hours, no travel); nothing becomes permanent without the employee's agreement; the leave cannot close until everything fits.

Why it exists: handover tools write a document and stop. Shetu holds the job safely from the first day of planning to the day the leave closes. Banks also need cover every year for mandatory annual leave.

## Who uses it (demo logins, all synthetic; password `shetu-demo-2026`)

| Login | Role | What they do |
|---|---|---|
| `rafiq` | Manager, Head of Finance | Starts leaves, proposes and changes cover, answers availability questions, decides changes, approves the phased return. Cannot approve a plan they prepared |
| `nusrat` | Employee going on leave | Does the interview, confirms or removes duties, sets return needs, accepts phasing |
| `farzana` | HR Manager | Sees everything in the organization, approves plans (a different person from the one who prepared them), resets the demo data, sees the mandatory leave view |
| `karim` and other cover colleagues | Cover | Normally use the signed phone link, not the app. They can also sign in |

The demo organization is a synthetic NGO ("Shapla Development Foundation"). Every screen says the data is synthetic.

## Screens

| Route | Who sees it | What it is | Code |
|---|---|---|---|
| `/sign-in` | everyone | Username and password, three suggested demo accounts, a searchable list of people. Left panel carries the idea in two sentences | `src/app/sign-in/page.tsx` |
| `/` | signed in | Overview: four counts, a leave calendar timeline, a "needs your attention" list, a table of every leave with stage dots | `src/app/(workspace)/page.tsx`, `leave-calendar.tsx`, `leaves-table.tsx` |
| `/leaves` | signed in | All leaves in tabs (All, Planning, On leave, Returning, Closed). HR can reset the demo data here | `leaves/page.tsx` |
| `/leaves/new` | manager | Start a leave: who, dates, job description. Accepts `?employee=<id>&days=<n>` | `leaves/new/page.tsx` |
| `/leaves/[id]` | participants and HR | One leave. A bridge (an arch drawn as four tabs: Before leave, Cover plan, During leave, At return) above the panels of the chosen stage. Details below | `leave-view.tsx`, `bridge.tsx` and the stage files |
| `/people` | signed in | The team: role, skills, cover hours held. Never a score or ranking | `people/page.tsx` |
| `/audit` | manager, HR | The audit log of every proposal, answer, approval and decision | `audit/page.tsx` |
| `/compliance` | manager, HR | Mandatory leave: who has scheduled one unbroken block this year (functional, deliberately plain) | `compliance/page.tsx` |
| `/cover/[token]` | anyone with a signed link | A phone page for a cover colleague: their duties in the employee's words, an Ask the handover box | `cover/[token]/page.tsx` |

Stage panels inside `/leaves/[id]`:

- **Before leave** (`map-stage.tsx`): the Interview chat (a language switch with four choices, scrolling, a full-screen button, an answer box) next to the Role Map (duties with evidence tags and Confirm or Remove buttons).
- **Cover plan** (`cover-stage.tsx`, `rules-inspector.tsx`, `outbox.tsx`): Propose cover; a list of duties with the proposed person, a "Why?" with matching skills, load against spare hours, signing limit and similar past cover (facts, no score); availability questions with one-tap hours; a rules panel with a pass or fail line per rule and the Approve button; the messages cover colleagues will receive.
- **During leave** (`during-stage.tsx`, `ask-handover.tsx`): report a change in one sentence; decide changes; ask the handover.
- **At return** (`return-stage.tsx`, `return-fit.tsx`): per-duty return decisions with explanations in English and Bangla; the employee's return needs (hours, weeks, no travel); suggested phasing; approve the phased return; close the leave.

## What is being added or may be added

- Already added this week: the interview language switch, a scrolling and full-screen chat, the app badge in the sidebar, maker-checker (the Approve button is disabled for whoever prepared the plan, with the reason), the Mandatory leave page.
- Coming: a public `/docs` page (what Shetu is, the rules, how AI is used, honest status and limits, evaluation results once the runs finish). It should be readable without signing in.
- Possible, not decided: a "found while away" feature (work discovered during the leave, scope still to be agreed); HR proposing a plan so the manager can be the approver; showing which model answered; optional semantic retrieval for Ask the handover (no screen change except better answers).
- Not planned: scoring or ranking people, a general task board, anything that asks why someone is away.

## Rules the redesign must keep

Product (never break): no reason for leave, health, pregnancy or family anywhere; nothing scores, ranks or rates people; suggested duties are questions until confirmed; the AI never approves; every screen says the data is synthetic; new text says "the employee" or "they".

Design system (`DESIGN.md`, `docs/DESIGN.md`): crimson `#BF092F`, paper `#F8F4EC`, ink `#222023`; Plus Jakarta Sans for everything and Hind Siliguri for Bangla; light theme only; no emoji; no pills or capsules, no numbered circles, no small uppercase labels, no highlighted words in headlines, no shadows at rest (the shared Panel component still has one), no tinted icon squares. The arch is the mark and a working control, not an illustration. Change the system only by editing `DESIGN.md` first and saying why.

Quality bars: three sizes matter. 1440 by 900 (a laptop), 1280 by 720 (a projector in a Congress Day room), 390 wide (a phone, and the whole cover colleague page). Bangla text must render properly (conjuncts, line height). Keyboard use and contrast should hold: grey text measures about 5 to 1 on the paper ground today; the pale locked buttons are about 2.6 to 1.

## Technical facts

- Next.js (App Router), React, TypeScript, Tailwind, shadcn/ui components in `src/components/ui`, TanStack Query. Colours and fonts are tokens in `src/app/globals.css`.
- API types are generated (`src/lib/api/schema.d.ts` from `openapi.json`). Do not change a response shape without the API change and regenerated types in the same push (see `AGENTS.md`).
- Browser tests (`apps/web/e2e/shetu.spec.ts`, Playwright) read the page by role and by text. They depend on these labels and words, so change them together with the test: buttons `Start the interview`, `Why?`, `Change`, `Save`, `Approve plan`, `Set my return needs`, `Approve the phased return`, `Close the leave`, `Reset demo data`, `Start the leave`, `Start leave`, `Ask`; headings `Mandatory leave` and `covering for <name>`; texts `Cover plan`, `Prepared by Rafiq Ahmed`, `You prepared this plan, so someone else approves it`, `Everyone holding a signing duty is allowed to sign that amount.`, `Shetu never asks why someone is away.`, `This link is no longer active`.
- Checks before you push: `pnpm exec prettier --check src`, `pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm build`, `pnpm exec playwright test`.
- Take screenshots with Playwright at the three sizes. The README images in `docs/images` date from 19 Nov and need retaking.

## Known problems (found by going through every screen on 8 Dec)

| Where | What | Task in `docs/PROJECT-STATE.md` |
|---|---|---|
| A new leave before the interview | Interview and Role Map panels are tall and almost empty, with one grey line | U1 |
| Cover plan | Locked buttons turn pale pink and look broken, not locked; the reason is only a small line | U2 |
| Overview, leave calendar | A short bar cuts its label to "Pla..." | U3 |
| Any screen on a phone | The top bar wraps the organization name and the synthetic-data note | U4 |
| The shared Panel | A faint resting shadow, against `DESIGN.md` | U5 |
| Demo screens | Body text is 13 px; check 1280 by 720 and the cover colleague page on a real phone | U6 |
| README and deck | Screenshots are stale | U7 |
| Small texts | Empty states, button labels, errors and Bangla strings need plain words | U8 |
| First-time viewers | The arch's progress mark may not read as progress | U9 (test with people) |

## Research to do

Privacy is the point judges from HR will probe: keep "never asks why" and the local-model option visible and easy to find on the sign-in page, the docs page and the leave screens. Ground every answer in sources you can name, and prefer what real products and published guidance do over taste.

1. **Approval and dual-control screens.** How do banks and finance tools show "maker" and "checker", locked actions with reasons, and audit trails? What makes a locked button feel intentional?
2. **Leave and capacity tools for HR and managers.** What do the leading ones put first on the overview, how do they show coverage and load, and what do they do with empty states?
3. **Trust and AI.** How should a screen show that the AI only proposes, where evidence comes from (a quote, a document line, a suggestion), and when it refuses? Look at guidance on citations and on "explain why" interfaces.
4. **Bangla and Banglish in the interface.** Typography for Bangla beside Latin text, line height, mixed-script input, the language switch, numerals, and accessibility for people who read Bangla first.
5. **Phones for non-account users.** The cover colleague page is the one most people may see on a phone, sometimes on a slow network. What should it show first?
6. **Presenting on a projector in a crowded room.** Minimum sizes, contrast, a calmer "present" mode.
7. **Accessibility.** Run an automated audit on at least the sign-in, overview, a leave in each stage, and the cover page; list failures with the fix.
8. **Device QA.** Make a short matrix and test it for real: a laptop (1440 by 900), a projector size (1280 by 720), a tablet (768), an Android phone and an iPhone (about 390 and 360 wide), in Chrome, Edge and Safari. Playwright device emulation covers most of it; check the cover colleague page and the interview on at least one real phone. List what breaks and fix it. Our mentor named this as the thing to do: more effort on the UI, tested on different devices.
9. **Our own screens.** Use every screen as every persona. Write down where you hesitated. Then ask three people who have not seen Shetu to do the main task (as the manager: propose and approve a cover plan) and note where they pause.

What to hand back in `docs/frontend-research.md`: findings per question with sources, a prioritized list of changes (what, where in the code, effort, risk to the tests), a proposal for the `/docs` page and the mandatory leave page, and a list of anything in `DESIGN.md` you recommend changing, with the reason.

## How to work

Follow `AGENTS.md`. In short: anyone can take any task; claim it in `docs/PROJECT-STATE.md`; push small changes straight to `main` after the checks pass; add an entry to `docs/HANDOFF-LOG.md` at the end of a session. Never copy this code into another repository. No slurs or profanity anywhere.
