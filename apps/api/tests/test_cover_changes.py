"""Reporting a change from a cover link, and what the employee is shown when they are back."""

from fastapi.testclient import TestClient

from tests.conftest import as_

FARHANA = "/api/v1/leaves/leave-farhana"
IMRAN_AWAY = "/api/v1/leaves/leave-imran/away"
SENTENCE = {"text": "Ami ar eta korte parbo na"}


def _token(client: TestClient, leave: str, person: str, manager: str) -> str:
    box = client.get(f"/api/v1/leaves/{leave}/outbox", headers=as_(manager)).json()
    return next(m for m in box if m["person_id"] == person)["link"].removeprefix("/cover/")


def _holders(client: TestClient) -> dict[str, str | None]:
    detail = client.get(FARHANA, headers=as_("rafiq")).json()
    return {a["duty_id"]: a["cover_person_id"] for a in detail["assignments"]}


def _report(client: TestClient, token: str) -> dict:
    """Sends a report from the link and returns the change the manager now sees."""
    listed = f"{FARHANA}/changes"
    seen = {c["id"] for c in client.get(listed, headers=as_("rafiq")).json()}
    r = client.post(f"/api/v1/cover/{token}/changes", json=SENTENCE)
    assert r.status_code == 200 and r.json()["decided_by"] == "Rafiq Ahmed"
    (change,) = [c for c in client.get(listed, headers=as_("rafiq")).json() if c["id"] not in seen]
    return change


def test_a_cover_link_report_waits_for_the_manager(client: TestClient) -> None:
    token = _token(client, "leave-farhana", "karim", "rafiq")
    before = _holders(client)
    change = _report(client, token)
    assert change["status"] == "proposed" and change["created_by_id"] == "karim"
    assert change["parsed"]["person_id"] == "karim"
    assert _holders(client) == before


def test_a_cover_link_can_only_give_up_its_own_duties(client: TestClient) -> None:
    # The recorded reading names Karim, but the link belongs to Arman.
    token = _token(client, "leave-farhana", "arman", "rafiq")
    before = _holders(client)
    change = _report(client, token)
    assert change["parsed"]["person_id"] == "arman"
    duty_id = change["parsed"]["duty_id"]
    assert duty_id is None or before[duty_id] == "arman"

    client.post(
        f"/api/v1/changes/{change['id']}/decision", headers=as_("rafiq"), json={"approve": True}
    )
    after = _holders(client)
    assert {d: p for d, p in after.items() if before.get(d) != "arman"} == {
        d: p for d, p in before.items() if p != "arman"
    }


def test_a_cover_link_report_is_refused_when_forged_or_after_the_leave(
    client: TestClient,
) -> None:
    token = _token(client, "leave-farhana", "karim", "rafiq")
    leave, _, expires, sig = token.split(".")
    forged = f"{leave}.arman.{expires}.{sig}"
    assert client.post(f"/api/v1/cover/{forged}/changes", json=SENTENCE).status_code == 404

    ended = _token(client, "leave-imran", "jannat", "rafiq")
    assert client.post("/api/v1/leaves/leave-imran/close", headers=as_("rafiq")).status_code == 200
    assert client.post(f"/api/v1/cover/{ended}/changes", json=SENTENCE).status_code == 409


def test_what_happened_while_away_is_shown_at_return(client: TestClient) -> None:
    items = client.get(IMRAN_AWAY, headers=as_("imran")).json()
    assert [i["kind"] for i in items] == ["change", "question"]
    assert items[0]["by"] == "Jannat Ferdous" and items[0]["status"] == "approved"
    assert "budget code" in items[1]["text"]
    for who in ("rafiq", "farzana"):
        assert client.get(IMRAN_AWAY, headers=as_(who)).status_code == 200
    # A cover colleague sees their own duties, not the whole record of the leave.
    assert client.get(IMRAN_AWAY, headers=as_("jannat")).status_code == 403


def test_nothing_is_summarised_before_the_return(client: TestClient) -> None:
    token = _token(client, "leave-farhana", "karim", "rafiq")
    client.post(f"/api/v1/cover/{token}/changes", json=SENTENCE)
    assert client.get(f"{FARHANA}/away", headers=as_("farhana")).json() == []
