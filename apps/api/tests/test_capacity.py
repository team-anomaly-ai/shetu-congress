"""Spare hours are one total per person, shared by every leave they cover."""

import os
import threading
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from shetu_api import services
from shetu_api.db import Base, get_engine, get_sessionmaker
from shetu_api.models import (
    Assignment,
    Availability,
    Duty,
    DutySource,
    Evidence,
    Leave,
    LeaveStatus,
    Person,
)
from tests.conftest import api_client, approve, as_
from tests.test_lifecycle import FARHANA, IMRAN, NUSRAT, _approved, _proposed

MAHMUD = "/api/v1/leaves/leave-mahmud"
BOSS, HR = "rafiq", "farzana"


def _cap(detail: dict[str, Any], person: str) -> dict[str, Any]:
    return next(c for c in detail["capacity"] if c["person_id"] == person)


def _rule(detail: dict[str, Any], rule: str) -> dict[str, Any]:
    return next(f for f in detail["findings"] if f["rule"] == rule)


def _get(client: TestClient, leave: str) -> dict[str, Any]:
    return client.get(leave, headers=as_(BOSS)).json()


def test_the_manager_sees_why_someone_is_full(client: TestClient) -> None:
    karim = _cap(_proposed(client, karim_hours=8), "karim")
    assert (karim["total"], karim["here"], karim["elsewhere"], karim["remaining"]) == (8, 9, 3, -4)
    assert [(c["employee_name"], c["hours_per_week"]) for c in karim["commitments"]] == [
        ("Farhana Islam", 3)
    ]
    assert karim["ask_again"] is False


def test_the_newest_answer_counts_for_every_leave(client: TestClient) -> None:
    before = _cap(_get(client, FARHANA), "karim")
    assert before["total"] == 4 and before["ask_again"]
    _proposed(client, karim_hours=8)
    assert _cap(_get(client, FARHANA), "karim")["total"] == 8
    # Less time than Farhana's plan already uses: that plan must show it too.
    client.put(f"{NUSRAT}/availability/karim", headers=as_(BOSS), json={"hours_per_week": 2})
    assert not _rule(_get(client, FARHANA), "R4")["ok"]


def test_a_plan_that_waits_for_approval_takes_nobodys_hours(client: TestClient) -> None:
    # Arman holds 2 h for Farhana and is proposed for 4 h on Mahmud's plan.
    arman = _cap(_get(client, MAHMUD), "arman")
    assert (arman["here"], arman["elsewhere"], arman["remaining"]) == (4, 2, 0)
    _proposed(client)
    assert _cap(_get(client, NUSRAT), "arman")["elsewhere"] == 2
    assert approve(client, f"{MAHMUD}", as_(HR)).status_code == 200
    assert _cap(_get(client, NUSRAT), "arman")["elsewhere"] == 6


def test_the_second_of_two_approvals_sees_the_first(client: TestClient) -> None:
    _proposed(client)
    client.put(f"{NUSRAT}/availability/sumaiya", headers=as_(BOSS), json={"hours_per_week": 4})
    # Sumaiya: 3 h for Nusrat or 2 h for Mahmud fits in 4 h. Both do not.
    assert _rule(_get(client, MAHMUD), "R4")["ok"] and _rule(_get(client, NUSRAT), "R4")["ok"]
    assert approve(client, f"{NUSRAT}", as_(HR)).status_code == 200
    r = approve(client, f"{MAHMUD}", as_(HR))
    assert r.status_code == 409 and "Sumaiya" in r.json()["detail"][0]["message"]


def test_hours_given_up_mid_leave_are_free_again(client: TestClient) -> None:
    changes = client.get(f"{FARHANA}/changes", headers=as_(BOSS)).json()
    (change,) = [c for c in changes if c["status"] == "proposed"]  # Arman, from day 12
    url = f"/api/v1/changes/{change['id']}/decision"
    assert client.post(url, headers=as_(BOSS), json={"approve": True}).status_code == 200
    arman = _cap(_get(client, MAHMUD), "arman")  # Mahmud's leave starts in week 5
    assert (arman["elsewhere"], arman["commitments"]) == (0, [])


def test_an_approved_phased_return_still_uses_the_colleagues_hours(client: TestClient) -> None:
    path = f"{IMRAN}/return"
    needs = {"hours_per_week": 3, "phase_weeks": 8, "no_travel": True}
    client.put(f"{path}/needs", json=needs, headers=as_("imran"))
    client.post(f"{path}/phase", headers=as_("imran"))
    assert _cap(_get(client, MAHMUD), "arman")["elsewhere"] == 2  # Farhana only, not approved yet
    assert client.post(f"{path}/phase/approve", headers=as_(BOSS)).status_code == 200
    assert client.post(f"{IMRAN}/close", headers=as_(BOSS)).status_code == 200
    after = _get(client, MAHMUD)
    assert _cap(after, "arman")["elsewhere"] == 5  # and 3 h kept for Imran for 8 weeks
    assert not _rule(after, "R4")["ok"]


def test_a_phased_return_needs_a_colleague_with_time(client: TestClient) -> None:
    path = f"{IMRAN}/return"
    client.put(f"{MAHMUD}/availability/arman", headers=as_(BOSS), json={"hours_per_week": 4})
    needs = {"hours_per_week": 3, "phase_weeks": 8, "no_travel": True}
    client.put(f"{path}/needs", json=needs, headers=as_("imran"))
    client.post(f"{path}/phase", headers=as_("imran"))
    r = client.post(f"{path}/phase/approve", headers=as_(BOSS))  # Arman: 3 + 2 for Farhana
    assert r.status_code == 409 and "Arman" in r.json()["detail"]["message"]


def _ask_for_a_lighter_start(client: TestClient, weeks: int = 8) -> str:
    """Imran returns in phases: the field visits stay with Jannat, the budget review with Arman."""
    path = f"{IMRAN}/return"
    needs = {"hours_per_week": 3, "phase_weeks": weeks, "no_travel": True}
    client.put(f"{path}/needs", json=needs, headers=as_("imran"))
    view = client.post(f"{path}/phase", headers=as_("imran")).json()
    assert {i["holder_id"] for i in view["items"] if i["phase_until"]} == {"jannat", "arman"}
    return f"{path}/phase/approve"


# Imran's 8 weeks run from the day after the leave to day 56. The hand-back window ends on day 14.
@pytest.mark.parametrize(
    ("first", "last", "blocked"),
    [
        (30, 50, True),  # only the extension reaches this far
        (56, 80, True),  # away from the last kept day
        (57, 80, False),  # the duty is back by then
        (-20, 0, False),  # back before the extension starts
        (-20, 1, True),  # away on its first day
    ],
)
def test_a_phased_return_never_rests_on_someone_who_is_away(
    client: TestClient, first: int, last: int, blocked: bool
) -> None:
    with get_sessionmaker()() as s:
        imran = s.get(Leave, "leave-imran")
        assert imran is not None
        s.add(
            Leave(
                id="leave-jannat",
                employee_id="jannat",
                manager_id=BOSS,
                starts_on=imran.ends_on + timedelta(days=first),
                ends_on=imran.ends_on + timedelta(days=last),
            )
        )
        s.commit()
    r = client.post(_ask_for_a_lighter_start(client), headers=as_(BOSS))
    if blocked:
        problem = r.json()["detail"]
        assert r.status_code == 409 and problem["rule"] == "R5" and "Jannat" in problem["message"]
        assert client.post(f"{IMRAN}/close", headers=as_(BOSS)).status_code == 409
    else:
        assert r.status_code == 200, r.text


def test_a_phased_return_needs_a_fresh_answer(client: TestClient) -> None:
    with get_sessionmaker()() as s:
        for row in s.scalars(select(Availability).where(Availability.person_id == "jannat")):
            row.answered_on = date.today() - timedelta(days=31)
        s.commit()
    approve = _ask_for_a_lighter_start(client)
    r = client.post(approve, headers=as_(BOSS))
    assert r.status_code == 409 and r.json()["detail"]["rule"] == "R7"
    body = {"hours_per_week": 6}
    client.put(f"{IMRAN}/availability/jannat", headers=as_(BOSS), json=body)
    assert client.post(approve, headers=as_(BOSS)).status_code == 200


def test_a_phased_return_respects_signing_authority(client: TestClient) -> None:
    approve = _ask_for_a_lighter_start(client)
    with get_sessionmaker()() as s:
        for duty in s.scalars(select(Duty).where(Duty.leave_id == "leave-imran")):
            duty.signing_needed = 10**9
        s.commit()
    r = client.post(approve, headers=as_(BOSS))
    assert r.status_code == 409 and r.json()["detail"]["rule"] == "R10"


def test_a_running_plan_keeps_its_approval_when_answers_age(client: TestClient) -> None:
    _approved(client)
    with get_sessionmaker()() as s:
        for row in s.scalars(select(Availability)):
            row.answered_on = date.today() - timedelta(days=90)
        s.commit()
    assert _rule(_get(client, NUSRAT), "R7")["ok"]


def test_migration_keeps_every_answer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from shetu_api import config

    url = f"sqlite:///{(tmp_path / 'old.db').as_posix()}"
    monkeypatch.setenv("SHETU_DATABASE_URL", url)
    config.get_settings.cache_clear()
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "d5a1c9e7b3f2")
    engine = create_engine(url)
    rows = [("a", "2026-10-01", 4), ("b", "2026-12-01", 8)]
    with engine.begin() as c:
        for rid, day, hours in rows:
            c.execute(
                text(
                    "insert into availability (id, leave_id, person_id, hours_per_week,"
                    " answered_by_id, answered_on) values (:i, 'l', 'p', :h, 'm', :d)"
                ),
                {"i": rid, "h": hours, "d": day},
            )
    command.upgrade(cfg, "head")
    with Session(engine) as s:
        kept = s.scalars(select(Availability).order_by(Availability.answered_at)).all()
        assert [(k.id, k.hours_per_week, k.answered_at.date()) for k in kept] == [
            (i, h, date.fromisoformat(d)) for i, d, h in rows
        ]
    with engine.begin() as c:  # the previous version of the app, after a rollback
        c.execute(
            text(
                "insert into availability (id, leave_id, person_id, hours_per_week,"
                " answered_by_id, answered_on) values ('c', 'l', 'p', 5, 'm', '2026-12-14')"
            )
        )
    engine.dispose()
    config.get_settings.cache_clear()


# --- PostgreSQL only: SQLite has no row locks ----------------------------------------------------

PG = os.environ.get("SHETU_TEST_POSTGRES_URL", "")


@pytest.fixture
def pg(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with api_client(PG, monkeypatch) as c:
        yield c
        Base.metadata.drop_all(get_engine())


def _plan_for(session: Session, employee: str, cover: str, hours: float) -> str:
    start = date.today() + timedelta(days=400)
    leave = Leave(
        id=f"race-{employee}",
        employee_id=employee,
        manager_id=BOSS,
        starts_on=start,
        ends_on=start + timedelta(days=27),
    )
    session.add(leave)
    session.flush()
    duty = Duty(
        leave_id=leave.id,
        title="Race duty",
        hours_per_week=hours,
        evidence=Evidence.SAID,
        source=DutySource.INTERVIEW,
        confirmed=True,
    )
    session.add(duty)
    session.flush()
    span = {"starts_on": leave.starts_on, "ends_on": leave.ends_on}
    session.add(Assignment(duty_id=duty.id, cover_person_id=cover, **span))
    return leave.id


@pytest.mark.skipif(not PG, reason="needs SHETU_TEST_POSTGRES_URL")
def test_two_approvals_at_the_same_moment_cannot_both_take_the_last_hours(pg: TestClient) -> None:
    make = get_sessionmaker()
    with make() as s:
        ids = [_plan_for(s, who, "tanvir", 4) for who in ("shirin", "jannat")]  # Tanvir has 6
        s.commit()
    results: dict[str, list[str]] = {}

    def approve(leave_id: str) -> None:
        with make() as s:
            leave, hr = s.get(Leave, leave_id), s.get(Person, HR)
            assert leave is not None and hr is not None
            failing = services.approve_plan(s, leave, hr, services.plan_version(leave))
            results[leave_id] = [f.rule.value for f in failing]

    with make() as first:
        # The first approval has checked and written, and has not committed yet.
        services.lock_people(first, ["tanvir"])
        one = first.get(Leave, ids[0])
        assert one is not None
        one.status = LeaveStatus.ACTIVE
        for d in one.duties:
            for a in d.assignments:
                a.status = services.AssignmentStatus.APPROVED
        first.flush()
        second = threading.Thread(target=approve, args=(ids[1],))
        second.start()
        second.join(1.5)
        assert second.is_alive(), "the second approval did not wait for the first"
        first.commit()
    second.join(10)
    assert results == {ids[1]: ["R4"]}
