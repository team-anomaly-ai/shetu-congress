# Contextual Retrieval for "Ask the handover": measured 14 December 2026

Before search, a model writes one or two sentences of context for each passage of a leave's
handover. Keyword search (BM25) then reads the context together with the passage. The context is
never shown and never given to the model that answers.

Command: `uv run python -m eval.retrieval_eval --contextual` (live provider chain Groq, then
Gemini; one call for each leave). Synthetic data: two jobs, 30 questions with a known answer and
18 that the handover cannot answer. No embeddings.

| Run | Same words, English | Same words, own language | Reworded: right duty first | Reworded: in top three | Unanswerable refused |
|---|---|---|---|---|---|
| Without context | 100% | 100% | 10% | 10% | 18 of 18 |
| With context, run 1 | 100% | 100% | 40% | 60% | 18 of 18 |
| With context, run 2 | 100% | 100% | 70% | 70% | 18 of 18 |
| With context, run 3 | 100% | 100% | 50% | 70% | 17 of 18 |

## Limits

- The set is small: 10 reworded questions, so one question is 10 points.
- The figures differ between runs because the model writes different context each time.
- This measures which passage search finds, not whether the final answer is right. The answering
  model still refuses when a found passage does not contain the answer.
- "Unanswerable refused" here means search returned nothing. When search does return a passage,
  the answering model is the second guard.
- The first question on a leave waits for the context to be written (about 5 seconds in a local
  run). It is kept in memory until the server restarts or the handover changes.
