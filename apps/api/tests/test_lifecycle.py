"""A leave moves one way: planning, active, returning, closed. These tests try to break that."""

from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select

from shetu_api.db import get_sessionmaker
from shetu_api.models import Leave, ReturnItem
from tests.conftest import approve, as_

API = "/api/v1/leaves"
NUSRAT = f"{API}/leave-nusrat"
FARHANA = f"{API}/leave-farhana"
IMRAN = f"{API}/leave-imran"
ANSWER = {"text": "protimash er 10 tarikh er age Donor A er expense reconcile kori"}


def _proposed(client: TestClient, karim_hours: float = 40) -> dict[str, Any]:
    """Nusrat's Role Map confirmed and a cover plan proposed."""
    me, boss = as_("nusrat"), as_("rafiq")
    client.post(f"{NUSRAT}/interview/start", headers=me)
    for d in client.post(f"{NUSRAT}/interview/reply", headers=me, json=ANSWER).json()["duties"]:
        client.patch(f"/api/v1/duties/{d['id']}", headers=me, json={"confirmed": True})
    client.post(f"{NUSRAT}/cover/propose", headers=boss)
    body = {"hours_per_week": karim_hours}
    return client.put(f"{NUSRAT}/availability/karim", headers=boss, json=body).json()


def _approved(client: TestClient) -> dict[str, Any]:
    _proposed(client)
    r = approve(client, f"{NUSRAT}", as_("farzana"))
    assert r.status_code == 200, r.text
    return r.json()


def _status(client: TestClient, leave: str) -> str:
    return client.get(leave, headers=as_("farzana")).json()["status"]


def test_a_leave_closes_only_from_the_return_stage(client: TestClient) -> None:
    for leave, stage in ((NUSRAT, "planning"), (FARHANA, "active")):
        r = client.post(f"{leave}/close", headers=as_("rafiq"))
        assert r.status_code == 409 and "return" in r.json()["detail"]["message"]
        assert _status(client, leave) == stage
        assert client.get(f"{leave}/return", headers=as_("rafiq")).json()["can_close"] is False


def test_a_leave_does_not_close_while_a_duty_has_no_return_decision(client: TestClient) -> None:
    with get_sessionmaker()() as s:
        item = s.scalars(select(ReturnItem).where(ReturnItem.leave_id == "leave-imran")).first()
        assert item is not None
        title = item.duty.title
        s.delete(item)
        s.commit()
    view = client.get(f"{IMRAN}/return", headers=as_("rafiq")).json()
    assert view["can_close"] is False and title in view["finding"]["message"]
    r = client.post(f"{IMRAN}/close", headers=as_("rafiq"))
    assert r.status_code == 409 and title in r.json()["detail"]["message"]


def test_a_closed_leave_stays_closed(client: TestClient) -> None:
    boss = as_("rafiq")
    assert client.post(f"{IMRAN}/close", headers=boss).status_code == 200
    assert client.post(f"{IMRAN}/close", headers=boss).status_code == 409
    assert client.post(f"{IMRAN}/demo/fast-forward", headers=boss).status_code == 409
    assert client.post(f"{IMRAN}/cover/propose", headers=boss).status_code == 409
    assert _status(client, IMRAN) == "closed"


def test_the_demo_jump_needs_an_approved_plan(client: TestClient) -> None:
    _proposed(client)
    assert client.post(f"{NUSRAT}/demo/fast-forward", headers=as_("rafiq")).status_code == 409
    assert _status(client, NUSRAT) == "planning"


def test_proposing_cover_again_cannot_wipe_a_running_plan(client: TestClient) -> None:
    before = _approved(client)["assignments"]
    assert client.post(f"{NUSRAT}/cover/propose", headers=as_("rafiq")).status_code == 409
    after = client.get(NUSRAT, headers=as_("rafiq")).json()["assignments"]
    assert after == before and all(a["status"] == "approved" for a in after)


def test_a_change_is_decided_once(client: TestClient) -> None:
    _approved(client)
    boss = as_("rafiq")
    text = {"text": "Ami ar donor reconciliation korte parbo na"}
    change = client.post(f"{NUSRAT}/changes", headers=as_("karim"), json=text).json()
    decide = f"/api/v1/changes/{change['id']}/decision"
    assert client.post(decide, headers=boss, json={"approve": True}).status_code == 200
    assert client.post(decide, headers=boss, json={"approve": False}).status_code == 409
    (kept,) = client.get(f"{NUSRAT}/changes", headers=boss).json()
    assert kept["status"] == "approved"


def test_the_return_waits_until_every_reported_change_is_decided(client: TestClient) -> None:
    _approved(client)
    boss = as_("rafiq")
    text = {"text": "Ami ar donor reconciliation korte parbo na"}
    change = client.post(f"{NUSRAT}/changes", headers=as_("karim"), json=text).json()
    r = client.post(f"{NUSRAT}/demo/fast-forward", headers=boss)
    assert r.status_code == 409 and "open changes" in r.json()["detail"]
    decide = f"/api/v1/changes/{change['id']}/decision"
    assert client.post(decide, headers=boss, json={"approve": False}).status_code == 200
    assert client.post(f"{NUSRAT}/demo/fast-forward", headers=boss).status_code == 200
    # Once the return started, a late change can be reported but not applied to the plan.
    late = client.post(f"{NUSRAT}/changes", headers=as_("karim"), json=text).json()
    decide = f"/api/v1/changes/{late['id']}/decision"
    assert client.post(decide, headers=boss, json={"approve": True}).status_code == 409
    assert client.post(decide, headers=boss, json={"approve": False}).status_code == 200


def test_another_answer_after_cover_is_proposed_does_not_copy_the_role_map(
    client: TestClient,
) -> None:
    duties = _proposed(client)["duties"]
    me = as_("nusrat")
    for d in duties:
        client.patch(f"/api/v1/duties/{d['id']}", headers=me, json={"confirmed": False})
    again = client.post(f"{NUSRAT}/interview/reply", headers=me, json=ANSWER).json()["duties"]
    assert sorted(d["title"] for d in again) == sorted(d["title"] for d in duties)


def test_an_empty_plan_cannot_be_approved(client: TestClient) -> None:
    r = approve(client, f"{API}/leave-arif", as_("nasrin"))
    assert r.status_code == 409 and "Role Map" in r.json()["detail"][0]["message"]


def test_someone_away_at_the_same_time_cannot_be_given_cover(client: TestClient) -> None:
    plan = _proposed(client)
    r = client.patch(  # Farhana's own leave overlaps Nusrat's
        f"/api/v1/assignments/{plan['assignments'][0]['id']}",
        headers=as_("rafiq"),
        json={"cover_person_id": "farhana"},
    )
    r5 = next(f for f in r.json()["findings"] if f["rule"] == "R5")
    assert not r5["ok"] and "Farhana" in r5["message"]
    assert approve(client, f"{NUSRAT}", as_("farzana")).status_code == 409


def test_a_colleague_back_before_the_cover_starts_is_not_blocked(client: TestClient) -> None:
    plan = _proposed(client)
    with get_sessionmaker()() as s:
        nusrat, farhana = s.get(Leave, "leave-nusrat"), s.get(Leave, "leave-farhana")
        assert nusrat is not None and farhana is not None
        farhana.ends_on = nusrat.starts_on - timedelta(days=1)
        s.commit()
    r = client.patch(
        f"/api/v1/assignments/{plan['assignments'][0]['id']}",
        headers=as_("rafiq"),
        json={"cover_person_id": "farhana"},
    )
    assert next(f for f in r.json()["findings"] if f["rule"] == "R5")["ok"]


def test_an_approval_is_for_the_plan_that_was_read(client: TestClient) -> None:
    _proposed(client)
    hr = as_("farzana")
    seen = client.get(NUSRAT, headers=hr).json()
    assert client.get(NUSRAT, headers=hr).json()["plan_version"] == seen["plan_version"]

    body = {"hours_per_week": seen["duties"][0]["hours_per_week"] + 1}
    client.patch(f"/api/v1/duties/{seen['duties'][0]['id']}", headers=as_("nusrat"), json=body)
    old = {"plan_version": seen["plan_version"]}
    r = client.post(f"{NUSRAT}/cover/approve", headers=hr, json=old)
    assert r.status_code == 409 and "changed since you opened it" in r.json()["detail"]
    assert _status(client, NUSRAT) == "planning"
    assert client.post(f"{NUSRAT}/cover/approve", headers=hr).status_code == 422
    assert approve(client, NUSRAT, hr).status_code == 200
