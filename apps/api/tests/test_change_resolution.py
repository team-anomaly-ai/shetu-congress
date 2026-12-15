"""A reported change is linked to a real duty before it can move work or reach the return check.

The model's reading is stubbed here, so these tests say what code does with each kind of reading.
Whether a live model reads a sentence correctly is checked by hand (docs/change-report-checks.md).
The raw replies in the gateway tests are the ones our live model sent on 15 Dec 2026."""

from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from shetu_api.ai import gateway, tasks
from shetu_api.ai.gateway import AIError, Gateway, HouseRules, OpenAICompatibleProvider
from shetu_api.ai.schemas import ParsedChange
from shetu_api.changes import match_duty
from shetu_api.config import get_settings
from shetu_api.db import get_sessionmaker
from shetu_api.models import ChangeRequest, Leave
from shetu_api.services import today
from tests.conftest import as_
from tests.test_returns import BOSS, LEAVE, _answer, _end_in, _item, _open, _propose, _view

PAYROLL = "Monthly payroll run"
RECON = "Bank reconciliation, operating account"

# --- the reply from the model ---------------------------------------------------------------------

TRAILING_SPACE = (
    '{"kind": "duty_changed", "summary": "The payroll run uses the new format.", '
    '"duty_ref ": "D1", "person_id ": "rafiq", "effective_from ": null}'
)
NULL_IN_KEY = (
    '{"kind": "duty_changed", "summary": "Salaries are uploaded in a new format.", '
    '"duty_ref null": null, "person_id null": null, "effective_from null": null}'
)


def _read_by_groq(monkeypatch: pytest.MonkeyPatch, raw: str) -> ParsedChange:
    provider = OpenAICompatibleProvider("groq", "http://localhost:1", "none", "test")
    monkeypatch.setattr(provider, "_complete", lambda *a, **k: raw)
    return provider.generate(task="parse_change", system="s", prompt="p", schema=ParsedChange)


def test_a_misspelled_key_does_not_lose_the_duty(monkeypatch: pytest.MonkeyPatch) -> None:
    read = _read_by_groq(monkeypatch, TRAILING_SPACE)
    assert (read.duty_ref, read.person_id) == ("D1", "rafiq")
    assert _read_by_groq(monkeypatch, NULL_IN_KEY).duty_ref is None


def test_a_correct_key_is_never_overwritten_by_a_repaired_one() -> None:
    assert gateway._tidy_keys({"duty_ref": "D2", "duty_ref ": "D3"}) == {"duty_ref": "D2"}
    assert gateway._tidy_keys({"a": [{"quote ": "kept"}]}) == {"a": [{"quote": "kept"}]}


def test_the_model_is_asked_for_every_key_but_code_accepts_a_missing_one() -> None:
    required = ParsedChange.model_json_schema()["required"]
    assert required == ["kind", "duty_ref", "person_id", "effective_from", "summary"]
    assert ParsedChange(kind="other", summary="Fine.").duty_ref is None


def test_every_live_model_gets_the_house_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    class Spy:
        name = "spy"

        def generate(self, *, task: str, system: str, prompt: str, schema: type[Any]) -> Any:
            seen.append(system)
            return schema(kind="other", summary="ok")

    wrapped = HouseRules(Spy())
    Gateway(wrapped).run(task="t", system="Task prompt.", prompt="p", schema=ParsedChange)
    assert wrapped.name == "spy"
    assert seen[0].startswith("Task prompt.") and 'their name or "they"' in seen[0]
    monkeypatch.setattr(gateway, "_single", lambda name, settings: Spy())
    live = get_settings().model_copy(update={"ai_provider": "groq", "ai_record": False})
    assert isinstance(gateway.build_provider(live), HouseRules)


# --- which duty -----------------------------------------------------------------------------------


def _duties(*titles: str) -> dict[str, Any]:
    return {f"D{i}": SimpleNamespace(title=t) for i, t in enumerate(titles, start=1)}


def _match(refs: dict[str, Any], text: str, ref: str | None, **more: Any) -> tuple[Any, Any]:
    more = {"kind": "duty_changed", "chosen": None, "own_only": False} | more
    duty, how = match_duty(refs, text, read_ref=ref, **more)
    return duty.title if duty else None, how


def test_how_a_duty_is_matched() -> None:
    refs = _duties(PAYROLL, RECON)
    assert _match(refs, "Salaries have a new format.", "D1") == (PAYROLL, "model")
    assert _match(refs, f"The {PAYROLL.lower()} has a new format.", None) == (PAYROLL, "title")
    assert _match(refs, "It changed.", None) == (None, None)  # missing
    assert _match(refs, "It changed.", "D9") == (None, None)  # not one the model was given
    assert _match(refs, f"{PAYROLL} and {RECON} changed.", "D1") == (None, None)  # two named
    assert _match(refs, f"{RECON} changed.", "D1") == (None, None)  # they disagree
    assert _match(refs, f"{RECON} changed.", "D1", chosen=refs["D1"]) == (PAYROLL, "reporter")


def test_two_similar_duties_stay_open() -> None:
    refs = _duties("Vendor payments", "Vendor contracts")
    assert _match(refs, "The vendor process is different.", None) == (None, None)


def test_a_colleague_with_one_duty_is_taken_to_mean_it() -> None:
    refs = _duties(RECON)
    assert _match(refs, "It has moved.", None, own_only=True) == (RECON, "only_duty")
    assert _match(refs, "It has moved.", None) == (None, None)  # not for the manager
    note = _match(refs, "Office closed.", None, own_only=True, kind="other")
    assert note == (None, None)


# --- through the API ------------------------------------------------------------------------------


def _stub(monkeypatch: pytest.MonkeyPatch, **read: Any) -> list[dict[str, Any]]:
    """The model reads every report as `read`. Returns what it was given each time."""
    given: list[dict[str, Any]] = []
    parsed = ParsedChange.model_validate({"kind": "duty_changed", "summary": "It changed."} | read)

    def fake(*args: Any, **kwargs: Any) -> ParsedChange:
        given.append(kwargs)
        return parsed

    monkeypatch.setattr(tasks, "parse_change", fake)
    return given


def _duty_id(client: TestClient, title: str) -> str:
    detail = client.get(LEAVE, headers=as_(BOSS)).json()
    return next(d["id"] for d in detail["duties"] if d["title"] == title)


def _ref(client: TestClient, monkeypatch: pytest.MonkeyPatch, title: str) -> str:
    """The reference the model is given for a duty."""
    given = _stub(monkeypatch, kind="other")
    _report(client, "Just a note.")
    return next(d["ref"] for d in given[0]["duties"] if d["title"] == title)


def _report(client: TestClient, text: str = "It changed.", who: str = BOSS, **body: Any) -> Any:
    r = client.post(f"{LEAVE}/changes", headers=as_(who), json={"text": text} | body)
    assert r.status_code == 200, r.text
    return r.json()


def _decide(client: TestClient, change: Any, yes: bool = True, **body: Any) -> Any:
    url = f"/api/v1/changes/{change['id']}/decision"
    return client.post(url, headers=as_(BOSS), json={"approve": yes} | body)


def _correct(client: TestClient, change: Any, who: str = BOSS, **body: Any) -> Any:
    kept = {k: change["parsed"].get(k) for k in ("kind", "duty_id", "person_id", "summary")}
    body = kept | {"revision": change["parsed"].get("revision", 0)} | body
    return client.patch(f"/api/v1/changes/{change['id']}", headers=as_(who), json=body)


def _again(client: TestClient, change: Any) -> Any:
    listed = client.get(f"{LEAVE}/changes", headers=as_(BOSS)).json()
    return next(c for c in listed if c["id"] == change["id"])


@pytest.mark.parametrize(
    "text",
    [
        "The monthly payroll run uses a new export format now.",
        "Salaries now have to be uploaded in the new HR format.",
        "Salary upload er format change hoyeche, notun ta use korte hobe.",
        "বেতনের ফাইল এখন নতুন ফরম্যাটে আপলোড করতে হবে।",
    ],
    ids=["title", "paraphrase", "banglish", "bangla"],
)
def test_a_report_in_any_language_reaches_its_duty(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, text: str
) -> None:
    _stub(monkeypatch, duty_ref=_ref(client, monkeypatch, PAYROLL))
    change = _report(client, text)
    assert change["parsed"]["duty_title"] == PAYROLL and change["raw_text"] == text
    assert change["effect"] == "return" and change["blocker"] is None


def test_the_model_is_told_what_each_duty_involves(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    given = _stub(monkeypatch)
    _report(client)
    payroll = next(d for d in given[0]["duties"] if d["title"] == PAYROLL)
    assert set(payroll) == {"ref", "title", "detail", "held_by"} and payroll["held_by"]


@pytest.mark.parametrize("read", [{}, {"duty_ref": "D9"}], ids=["no reference", "made up"])
def test_an_unlinked_duty_change_cannot_be_approved_until_the_manager_chooses(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, read: dict[str, Any]
) -> None:
    _stub(monkeypatch, **read)
    change = _report(client, "The process is different now.")
    assert change["parsed"]["duty_id"] is None and "Choose the responsibility" in change["blocker"]
    r = _decide(client, change)
    assert r.status_code == 409 and "Choose the responsibility" in r.json()["detail"]
    assert _again(client, change)["status"] == "proposed"

    recon = _duty_id(client, RECON)
    assert _correct(client, change, duty_id=recon).status_code == 200
    fixed = _again(client, change)
    assert fixed["blocker"] is None and fixed["parsed"]["duty_title"] == RECON
    assert fixed["parsed"]["match"] == "manager" and fixed["parsed"]["revision"] == 1
    assert fixed["raw_text"] == "The process is different now."
    assert fixed["parsed"]["read"]["duty_id"] is None  # the first reading is kept
    assert _decide(client, fixed).status_code == 409  # the old reading was approved
    assert _decide(client, fixed, revision=1).status_code == 200

    audit = client.get(f"{LEAVE}/audit", headers=as_(BOSS)).json()
    summaries = [e["summary"] for e in audit]
    assert any("corrected a reported change" in s and RECON in s for s in summaries)


def test_it_can_be_kept_as_a_general_note_instead(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub(monkeypatch)
    change = _report(client)
    assert _correct(client, change, kind="other").status_code == 200
    note = _again(client, change)
    assert note["effect"] == "record" and note["blocker"] is None
    assert _decide(client, note, revision=1).status_code == 200


@pytest.mark.parametrize("kind", ["new_duty", "date_change", "other"])
def test_a_report_that_only_records_needs_no_duty(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    _stub(monkeypatch, kind=kind)
    before = client.get(LEAVE, headers=as_(BOSS)).json()["assignments"]
    change = _report(client)
    assert change["effect"] == "record" and change["blocker"] is None
    assert _decide(client, change).status_code == 200
    assert client.get(LEAVE, headers=as_(BOSS)).json()["assignments"] == before


def test_only_the_manager_corrects_and_only_with_real_choices(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub(monkeypatch)
    change = _report(client)
    recon = _duty_id(client, RECON)
    assert _correct(client, change, who="karim", duty_id=recon).status_code == 403
    assert _correct(client, change, who="farzana", duty_id=recon).status_code == 403
    assert _correct(client, change, duty_id="not-a-duty").status_code == 422
    assert _correct(client, change, duty_id=recon, person_id="ritu").status_code == 422
    assert _correct(client, change, duty_id=recon).status_code == 200
    stale = _correct(client, change, duty_id=recon)  # still revision 0
    assert stale.status_code == 409 and "meanwhile" in stale.json()["detail"]
    assert _decide(client, change, False).status_code == 200
    assert _correct(client, _again(client, change), duty_id=recon).status_code == 409


def test_a_lost_cover_needs_a_colleague_who_holds_the_duty(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ref = _ref(client, monkeypatch, RECON)  # Karim holds it
    _stub(monkeypatch, kind="cover_unavailable", duty_ref=ref, person_id="nabila")
    change = _report(client)
    assert change["effect"] == "plan" and "does not cover" in change["blocker"]
    assert _decide(client, change).status_code == 409
    assert _correct(client, change, person_id="karim").status_code == 200
    fixed = _again(client, change)
    assert fixed["blocker"] is None and _decide(client, fixed, revision=1).status_code == 200
    detail = client.get(LEAVE, headers=as_(BOSS)).json()
    recon = _duty_id(client, RECON)
    lost = [a for a in detail["assignments"] if a["duty_id"] == recon]
    assert any(a["cover_person_id"] is None and a["status"] == "proposed" for a in lost)


def test_an_old_unlinked_report_is_held_until_someone_links_it(client: TestClient) -> None:
    """Reports saved before this check have no revision and no match."""
    with get_sessionmaker()() as s:
        old = ChangeRequest(
            leave_id="leave-farhana",
            raw_text="The bank portal changed.",
            parsed={"kind": "duty_changed", "duty_id": None, "summary": "The portal changed."},
            created_by_id=BOSS,
        )
        s.add(old)
        s.commit()
        old_id = old.id
    change = _again(client, {"id": old_id})
    assert change["blocker"] and _decide(client, change).status_code == 409
    assert _correct(client, change, duty_id=_duty_id(client, RECON)).status_code == 200
    assert _decide(client, change, revision=1).status_code == 200


def test_the_report_is_kept_when_the_model_fails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(*args: Any, **kwargs: Any) -> ParsedChange:
        raise AIError("parse_change: every provider failed")

    monkeypatch.setattr(tasks, "parse_change", down)
    text = "Bank reconciliation ekhon notun portal e."
    change = _report(client, text)
    assert change["raw_text"] == change["parsed"]["summary"] == text
    assert change["parsed"]["unread"] and "could not read" in change["blocker"]
    assert _decide(client, change).status_code == 409
    fixed = {"kind": "duty_changed", "duty_id": _duty_id(client, RECON)}
    assert _correct(client, change, summary="It moved to a new portal.", **fixed).status_code == 200
    assert _decide(client, change, revision=1).status_code == 200


# --- what the reporter picks ----------------------------------------------------------------------


def test_the_reporters_choice_wins_over_the_model(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub(monkeypatch, duty_ref=_ref(client, monkeypatch, PAYROLL))
    change = _report(client, duty_id=_duty_id(client, RECON))
    assert change["parsed"]["duty_title"] == RECON and change["parsed"]["match"] == "reporter"


def test_a_colleague_picks_only_a_duty_they_hold(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub(monkeypatch)
    recon, payroll = _duty_id(client, RECON), _duty_id(client, PAYROLL)
    body = {"text": "It changed.", "duty_id": payroll}
    r = client.post(f"{LEAVE}/changes", headers=as_("karim"), json=body)
    assert r.status_code == 422
    assert _report(client, who="karim", duty_id=recon)["parsed"]["duty_id"] == recon

    box = client.get(f"{LEAVE}/outbox", headers=as_(BOSS)).json()
    link = next(m["link"] for m in box if m["person_id"] == "karim").removeprefix("/cover/")
    held = client.get(f"/api/v1/cover/{link}").json()["duties"]
    assert [d["duty_id"] for d in held] == [recon]
    url = f"/api/v1/cover/{link}/changes"
    assert client.post(url, json=body).status_code == 422
    reply = client.post(url, json={"text": "It changed."}).json()
    assert reply["duty_title"] == RECON and reply["read"]  # the only duty on the link


# --- reaching the return --------------------------------------------------------------------------


def test_an_approved_change_reaches_the_return_check_and_asks_again(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ref = _ref(client, monkeypatch, RECON)
    _end_in(5)
    view = _open(client)
    item = next(i for i in view["items"] if i["duty_title"] == RECON)
    assert _propose(client, item, outcome="changed", note="Monthly now.").status_code == 200
    item = _item(_view(client), item["id"])
    assert _answer(client, item, "agree").status_code == 200

    _stub(monkeypatch, duty_ref=ref, summary="It is now done in the new bank portal.")
    change = _report(client, "Reconciliation is in the new bank portal now.")
    assert _decide(client, change).status_code == 200
    after = _item(_view(client), item["id"])
    assert after["outcome"] == "changed" and after["employee_agreed"] is None
    assert "new bank portal" in after["note"] and after["revision"] > item["revision"]


# --- the plan moves while the model reads ---------------------------------------------------------


def _move_duty_during_reading(
    monkeypatch: pytest.MonkeyPatch, title: str, to: str | None, **read: Any
) -> None:
    """The model reads the report as `read`, and while it reads, the plan changes: every approved
    assignment of the duty called `title` passes to `to` (or to nobody)."""
    parsed = ParsedChange.model_validate({"kind": "duty_changed", "summary": "It changed."} | read)

    def reading(*args: Any, **kwargs: Any) -> ParsedChange:
        with get_sessionmaker()() as s:
            leave = s.get(Leave, "leave-farhana")
            assert leave is not None
            duty = next(d for d in leave.duties if d.title == title)
            for a in duty.assignments:
                a.cover_person_id = to
            s.commit()
        return parsed

    monkeypatch.setattr(tasks, "parse_change", reading)


def _link_of(client: TestClient, person: str) -> str:
    box = client.get(f"{LEAVE}/outbox", headers=as_(BOSS)).json()
    return next(m["link"] for m in box if m["person_id"] == person).removeprefix("/cover/")


@pytest.mark.parametrize("picked", [True, False], ids=["reporter picked it", "model matched it"])
def test_a_duty_that_moved_while_the_model_read_is_not_attached_to_the_reporter(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, picked: bool
) -> None:
    """Nabila holds two duties and reports on payroll. While the model reads, payroll passes to
    Arman. She still holds another duty, so the old check let the report through, linked to a duty
    she no longer holds."""
    payroll = _duty_id(client, PAYROLL)
    ref = _ref(client, monkeypatch, PAYROLL)
    _move_duty_during_reading(monkeypatch, PAYROLL, "arman", kind="cover_unavailable", duty_ref=ref)
    body: dict[str, Any] = {"text": "Payroll will be late next month."}
    if picked:
        body["duty_id"] = payroll
    r = client.post(f"/api/v1/cover/{_link_of(client, 'nabila')}/changes", json=body)
    assert r.status_code == 200, r.text

    listed = client.get(f"{LEAVE}/changes", headers=as_(BOSS)).json()
    change = next(c for c in listed if c["raw_text"] == body["text"])
    assert change["parsed"]["duty_id"] is None and change["parsed"]["match"] is None
    assert change["parsed"]["duty_moved"] is True
    assert "changed while the report was being read" in change["blocker"]
    assert _decide(client, change).status_code == 409  # a person chooses the duty first


def test_a_report_about_a_duty_still_held_keeps_its_link(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ref = _ref(client, monkeypatch, PAYROLL)
    _stub(monkeypatch, kind="duty_changed", duty_ref=ref)
    change = _report(client, "Payroll has a new format.", who="nabila", duty_id=None)
    assert change["parsed"]["duty_title"] == PAYROLL and change["parsed"]["duty_moved"] is False


def test_a_colleague_who_lost_every_duty_while_the_model_read_is_told_so(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _move_duty_during_reading(monkeypatch, RECON, "arman", kind="other")
    r = client.post(f"/api/v1/cover/{_link_of(client, 'karim')}/changes", json={"text": "Note."})
    assert r.status_code == 409 and "no longer cover" in r.json()["detail"]


# --- the colleague an approval is about -----------------------------------------------------------


def test_an_unnamed_colleague_is_resolved_and_a_later_return_arrangement_is_kept(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Karim alone covers reconciliation. The report does not name him. Arman was proposed to keep
    the duty after the leave. Approving must take the duty from Karim and leave Arman's agreed
    arrangement alone."""
    ref = _ref(client, monkeypatch, RECON)
    _end_in(5)
    item = next(i for i in _open(client)["items"] if i["duty_title"] == RECON)
    assert _propose(client, item, outcome="stays_with_cover", holder_id="arman").status_code == 200
    item = _item(_view(client), item["id"])
    assert _answer(client, item, "agree").status_code == 200
    agreed = _item(_view(client), item["id"])
    assert agreed["holder_id"] == "arman" and agreed["employee_agreed"] is True

    _stub(monkeypatch, kind="cover_unavailable", duty_ref=ref, person_id=None)
    change = _report(client, "The reconciliation cannot be covered from tomorrow.")
    assert change["parsed"]["person_id"] is None and change["blocker"] is None
    assert _decide(client, change).status_code == 200

    after = _item(_view(client), item["id"])
    assert after["holder_id"] == "arman" and after["employee_agreed"] is True
    assert after["revision"] == agreed["revision"]
    recon = _duty_id(client, RECON)
    detail = client.get(LEAVE, headers=as_(BOSS)).json()
    mine = [a for a in detail["assignments"] if a["duty_id"] == recon]
    assert not any(a["cover_person_id"] == "karim" and a["ends_on"] >= str(today()) for a in mine)

    decided = _again(client, change)
    assert decided["parsed"]["person_id"] == "karim"  # the person who was resolved is on record
    log = client.get(f"{LEAVE}/audit", headers=as_(BOSS)).json()
    assert any(e["action"] == "change.approved" and "karim" in str(e) for e in log)
