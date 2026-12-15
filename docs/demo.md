# The offline demonstration

For Congress Day, when the network or a model service cannot be relied on. Everything runs on one laptop.

**The AI replies here are prepared, not live.** The screen says "Prepared replies, not live AI" the whole time, and whoever presents says so too. The replies to change reports, handover questions and return explanations are what the free Groq model answered to these same inputs on 15 December 2026, with a few wrong words corrected by hand (`apps/api/fixtures/replay/*/scripted.json`). The interview and the cover proposal use the fixtures the tests use. The rules, permissions, approvals and audit log are the real code. A prepared reply is given only to the exact sentence it was prepared for (capitals and spacing do not matter), so a longer or different question is refused instead of getting an unrelated answer. The Bangla of the prepared return explanations has been reviewed for natural wording but not yet by a Bangla reader on the team; do not describe it as validated.

## Start

```powershell
.\demo.ps1              # the day before, with a network: builds and starts
.\demo.ps1 -SkipBuild   # on the day: starts from that build, no network needed
```

Every start deletes `apps/api/demo.db` and builds the synthetic data again. The dates are counted from today, so the story reads correctly on any day. Sign in with the password shown on the sign-in page.

## The guided tour (90 seconds)

On the sign-in page, "Take the 90-second guided tour" (also in the sidebar) walks eight steps over the real screens: the overview, the interview, an overloaded colleague, the independent approval, a cited answer, a change report, the Return Guard and the employee's decision. A bar under the header says who you are and what to do next; "Continue as X" switches the demo account, "Type it for me" fills in the exact prepared sentence, Escape or "End tour" leaves. The tour is not a separate front end: it drives the same screens, rules and prepared replies as the steps below, on the same synthetic data. Every reply in it is a prepared reply and the header says so.

## Steps

Type the sentences exactly. A different one gets a clear "no prepared reply" message instead of an invented answer.

### 1. A leave that is running: Farhana

As **Rafiq Ahmed**, open Farhana Islam's leave at **During leave**.

1. In **Ask the handover**: `When is the monthly payroll run?` The answer comes with its sources.
2. `Payroll kobe run korte hoy?` The same question in Banglish.
3. `What is the office wifi password?` Refused: it is not in the handover. No model is asked.
4. In **Report a change**: `Bank reconciliation, operating account: it is now done in the new bank portal.` The card shows the duty it is about and says that approving it goes to the return check.
5. Optional: `Advance settlement er form ta change hoyeche, notun form use korte hobe.`
6. Approve a change, then open the audit log.

Ask the questions before approving anything, because an approval changes what the handover says.

### 2. Coming back: Imran

Sign in as **Imran Kabir**, open the leave at **At return**, press **Explain**. His duty "Sub-grantee expense checks" stays with Jannat (agreed), and the note says what changed while he was away: sub-grantee offices now send their sheets on the 5th, not the 1st. The explanation repeats that. (A deployed demo shows this only after HR presses "Reset demo data".)

### 3. The whole life of a leave: Nusrat

1. As **Nusrat Jahan**: start the interview, send `protimash er 10 tarikh er age Donor A er expense reconcile kori`, confirm every duty.
2. As **Rafiq**: **Propose cover**. Capacity (R4) fails. Set Karim's hours to 8, then move the monthly donor reconciliation to Tanvir.
3. Rafiq prepared the plan, so he cannot approve it (R12). Sign in as **Farzana Haque** and approve.
4. As **Rafiq**: at **At return**, **Jump to the return day (demo)**. One duty stayed with Karim without Nusrat's agreement, so the leave cannot close (R8).
5. As **Nusrat**: press **Explain**, then **Return it to me**. As **Rafiq**: close the leave.

Press **Explain** before deciding. The prepared explanation describes the job as it stands before her decision.

## If something goes wrong

| What you see | What to do |
|---|---|
| A step is already done, or the data is in a muddle | Close both windows and run `.\demo.ps1 -SkipBuild` again. It takes under a minute |
| "Port 8000 (or 3000) is already in use" | Close the other Shetu windows, or restart the laptop, and run it again |
| "No prepared reply for this" | The sentence differs from the one above. Copy it from this page |
| "Could not reach the server" | Look at the API window. If it has stopped, start again as above |
| The browser shows old names or a signed-in account | Sign out from the account menu, or open a private window |
| The laptop has a network and you want live AI | Use https://shetu-congress.vercel.app. Open it ten minutes early, because the server sleeps |

A screen recording of the same steps is the last resort. Say that it is a recording.

## Before the day

- Run `.\demo.ps1` once on the presenting laptop, then `.\demo.ps1 -SkipBuild` with the network switched off, and walk through every step.
- Set the browser zoom so the judges can read it, and close other tabs.
