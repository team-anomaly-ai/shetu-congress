"""The last days of a leave: the return is being prepared while the employee is still away, so the
cover, the plan and the reports have to keep working until the day they are due back."""

import threading
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from shetu_api import returns, services
from shetu_api.ai import tasks
from shetu_api.ai.schemas import ParsedChange
from shetu_api.db import get_sessionmaker
from shetu_api.models import (
    AssignmentStatus,
    AuditEvent,
    Availability,
    ChangeRequest,
    Leave,
    LeaveStatus,
    Person,
)
from shetu_api.schemas import ReturnNeedsIn
from tests.conftest import Clock, approve, as_
from tests.test_concurrency import both, needs_pg, pg  # noqa: F401  (fixtures)
from tests.test_returns import (
    BOSS,
    EMPLOYEE,
    HR,
    LEAVE,
    _answer,
    _close,
    _end_in,
    _item,
    _open,
    _propose,
    _view,
)

MAHMUD = "/api/v1/leaves/leave-mahmud"


def _move_end(client: TestClient, end: date) -> Any:
    body = {"ends_on": end.isoformat()}
    return client.put(f"{LEAVE}/end", headers=as_(BOSS), json=body)


def _fresh_answers() -> None:
    """Every colleague answered today and has time."""
    with get_sessionmaker()() as s:
        for person in ("nabila", "karim", "arman", "sumaiya"):
            s.add(
                Availability(
                    leave_id="leave-farhana",
                    person_id=person,
                    hours_per_week=40,
                    answered_by_id=BOSS,
                    answered_on=date.today(),
                )
            )
        s.commit()


def _report(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, url: str = f"{LEAVE}/changes", **read: Any
) -> Any:
    """Report a change that the model reads as `read`."""
    parsed = ParsedChange.model_validate({"kind": "duty_changed", "summary": "It changed."} | read)
    monkeypatch.setattr(tasks, "parse_change", lambda *a, **k: parsed)
    headers = as_(BOSS) if url.startswith(LEAVE) else {}
    return client.post(url, headers=headers, json={"text": "It changed."})


def _decide(client: TestClient, change_id: str, yes: bool = True) -> Any:
    url = f"/api/v1/changes/{change_id}/decision"
    return client.post(url, headers=as_(BOSS), json={"approve": yes})


def _elsewhere(client: TestClient, person: str) -> float:
    plan = client.get(MAHMUD, headers=as_(BOSS)).json()
    return next(c["elsewhere"] for c in plan["capacity"] if c["person_id"] == person)


# --- closing waits for the day the employee is due back ------------------------------------------


def test_a_settled_return_still_waits_for_the_day_they_are_due_back(
    client: TestClient, later: Clock
) -> None:
    end = _end_in(5)
    _open(client)
    for day in (0, 5):  # today, and the last day away
        later(day)
        view = _view(client)
        assert not view["can_close"]
        r = _close(client)
        assert r.status_code == 409 and f"{end + timedelta(days=1):%d %b %Y}" in str(r.json())
    later(6)
    assert _view(client)["can_close"] and _close(client).status_code == 200


def test_cover_and_absence_count_until_the_last_day(client: TestClient) -> None:
    """Mahmud's leave starts in 5 weeks. Arman covers for Farhana until week 6."""
    _end_in(42)
    held = _elsewhere(client, "arman")
    assert held > 0
    with (
        get_sessionmaker()() as s
    ):  # closed early, as version 1 allowed and the demo date still does
        leave = s.get(Leave, "leave-farhana")
        assert leave is not None
        leave.status = LeaveStatus.CLOSED
        s.commit()
    assert _elsewhere(client, "arman") == held
    plan = client.get(MAHMUD, headers=as_(BOSS)).json()["assignments"][0]
    r = client.patch(
        f"/api/v1/assignments/{plan['id']}", headers=as_(BOSS), json={"cover_person_id": EMPLOYEE}
    )
    r5 = next(f for f in r.json()["findings"] if f["rule"] == "R5")
    assert not r5["ok"] and "Farhana" in r5["message"]


def test_an_early_return_moves_the_last_day_first(client: TestClient) -> None:
    _end_in(5)
    _open(client)
    yesterday = date.today() - timedelta(days=1)
    assert _move_end(client, yesterday - timedelta(days=1)).status_code == 422
    plan = _move_end(client, yesterday)
    assert plan.status_code == 200, plan.text
    assert {a["ends_on"] for a in plan.json()["assignments"]} == {yesterday.isoformat()}
    assert _view(client)["can_close"] and _close(client).status_code == 200
    log = client.get(f"{LEAVE}/audit", headers=as_(HR)).json()
    assert "leave.end_changed" in [e["action"] for e in log]


def test_the_demo_date_is_marked_and_releases_nothing(client: TestClient) -> None:
    end = _end_in(42)
    held = _elsewhere(client, "arman")
    view = client.post(f"{LEAVE}/demo/fast-forward", headers=as_(BOSS)).json()
    back = (end + timedelta(days=1)).isoformat()
    assert client.get(LEAVE, headers=as_(BOSS)).json()["demo_today"] == back
    assert client.get(MAHMUD, headers=as_(BOSS)).json()["demo_today"] is None
    for item in view["items"]:
        if item["employee_agreed"] is None:
            view = _answer(client, item, "return").json()
    assert view["can_close"] and _close(client).status_code == 200
    assert _elsewhere(client, "arman") == held  # the simulated close frees nobody
    log = client.get(f"{LEAVE}/audit", headers=as_(HR)).json()
    closed = next(e for e in log if e["action"] == "leave.closed")
    assert closed["detail"]["demo_today"] == back and "demo" in closed["summary"]


def test_the_demo_jump_also_works_once_the_return_is_open(client: TestClient) -> None:
    _end_in(5)
    before = _open(client)["items"]
    r = client.post(f"{LEAVE}/demo/fast-forward", headers=as_(BOSS))
    assert r.status_code == 200 and r.json()["items"] == before and r.json()["can_close"]
    assert client.post(f"{LEAVE}/demo/fast-forward", headers=as_(BOSS)).status_code == 409


def test_the_demo_date_means_nothing_outside_demo_mode(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _end_in(5)
    _open(client)
    client.post(f"{LEAVE}/demo/fast-forward", headers=as_(BOSS))
    monkeypatch.setattr(services.get_settings(), "demo_mode", False)
    assert not _view(client)["can_close"] and _close(client).status_code == 409


# --- cover stays manageable until then -----------------------------------------------------------


def test_an_extension_can_be_approved_after_the_return_was_opened(client: TestClient) -> None:
    end = _end_in(5)
    _fresh_answers()
    _move_end(client, end + timedelta(days=7))
    _open(client)  # the added days still wait
    assert _view(client)["cover_open"]
    r = approve(client, LEAVE, as_(HR))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "returning"
    assert all(a["status"] == "approved" for a in r.json()["assignments"])
    assert not _view(client)["cover_open"]


def test_cover_lost_in_the_last_days_can_be_given_to_someone_else(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _end_in(5)
    _fresh_answers()
    _open(client)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    change = _report(
        client,
        monkeypatch,
        kind="cover_unavailable",
        duty_ref="D1",
        person_id="nabila",
        effective_from=tomorrow,
    )
    assert _decide(client, change.json()["id"]).status_code == 200
    plan = client.get(LEAVE, headers=as_(BOSS)).json()
    assert not next(f for f in plan["findings"] if f["rule"] == "R3")["ok"]
    (gap,) = [a for a in plan["assignments"] if a["cover_person_id"] is None]
    r = client.patch(
        f"/api/v1/assignments/{gap['id']}", headers=as_(BOSS), json={"cover_person_id": "karim"}
    )
    assert r.status_code == 200, r.text
    assert approve(client, LEAVE, as_(HR)).status_code == 200


def test_cover_never_settled_does_not_hold_the_return_for_ever(
    client: TestClient, later: Clock
) -> None:
    end = _end_in(5)
    _open(client)
    _move_end(client, end + timedelta(days=7))
    later(6)  # the first planned return day: the leave was extended, so they are still away
    assert _close(client).status_code == 409
    later(13)
    assert _view(client)["can_close"] and _close(client).status_code == 200
    log = client.get(f"{LEAVE}/audit", headers=as_(HR)).json()
    closed = next(e for e in log if e["action"] == "leave.closed")
    assert (
        len(closed["detail"]["cover_open"]) == 4 and "without approved cover" in closed["summary"]
    )


def test_moving_the_end_withdraws_later_restarts(client: TestClient) -> None:
    """Their dates were agreed for the old last day."""
    end = _end_in(5)
    item = _open(client)["items"][0]
    until = (end + timedelta(weeks=1)).isoformat()
    item = _item(_propose(client, item, outcome="extended", until=until).json(), item["id"])
    _fresh_answers()
    _answer(client, item, "agree")
    client.post(f"{LEAVE}/return/phase/approve", headers=as_(BOSS))
    _move_end(client, end + timedelta(weeks=3))
    view = _view(client)
    now = _item(view, item["id"])
    assert now["phase_until"] is None and now["holder_id"] is None and not view["phase_approved"]
    assert now["revision"] > item["revision"] + 1


# --- changes reported in the last days -----------------------------------------------------------


def test_a_change_in_the_last_days_reaches_the_comparison(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, later: Clock
) -> None:
    _end_in(5)
    first = _open(client)["items"][0]
    later(6)
    change = _report(client, monkeypatch, duty_ref="D1", summary="A new template.").json()
    r = _close(client)
    assert r.status_code == 409 and "open changes" in str(r.json())
    assert not _view(client)["can_close"]
    assert _decide(client, change["id"]).status_code == 200
    item = _item(_view(client), first["id"])
    assert (item["outcome"], item["note"], item["employee_agreed"]) == (
        "changed",
        "A new template.",
        None,
    )
    assert _answer(client, first, "agree").status_code == 409  # not the text they read
    assert _close(client).status_code == 409
    # The manager cannot call it unchanged now.
    back = _item(_propose(client, item, outcome="returns").json(), item["id"])
    assert back["outcome"] == "changed" and back["employee_agreed"] is None
    assert _answer(client, back, "agree").json()["can_close"]
    assert _close(client).status_code == 200


def test_a_change_to_a_duty_that_moved_asks_the_employee_again(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _end_in(5)
    item = _open(client)["items"][0]
    item = _item(_propose(client, item, outcome="stays_with_cover").json(), item["id"])
    _answer(client, item, "agree")
    change = _report(client, monkeypatch, duty_ref="D1", summary="Now twice as long.").json()
    _decide(client, change["id"])
    now = _item(_view(client), item["id"])
    assert now["outcome"] == "stays_with_cover" and now["employee_agreed"] is None
    assert now["note"] == "It works well this way. Now twice as long."


def test_a_colleague_who_cannot_go_on_does_not_keep_the_duty(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _end_in(5)
    item = _open(client)["items"][0]
    item = _item(_propose(client, item, outcome="stays_with_cover").json(), item["id"])
    _answer(client, item, "agree")
    change = _report(
        client, monkeypatch, kind="cover_unavailable", duty_ref="D1", person_id=item["holder_id"]
    ).json()
    _decide(client, change["id"])
    now = _item(_view(client), item["id"])
    assert now["outcome"] == "returns" and now["holder_id"] is None


def test_a_cover_link_can_report_until_the_leave_closes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, later: Clock
) -> None:
    _end_in(5)
    out = client.get(f"{LEAVE}/outbox", headers=as_(BOSS)).json()
    link = next(m["link"] for m in out if m["person_id"] == "karim").removeprefix("/cover/")
    url = f"/api/v1/cover/{link}/changes"
    _open(client)
    assert _report(client, monkeypatch, url, duty_ref="D2").status_code == 200
    (change,) = [
        c
        for c in client.get(f"{LEAVE}/changes", headers=as_(BOSS)).json()
        if c["status"] == "proposed"
    ]
    assert _decide(client, change["id"], yes=False).status_code == 200
    later(6)
    assert _close(client).status_code == 200
    assert _report(client, monkeypatch, url, duty_ref="D2").status_code == 409


@pytest.mark.parametrize("stage", [LeaveStatus.PLANNING, LeaveStatus.CLOSED])
def test_no_report_lands_where_nobody_can_decide_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, stage: LeaveStatus
) -> None:
    _set_status(stage)
    assert _report(client, monkeypatch).status_code == 409


def _set_status(stage: LeaveStatus) -> None:
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana", with_for_update=True)
        assert leave is not None
        leave.status = stage
        s.commit()


# --- two people at the same moment ---------------------------------------------------------------


def test_a_leave_that_closes_while_a_report_is_read_takes_no_report(
    both: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def read(*a: Any, **k: Any) -> ParsedChange:
        _set_status(LeaveStatus.CLOSED)
        return ParsedChange(kind="other", summary="Too late.")

    monkeypatch.setattr(tasks, "parse_change", read)
    r = both.post(f"{LEAVE}/changes", headers=as_(BOSS), json={"text": "Too late."})
    assert r.status_code == 409
    with get_sessionmaker()() as s:
        assert not s.scalars(
            select(ChangeRequest).where(ChangeRequest.raw_text == "Too late.")
        ).all()


NEEDS = ReturnNeedsIn(hours_per_week=3, phase_weeks=2, no_travel=False)


@pytest.mark.parametrize("step", ["needs", "phase", "approve"])
@pytest.mark.parametrize("stage", [LeaveStatus.CLOSED, LeaveStatus.ACTIVE])
def test_a_return_step_checks_the_stage_after_it_waited(
    both: TestClient,  # noqa: F811
    step: str,
    stage: LeaveStatus,
) -> None:
    """The session read the leave at its return stage, then someone else moved it on."""
    _end_in(5)
    _open(both)
    with get_sessionmaker()() as s:
        leave, boss = s.get(Leave, "leave-farhana"), s.get(Person, BOSS)
        assert leave is not None and boss is not None and leave.return_items
        s.commit()
        _set_status(stage)
        with pytest.raises(returns.ReturnConflictError):
            if step == "needs":
                returns.set_return_needs(s, leave, NEEDS, boss)
            elif step == "phase":
                returns.apply_phasing(s, leave, boss)
            else:
                returns.approve_phasing(s, leave, boss)
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana")
        assert leave is not None
        assert (leave.return_phase_weeks, leave.return_phase_approved) == (0, False)


def test_an_approval_checks_the_stage_after_it_waited(both: TestClient) -> None:  # noqa: F811
    _end_in(5)
    _fresh_answers()
    with get_sessionmaker()() as s:
        leave, hr = s.get(Leave, "leave-farhana"), s.get(Person, HR)
        assert leave is not None and hr is not None
        version = services.plan_version(leave)
        s.commit()
        _set_status(LeaveStatus.CLOSED)
        with pytest.raises(services.PlanChangedError):
            services.approve_plan(s, leave, hr, version)


@needs_pg
@pytest.mark.parametrize("step", ["needs", "phase", "phase/approve", "cover"])
def test_a_request_that_waits_for_the_close_changes_nothing(
    pg: TestClient,  # noqa: F811
    step: str,
) -> None:
    """The close holds the lock and has not committed when the other request arrives."""
    _end_in(5)
    _fresh_answers()
    _open(pg)
    version = pg.get(LEAVE, headers=as_(HR)).json()["plan_version"]
    result: list[int] = []

    def act() -> None:
        if step == "needs":
            r = pg.put(f"{LEAVE}/return/needs", headers=as_(EMPLOYEE), json=NEEDS.model_dump())
        elif step == "cover":
            body = {"plan_version": version}
            r = pg.post(f"{LEAVE}/cover/approve", headers=as_(HR), json=body)
        else:
            who = EMPLOYEE if step == "phase" else BOSS
            r = pg.post(f"{LEAVE}/return/{step}", headers=as_(who))
        result.append(r.status_code)

    with get_sessionmaker()() as closing:
        leave = closing.get(Leave, "leave-farhana", with_for_update=True)
        assert leave is not None
        leave.status = LeaveStatus.CLOSED
        closing.flush()
        other = threading.Thread(target=act)
        other.start()
        other.join(1.5)
        assert other.is_alive(), "the request did not wait for the close"
        closing.commit()
    other.join(10)
    assert result == [409]
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana")
        assert leave is not None and leave.status == LeaveStatus.CLOSED
        assert (leave.return_phase_weeks, leave.return_phase_approved) == (0, False)


# --- R12 for a longer leave ----------------------------------------------------------------------


def _r12_blocks(client: TestClient, who: str) -> bool:
    r = approve(client, LEAVE, as_(who))
    return r.status_code == 409 and any(f["rule"] == "R12" for f in r.json()["detail"])


def _record(actor: str, action: str, days_ago: int = 0) -> None:
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana")
        person = s.get(Person, actor)
        assert leave is not None and person is not None
        services.audit(s, person, action, leave)
        s.flush()
        s.commit()
        if days_ago:
            event = s.scalars(
                select(AuditEvent)
                .where(AuditEvent.leave_id == leave.id)
                .order_by(AuditEvent.at.desc())
            ).first()
            assert event is not None
            event.at -= timedelta(days=days_ago)
            s.commit()


def test_whoever_extends_a_leave_does_not_approve_the_added_days(client: TestClient) -> None:
    """Someone else prepared the first plan, for example the manager before this one."""
    _end_in(5)
    _fresh_answers()
    with get_sessionmaker()() as s:
        for e in s.scalars(select(AuditEvent).where(AuditEvent.action == "cover.proposed")):
            e.actor_id = "selina"
        s.commit()
    _move_end(client, date.today() + timedelta(days=12))
    assert client.get(LEAVE, headers=as_(HR)).json()["plan_maker"]["id"] == BOSS
    assert _r12_blocks(client, BOSS)
    assert approve(client, LEAVE, as_(HR)).status_code == 200


def test_everyone_who_prepared_a_part_since_the_last_approval_is_a_maker(
    client: TestClient,
) -> None:
    end = _end_in(5)
    _fresh_answers()
    _move_end(client, end + timedelta(days=7))
    _record(HR, "assignment.changed")  # a later edit by someone else does not clear the manager
    assert _r12_blocks(client, BOSS) and _r12_blocks(client, HR)


def test_an_earlier_plan_does_not_count_after_its_approval(client: TestClient) -> None:
    end = _end_in(5)
    _fresh_answers()
    _record(HR, "assignment.changed", days_ago=70)  # before the approval 58 days ago
    _move_end(client, end + timedelta(days=7))
    assert approve(client, LEAVE, as_(HR)).status_code == 200
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana")
        assert leave is not None
        assert all(
            a.status == AssignmentStatus.APPROVED for d in leave.duties for a in d.assignments
        )
