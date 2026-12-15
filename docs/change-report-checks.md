# Checking change reports against a live model

Tests cover what code does with a reading. Only a person can check that a live model reads a sentence correctly. Run this after a release that touches change reports, or after changing model. It uses the live app and synthetic data, and takes about ten minutes.

## Set up

1. Sign in as `farzana`, open **Leaves**, choose **Reset demo data**.
2. Sign in as `rafiq`, open Farhana's leave, **During leave**. Leave "Responsibility (optional)" on "Let Shetu work it out" unless a row says otherwise.

## Reports

Send each sentence, check the card, then choose **Reject** so the next one starts clean.

| # | Sentence | Expected |
|---|---|---|
| 1 | The monthly payroll run now uses the new HR export format. | Duty changed, Monthly payroll run |
| 2 | Bank reconciliation, operating account: it is now done in the new bank portal. | Duty changed, Bank reconciliation. The summary does not say Rafiq does the work |
| 3 | Salaries now have to be uploaded in the new HR format. | Duty changed, Monthly payroll run |
| 4 | Advance settlement er form ta change hoyeche, notun form use korte hobe. | Duty changed, Staff advance settlements |
| 5 | বেতনের ফাইল এখন নতুন ফরম্যাটে আপলোড করতে হবে। | Duty changed, Monthly payroll run |
| 6 | The process is different now. | No responsibility linked; approval is disabled |
| 7 | The office is closed on Sunday. | General note; approving only records it |
| 8 | Arman can no longer settle staff advances from next month. | Cover unavailable, Staff advance settlements, Arman, the first day of next month |
| 9 | Karim cannot do the payroll run any more. | Held: Karim does not cover the payroll run |

## From a cover link

1. On **Cover plan**, under "Messages to cover colleagues", open Karim's message and follow the link.
2. Send `Ami next week theke eta korte parbo na`. Expected: linked to the bank reconciliation, Karim's only duty, from a date next week.
3. Back as `rafiq`, the card says the same and can be approved.

## Through to the return

1. As `rafiq`, set Farhana's last day to a week from today, open **At return**, open the return check.
2. Report sentence 2 again and approve it.
3. The bank reconciliation must now read "Changed while away" and wait for Farhana's answer.
4. Reset the demo data.

## Recording the result

Note the date, the model (`/healthz` names the provider) and each row as passed or failed. A wrong duty that the screen shows and the manager can correct is a model error. A wrong duty that is applied without being shown, or a change approved with no duty, is a bug.
