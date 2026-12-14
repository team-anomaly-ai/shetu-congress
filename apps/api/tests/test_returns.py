"""The return without the demo jump: opened from the records, proposed, answered, then closed."""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from shetu_api.db import get_sessionmaker
from shetu_api.domain.rules import MAX_PHASE_WEEKS, ReturnFact, check_return
from shetu_api.models import Assignment, AssignmentStatus, ChangeRequest, ChangeStatus, Leave
from tests.conftest import Clock, as_

API = "/api/v1/leaves"
LEAVE = f"{API}/leave-farhana"  # active in the seed, with an approved plan
BOSS, EMPLOYEE, HR = "rafiq", "farhana", "farzana"


def _end_in(days: int) -> date:
    """Move the running leave so that it ends this many days from today, with no open change."""
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana")
        assert leave is not None
        old, leave.ends_on = leave.ends_on, date.today() + timedelta(days=days)
        leave.starts_on = leave.ends_on - timedelta(weeks=20)
        for c in leave.changes:  # the seed has one waiting
            c.status = ChangeStatus.REJECTED
        for d in leave.duties:
            for a in d.assignments:
                a.ends_on = leave.ends_on if a.ends_on == old else a.ends_on
                a.starts_on = min(a.starts_on, leave.starts_on)
        s.commit()
        return leave.ends_on


def _record_change(duty_id: str, summary: str) -> None:
    """An approved report that the way a duty is done changed."""
    with get_sessionmaker()() as s:
        parsed = {"kind": "duty_changed", "duty_id": duty_id, "summary": summary}
        s.add(
            ChangeRequest(
                leave_id="leave-farhana",
                raw_text=summary,
                parsed=parsed,
                status=ChangeStatus.APPROVED,
                created_by_id="karim",
            )
        )
        s.commit()


def _open(client: TestClient) -> dict[str, Any]:
    r = client.post(f"{LEAVE}/return/open", headers=as_(BOSS))
    assert r.status_code == 200, r.text
    return r.json()


def _propose(client: TestClient, item: dict[str, Any], who: str = BOSS, **body: Any) -> Any:
    body = {"revision": item["revision"], "note": "It works well this way."} | body
    return client.post(f"/api/v1/return-items/{item['id']}/proposal", headers=as_(who), json=body)


def _answer(
    client: TestClient, item: dict[str, Any], decision: str, who: str = EMPLOYEE, note: str = ""
) -> Any:
    body = {"revision": item["revision"], "decision": decision, "note": note}
    return client.post(f"/api/v1/return-items/{item['id']}/decision", headers=as_(who), json=body)


def _item(view: dict[str, Any], item_id: str) -> dict[str, Any]:
    return next(i for i in view["items"] if i["id"] == item_id)


def _view(client: TestClient) -> Any:
    return client.get(f"{LEAVE}/return", headers=as_(BOSS)).json()


def _close(client: TestClient) -> Any:
    return client.post(f"{LEAVE}/close", headers=as_(BOSS))


def test_an_unchanged_job_returns_and_closes_without_the_demo_jump(
    client: TestClient, later: Clock
) -> None:
    _end_in(5)
    duties = client.get(LEAVE, headers=as_(BOSS)).json()["duties"]
    view = _open(client)
    assert [i["duty_id"] for i in view["items"]] == [d["id"] for d in duties]
    assert all(i["outcome"] == "returns" and i["employee_agreed"] for i in view["items"])
    assert all(i["covered_by"] for i in view["items"])
    later(6)  # they are due back
    assert _view(client)["can_close"] and _close(client).json()["status"] == "closed"
    log = [e["action"] for e in client.get(f"{LEAVE}/audit", headers=as_(HR)).json()]
    assert "return.opened" in log and "leave.closed" in log and "demo.jumped" not in log


@pytest.mark.parametrize(("days", "opens"), [(14, True), (15, False)])
def test_the_return_opens_in_the_last_days_of_the_leave(
    client: TestClient, days: int, opens: bool
) -> None:
    _end_in(days)
    view = client.get(f"{LEAVE}/return", headers=as_(BOSS)).json()
    assert (view["open_problem"] is None) is opens
    r = client.post(f"{LEAVE}/return/open", headers=as_(BOSS))
    assert r.status_code == (200 if opens else 409)


def test_only_the_manager_opens_it_and_only_once(client: TestClient) -> None:
    _end_in(5)
    for who in (EMPLOYEE, "karim"):
        assert client.post(f"{LEAVE}/return/open", headers=as_(who)).status_code == 403
    _open(client)
    assert client.post(f"{LEAVE}/return/open", headers=as_(BOSS)).status_code == 409


def test_a_recorded_change_waits_for_the_employee(client: TestClient, later: Clock) -> None:
    _end_in(5)
    duty = client.get(LEAVE, headers=as_(BOSS)).json()["duties"][0]
    _record_change(duty["id"], "The report now uses a new template.")
    view = _open(client)
    item = next(i for i in view["items"] if i["duty_id"] == duty["id"])
    assert item["outcome"] == "changed" and item["employee_agreed"] is None
    assert item["note"] == "The report now uses a new template."
    assert "Waiting for the employee's answer" in view["finding"]["message"]
    assert _close(client).status_code == 409
    assert _answer(client, item, "return").status_code == 409  # it is already theirs
    later(6)  # they are due back
    view = _answer(client, item, "agree").json()
    assert view["can_close"] and _close(client).status_code == 200


def test_a_transfer_is_disputed_then_changed_then_agreed(client: TestClient, later: Clock) -> None:
    _end_in(5)
    item = _open(client)["items"][0]
    holder = item["covered_by"][-1]
    view = _propose(client, item, outcome="stays_with_cover").json()
    item = _item(view, item["id"])
    assert item["holder_id"] == holder and item["employee_agreed"] is None
    assert _close(client).status_code == 409

    assert _answer(client, item, "agree", who=BOSS).status_code == 403  # nobody answers for them
    assert _answer(client, item, "agree", who=HR).status_code == 403
    assert _answer(client, item, "dispute").status_code == 409  # a dispute says what is wrong
    view = _answer(client, item, "dispute", note="I want this one back.").json()
    item = _item(view, item["id"])
    assert item["employee_agreed"] is False and item["employee_note"] == "I want this one back."
    assert "Disputed by the employee" in view["finding"]["message"]
    assert _close(client).status_code == 409

    # The manager answers with something else, and the old dispute does not count against it.
    view = _propose(client, item, outcome="changed", note="Monthly instead of weekly.").json()
    item = _item(view, item["id"])
    assert item["employee_agreed"] is None and item["holder_id"] is None
    assert item["employee_note"] == ""
    later(6)  # they are due back
    view = _answer(client, item, "agree").json()
    assert view["can_close"] and _close(client).status_code == 200


def test_an_agreed_transfer_closes_and_the_employee_can_take_a_duty_back(
    client: TestClient, later: Clock
) -> None:
    _end_in(5)
    first, second = _open(client)["items"][:2]
    stays = _item(_propose(client, first, outcome="stays_with_cover").json(), first["id"])
    back = _item(_propose(client, second, outcome="stays_with_cover").json(), second["id"])
    _answer(client, stays, "agree")
    view = _answer(client, back, "return").json()
    assert _item(view, back["id"])["outcome"] == "returns"
    assert _item(view, back["id"])["holder_id"] is None
    later(6)  # they are due back
    assert _close(client).status_code == 200


def test_an_answer_counts_only_for_the_proposal_it_was_given_to(client: TestClient) -> None:
    _end_in(5)
    seen = _open(client)["items"][0]
    seen = _item(_propose(client, seen, outcome="changed").json(), seen["id"])
    now = _item(_propose(client, seen, outcome="stays_with_cover").json(), seen["id"])
    r = _answer(client, seen, "agree")  # the page still shows the first proposal
    assert r.status_code == 409 and "changed since you opened it" in r.json()["detail"]
    assert _propose(client, seen, outcome="returns").status_code == 409
    assert _answer(client, now, "agree").status_code == 200


def test_a_temporary_extension_needs_both_people_and_keeps_the_cover_link(
    client: TestClient, later: Clock
) -> None:
    end = _end_in(5)
    until = end + timedelta(weeks=4)
    item = _open(client)["items"][0]
    view = _propose(client, item, outcome="extended", until=until.isoformat()).json()
    item = _item(view, item["id"])
    holder = item["holder_id"]
    assert item["outcome"] == "returns" and item["phase_until"] == until.isoformat()
    assert item["employee_agreed"] is None and not view["can_close"]
    assert "Waiting" in view["finding"]["message"]

    view = _answer(client, item, "agree").json()
    assert view["finding"]["ok"] and not view["can_close"]  # the manager approves the whole set
    assert _close(client).status_code == 409
    later(6)  # they are due back
    view = client.post(f"{LEAVE}/return/phase/approve", headers=as_(BOSS)).json()
    assert view["phase_approved"] and view["can_close"]

    out = client.get(f"{LEAVE}/outbox", headers=as_(BOSS)).json()
    link = next(m["link"] for m in out if m["person_id"] == holder).rsplit("/", 1)[-1]
    assert date.fromtimestamp(int(link.split(".")[2])) >= until - timedelta(days=1)
    brief = client.get(f"/api/v1/cover/{link}").json()
    kept = next(d for d in brief["duties"] if d["title"] == item["duty_title"])
    assert kept["ends_on"] == (until - timedelta(days=1)).isoformat()
    assert _close(client).status_code == 200


def test_changing_an_extension_undoes_its_approval(client: TestClient) -> None:
    end = _end_in(5)
    item = _open(client)["items"][0]
    until = (end + timedelta(weeks=2)).isoformat()
    item = _item(_propose(client, item, outcome="extended", until=until).json(), item["id"])
    item = _item(_answer(client, item, "agree").json(), item["id"])
    client.post(f"{LEAVE}/return/phase/approve", headers=as_(BOSS))
    later = (end + timedelta(weeks=8)).isoformat()
    view = _propose(client, item, outcome="extended", until=later).json()
    assert not view["phase_approved"] and not view["can_close"]


def test_an_extension_has_a_longest_length(client: TestClient) -> None:
    end = _end_in(5)
    item = _open(client)["items"][0]
    last = end + timedelta(days=1, weeks=MAX_PHASE_WEEKS)
    for until in (None, end, end + timedelta(days=1), last + timedelta(days=1)):
        sent = until.isoformat() if until else None
        assert _propose(client, item, outcome="extended", until=sent).status_code == 409, until
    ok = _propose(client, item, outcome="extended", until=last.isoformat())
    assert ok.status_code == 200


def test_a_proposal_needs_a_reason_a_teammate_and_the_manager(client: TestClient) -> None:
    _end_in(5)
    item = _open(client)["items"][0]
    assert _propose(client, item, outcome="changed", note=" ").status_code == 409
    for stranger in ("nasrin", EMPLOYEE):  # another organization; the employee
        r = _propose(client, item, outcome="stays_with_cover", holder_id=stranger)
        assert r.status_code == 409 and "this team" in r.json()["detail"]
    for who in (EMPLOYEE, HR, "karim"):
        assert _propose(client, item, who=who, outcome="changed").status_code == 403


def test_a_transfer_respects_signing_authority(client: TestClient) -> None:
    _end_in(5)
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana")
        assert leave is not None
        duty = min(leave.duties, key=lambda d: d.position)
        duty.signing_needed = 10**9
        s.commit()
    item = _open(client)["items"][0]
    r = _propose(client, item, outcome="stays_with_cover")
    assert r.status_code == 409 and "cannot sign" in r.json()["detail"]


def test_a_duty_that_changed_hands_shows_everyone_who_held_it(client: TestClient) -> None:
    end = _end_in(5)
    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-farhana")
        assert leave is not None
        duty = min(leave.duties, key=lambda d: d.position)
        for a in list(duty.assignments):
            s.delete(a)
        split = end - timedelta(days=30)
        spans = (("arman", split, end), ("karim", leave.starts_on, split - timedelta(days=1)))
        for person, first, last in spans:  # stored latest first on purpose
            s.add(
                Assignment(
                    duty_id=duty.id,
                    cover_person_id=person,
                    starts_on=first,
                    ends_on=last,
                    status=AssignmentStatus.APPROVED,
                )
            )
        s.commit()
    item = _open(client)["items"][0]
    assert item["covered_by"] == ["karim", "arman"]
    view = _propose(client, item, outcome="stays_with_cover").json()
    assert _item(view, item["id"])["holder_id"] == "arman"


def test_the_demo_jump_records_the_same_steps_and_says_it_was_scripted(client: TestClient) -> None:
    _end_in(60)  # weeks before the real return could open
    view = client.post(f"{LEAVE}/demo/fast-forward", headers=as_(BOSS)).json()
    assert not view["can_close"]
    log = client.get(f"{LEAVE}/audit", headers=as_(HR)).json()
    actions = [e["action"] for e in log]
    assert {"demo.jumped", "return.opened", "return.proposed", "return.agree"} <= set(actions)
    assert any("scripted" in e["summary"] for e in log if e["action"] == "demo.jumped")


def test_r8_waits_for_an_answer_to_anything_that_differs() -> None:
    same = ReturnFact("a", "Payroll", False, True)
    assert check_return([same]).ok
    for agreed, ok in ((None, False), (False, False), (True, True)):
        later = ReturnFact("b", "Visits", False, agreed, needs_answer=True)
        assert check_return([same, later]).ok is ok
        moved = ReturnFact("c", "Reports", True, agreed)
        assert check_return([same, moved]).ok is ok
