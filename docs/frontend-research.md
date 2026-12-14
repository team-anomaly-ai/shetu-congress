# Frontend research: Shetu

Prepared for Tonni, Team_Anomaly, on 12 December 2026. Research and proposals only. **No redesign is approved or implemented.**

## Findings that should shape the redesign

Fix the meaning of the workflow before changing its appearance. The manager is sent to an approval they cannot perform, HR is told there is nothing to do when approval is waiting, and an approved future leave is immediately labelled as underway. These are observed product problems, not aesthetic preferences. The next priorities are page-wide overflow on phones/tablets, keyboard access, and clear evidence and privacy wording.

The preferred proposal is a small, role-aware repair of the existing screens: keep the four leave stages and existing product identity; put the responsible person's next action and its reason first; make evidence readable; then improve density. A new dashboard framework, general task board or wholesale restyle would add risk without solving these observed problems.

This document answers **all nine** questions in the current brief. The request said eight, but the brief now includes Device QA and Our own screens separately.

### Evidence labels and limits

- **Observed:** exercised or measured in a local browser during this session.
- **Code fact:** read in the named source file; not necessarily reproduced end to end.
- **Published fact:** supported by the adjacent named external source.
- **Proposal/inference:** a design recommendation; evidence informs it but does not prove it will help Shetu users.
- **Unverified:** needs another check. Proposed sizes and effort estimates are judgments, not standards or measured outcomes.

Tonni will provide the three first-time participant sessions and physical-phone observations on **13 December**. Those results are pending. No participant success rate, actual projector legibility, native Bangla assessment, screen-reader result, Android hardware result or iPhone/Safari result is claimed here.

### Baseline and method

The repository was pulled, then fetched again when Tonni asked about a teammate's push. The reviewed code baseline is [`0eb7f01`](https://github.com/team-anomaly-ai/shetu-congress/commit/0eb7f018e54673d6ea2de0dd67f69a5e8e8207d1), following `dfd31cb`. The newer commit adds Anthropic token accounting to the evaluation runner and gateway; it changes neither frontend screens nor API response shapes, and is a running usage total rather than a spending cap.

During publication preparation, two further upstream commits were pulled and read: [`9ffd336`](https://github.com/team-anomaly-ai/shetu-congress/commit/9ffd336) makes Match me choose a language in code from the last three employee answers, with six tests; [`cc4a744`](https://github.com/team-anomaly-ai/shetu-congress/commit/cc4a744) clarifies the mandatory-leave circular's unverified details and claims E3 for Ahmad. Neither changes frontend files or API shapes. The screenshots and axe evidence retain their original `0eb7f01` baseline; they are not relabelled as a new audit. The research claim was published as `778102b` under Tonni's account.

The final synchronization brought [`b8d905b`](https://github.com/team-anomaly-ai/shetu-congress/commit/b8d905b): Ahmad records that the circular has now been read in full and marks E3 Done. It changes comments/docstrings and documentation only. The mandatory-leave proposal below incorporates that team evidence; this research did not independently inspect the PDF.

Read the full required brief, root/web instructions, both design documents, project state, decisions and recent handoffs. Connected them to the route files, shared shell/components, stage logic, API services and all 11 existing browser test cases. The earlier repository-wide static audit supplies additional leads, labelled as code findings below rather than silently presented as runtime results.

Ran `dev.ps1`. Its hidden installer processes initially competed with the monitored install; the duplicate processes started for this task were stopped. Locked dependency installation then completed. The equivalent local API/web commands ran successfully with **replay AI, recording off, no fallback and embeddings off**. No live model evaluation or paid request was made. Local UI actions changed synthetic SQLite demo data; they did not change product source or live data.

Chrome 158.0.8127.108: all listed routes were loaded as Rafiq, Nusrat and Farzana at 1440×900, 1280×720 and 390×844; Nusrat's four stage panels were selected as employee and HR, and populated planning/active/returning/closed examples were inspected as manager and HR. Role denials were recorded, not bypassed. Public docs and signed cover access were also checked without an account. The browser test suite exercises additional creation, approval, signing-limit, reset, handover and phased-return flows.

Screenshots and detailed local walkthrough records are retained outside the repository in Tonni's Codex visualization folder for this chat. They are research captures, not replacement README images. Raw signed URLs, sessions, demo passwords and screenshots containing login details are not included in this document or its evidence file.

## 1. Approval and dual control

**Published facts.** HSBCnet separates payments needing action from those needing none and exposes status plus action history in payment details. Mercury's optional separation-of-duties control excludes the creator from approval and from approval notifications. Its default policy is different, so borrow the interaction pattern, not its default permissions. [HSBCnet payment tracking, pp. 2–4](https://www2.secure.hsbcnet.com/pims/static/dtc/cms/content/dam/nett/user-guides/pdf/pdf-guides-on-pws/mobile/using-services/track_pay/track_pay.pdf), [Mercury separation of duties](https://support.mercury.com/hc/en-us/articles/45985054591508-Enforcing-separation-of-duties-for-per-payment-approvals).

GOV.UK recommends avoiding disabled buttons where possible because they can be unclear and have poor contrast. This does not mean every disabled button violates accessibility standards. [GOV.UK Button guidance](https://design-system.service.gov.uk/components/button/#disabled-buttons).

**Observed/code fact.** Rafiq's overview offers “Approve Mahmud's cover plan”; the detail correctly disables approval and names R12. Farzana's overview says “You're up to date”, although the detail allows HR approval. `lib/overview.ts:tasksFor` only creates approval work in the manager branch and checks `can_approve` without `plan_maker`; `cover-stage.tsx` checks both role and maker identity. The API's `can_approve` expresses rule readiness, not authorization for the current viewer.

**Proposal.** Show three separate facts together: who prepared the plan, whether its checks pass, and who can decide now. Put an adjacent, readable lock explanation before the decision control. For a maker, retain the tested explanation and say HR must review; do not claim a notification was sent. For independent HR, show the pending review in their overview. Unknown availability, failed checks, maker restriction and already-approved states need distinct messages. API authorization remains decisive.

Keep an accessible record of preparer, actual approver and time, with a leave-filtered audit link. Do not infer the approver from the leave's manager. The current signed-cover page prints `manager_name` after “approved by”; this becomes misleading when HR approved. An actual approval actor/time in that brief needs backend coordination, not a frontend-invented response field.

**Tradeoff/test.** Always-visible reasons take space but remove the need to guess from pink opacity. First test whether a new viewer can name the blocker and the next responsible person. Preserve the exact maker-checker labels used in the browser tests.

## 2. Leave and capacity tools

**Published facts.** Personio routes approval tasks to assigned approvers and shows the relevant dates, overlaps and approval chain in the detail view. Float shows scheduled hours, available capacity and excess allocation against an explicit time period, accounting for time off. These are useful product precedents; their documentation does not establish a universal best dashboard. [Personio employee request approvals](https://support.personio.de/hc/en-us/articles/21479538813085-Approve-an-employee-request), [Float capacity planning](https://support.float.com/en/articles/13847946-capacity-planning-and-resource-scheduling).

Carbon's empty-state guidance pairs a concise explanation of what is missing with a way to populate it. [Carbon empty states](https://www.carbondesignsystem.com/building-blocks/core/patterns/empty-states).

**Proposal.** Put personal actions first on narrow screens, then upcoming leaves and their readiness, then the complete leave list/calendar. Keep workload as hours against stated spare hours and name the period. Show unknown or stale availability as unknown/stale. Do not import utilization targets, billability metrics or personnel rankings from resource-management products.

**Observed.** The initial interview reserves a very tall empty panel. At laptop/projector sizes its start button can sit below the first screen. The manager's equivalent is equally tall but cannot be acted on. Make the employee's purpose, privacy note and “Start the interview” contiguous; the manager sees who must start. The Role Map can initially be a compact explanation and expand as duties arrive.

Keep loading, genuine empty, partially failed and failed states separate. `useWorkspace` currently omits failed row queries rather than surfacing an error (code fact); do not tell users nothing needs attention when data could not load. Do not recompute rule capacity in the browser.

## 3. Trust, evidence and AI refusal

**Published facts.** Microsoft's HAX guideline recommends explanations but warns that explanations themselves can inflate trust. Google's PAIR guidance emphasizes helping people understand when to rely on AI and when to apply judgment. Neither source supports treating an attractive explanation as proof that an output is correct. [Microsoft HAX Guideline 11](https://www.microsoft.com/en-us/haxtoolkit/guideline/make-clear-why-the-system-did-what-it-did/), [Google PAIR: Explainability and Trust](https://pair.withgoogle.com/guidebook-v2/chapter/explainability-trust/).

**Proposal.** Keep separate treatments for employee quote, job-description evidence and unconfirmed suggestion. A suggested duty stays a question with the employee's explicit decision; never style it as established work. Put the supporting passage next to the claim, retain the source kind, and provide a way to inspect its context. Do not invent line numbers where the API supplies none. Preserve exact quoted text; do not silently translate or normalize it.

The current “Why?” is worth retaining because it exposes concrete skills, spare hours, signing limits and prior cover. In the seeded plan, the generic rationale says the person already works in the area while the expanded facts say no listed skill matches. Prioritize the inspectable facts over that generic reassurance. These are checks and input facts, not an explanation of hidden model reasoning and not a score.

**Observed.** The signed cover page returned a source-labelled reconciliation answer and refused a weather question. Replay answers are recorded stand-ins; this verifies UI handling, not the factual quality or language compliance of a live model. The refusal says it has passed the question to the manager. The audit logs a refusal, but its present UI does not expose a useful question-resolution queue (code fact). Clarify the actual mechanism; do not promise delivery or resolution that was not implemented.

**Privacy correction.** `/docs` says the absence of a dedicated reason field means sensitive information cannot be stored. Free-text interview answers and notes make that absolute statement unsafe as an implementation claim. Propose wording that says the product never asks for a reason and limits the demo to synthetic work data, while documenting the unresolved ingestion/retention boundary for the backend. No sensitive sample was submitted in this research. Also distinguish a fully local chat-and-embedding configuration from hosted providers; a local chat model alone does not prove all processing stays local. See the repository's [decision 14](DECISIONS.md).

## 4. Bangla and Banglish

**Published facts.** Bengali shaping involves conjuncts and combining signs; W3C's Bengali layout work explains why text editing and line breaking must preserve these units. It is developing internationalization guidance, not a finished normative standard. Hind Siliguri's upstream description identifies Bengali and Latin coverage and an interface-oriented design. [W3C Bengali Layout Requirements](https://www.w3.org/International/ilreq/bengali/), [Google Fonts: Hind Siliguri](https://github.com/google/fonts/blob/main/ofl/hindsiliguri/DESCRIPTION.en_us.html).

**Proposal.** Retain Plus Jakarta Sans and Hind Siliguri. Add the Bengali face to the ordinary fallback stack so arbitrary Bengali messages do not rely on an incidental system font; explicitly style known Bangla passages. Reconcile the loaded Hind weights (500/600) with DESIGN's specified 400 body weight. Trial 16px message/input text and unitless 1.65–1.75 Bangla line height. These are test candidates, not a universal Bengali requirement. Inspect conjuncts, vowel marks, copying, selection and wrapping with a Bangla-first reader.

WCAG's 1.5 line-height value is a user-spacing override test, not a mandatory default. Ensure content remains usable when spacing is changed. The English shell can retain `lang="en"`; known Bangla passages and the বাংলা option should have appropriate language metadata. Do not relabel historical messages from the currently selected interview language. Banglish is not reliably classified by Latin script alone. [WCAG Text Spacing](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html), [WCAG Language of Parts](https://www.w3.org/WAI/WCAG22/Understanding/language-of-parts.html).

**Observed/code fact.** Mixed-script input rendered, but the chosen বাংলা radio still displayed a recorded Banglish question in replay mode. This is not evidence about live provider behavior. ArrowRight left the language selection unchanged. The Enter shortcut in `map-stage.tsx` lacks a composition guard. Use native radios or implement the full radio keyboard contract; prevent submit while an IME composition is being committed. Preserve explicit Send. Actual Android/iOS keyboard composition remains untested. [WAI radio pattern](https://www.w3.org/WAI/ARIA/apg/patterns/radio/), [W3C UI Events: composition key events](https://www.w3.org/TR/uievents/#events-composition-key-events).

**Upstream update:** the new Match me detector prioritizes any Bengali-block character in the last three nonempty answers, otherwise uses a small Banglish word list, otherwise English; an explicit language choice still wins. This is a heuristic for the interviewer, not reliable passage-level language metadata and not whole-app localization. Do not duplicate it in the frontend or assume it proves live model compliance. Review language switching and mixed-script cases with the backend owner.

CLDR supports Bengali and Latin digits for Bangla. Keep canonical API numbers; choose display locale explicitly and never rewrite digits inside employee quotes. Choosing the interview language should not unexpectedly alter the whole application's dates or numerals. A future Bangla interface needs coherent instructions, errors and numeric-entry testing, not only a translated radio label. [Unicode CLDR Bangla numbers](https://unicode.org/cldr/charts/50/verify/numbers/bn.html).

## 5. Phone access without an account

**Published facts.** web.dev recommends visible labels, a simple single-column form and keyboard testing. WCAG 2.2's AA target minimum is 24×24 CSS pixels with defined exceptions; 44×44 is the enhanced criterion, not a blanket AA requirement. [web.dev form design](https://web.dev/learn/forms/design-basics), [WCAG Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).

**Proposal, first-screen order.** A permanent synthetic-data notice; whose temporary cover this is; start/end and handback dates; the colleague's own duties with hours and signing bounds; then “Ask the handover” with source/refusal behavior and the manager's role. Keep the existing no-account flow. Aim for 44px primary touch controls as a design preference and retain visible field labels. An account menu and whole-company metrics have no purpose here.

**Observed.** The valid cover page fits 390/360/320 widths. The organization suffix is truncated in its header, so the clear synthetic notice depends on the footer. An invalid token has neither an h1 nor a synthetic notice. Simulating a failed cover API request produced the same expired-link message as an invalid token. Separate loading, unreachable service, expired/revoked link, and usable brief. Provide Retry for connection failure while preserving a draft question in memory; do not expose or persist the signed link unnecessarily. GOV.UK distinguishes unavailable-service explanations from ordinary content and form errors; Shetu must likewise describe the actual failure. [GOV.UK service unavailable pattern](https://design-system.service.gov.uk/patterns/service-unavailable-pages/).

For slow connections, prioritize the brief over optional AI interaction, keep progress feedback local to the question, and avoid duplicate submits. Do not introduce offline caching of signed duties as a quick fix: revocation and freshness need a deliberate backend/product decision. The failure test is functional, not a bandwidth or performance benchmark.

## 6. Projector presentation

**Published facts.** WAI advises limiting text, using sufficiently large text/visuals for the back of the room, sufficient contrast and restrained motion. It supplies no universal CSS-pixel size that guarantees readability for every projector and room. WCAG AA requires 4.5:1 for ordinary text and 3:1 for qualifying large text; inactive controls are exempt from that criterion. [WAI accessible presentations](https://www.w3.org/WAI/teach-advocate/accessible-presentations/), [WCAG Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).

**Observed.** At 1280×720 the bridge/header uses much of the initial view, the approval button is below the fold, and the cover table's “Why this person” column needs horizontal scrolling within its panel. Much of the explanation is 12–13px. This is a layout observation, not a room-based legibility measurement.

**Proposal.** First rehearse browser zoom and a reduced-density arrangement with the actual projector. Keep light paper/ink styling. If a product presentation mode is justified, use the same real data and authorization, larger body/evidence text (trial 18–20px), a compact bridge, a visible current-stage sentence and one decision area. Do not hide failing checks, synthetic status or the second approver. Present one duty and its evidence at a time; leave the full list available. Retain reduced-motion support already in `globals.css`.

**Tradeoff.** Larger type reduces simultaneous information. A separate presentation route could drift from the product. Prefer layout/reading-size adjustments over a scripted alternate workflow. Final size is accepted only after a back-of-room check.

## 7. Automated accessibility audit

### Method and result

Ran the already installed **axe-core 4.14.1** through Playwright against the local development app: 11 screen/state samples × 3 widths = **33 scans**. All default applicable axe rules were run, including best-practice rules. Excluded only `nextjs-portal`, the development overlay; no product element was excluded. The local app emitted Next instant-navigation validation messages, recorded separately below.

[Full per-scan evidence](frontend-a11y-results.json) contains every reported violation, affected selector, engine failure summary, standards tag and incomplete result. It excludes page URLs, tokens and HTML field values. The table below supplies the proposed fix for **each of the nine distinct rule IDs**. Counts are affected nodes within one scan, not unique people or independent defects.

| Screen/state | 1440×900 | 1280×720 | 390×844 |
|---|---|---|---|
| Sign-in, signed out | No violations | No violations | No violations |
| Before leave, Nusrat interview | C1, M1, M2, M3, R7 | C1, M1, M2, M3, R7, S1 | M1, M2, M3 |
| Overview, Rafiq | A5, C1, M1, M2, M3, R8 | Same | A5, M1, M2, M3 |
| Cover plan, approved Mahmud | C1, M1, M2, M3, R8 | Same | M1, M2, M3 |
| Cover plan, empty Nusrat | C1, M1, M2, M3, R8 | Same | M1, M2, M3 |
| During leave, Farhana | C1, M1, M2, M3, R8 | Same | M1, M2, M3 |
| At return, Imran | C1, M1, M2, M3, R8 | Same | M1, M2, M3 |
| Public docs | No violations | No violations | S2 |
| Mandatory leave, manager | C1, E1, M1, M2, M3, R8 | Same | E1, M1, M2, M3 |
| Signed cover, refusal visible | No violations | No violations | No violations |
| Invalid cover link | H1 | H1 | H1 |

Legend: A5 means five nodes for A; C1 one contrast node; R7/R8 seven/eight nodes for R; S1/S2 one/two scroll containers. M1/M2/M3 are the three distinct landmark rule IDs below, each with one node. H1 here is an audit code for the missing-heading issue.

### Every failure type and proposed fix

| Code / axe rule | Classification and observed target | Fix and code location |
|---|---|---|
| A — `aria-prohibited-attr` | Serious, WCAG 4.1.2. All five overview progress summaries put `aria-label` on a generic span. | `components/stage-dots.tsx`: use a semantically named graphic (`role="img"`) with the complete stage summary, or equivalent accessible text with decorative dots hidden. Preserve the summary rather than merely deleting its label. [Deque rule](https://dequeuniversity.com/rules/axe/4.14/aria-prohibited-attr) |
| C — `color-contrast` | Serious, WCAG 1.4.3. Desktop sidebar “Workspace”: computed foreground `#7f7a7b` on `#fbf8f2`, 12px, **3.98:1**. | `components/ui/sidebar.tsx:SidebarGroupLabel` / `app-sidebar.tsx`: remove the 70% text opacity or choose a tested token meeting 4.5:1. Recheck actual composed colors. [Deque contrast rule](https://dequeuniversity.com/rules/axe/4.14/color-contrast) |
| M1 — `landmark-main-is-top-level` | Moderate, Deque best practice. Inner workspace main is inside `SidebarInset`'s main. | In `app/(workspace)/layout.tsx` and `components/ui/sidebar.tsx`, retain exactly one main landmark; use a div for the other layout wrapper. [Deque top-level main](https://dequeuniversity.com/rules/axe/4.14/landmark-main-is-top-level) |
| M2 — `landmark-no-duplicate-main` | Moderate, best practice. Same shared shell has two main regions. | Same structural repair as M1; do not add labels to preserve unnecessary duplicate mains. [Deque duplicate main](https://dequeuniversity.com/rules/axe/4.14/landmark-no-duplicate-main) |
| M3 — `landmark-unique` | Moderate, best practice. Duplicate unnamed main roles. | Same M1 repair; give separate navigation regions descriptive names if needed. [Deque landmark uniqueness](https://dequeuniversity.com/rules/axe/4.14/landmark-unique) |
| R — `region` | Moderate, best practice. Sidebar logo/name, Workspace label, navigation items and “How Shetu decides” sit outside landmarks. Employee has seven affected nodes; manager eight. | `app-sidebar.tsx` / sidebar primitive: semantic aside containing named nav, with informational/footer content in appropriate regions. Do not create a landmark for every label. [Deque region rule](https://dequeuniversity.com/rules/axe/4.14/region) |
| S — `scrollable-region-focusable` | Serious, WCAG 2.1.1/2.1.3. Interview transcript at projector width; rules and evaluation tables on phone docs. | `map-stage.tsx`, `app/docs/page.tsx`: keyboard-focusable, visibly focused, named scrolling region, or reflow the material so that region is unnecessary. Check arrows/PageDown and avoid excess tab stops. [Deque scroll rule](https://dequeuniversity.com/rules/axe/4.14/scrollable-region-focusable) |
| E — `empty-table-header` | Minor, best practice. Fifth column of mandatory-leave table has an empty header. | `app/(workspace)/compliance/page.tsx`: accessible “Action” header; omit action column entirely for HR if no actions exist. [Deque empty header](https://dequeuniversity.com/rules/axe/4.14/empty-table-header) |
| H — `page-has-heading-one` | Moderate, best practice. Invalid cover link renders its title as a paragraph. | `app/cover/[token]/page.tsx`: h1 for the error state; add the synthetic notice independently of successful data loading. [Deque heading rule](https://dequeuniversity.com/rules/axe/4.14/page-has-heading-one) |

### Incomplete and manual findings

Zero automated violations does **not** mean accessible. axe returned incomplete contrast results on sign-in (desktop), interview (all widths), overview (projector/phone), approved cover (projector/phone), docs (phone), compliance (phone) and signed cover (phone). Exact selectors/counts are preserved in the evidence file; these are unresolved reviews, not passes or confirmed failures. Several are clipped/off-screen text or overlapping content. Recheck after overflow repair and with all content visible. Automated tools cannot determine full conformance. [WAI evaluation overview](https://www.w3.org/WAI/test-evaluate/), [Playwright accessibility testing](https://playwright.dev/docs/accessibility-testing).

Additional manual/code findings:

- **Observed:** Tab exits the full-screen interview into background controls; Escape closes it but leaves focus on BODY. Use the existing dialog primitive with containment, inert background and focus restoration. [WAI modal-dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).
- **Observed:** language radio arrows do nothing; native/radix radio behavior is preferable. IME submission risk is a code finding pending physical-keyboard testing.
- **Observed:** overview/leaves make the whole page wider than 320/360/390px. Two-dimensional tables may have their own scrolling exception; it does not justify expanding the entire shell. [WCAG Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).
- **Measured:** several “Why?”, signing-edit and inline links are under 24px high. This alone is not a confirmed Target Size failure because spacing/equivalent/inline exceptions matter. Increase important touch hit areas and verify neighboring targets, not just visible text bounds.
- **Unverified:** complete screen-reader task flow, 200% text enlargement, custom text spacing, browser zoom behavior on real mobile devices, native Bangla pronunciation and all focus-obscuration cases. These must remain release checks.

## 8. Device QA

Playwright emulates viewport, touch and related browser settings; it is not a physical keyboard, device or proof of Safari behavior. web.dev explicitly recommends cross-device and keyboard checks. [Playwright emulation](https://playwright.dev/docs/emulation), [web.dev cross-platform form testing](https://web.dev/learn/forms/cross-platform-testing).

| Environment | What actually ran | Result / remaining work |
|---|---|---|
| Chrome, Windows, 1440×900 | Walkthrough of all listed routes/personas and stage samples; screenshots. Axe only on the 11 selected samples in section 7 | Workflow/keyboard issues above; long initial panels |
| Chrome, 1280×720 | Same walkthrough set; screenshots. Axe only on the same 11 selected samples | Short calendar label, off-screen approval, transcript scroll focus issue; actual projector pending |
| Chrome, 390×844 | Same walkthrough set; signed cover fresh context; screenshots. Axe only on the same 11 selected samples | Overview/leaves document width 821px; top bar wraps; cover fits |
| Chrome, 768×1024 | Overview, leaves, docs, compliance, interview and signed cover | Overview/leaves document width 1085px; remaining sampled routes stay within viewport |
| Chrome, 360 and 320 wide | Same supplementary routes and signed cover | Overview/leaves still 821px; cover and docs fit page width, internal docs tables still require horizontal scrolling |
| Chromium touch emulation, 390×844 | Fresh no-account signed cover; touch enabled, DPR 3 | Brief rendered; simulated API failure incorrectly appeared expired. This was not an Android or iPhone hardware test |
| Edge 158.0.4370.61, Windows | Rafiq on 11 routes at all five requested widths: 1440, 1280, 768, 390, 360 | Same overview/leaves overflow; no new whole-page overflow in other sampled routes. HR/employee behavior not repeated in Edge |
| Safari / WebKit | Launch attempted; installed WebKit executable absent | Not run. No additional browser dependency installed; actual Safari/iPhone results pending |
| Real Android and iPhone | Tonni arranging observations for 13 Dec | Not run by this researcher; record OS, browser, keyboard, viewport/zoom and task observations |

No measured slow-network speed budget is claimed. A cover fetch was deliberately failed to inspect recovery, not timed to benchmark production. Do not use development-server timings as live performance results.

## 9. Our screens and first-time use

### Screen inspection and hesitation log

All entries below describe observations unless explicitly marked code fact. Source paths are relative to `apps/web/src`.

| Screen | What works / what caused hesitation | Where |
|---|---|---|
| Sign-in | Suggested accounts work; roles visible. Desktop headline highlights words contrary to design rules. Phone hides the panel carrying “never asks why”; local-processing option is absent from sign-in. | `app/sign-in/page.tsx` |
| Overview: Rafiq | Manager queue leads to an action blocked for its maker. Short calendar bar reads “Pla...”. | `lib/overview.ts`, `components/leave-calendar.tsx` |
| Overview: Farzana | Approval count exists but attention area says up to date. HR sees a university leave as well as NGO leaves; organization isolation claim needs API review. | `lib/overview.ts`; API permissions/services |
| Overview/leaves: all three | 390px page grows to 821px, so actions and later columns move off screen. Employee interview action follows a wide table. | workspace shell, `leaves-table.tsx`, `leave-calendar.tsx` |
| Leaves | Stage filters and seeded stages render. Reset is HR-only. Filter keyboard semantics need a dedicated follow-up; role/text behavior is the test contract. | `app/(workspace)/leaves/page.tsx` |
| Start leave | Manager sees employee, dates, optional job description and a clear no-reason statement; employee/HR receive a manager-only explanation. Code validation rounds weeks while API validates exact day bounds, so limits need alignment. | `leaves/new/page.tsx`, `lib/format.ts` |
| Before leave | Blank initial panels and start action below fold. Mixed-script draft renders; language selector changes interview setting, not the whole interface. Full-screen keyboard containment/restoration fails. | `map-stage.tsx` |
| Cover plan | Useful “Why?” facts and readable rule names. Empty plan can say “All passing” while approval remains locked. Maker explanation is correct but remote from overview context. | `cover-stage.tsx`, `rules-inspector.tsx` |
| Cover availability | Code only offers an answer when absent, not when stale; 8+ records 8. R7 can therefore need a refresh the UI cannot offer. This was not aged through 30 days in the browser. | `cover-stage.tsx` |
| During leave | Change/refusal/citation states render. Need visible confirmation of who handles a refusal; do not equate an audit entry with a delivered message. | `during-stage.tsx`, `ask-handover.tsx`, audit page |
| At return | Imran's populated return check displays settled duties and close action. Closed Shirin instead shows “Opens on the return date” and demo jump-ahead copy. State-specific completion copy needs repair. | `return-stage.tsx`, `lib/stages.ts` |
| People | Shows roles, skills and cover hours without scores; phone table is contained. “On leave” derives from stored status, so future approved leave may be misleading. | `people/page.tsx` |
| Audit | Actor/action/time visible to manager and HR. Employee navigation still offers Audit log, which then denies access. Recorded refusal details are not useful as a resolution view. | `app-sidebar.tsx`, `audit/page.tsx` |
| Mandatory leave | Manager gets Start leave, HR read-only; phone table stays contained but hides dates/action to the right. Current wording implies organization-specific configuration though setting is global. | `compliance/page.tsx`; API config |
| Public docs | Public and detailed; all 12 rules present. Phone tables need accessible scrolling. Synthetic disclosure/privacy is far down; some safety and deployment claims exceed what code proves. | `app/docs/page.tsx` |
| Public cover | Own assigned duty renders without sign-in; question can answer with source or refuse. Error/network states lack synthetic notice, heading and reliable distinction. | `app/cover/[token]/page.tsx` |
| Shared shell/design | Mobile organization/notice wrap. Panel has a resting shadow; sticky header has blur. Actual rail is pale, whereas root DESIGN describes crimson. | workspace layout, `shared.tsx`, `globals.css` |

Nusrat cannot inspect other employees' leaves. Initial route captures can show the loading shell while retries settle; these are not evidence of successful access. The denial/error experience needs explicit, prompt handling, rather than leaving a first-time viewer to wait. No access restriction was bypassed.

The development server repeatedly logged `instant-unrendered-segment` validation messages and displayed an Insight badge even with `devIndicators: false`. The production build passed. This is an existing development-runtime issue to investigate against the installed Next documentation; it is not proof that production navigation fails. Do not redesign around the development badge.

### Three participant sessions: pending 13 December

GOV.UK's moderated testing method observes concrete tasks and asks participants to explain what they are thinking. Three sessions are formative observations, not a statistically representative usability result. [GOV.UK moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing).

Use participant codes P1/P2/P3, with consent; no names, private chats, personal leave details or recordings are necessary. Start from fresh **local synthetic** data for each session; do not reset the shared live demo without coordination.

1. Give the outcome, not button instructions: arrange cover for the seeded procurement leave and get it independently approved. Let the participant begin as Rafiq. They may inspect the existing proposal or propose again; record which and what they believe happened.
2. Ask who must decide next and why. Provide Farzana's role only when a handoff is requested or the participant is blocked; record assistance. The task must not require the same maker to approve, despite the shorthand wording in the brief.
3. Observe finding the plan as HR, checking evidence/rules and approving. Then ask what date the employee is actually away and whether AI made a decision.
4. Ask what the bridge indicates and what the next action is. Record pauses, wrong turns, mistaken completion and plain-language explanations. Do not score the person; assess the interface.
5. On an actual phone, test the interview and cover page: Bangla/Latin keyboard switching, candidate completion without early sending, reading a duty/citation, scrolling to a control, retry after connection loss and invalid-link recovery.

Record columns: participant code; device/browser/keyboard; task; observed pause or wrong turn; expected behavior; assistance; result; proposed follow-up. All three rows are currently **pending**, not successful.

## Prioritized proposal and browser-test risk

Effort is a planning estimate for an experienced contributor: S = under half a day, M = roughly half to one day, L = multiple coordinated changes. It excludes unresolved backend work and real-device validation. No row below is approval to implement.

| Priority / existing task | What | Code locations | Effort | Risk and required verification |
|---|---|---|---|---|
| P0 / addition | Correct manager/HR action eligibility; distinguish preparation, checks and approval | `lib/overview.ts`, `cover-stage.tsx`, workspace overview | M | High behavior risk. Maker blocked, independent HR prompted, approved/failed plans not misqueued; API still enforces R12 |
| P0 / U4, U6, U10 | Contain overview/leaves width; make phone action and stage visible | workspace layout/page, `leaves-table.tsx`, `leave-calendar.tsx` | M | Medium. Assert document width at 320/360/390/768; keep row links, reading order and intentional internal scrolling |
| P0 / addition | Fix all nine axe rule types and manual dialog/radio defects | sidebar/layout, `stage-dots.tsx`, `map-stage.tsx`, docs/compliance/cover pages | M–L in small patches | Medium. Repeat exact scans, keyboard tasks and stable role/text tests; no silent axe exclusions |
| P0 / addition | Protect IME composition from Enter submission | `map-stage.tsx` | S | High input-behavior importance. Composition-event regression and actual phone keyboard; retain explicit Send |
| P0 / addition | Correct privacy/approval claims and error-state synthetic notices | sign-in/docs/cover; backend handoff for actual approver and data boundary | S frontend; backend unestimated | Medium. Preserve public headings/rule cells and revoked-link phrase; do not invent fields or guarantees |
| P1 / U1 | Compact interview/Role Map empty states with the next actor/action | `map-stage.tsx`, `shared.tsx` | S–M | Low–medium. “Start the interview” remains discoverable; test blank and populated states |
| P1 / U2 | Adjacent lock reason, readable action/state, no misleading “All passing” for no plan | `cover-stage.tsx`, `rules-inspector.tsx` | M | Medium. Keep exact R12 sentence/Approve plan text or update tests in same push |
| P1 / U3 | Short calendar bars show dates/stage in an accessible alternative | `leave-calendar.tsx` | S | Low. Hover alone is insufficient; keyboard focus and touch must reveal the same information |
| P1 / U5 | Remove resting Panel shadow and reconcile inherited blur/contact-shadow rules | `shared.tsx`, workspace layout, DESIGN documents first | S | Low. Visual checks, focus outlines remain |
| P1 / U6, U8 | Readable text tokens, Bangla fallback/lang, coherent small copy and error states | `globals.css`, `layout.tsx`, shared/stage/cover components | M–L | Medium–high wrapping/selector risk. Three sizes, native-reader review and exact test labels |
| P1 / addition | Distinguish fetch failure from empty/expired data; retry without losing draft | `lib/overview.ts`, cover page, `ask-handover.tsx` | M | Medium. Inject failed request, then recover; no cached stale authorization claims |
| P1 / addition | Closed/return progress and stale availability wording; backend-supported refresh path | `return-stage.tsx`, `lib/stages.ts`, `cover-stage.tsx` | M plus backend | High workflow risk. Do not change temporal rules or response shapes from frontend |
| P1 / public pages | Implement the docs/mandatory-leave proposals below | docs and compliance pages | M each | Medium. Public access, R1/R9/R10/R12 cells, mandatory heading and manager/HR difference stay covered |
| P2 / U9, U10 | Incorporate participant/real-device evidence and rerun regressions | research document and browser tests | M plus participant time | Pending 13 Dec. Never mark complete based on emulator alone |
| P2 / U7 | Retake README/deck images after approved changes land | `docs/images`, README/deck | S–M | Only after stable UI; no credentials or signed tokens in captures |
| Optional experiment | Larger reading/presentation layout using the same real state | shared tokens and leave layout | M | Do only if projector/phone evidence justifies it; must not bypass checks |

### Protected browser-test contract

Preserve or update the same-push tests for: `Start the interview`, `Why?`, `Change`, `Save`, `Approve plan`, `Set my return needs`, `Approve the phased return`, `Close the leave`, `Reset demo data`, `Start the leave`, `Start leave`, `Ask`; headings `Mandatory leave` and `covering for <name>`; and the exact tested preparation, maker restriction, signing-authority, never-asks-why and inactive-link phrases in the front-end brief (removed once the redesign was built; see git history). The public docs test also checks its main heading, rule cells and the statement that AI never approves. New wording and accessibility semantics must change their tests together when selectors legitimately change.

## Proposed public docs page

This page already exists; do not build a duplicate or describe it as coming soon. Proposed reading order:

1. Product purpose, permanent synthetic-demo notice, privacy boundary and demo link.
2. Four stages, each explaining the human decision and the evidence it uses.
3. What the AI proposes, what deterministic rules check and who can approve; maker-checker stated plainly.
4. Data and deployment: what is stored, who can access it, hosted processing versus a fully local configuration; limitations and backend boundaries accurately stated.
5. Measurements: date, sample size, method, model/configuration, measured result and limitations together. Separate keyword baseline, optional embedding code, measured local embedding experiment and verified live deployment. Do not present threshold-tuned synthetic results as general accuracy, and do not publish unfinished interview evaluation numbers.
6. Rules R1–R12 in readable sections or accessible table; distinguish intended rule from a known unresolved implementation gap. R7 currently blocks stale availability; “asked again” should not imply an automatic refresh workflow exists.
7. Current limits, dated status, source code and API links; task-specific details can expand, but essential caveats stay visible.

**Text sketch, not approved interface copy:** purpose → synthetic/privacy boundary → how the four decisions work → evidence and measured limits → rules → current limitations and links. This preserves a short route for judges while keeping technical detail inspectable. Use in-page headings/anchors; do not shrink twelve rules into tiny cards or decorative labels.

No new API is required for a static, truthful documentation restructure. D1/D8 owners must confirm evaluation and live-provider claims. Preserve the existing honest statements about simulated messages, missing production identity integration and absence of real pilot usage. Replace “embeddings not in the product yet” with a precise distinction between implemented optional code, measured configuration and live enablement after confirming the current deployment.

## Proposed mandatory-leave page

Keep the title and existing route. Present year, configured threshold, **calendar-day basis** and the policy source and implementation limits before the counts. **Team-recorded evidence, not independently verified in this research:** E3 is now Done. Ahmad's reading records 10 uninterrupted days annually for bank branch employees, a recreation-leave exception and a review of the employee's prior work; the circular does not specify calendar or working days. See [Ahmad's circular-reading commit and handoff](https://github.com/team-anomaly-ai/shetu-congress/commit/b8d905b). The code still counts calendar days and does not model the recreation-leave exception. Do not label people or the organization legally compliant, generalize bank-specific applicability to the NGO/university demos, or add a reason-for-leave field to implement the exception. Any policy handling requires a separate privacy-preserving backend/product decision.

Show scheduled blocks, short blocks and no block separately, then dates/duration, cover readiness and the authorized next action. Do not count a scheduled block as evidence the leave was taken. Current data concerns scheduling; add completion/attendance distinctions only with backend support. Mark global configuration honestly until organization-specific settings exist.

On phones, propose a compact row that includes person, period, scheduling state and action without requiring a sideways search. Retain a comparison table on larger screens. For a person who already has an open future leave, link to that plan rather than offering a new leave that the API will reject; coordinate if the report lacks enough context. Keep year-crossing count explanations and no-reason privacy. HR remains read-only for creation under current permissions. Avoid ranking people, percentages presented as a score, or collecting absence categories.

**Text sketch, not approved copy:** year and policy basis → scheduling counts → person and dated block → cover readiness → open existing plan / Start leave where permitted. Any per-organization policy, working-day calculation or new completion field goes through the backend handoff first.

## Recommended DESIGN.md changes, for approval

Do not change the design documents yet. First reconcile them so the next contributor does not choose whichever rule suits a component.

| Proposal | Reason and boundary |
|---|---|
| Remove permission for resting button/select contact shadows, pill navigation and translucent blur; retain shadows only for floating dialogs/menus | Root DESIGN contradicts `docs/DESIGN.md` and Tonni's explicit rules. No need to relax those bans |
| Replace the blanket 13px body / 11px metadata prescription with tested reading and compact-data tokens | Phone evidence and projector layout justify testing 16px reading text, at least 13px informative labels, and a larger optional presentation scale. These sizes are proposals, not WCAG minima |
| Define disabled, busy, unavailable-to-this-role and already-approved as separate states | Opacity alone cannot explain the next actor or missing condition. Associate readable reasons with controls; preserve native disabled semantics where appropriate |
| State reflow, focus, keyboard, language and target-size acceptance criteria | Add 320px page reflow, 200% text/spacing checks, modal containment, radio interaction and known-language markup. Use WCAG minimum/exception wording accurately |
| Document a consistent radius scheme and reconcile status colors | Root defines 8px buttons/6px badges; docs specifies 6px/4px, with different green/amber values. Keep the brand; select one tested palette and schema before code changes |
| Decide whether the current pale sidebar is retained and document its actual breakpoint/layout | Root describes a crimson 240px rail and horizontal mobile tabs; implementation uses a pale collapsible sidebar/drawer. Proposal: retain the current navigation mechanics until tests show a need, and correct the document after approval |
| Treat the bridge as a labelled stage control with a textual current state; keep table dots accessible | Do not rely on an unlabeled arc percentage. U9 must establish whether viewers understand it. The rule against numbered circles remains |

No recommendation introduces pills, numbered circles, small uppercase labels, highlighted headline words, resting shadows, tinted icon squares, emoji or a third font. Existing violations are findings, not permission to reproduce them.

## Alternatives, risks and inexpensive tests

**Recommended:** repair role/action truth, accessibility and responsive containment in small increments, then adjust density. It addresses verified problems with the smallest behavioral surface.

**Alternative:** a new action-led overview and leave layout throughout. It could improve scanning but would change more selectors, focus order and stage behavior before participant evidence arrives. Defer until the small repair has been tested.

**Alternative:** a separate judge/presentation interface. It may help a distant audience but risks becoming a second product with inaccurate state or a hidden approval bypass. First try zoom and a calmer layout on the same components.

**Wildcard, unverified:** a single “next handover decision” summary may outperform aggregate counts on a phone. Test a paper/text sketch against the existing overview with P1–P3; reject it if it hides other urgent work. **Wildcard, unverified:** a persistent reading-size preference could serve Bangla readers and projector use; first test native browser zoom so a new setting is justified.

The strongest objection to the recommendation is that incremental fixes may leave the visual hierarchy feeling inconsistent. Mitigate this by agreeing the revised tokens and decision block once, then applying them one screen at a time with the same screenshots and role tests. Do not trade trustworthy behavior for a single large visual push.

## Backend handoff and remaining evidence

The handoff log records these boundaries: actual approval actor/time in the signed brief; future-approved versus currently-away semantics; scoped signed Q&A versus whole-leave retrieval; stale availability refresh; closure/return/assignment lifecycle; free-text privacy and organization isolation; mandatory-leave policy/year/open-plan context. No API response was changed in this work.

Additional static leads that need backend reproduction rather than visual concealment: the final interview question may complete the interview before its answer is accepted; assignment edits after approval may not preserve an approved baseline; early closure and phased-return assignment/link duration need lifecycle tests. These were not all exercised by this research and must not be labelled fixed.

Research is ready for review with human/device evidence outstanding. U1–U10 remain unimplemented. Tonni's explicit approval is required before Step 2. Treat **14 December** as the submission deadline per the team's recorded organizer confirmation; the portal's 15 December display is not the safer planning assumption. Research target is 13 December; redesign by 18 December and freeze on 20 December remain suggestions, not team decisions. Congress Day is 26 December. See [PROJECT-STATE](PROJECT-STATE.md) and [DECISIONS](DECISIONS.md).

### Verification status

At baseline `0eb7f01`, formatting, lint, standalone TypeScript and production build passed; all **11 existing Playwright tests passed** (1.5 minutes). They exercise creation, maker-checker, signing limits, cover Q&A, HR reset, phased return, mandatory leave and public docs. The repeated pre-publication run at `778102b`, including the new upstream commits, also passed all five checks and all 11 browser tests (1.4 minutes). The six new API language tests passed separately. Existing Next instant-navigation validation messages remain a development-mode finding. Accessibility defects above remain open; passing functional tests is not an accessibility clearance. This research changed no production source, API schema, prompt, fixture, design rule or README image.
