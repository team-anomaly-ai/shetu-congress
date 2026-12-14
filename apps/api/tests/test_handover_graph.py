"""The leave's knowledge graph: who holds which duty, and who is allowed to be told."""

from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from shetu_api import handover_graph
from shetu_api.models import AssignmentStatus, Evidence, Speaker
from tests.conftest import as_

NAMES = {"nabila": "Nabila Rahman", "karim": "Karim Hossain", "arman": "Arman Kabir"}
APPROVED, PROPOSED = AssignmentStatus.APPROVED, AssignmentStatus.PROPOSED


def assignment(person: str | None, status: AssignmentStatus = APPROVED) -> SimpleNamespace:
    return SimpleNamespace(
        cover_person_id=person,
        starts_on=date(2026, 11, 1),
        ends_on=date(2027, 4, 30),
        status=status,
    )


def duty(position: int, title: str, *held: SimpleNamespace, confirmed: bool = True) -> Any:
    evidence = Evidence.DOCUMENTED if confirmed else Evidence.SUGGESTED
    return SimpleNamespace(
        position=position,
        title=title,
        frequency="monthly",
        hours_per_week=2.0,
        detail="",
        quote="",
        confirmed=confirmed,
        evidence=evidence,
        assignments=list(held),
    )


def make_leave(*duties: Any) -> Any:
    turn = SimpleNamespace(seq=1, speaker=Speaker.EMPLOYEE, text="The advances are in a sheet.")
    return SimpleNamespace(duties=list(duties), turns=[turn], job_description="")


LEAVE = make_leave(
    duty(0, "Payroll run", assignment("nabila")),
    duty(1, "Bank reconciliation", assignment("karim")),
    duty(2, "Advance settlements", assignment("arman", PROPOSED)),
    duty(3, "Provident fund statement", assignment("nabila")),
    duty(4, "Petty cash", assignment(None)),
)


def facts(question: str, leave: Any = LEAVE) -> str:
    graph = handover_graph.build(leave, NAMES)
    return " | ".join(p.text for p in handover_graph.expand(graph, question, []))


def test_a_named_person_brings_every_duty_they_hold_and_no_one_elses() -> None:
    found = facts("What is Nabila covering?")
    assert "Nabila Rahman covers “Payroll run” from 1 Nov 2026 to 30 Apr 2027." in found
    assert "Nabila Rahman covers “Provident fund statement”" in found
    assert "Karim" not in found and "Bank reconciliation" not in found


def test_a_banglish_ending_still_names_the_person_but_a_longer_word_does_not() -> None:
    graph = handover_graph.build(LEAVE, NAMES)
    assert handover_graph.named(graph, "Karimer kaj ki ki?") == ["karim"]
    assert handover_graph.named(graph, "Nabilar duty gulo bolo") == ["nabila"]
    assert handover_graph.named(graph, "Where is the Karimganj file?") == []


def test_cover_that_is_not_approved_is_not_stated_as_anyones() -> None:
    assert "covers" not in facts("What does Arman do?")
    graph = handover_graph.build(LEAVE, NAMES)
    found = handover_graph.expand(graph, "Who covers the advances?", [])
    text = " | ".join(p.text for p in found)
    assert "has been proposed and is not approved yet" in text
    assert "Arman" not in text


def test_a_duty_with_nobody_assigned_says_so() -> None:
    assert "No cover person is set for “Petty cash”" in facts("Who covers what?")


def test_an_unconfirmed_suggestion_is_not_in_the_graph() -> None:
    leave = make_leave(duty(0, "Audit folder", assignment("karim"), confirmed=False))
    assert facts("What is Karim covering?", leave) == ""


def test_a_question_about_nothing_in_the_plan_adds_nothing() -> None:
    assert facts("What is the office wifi password?") == ""


def capture_passages(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Stand in for the model: keep what it was shown, and answer nothing."""
    from shetu_api import routes
    from shetu_api.ai.schemas import HandoverAnswer

    shown: list[str] = []

    def answer(gw: Any, *, question: str, passages: list[tuple[str, str, str]]) -> HandoverAnswer:
        shown.extend(text for _, _, text in passages)
        return HandoverAnswer(answerable=False, answer="", cited=[])

    monkeypatch.setattr(routes.tasks, "answer_handover", answer)
    return shown


def test_a_signed_in_viewer_is_told_who_covers_but_a_cover_link_is_not(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from shetu_api.cover_links import issue_cover_token
    from shetu_api.db import get_sessionmaker
    from shetu_api.models import Leave

    shown = capture_passages(monkeypatch)
    question = {"question": "What is Nabila covering?"}
    r = client.post("/api/v1/leaves/leave-farhana/ask", json=question, headers=as_("rafiq"))
    assert r.status_code == 200, r.text
    assert any(t.startswith("Nabila Rahman covers “Monthly payroll run”") for t in shown)

    with get_sessionmaker()() as session:
        leave = session.get(Leave, "leave-farhana")
        assert leave is not None
        token = issue_cover_token(leave, "karim")
    shown.clear()
    r = client.post(f"/api/v1/cover/{token}/ask", json=question)
    assert r.status_code == 200, r.text
    assert not any(" covers “" in t for t in shown)


def test_sample_history_has_hr_approving_and_a_change_tied_to_its_duty(client: TestClient) -> None:
    from shetu_api.db import get_sessionmaker
    from shetu_api.models import AuditEvent, ChangeRequest

    with get_sessionmaker()() as session:
        events = session.query(AuditEvent).filter_by(leave_id="leave-farhana").all()
        actors = {e.action: e.actor_id for e in events}
        assert actors["cover.proposed"] == "rafiq"
        assert actors["cover.approved"] == "farzana"
        change = session.query(ChangeRequest).filter_by(leave_id="leave-farhana").one()
        assert change.parsed["duty_id"]
