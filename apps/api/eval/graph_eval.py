"""Does the leave's knowledge graph help "Ask the handover" answer who covers what?

No model calls: this measures what the answering model would be shown, not what it writes.
The leaves are the two used by retrieval_eval, with their duties shared among made-up colleagues.
Three ways of building the passages are compared on the same questions:
  A  search only, as before (the passages never say who covers a duty)
  B  search, with the cover person's name written into each duty's searchable passage
  C  search, then the facts linked in the graph (handover_graph.expand)
Two kinds of question:
  person  "What is X covering?"  right only if every duty X holds is shown with X's name
  who     the duty questions of retrieval_eval  right only if that duty is shown with its holder

Run from apps/api:  uv run python -m eval.graph_eval
Synthetic data only.
"""

from collections.abc import Callable
from datetime import date
from types import SimpleNamespace

from eval.retrieval_eval import (
    HOSPITAL,
    HOSPITAL_JD,
    NUSRAT,
    NUSRAT_JD,
    UNANSWERABLE,
    make_leave,
)
from shetu_api import handover_graph, retrieval
from shetu_api.models import AssignmentStatus

COLLEAGUES = {"karim": "Karim Hossain", "nabila": "Nabila Rahman", "arman": "Arman Kabir"}
Build = Callable[[SimpleNamespace, str], list[retrieval.Passage]]
plain_passages = retrieval.passages_for


def assign(leave: SimpleNamespace, people: list[str]) -> None:
    for i, d in enumerate(leave.duties):
        d.assignments = [
            SimpleNamespace(
                cover_person_id=people[i % len(people)],
                starts_on=date(2026, 11, 1),
                ends_on=date(2027, 4, 30),
                status=AssignmentStatus.APPROVED,
            )
        ]


def search_only(leave: SimpleNamespace, question: str) -> list[retrieval.Passage]:
    return retrieval.search(leave, question)


def names_in_text(leave: SimpleNamespace, question: str) -> list[retrieval.Passage]:
    held = {
        f"Role Map: {d.title}": COLLEAGUES[d.assignments[0].cover_person_id] for d in leave.duties
    }

    def with_cover(source: SimpleNamespace) -> list[tuple[str, str, str]]:
        return [
            (kind, label, f"{text} Covered by {held[label]}." if label in held else text)
            for kind, label, text in plain_passages(source)
        ]

    retrieval.passages_for = with_cover
    try:
        return retrieval.search(leave, question)
    finally:
        retrieval.passages_for = plain_passages


def graph(leave: SimpleNamespace, question: str) -> list[retrieval.Passage]:
    built = handover_graph.build(leave, COLLEAGUES)
    return handover_graph.expand(built, question, retrieval.search(leave, question))


def shows(found: list[retrieval.Passage], title: str, name: str) -> bool:
    return any(name in p.text and (title in p.label or title in p.text) for p in found)


def evaluate(label: str, build: Build, people: list[str]) -> None:
    person, who = [0, 0], {kind: [0, 0] for kind in ("english", "native", "paraphrase")}
    refused = [0, 0]
    for jd, cases in ((NUSRAT_JD, NUSRAT), (HOSPITAL_JD, HOSPITAL)):
        leave = make_leave(jd, cases)
        assign(leave, people)
        for person_id in people:
            name = COLLEAGUES[person_id]
            first = name.split()[0]
            titles = [
                d.title for d in leave.duties if d.assignments[0].cover_person_id == person_id
            ]
            for q in (f"What is {first} covering?", f"{first} er kaj gulo ki ki?"):
                found = build(leave, q)
                person[0] += all(shows(found, t, name) for t in titles)
                person[1] += 1
        for d, (title, _, questions) in zip(leave.duties, cases, strict=True):
            name = COLLEAGUES[d.assignments[0].cover_person_id]
            for kind, q in questions.items():
                who[kind][0] += shows(build(leave, q), title, name)
                who[kind][1] += 1
        for q in UNANSWERABLE:
            refused[0] += not build(leave, q)
            refused[1] += 1
    cells = [person, who["english"], who["native"], who["paraphrase"], refused]
    print(f"| {label} | " + " | ".join(f"{a}/{b}" for a, b in cells) + " |")


def main() -> None:
    for people in (["karim", "nabila", "arman"], ["karim", "nabila"]):
        print(f"\nDuties shared among {len(people)} colleagues")
        print(
            "| Passages | person | who, English | who, own language | who, other words | "
            "unanswerable gets nothing |"
        )
        print("|---|---|---|---|---|---|")
        evaluate("A search only", search_only, people)
        evaluate("B names in searched text", names_in_text, people)
        evaluate("C search and graph", graph, people)


if __name__ == "__main__":
    main()
