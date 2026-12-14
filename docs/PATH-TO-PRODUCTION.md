# Path from prototype to a pilot

Shetu today is a prototype that runs on invented data. This note says what is missing before a real organization could use it, in the order we would do it. Nothing here is built unless it says "done".

## What a first pilot needs

| Area | Today | Needed for a pilot |
|---|---|---|
| Sign-in | A shared demo password for invented accounts. `SHETU_DEMO_MODE=false` switches it off, and a real deployment then refuses to start without `SHETU_SESSION_SECRET` | The organization's own identity provider (OpenID Connect), with roles taken from its directory. Not built |
| Separate organizations | HR and managers only see their own organization in code (done 12 Dec, with tests) | The same rule enforced in the database as well (row-level security), and per-organization settings |
| Cover colleagues | Each gets a signed link; the demo shows the message instead of sending it | Send the link by email or SMS, let a manager revoke it, and keep the link out of logs and referrers (headers done) |
| Free text | Interview answers are stored as typed | Tell employees to describe work only, set a retention period, delete at close, and filter obvious personal details. Never add a field for the reason for leave |
| AI processing | Hosted models (Groq, Gemini, Claude) on invented data; a local model (Ollama) runs on a laptop but is weaker, especially in Banglish | Per organization: hosted with a data-processing agreement, or a local model on its own machine. Measure the local model on real wording before relying on it |
| Rules | Twelve rules as code, with tests | Per-organization settings for capacity hours, signing limits and the mandatory-leave days; review of every rule with the organization's HR |
| Mandatory annual leave | Counts one unbroken block of N calendar days per person per year | For banks, BRPD Circular 15 (2018): 10 uninterrupted days a year for branch employees, no mandatory leave in a year with recreation leave, branch review of the previous year's work. Confirm calendar or working days and model the recreation-leave exception |
| Audit | Every action is logged and visible to the manager and HR | Export, and storage that cannot be edited |
| Hosting | Free plans (Vercel, Render, Neon), kept awake by a monitor | Paid plans, backups, alerts, and a restore test |
| Interface | Redesigned on 14 Dec and checked in Chrome at laptop and phone widths; not yet checked on a real phone, Safari or a projector | Test on real devices, and with a Bangla-first reader |

## The pilot itself

1. **Walkthrough.** Show one HR team the product with an invented employee. Collect their corrections to the rules and the wording. Success: they can say who approves a plan and why, without help.
2. **Small pilot.** One team, one planned leave, with the employee's agreement. The pilot team is **to be agreed**; we do not claim one yet.
3. **What we would measure.** Duties the interview found that the job description did not list, how many the employee corrected or removed, rules that blocked an unsafe plan, and whether cover colleagues needed to contact anyone.
4. **Stop conditions.** The employee can withdraw at any time. Shetu never asks why someone is away, and the pilot must not change that.

## Planned features (not built)

- **Positions.** A job description, signing limit and needed skills are entered once per position and filled in for each new leave, with a CSV import for HR.
- **Did the job come back whole?** An HR view, per return, of which duties came back to the employee, which stayed with cover and whether the employee agreed. About duties, never a score for a person. A clickable prototype with invented data is in [prototypes/hr-job-came-back.html](prototypes/hr-job-came-back.html) (made with Claude Artifacts; not part of the app).
- **HR can start a leave** and choose the manager.
- **Unanswered handover questions** appear in the manager's "Needs your attention" list. Today they are written to the audit log and shown to the employee at return.
- **Meaning search switched on.** Embeddings for "Ask the handover" are built and switched off in the live app.

## Not planned

Scoring or ranking people, a general task board, and anything that asks for the reason for leave.
