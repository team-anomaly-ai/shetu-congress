"""A small knowledge graph of one leave, built from its records for each question.

    person  <- assigned to -  assignment  - of ->  duty  - supported by ->  Role Map passage

"Ask the handover" searches text, and the text does not say who holds which duty. The graph does:
from a person named in the question it follows their assignments to each duty and its evidence,
and from a duty that search found it follows back to whoever holds it.

It is rebuilt from the database for every question, in memory: no graph database, nothing stored,
and no model involved. It states only what the records say.

SECURITY: it is used for signed-in viewers of the leave only, who can already read the whole plan.
A cover link does not get it, so a link can reach no more than it could before.
"""

import re
from dataclasses import dataclass
from datetime import date

from shetu_api.models import AssignmentStatus, Leave
from shetu_api.retrieval import Passage, passages_for

# AI NOTE: the question panel shows a kind it does not know as written, so this reads as a label.
KIND = "Cover plan"
MAX_PASSAGES = 16
_WHOLE_PLAN = re.compile(r"\bcover(?:s|ed|ing)?\b", re.IGNORECASE)


@dataclass(frozen=True)
class Assigned:
    """One assignment: an edge from a person (or nobody) to a duty, for a period."""

    duty: str  # the duty's title, which is also how its passage is labelled
    person_id: str | None
    starts_on: date
    ends_on: date
    approved: bool


@dataclass(frozen=True)
class Graph:
    names: dict[str, str]  # person id to name, for the people who hold an assignment
    assignments: list[Assigned]  # in Role Map order
    evidence: dict[str, tuple[str, str, str]]  # duty title to its Role Map passage

    def of_person(self, person_id: str) -> list[Assigned]:
        """Only approved cover is stated as theirs (rule R9)."""
        return [a for a in self.assignments if a.person_id == person_id and a.approved]

    def of_duty(self, title: str) -> list[Assigned]:
        return [a for a in self.assignments if a.duty == title]


def build(leave: Leave, names: dict[str, str]) -> Graph:
    evidence = {
        label.removeprefix("Role Map: "): (kind, label, text)
        for kind, label, text in passages_for(leave)
        if kind == "duty"
    }
    assignments = [
        Assigned(
            d.title,
            a.cover_person_id,
            a.starts_on,
            a.ends_on,
            a.status == AssignmentStatus.APPROVED,
        )
        for d in sorted(leave.duties, key=lambda d: d.position)
        if d.title in evidence  # an unconfirmed suggestion is not part of the handover (R2)
        for a in sorted(d.assignments, key=lambda a: a.starts_on)
    ]
    held = {a.person_id for a in assignments if a.person_id}
    return Graph({p: names[p] for p in held if p in names}, assignments, evidence)


def named(graph: Graph, question: str) -> list[str]:
    """People in the plan whom the question names, by first or full name. Banglish endings such as
    "Karimer" or "Nabilar" count; a longer word that merely starts the same way does not."""
    found = []
    for person_id, name in graph.names.items():
        first = re.escape(name.split()[0])
        if re.search(rf"\b{first}(?:'s|er|r|ke)?\b", question, re.IGNORECASE):
            found.append(person_id)
    return found


def _day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _fact(graph: Graph, a: Assigned) -> tuple[str, str, str]:
    period = f"from {_day(a.starts_on)} to {_day(a.ends_on)}"
    if a.person_id is None:
        text = f"No cover person is set for “{a.duty}” {period}."
    elif not a.approved:
        text = f"Cover for “{a.duty}” {period} has been proposed and is not approved yet."
    else:
        text = f"{graph.names[a.person_id]} covers “{a.duty}” {period}. This cover is approved."
    return (KIND, f"{KIND}: {a.duty}", text)


def expand(graph: Graph, question: str, found: list[Passage]) -> list[Passage]:
    """The passages search found, plus the facts and evidence linked to them.

    A named person's duties are all listed, however many, so an answer is never a partial list
    by accident of ranking."""
    linked: list[tuple[str, str, str]] = []
    people = named(graph, question)
    for person_id in people:
        for a in graph.of_person(person_id):
            linked += [_fact(graph, a), graph.evidence[a.duty]]
    searched = [(p.kind, p.label, p.text) for p in found]
    if not people:
        titles = [label.removeprefix("Role Map: ") for kind, label, _ in searched if kind == "duty"]
        if not titles and _WHOLE_PLAN.search(question):  # "who is covering what?"
            titles = list(graph.evidence)
            searched += [graph.evidence[t] for t in titles]
        linked = [_fact(graph, a) for t in titles for a in graph.of_duty(t)]
    ordered = list(dict.fromkeys(linked + searched))[:MAX_PASSAGES]
    return [
        Passage(ref=f"P{n}", kind=kind, label=label, text=text)
        for n, (kind, label, text) in enumerate(ordered, 1)
    ]
