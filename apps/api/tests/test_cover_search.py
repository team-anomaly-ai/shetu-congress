"""A cover link has no account, so it may only be answered from what concerns its own duties."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from shetu_api.cover_links import issue_cover_token
from shetu_api.db import get_sessionmaker
from shetu_api.models import AssignmentStatus, Evidence, Leave, Speaker
from shetu_api.retrieval import search, visible_to
from tests.conftest import as_

PAYROLL = "payroll run on the 25th"
BANK = "bank reconciliation every Thursday"


def fake_leave(*answers: str, approved: bool = True) -> SimpleNamespace:
    """Payroll is held by Nabila, the bank reconciliation by Karim."""
    status = AssignmentStatus.APPROVED if approved else AssignmentStatus.PROPOSED

    def duty(pos: int, title: str, quote: str, holder: str) -> SimpleNamespace:
        return SimpleNamespace(
            id=f"d{pos}",
            title=title,
            position=pos,
            quote=quote,
            detail="",
            frequency="weekly",
            hours_per_week=2.0,
            evidence=Evidence.SAID,
            confirmed=True,
            assignments=[SimpleNamespace(cover_person_id=holder, status=status)],
        )

    turns = [
        SimpleNamespace(seq=i, speaker=Speaker.EMPLOYEE, text=text)
        for i, text in enumerate(answers, 1)
    ]
    return SimpleNamespace(
        duties=[duty(1, "Payroll", PAYROLL, "nabila"), duty(2, "Bank", BANK, "karim")],
        turns=turns,
        job_description=f"Runs the {PAYROLL}.\nDoes the {BANK}.",
    )


def labels(leave: SimpleNamespace, holder: str) -> set[str]:
    return {label for _, label, _ in visible_to(leave, holder)}


def test_free_text_is_shown_only_when_every_duty_quoted_in_it_is_held() -> None:
    leave = fake_leave(
        f"I do the {BANK}.",
        f"I do the {PAYROLL} and the {BANK}.",
        "The office safe key is in the second drawer.",
    )
    assert labels(leave, "karim") == {
        "Role Map: Bank",
        "Interview, answer 1",
        "Job description, line 2",
    }


def test_a_proposed_assignment_opens_nothing() -> None:
    assert labels(fake_leave(f"I do the {BANK}.", approved=False), "karim") == set()


def test_search_returns_only_the_holders_passages_even_with_a_single_duty() -> None:
    leave = fake_leave(f"I do the {PAYROLL} and the {BANK}.")
    found = search(leave, "When is the bank reconciliation?", holder="karim")
    assert found and {p.label for p in found} <= {"Role Map: Bank", "Job description, line 2"}
    assert search(leave, "When is the payroll run?", holder="karim") == []


def test_a_cover_link_cannot_read_about_a_colleagues_duty(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from shetu_api import routes
    from shetu_api.ai.schemas import HandoverAnswer

    shown: list[str] = []

    def answer(_gw, *, question, passages):
        shown.extend(f"{label}: {text}" for _, label, text in passages)
        return HandoverAnswer(answerable=False, answer="", cited=[])

    monkeypatch.setattr(routes.tasks, "answer_handover", answer)
    with get_sessionmaker()() as session:
        leave = session.get(Leave, "leave-farhana")
        assert leave is not None
        token = issue_cover_token(leave, "karim")

    question = {"question": "Payroll kobe run korte hoy?"}
    reply = client.post(f"/api/v1/cover/{token}/ask", json=question).json()
    assert reply["answered"] is False and "for your duties" in reply["answer"]
    assert not any("payroll" in text.lower() for text in shown)

    # Someone signed in to the leave can still ask about it.
    shown.clear()
    client.post("/api/v1/leaves/leave-farhana/ask", json=question, headers=as_("nabila"))
    assert any("payroll" in text.lower() for text in shown)
