"""Two people act on one leave at the same moment. The slow part is always the AI call, so most
tests let the other person act while it runs. The same tests run on PostgreSQL in CI, where a lock
held during the call would stop the other person."""

import os
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from shetu_api.ai import tasks
from shetu_api.db import Base, get_engine, get_sessionmaker
from shetu_api.models import Assignment, AssignmentStatus, Leave, LeaveStatus, ReturnItem
from tests.conftest import api_client, as_
from tests.test_lifecycle import NUSRAT, _proposed

PG = os.environ.get("SHETU_TEST_POSTGRES_URL", "")
needs_pg = pytest.mark.skipif(not PG, reason="needs SHETU_TEST_POSTGRES_URL")


@pytest.fixture(params=["sqlite", pytest.param("postgresql", marks=needs_pg)])
def both(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    pg = request.param == "postgresql"
    with api_client(PG if pg else f"sqlite:///{tmp_path / 'test.db'}", monkeypatch) as c:
        yield c
        if pg:
            Base.metadata.drop_all(get_engine())


@pytest.fixture
def pg(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with api_client(PG, monkeypatch) as c:
        yield c
        Base.metadata.drop_all(get_engine())


def _during_the_proposal(monkeypatch: pytest.MonkeyPatch, act: Callable[[Session], None]) -> None:
    _during(monkeypatch, "propose_cover", act)


def _during(monkeypatch: pytest.MonkeyPatch, task: str, act: Callable[[Session], None]) -> None:
    """Run `act` in its own transaction while the model works on a task."""
    real = getattr(tasks, task)

    def slow(*args: Any, **kwargs: Any) -> Any:
        with get_sessionmaker()() as other:
            if other.get_bind().dialect.name == "postgresql":  # fail at once, do not wait
                other.execute(text("set local lock_timeout = '2s'"))
            act(other)
            other.commit()
        return real(*args, **kwargs)

    monkeypatch.setattr(tasks, task, slow)


def _plan() -> list[tuple[str, str | None, str]]:
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-nusrat")
        assert leave is not None
        rows = [a for d in leave.duties for a in d.assignments]
        return sorted((a.id, a.cover_person_id, a.status.value) for a in rows)


def _approve(s: Session) -> None:
    leave = s.get(Leave, "leave-nusrat", with_for_update=True)
    assert leave is not None
    leave.status = LeaveStatus.ACTIVE
    for d in leave.duties:
        for a in d.assignments:
            a.status = AssignmentStatus.APPROVED


def test_a_proposal_cannot_replace_a_plan_approved_while_it_was_written(
    both: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _proposed(both)
    before = _plan()
    _during_the_proposal(monkeypatch, _approve)
    r = both.post(f"{NUSRAT}/cover/propose", headers=as_("rafiq"))
    assert r.status_code == 409 and "approved while" in r.json()["detail"]
    assert _plan() == [(i, person, "approved") for i, person, _ in before]
    log = both.get(f"{NUSRAT}/audit", headers=as_("farzana")).json()
    assert [e["action"] for e in log].count("cover.proposed") == 1


def test_a_proposal_cannot_replace_an_edit_made_while_it_was_written(
    both: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _proposed(both)
    target = _plan()[0][0]

    def edit(s: Session) -> None:
        a = s.get(Assignment, target)
        assert a is not None
        a.cover_person_id = "arman" if a.cover_person_id != "arman" else "karim"

    _during_the_proposal(monkeypatch, edit)
    r = both.post(f"{NUSRAT}/cover/propose", headers=as_("rafiq"))
    assert r.status_code == 409 and "changed while" in r.json()["detail"]


def test_a_proposal_goes_through_when_nothing_else_happened(
    both: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _proposed(both)
    old = {i for i, _, _ in _plan()}
    _during_the_proposal(monkeypatch, lambda s: None)
    assert both.post(f"{NUSRAT}/cover/propose", headers=as_("rafiq")).status_code == 200
    assert not old & {i for i, _, _ in _plan()}


@pytest.mark.parametrize("task", ["extract_duties", "next_question"])
def test_an_answer_cannot_change_a_plan_approved_while_it_was_read(
    both: TestClient, monkeypatch: pytest.MonkeyPatch, task: str
) -> None:
    _proposed(both)
    duties = both.get(NUSRAT, headers=as_("nusrat")).json()["duties"]
    _during(monkeypatch, task, _approve)
    r = both.post(f"{NUSRAT}/interview/reply", headers=as_("nusrat"), json={"text": "ar kichu nai"})
    assert r.status_code == 409 and "approved in the meantime" in r.json()["detail"]
    after = both.get(NUSRAT, headers=as_("nusrat")).json()
    assert after["status"] == "active" and after["duties"] == duties
    assert after["turns"][-1]["text"] == "ar kichu nai"  # their words are kept


@needs_pg
def test_a_proposal_waits_for_an_approval_that_is_being_written(pg: TestClient) -> None:
    """The approval has the lock and has not committed when the model answers."""
    _proposed(pg)
    before = _plan()
    result: list[int] = []

    def propose() -> None:
        r = pg.post(f"{NUSRAT}/cover/propose", headers=as_("rafiq"))
        result.append(r.status_code)

    with get_sessionmaker()() as approving:
        _approve(approving)
        approving.flush()
        other = threading.Thread(target=propose)
        other.start()
        other.join(2)
        assert other.is_alive(), "the proposal did not wait for the approval"
        approving.commit()
    other.join(10)
    assert result == [409]
    assert _plan() == [(i, person, "approved") for i, person, _ in before]


@needs_pg
def test_a_new_phasing_cannot_slip_under_an_approval(pg: TestClient) -> None:
    """The manager approves a set of kept duties while the employee asks for a longer one. The
    approval is for the set that was read, so the new set has to wait for its own."""
    imran = "/api/v1/leaves/leave-imran/return"
    needs = {"hours_per_week": 3, "phase_weeks": 2, "no_travel": True}
    pg.put(f"{imran}/needs", json=needs, headers=as_("imran"))
    pg.post(f"{imran}/phase", headers=as_("imran"))

    def ask_again() -> None:
        pg.put(f"{imran}/needs", json=needs | {"phase_weeks": 8}, headers=as_("imran"))
        pg.post(f"{imran}/phase", headers=as_("imran"))

    with get_sessionmaker()() as approving:
        leave = approving.get(Leave, "leave-imran", with_for_update=True)
        assert leave is not None
        leave.return_phase_approved = True
        approving.flush()
        other = threading.Thread(target=ask_again)
        other.start()
        other.join(1.5)
        assert other.is_alive(), "the new request did not wait for the approval"
        approving.commit()
    other.join(10)
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-imran")
        assert leave is not None and leave.return_phase_weeks == 8
        assert not leave.return_phase_approved
        assert s.scalars(select(ReturnItem).where(ReturnItem.phase_until.is_not(None))).all()
