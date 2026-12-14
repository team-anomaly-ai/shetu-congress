# Equal question budget (14 Dec 2026)

The runs of 12 Dec gave Shetu 12 questions and the fixed form 8. Here both get 8. The cooperative employee is in this
folder, the vague one in `../results_equal_hard/`; the two are never merged.

| Hidden duties found, of 23 | Fixed form, 8 | Shetu, 8 | Earlier runs: form 8, Shetu 12 |
|---|---|---|---|
| Cooperative employee | 23 | 22 | 23, 23 |
| Vague first answers | 9 | 15 | 8, 19 |

- **What it says against us:** with a cooperative employee the interview has no advantage over a good form; it missed one
  duty that the form found. With a vague employee the lead is 6 duties, not the 11 of the 12-question run. For one
  employee (Arif) both found 3 of 4, and for another (hospital) both found all 4.
- **What it says for us:** with vague answers, follow-up questions still find more in the same number of questions. The
  test favours follow-up by construction, because a form cannot ask one.
- **Command:** `uv run python -m eval.run_eval --arms form,shetu --questions 8 --out eval/results_equal`, and the same with
  `--hard --out eval/results_equal_hard`.
- **Model:** Claude Haiku 5.5 in every role, no fallback. The employee, the judge and both methods are the same model.
  `--method-provider` can separate them; that has not been run with real models.
- **Not the live model:** the live app tries Groq first. Its key allows 1,000 output tokens a minute and serves the demo, so
  a full run there would take hours and slow the demo down.
- **One run per cell, matches not checked by a person.** Read the direction, not a precise rate.
- **Size:** about 706,000 input and 305,000 output tokens, close to the 12 Dec runs that showed about $0.27.

## Estimate from the saved 12 Dec runs (no model calls)

`--retrospective 8` counts the hidden duties whose quote comes from Shetu's first 8 answers: 20 of 23 with the cooperative
employee and 18 of 23 with the vague one. This is **a retrospective estimate until independently verified**: the extraction
had read all 12 answers. The real 8-question run found 22 and 15, so the estimate was not a good stand-in for a run.
