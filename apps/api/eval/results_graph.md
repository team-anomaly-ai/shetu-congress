# The leave's knowledge graph: what it changes (14 Dec 2026)

"Ask the handover" searches text, and the text does not say who covers which duty. The graph
(`shetu_api/handover_graph.py`) links people, assignments, duties and their evidence, and adds the
linked facts to what the answering model sees. It is built in memory from the database for each
question. No graph database, no model call.

## Passages shown, without a model

`uv run python -m eval.graph_eval`. Two synthetic leaves, five duties each, shared among made-up
colleagues. "Person" is right only if every duty that person holds is shown with their name. "Who"
is right only if the duty asked about is shown with its holder.

Duties shared among 3 colleagues:

| Passages | person | who, English | who, own language | who, other words | unanswerable gets nothing |
|---|---|---|---|---|---|
| A search only | 0/12 | 0/10 | 0/10 | 0/10 | 18/18 |
| B names in searched text | 11/12 | 10/10 | 10/10 | 1/10 | 18/18 |
| C search and graph | 12/12 | 10/10 | 10/10 | 1/10 | 18/18 |

Duties shared among 2 colleagues:

| Passages | person | who, English | who, own language | who, other words | unanswerable gets nothing |
|---|---|---|---|---|---|
| A search only | 0/8 | 0/10 | 0/10 | 0/10 | 18/18 |
| B names in searched text | 5/8 | 10/10 | 10/10 | 1/10 | 18/18 |
| C search and graph | 8/8 | 10/10 | 10/10 | 1/10 | 18/18 |

## What this does and does not show

- A scores nothing by construction: its passages never name a cover person.
- B, the cheaper change, matches the graph on questions about one duty. The graph is better only on
  "what is this person covering", and the gap grows as one person holds more duties, because search
  keeps four passages.
- Neither helps a question that uses other words for a duty (1/10). That is search's limit, which
  Contextual Retrieval addresses (`results_contextual.md`). The two were not measured together here.
- The questions are few, hand-written and ours. Names typed in Bangla script are not matched.

## Live model, sample leave (leave-farhana)

One run each, asked as the manager, recording off.

- Before: "What is Nabila covering?", "Who covers the bank reconciliation?" and "Who is covering
  what?" were refused.
- After: all three were answered and cited the cover plan. So were Banglish forms about Karim and
  Nabila, and "Is Arman covering payroll?" (no). The first Banglish question was still refused until
  the answer prompt was told that passages may come from the cover plan.

A cover link does not get the graph: it is for signed-in viewers, who can already read the plan.
