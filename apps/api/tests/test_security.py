"""Loopholes found in the permissions audit of 12 Dec 2026, each with the request that used to work.

Every test sends the request a person could really send. Nothing here weakens a rule: it checks
that the server refuses what the interface never offers.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.conftest import approve, as_

NGO_LEAVE = "/api/v1/leaves/leave-nusrat"
UNI_LEAVE = "/api/v1/leaves/leave-arif"


# --- HR belongs to one organization ----------------------------------------------------------------


def test_hr_of_another_organization_cannot_see_or_approve(client: TestClient) -> None:
    assert client.get(NGO_LEAVE, headers=as_("farzana")).status_code == 200
    assert client.get(UNI_LEAVE, headers=as_("farzana")).status_code == 403
    assert client.get(NGO_LEAVE, headers=as_("nasrin")).status_code == 403
    assert client.get(UNI_LEAVE, headers=as_("nasrin")).status_code == 200
    assert approve(client, f"{UNI_LEAVE}", as_("farzana")).status_code == 403
    assert client.get(f"{UNI_LEAVE}/audit", headers=as_("farzana")).status_code == 403
    assert client.get(f"{UNI_LEAVE}/outbox", headers=as_("farzana")).status_code == 403


def test_hr_lists_only_leaves_of_its_own_organization(client: TestClient) -> None:
    ids = {lv["id"] for lv in client.get("/api/v1/leaves", headers=as_("nasrin")).json()}
    assert ids == {"leave-arif"}


# --- the cover plan accepts only people from the leave's own team ----------------------------------


def test_an_assignment_cannot_go_to_someone_outside_the_team(client: TestClient) -> None:
    boss = as_("rafiq")
    detail = client.get("/api/v1/leaves/leave-mahmud", headers=boss).json()
    url = f"/api/v1/assignments/{detail['assignments'][0]['id']}"
    on_leave = detail["employee"]["id"]
    assert client.patch(url, headers=boss, json={"cover_person_id": "mehedi"}).status_code == 422
    assert client.patch(url, headers=boss, json={"cover_person_id": "nobody"}).status_code == 422
    # The person on leave cannot cover their own duty either.
    assert client.patch(url, headers=boss, json={"cover_person_id": on_leave}).status_code == 422
    assert client.patch(url, headers=boss, json={"cover_person_id": "karim"}).status_code == 200


def test_availability_cannot_be_set_for_someone_outside_the_team(client: TestClient) -> None:
    boss = as_("rafiq")
    put = f"{NGO_LEAVE}/availability"
    assert client.put(f"{put}/mehedi", headers=boss, json={"hours_per_week": 5}).status_code == 422
    assert client.put(f"{put}/nobody", headers=boss, json={"hours_per_week": 5}).status_code == 422
    assert client.put(f"{put}/karim", headers=boss, json={"hours_per_week": 5}).status_code == 200


# --- work after approval goes through the plan and the change requests -----------------------------


def _active_leave(client: TestClient) -> dict:
    leaves = client.get("/api/v1/leaves", headers=as_("farzana")).json()
    leave = next(lv for lv in leaves if lv["status"] == "active")
    detail = client.get(f"/api/v1/leaves/{leave['id']}", headers=as_("farzana")).json()
    return {"id": leave["id"], "employee": leave["employee"]["id"], "detail": detail}


def test_the_role_map_is_closed_once_the_leave_is_active(client: TestClient) -> None:
    leave = _active_leave(client)
    duty_id = leave["detail"]["duties"][0]["id"]
    me = as_(leave["employee"])
    assert (
        client.patch(
            f"/api/v1/duties/{duty_id}", headers=me, json={"hours_per_week": 1}
        ).status_code
        == 409
    )
    assert client.delete(f"/api/v1/duties/{duty_id}", headers=me).status_code == 409
    assert (
        client.post(f"/api/v1/leaves/{leave['id']}/interview/start", headers=me).status_code == 409
    )


def test_a_closed_leave_cannot_be_approved_again(client: TestClient) -> None:
    leaves = client.get("/api/v1/leaves", headers=as_("farzana")).json()
    closed = next(lv for lv in leaves if lv["status"] == "closed")
    r = approve(client, f"/api/v1/leaves/{closed['id']}", as_("farzana"))
    assert r.status_code == 409


# --- demo conveniences have an off switch ----------------------------------------------------------


@pytest.fixture
def no_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHETU_DEMO_MODE", "false")
    monkeypatch.setenv("SHETU_SESSION_SECRET", "a-test-secret-that-is-long-enough-to-use")


def test_demo_routes_are_off_when_demo_mode_is_off(no_demo: None, client: TestClient) -> None:
    assert client.get("/api/v1/personas").status_code == 404
    login = client.post(
        "/api/v1/session", json={"username": "rafiq", "password": "shetu-demo-2026"}
    )
    assert login.status_code == 503
    assert client.post("/api/v1/demo/reset", headers=as_("farzana")).status_code == 404
    ff = client.post(f"{NGO_LEAVE}/demo/fast-forward", headers=as_("rafiq"))
    assert ff.status_code == 404


def test_demo_routes_work_in_demo_mode(client: TestClient) -> None:
    assert client.get("/api/v1/personas").status_code == 200
    login = client.post(
        "/api/v1/session", json={"username": "rafiq", "password": "shetu-demo-2026"}
    )
    assert login.status_code == 200


def test_a_real_deployment_will_not_start_without_its_own_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from shetu_api import config, db
    from shetu_api.main import create_app

    monkeypatch.setenv("SHETU_ENVIRONMENT", "production")
    monkeypatch.setenv("SHETU_DATABASE_URL", f"sqlite:///{tmp_path / 'p.db'}")
    monkeypatch.setenv("SHETU_DEMO_MODE", "false")
    monkeypatch.delenv("SHETU_SESSION_SECRET", raising=False)
    for cached in (config.get_settings, db.get_engine, db.get_sessionmaker):
        cached.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="SHETU_SESSION_SECRET"), TestClient(create_app()):
            pass
    finally:
        for cached in (config.get_settings, db.get_engine, db.get_sessionmaker):
            cached.cache_clear()


# --- response headers ------------------------------------------------------------------------------


def test_responses_are_not_sniffed_framed_or_sent_on_as_referrers(client: TestClient) -> None:
    r = client.get("/healthz")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"


def test_a_cover_link_and_sign_in_are_never_cached(client: TestClient) -> None:
    assert client.get("/api/v1/cover/not-a-real-token").headers["cache-control"] == "no-store"
    login = client.post("/api/v1/session", json={"username": "rafiq", "password": "wrong"})
    assert login.headers["cache-control"] == "no-store"


# --- a person added to the demo data later reaches an existing database ----------------------------


def test_missing_demo_people_are_added_without_touching_existing_ones(client: TestClient) -> None:
    from shetu_api.db import get_sessionmaker
    from shetu_api.models import Person
    from shetu_api.seed import ensure_people

    with get_sessionmaker()() as session:
        session.delete(session.get(Person, "nasrin"))
        session.get(Person, "karim").job_title = "Changed on purpose"  # type: ignore[union-attr]
        session.commit()
        assert ensure_people(session) == 1
        assert session.get(Person, "nasrin") is not None
        assert session.get(Person, "karim").job_title == "Changed on purpose"  # type: ignore[union-attr]
        assert ensure_people(session) == 0


# --- the cover page names who actually approved the plan -------------------------------------------


def test_the_cover_brief_names_the_real_approver(client: TestClient) -> None:
    from shetu_api.cover_links import issue_cover_token
    from shetu_api.db import get_sessionmaker
    from shetu_api.models import AuditEvent, Leave

    # Mahmud's plan was prepared by Rafiq, so HR (Farzana) approves it, not the manager.
    with get_sessionmaker()() as session:
        leave = session.get(Leave, "leave-mahmud")
        assert leave is not None
        detail = client.get("/api/v1/leaves/leave-mahmud", headers=as_("farzana")).json()
        holder = next(a["cover_person_id"] for a in detail["assignments"] if a["cover_person_id"])
        token = issue_cover_token(leave, holder)
    approved = approve(client, "/api/v1/leaves/leave-mahmud", as_("farzana"))
    assert approved.status_code == 200, approved.text
    brief = client.get(f"/api/v1/cover/{token}").json()
    assert brief["approved_by_name"] == "Farzana Haque"
    assert brief["manager_name"] != brief["approved_by_name"]
    with get_sessionmaker()() as session:
        kinds = [e.action for e in session.query(AuditEvent).filter_by(leave_id="leave-mahmud")]
        assert "cover.approved" in kinds
