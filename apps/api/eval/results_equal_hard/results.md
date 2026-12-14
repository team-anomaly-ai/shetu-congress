# Evaluation results (synthetic)

Generated 2026-12-14 from 10 runs in `eval/results/raw/`. Every person, employer and duty is invented. Nothing here is a study of real people.

## What was measured

A simulated employee (a model that knows the persona's hidden duties) was asked about its job by four methods. A judge model then marked every duty each method found against the answer key. **Hidden-duty recall** is the share of hidden duties found. **Evidenced recall** counts only duties that the method backs with the employee's exact words (rule R1) or the job description. **Unsupported** is the share of found duties that match neither the key nor the job description.

## Results by method

| Method | Runs | Hidden-duty recall | Evidenced recall | Duties found | Unsupported |
| --- | --- | --- | --- | --- | --- |
| Fixed form, 8 generic questions | 5 | 42% (0 to 100) | 42% (0 to 100) | 8.6 | 25% (0 to 56) |
| Shetu interview, 8 questions | 5 | 66% (40 to 100) | 66% (40 to 100) | 9.0 | 18% (9 to 25) |

## Results by persona (hidden-duty recall)

| Persona | Hidden duties | Fixed form, 8 generic questions | Shetu interview, 8 questions |
| --- | --- | --- | --- |
| Nusrat Jahan (banglish) | 6 | 17% | 67% |
| Arif Hasan (english) | 4 | 75% | 75% |
| Tanvir Ahmed (banglish) | 5 | 20% | 40% |
| Mahin Chowdhury (english) | 4 | 0% | 50% |
| Sharmin Akter (bangla) | 4 | 100% | 100% |

## Simulated employee

Mode: hard. The employee answers vaguely first and names an unwritten item only when asked for specifics, so this tests follow-up questions; a fixed form cannot ask one.

## Models

Recorded in the run files: `anthropic:claude-haiku-5-5`. The simulated employee, the interviewer, the chatbot, the extractor and the judge all used the gateway with that setting, so differences between methods come from the method.

## Limits, stated plainly

- The simulated employee and the judge are models, and they share model families with the methods being tested. Results compare methods under one simulation; they do not predict how real employees behave.
- The job-description checklist finds no hidden duty by construction: it copies the written description, which is how handover checklists are made today. It is the baseline, not a competitor that was tried and lost.
- Every method's output goes through the same extractor, so differences come from the questions asked, not from the extraction.
- The judge's matches have not all been checked by hand. `matches.md` lists every match so a person can check them; the count of corrections is recorded below once someone does.
- Few runs per cell. Read the ranges, not only the means.
- This does not test the rules engine (cover plans, signing limits, return guard): those are deterministic code with unit tests, not something a simulation measures.

Hand-check status: not done yet.
