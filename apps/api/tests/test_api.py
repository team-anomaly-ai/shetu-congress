"""End-to-end flow in replay mode, plus permission checks (R9)."""

import pytest
from fastapi.testclient import TestClient

from shetu_api.ai.gateway import get_gateway
from tests.conftest import approve, as_

NUSRAT = "/api/v1/leaves/leave-nusrat"


def test_health(client: TestClient) -> None:
    assert client.get("/healthz").json()["status"] == "ok"


def test_livez_never_opens_the_database(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_database() -> None:
        raise AssertionError("the liveness check must not use the database")

    with monkeypatch.context() as patch:
        patch.setattr("shetu_api.health.get_engine", no_database)
        patch.setattr("shetu_api.db.get_engine", no_database)
        assert client.get("/healthz").status_code == 503  # the readiness check does use it
        assert client.get("/livez").json() == {"status": "ok"}
        assert client.head("/livez").status_code == 200


def test_persona_required(client: TestClient) -> None:
    assert client.get("/api/v1/leaves").status_code == 401


def test_cover_person_cannot_approve(client: TestClient) -> None:
    assert approve(client, f"{NUSRAT}", as_("karim")).status_code == 403


def test_manager_cannot_run_the_employee_interview(client: TestClient) -> None:
    assert client.post(f"{NUSRAT}/interview/start", headers=as_("rafiq")).status_code == 403


def test_full_flow_interview_cover_change_return(client: TestClient) -> None:
    me, boss = as_("nusrat"), as_("rafiq")

    # Interview: the replay extractor returns quotes that are not in this transcript,
    # so R1 must downgrade them to suggested.
    r = client.post(f"{NUSRAT}/interview/start", headers=me)
    assert r.status_code == 200 and r.json()["turns"][0]["speaker"] == "shetu"
    r = client.post(
        f"{NUSRAT}/interview/reply",
        headers=me,
        json={"text": "protimash er 10 tarikh er age Donor A er expense reconcile kori"},
    )
    duties = r.json()["duties"]
    by_title = {d["title"]: d for d in duties}
    assert by_title["Monthly donor reconciliation (Donor A)"]["evidence"] == "said"
    assert by_title["Bank relationship contact"]["evidence"] == "suggested"
    assert "R1" in by_title["Bank relationship contact"]["flag"]

    # She confirms every suggestion, so all six duties enter the plan (R2).
    for d in duties:
        r = client.patch(f"/api/v1/duties/{d['id']}", headers=me, json={"confirmed": True})
    assert r.status_code == 200

    # Cover: the replay planner gives Karim 9 h a week. He already covers 3 h for Farhana, and
    # his last answer is too old to rely on (R7).
    detail = client.post(f"{NUSRAT}/cover/propose", headers=boss).json()
    r4 = next(f for f in detail["findings"] if f["rule"] == "R4")
    assert not r4["ok"] and "Karim Hossain: up to 12 h a week needed" in r4["message"]
    r7 = next(f for f in detail["findings"] if f["rule"] == "R7")
    assert not r7["ok"] and "Karim Hossain" in r7["message"]
    assert approve(client, f"{NUSRAT}", boss).status_code == 409

    detail = client.put(
        f"{NUSRAT}/availability/karim", headers=boss, json={"hours_per_week": 8}
    ).json()
    r4 = next(f for f in detail["findings"] if f["rule"] == "R4")
    assert not r4["ok"]
    assert "12 h a week needed (9 h here, 3 h already covering other leave)" in r4["message"]
    assert next(f for f in detail["findings"] if f["rule"] == "R7")["ok"]

    # The manager moves the donor reconciliation (4 h) to Tanvir: Karim 5 + 3 of 8, Tanvir 5 of 6.
    recon = next(d for d in detail["duties"] if d["title"].startswith("Monthly donor"))
    a = next(x for x in detail["assignments"] if x["duty_id"] == recon["id"])
    client.patch(f"/api/v1/assignments/{a['id']}", headers=boss, json={"cover_person_id": "tanvir"})
    # R12: Rafiq prepared this plan, so he cannot approve it. HR approves instead.
    r = approve(client, f"{NUSRAT}", boss)
    assert r.status_code == 409 and any(f["rule"] == "R12" for f in r.json()["detail"])
    assert client.get(NUSRAT, headers=boss).json()["plan_maker"]["id"] == "rafiq"
    r = approve(client, f"{NUSRAT}", as_("farzana"))
    assert r.status_code == 200, r.json()
    assert r.json()["status"] == "active"

    # Change during leave, reported by a covering colleague, approved by the manager.
    change = client.post(
        f"{NUSRAT}/changes",
        headers=as_("karim"),
        json={"text": "Ami ar donor reconciliation korte parbo na"},
    ).json()
    assert change["parsed"]["kind"] == "cover_unavailable"
    # The donor reconciliation is with Tanvir by now, so approving "Karim cannot" would move
    # nothing. It is refused, and the manager says who it is really about.
    decide = f"/api/v1/changes/{change['id']}/decision"
    r = client.post(decide, headers=boss, json={"approve": True})
    assert r.status_code == 409 and "does not cover" in r.json()["detail"]
    fixed = {k: change["parsed"][k] for k in ("kind", "effective_from", "summary")}
    fixed |= {"duty_id": change["parsed"]["duty_id"], "person_id": "tanvir", "revision": 0}
    url = f"/api/v1/changes/{change['id']}"
    assert client.patch(url, headers=boss, json=fixed).status_code == 200
    r = client.post(decide, headers=boss, json={"approve": True, "revision": 1})
    assert r.status_code == 200, r.json()

    # Return: the scripted fast-forward leaves one duty kept without her agreement (R8).
    view = client.post(f"{NUSRAT}/demo/fast-forward", headers=boss).json()
    assert view["can_close"] is False
    assert client.post(f"{NUSRAT}/close", headers=boss).status_code == 409
    explain = client.post(f"{NUSRAT}/return/explain", headers=me).json()
    assert explain["summary_bn"]

    blocked = next(
        i
        for i in view["items"]
        if i["outcome"] == "stays_with_cover" and i["employee_agreed"] is None
    )
    view = client.post(
        f"/api/v1/return-items/{blocked['id']}/decision",
        headers=me,
        json={"decision": "return", "revision": blocked["revision"]},
    ).json()
    assert view["can_close"] is True
    assert client.post(f"{NUSRAT}/close", headers=boss).json()["status"] == "closed"

    log = client.get(f"{NUSRAT}/audit", headers=as_("farzana")).json()
    assert "cover.approved" in [e["action"] for e in log]


def test_status_page_at_root(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200 and "Shetu API" in r.text and "/docs" in r.text


def test_health_json_reports_checks(client: TestClient) -> None:
    body = client.get("/healthz").json()
    assert body["status"] == "ok"
    assert {c["name"] for c in body["checks"]} >= {"Database", "Primary AI"}


def test_health_page_for_browsers(client: TestClient) -> None:
    r = client.get("/healthz", headers={"Accept": "text/html"})
    assert r.headers["content-type"].startswith("text/html") and "All systems operational" in r.text


def test_api_reference_page(client: TestClient) -> None:
    r = client.get("/docs")
    assert r.status_code == 200 and "Shetu API reference" in r.text


def test_session_token_is_required_and_verified(client):
    assert client.get("/api/v1/leaves").status_code == 401
    assert client.get("/api/v1/leaves", headers={"X-Shetu-Persona": "rafiq"}).status_code == 401
    forged = {"Authorization": "Bearer rafiq.9999999999.forged-signature"}
    assert client.get("/api/v1/leaves", headers=forged).status_code == 401
    wrong = client.post("/api/v1/session", json={"username": "rafiq", "password": "guess"})
    assert wrong.status_code == 401
    r = client.post("/api/v1/session", json={"username": "Rafiq", "password": "shetu-demo-2026"})
    assert r.status_code == 200 and r.json()["person"]["id"] == "rafiq"
    ok = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/v1/leaves", headers=ok).status_code == 200
    unknown = {"username": "nobody", "password": "shetu-demo-2026"}
    assert client.post("/api/v1/session", json=unknown).status_code == 401


def test_ai_calls_are_rate_limited_per_person(client, monkeypatch):
    from shetu_api import quota

    monkeypatch.setattr(quota, "PER_PERSON", 1)
    leave = client.get("/api/v1/leaves", headers=as_("nusrat")).json()[0]["id"]
    first = client.post(f"/api/v1/leaves/{leave}/interview/start", headers=as_("nusrat"))
    second = client.post(f"/api/v1/leaves/{leave}/interview/start", headers=as_("nusrat"))
    assert first.status_code != 429
    assert second.status_code == 429


FARHANA = "/api/v1/leaves/leave-farhana"


def test_ask_the_handover_answers_with_sources(client):
    r = client.post(
        f"{FARHANA}/ask", json={"question": "Payroll kobe run korte hoy?"}, headers=as_("nabila")
    )
    assert r.status_code == 200
    body = r.json()
    assert body["answered"] is True
    assert body["sources"] and "payroll" in body["sources"][0]["text"].lower()


def test_ask_the_handover_refuses_and_escalates_when_not_in_handover(client):
    r = client.post(
        f"{FARHANA}/ask",
        json={"question": "What is the wifi password for the guest network?"},
        headers=as_("nabila"),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["answered"] is False and body["sources"] == []
    assert "will not be contacted" in body["answer"]
    log = client.get(f"{FARHANA}/audit", headers=as_("rafiq")).json()
    assert any(e["action"] == "handover_question_escalated" for e in log)


def test_ask_the_handover_rejects_answers_citing_unknown_passages(client, monkeypatch):
    from shetu_api.ai import tasks
    from shetu_api.ai.schemas import HandoverAnswer

    monkeypatch.setattr(
        tasks,
        "answer_handover",
        lambda *a, **k: HandoverAnswer(answerable=True, answer="Invented.", cited=["P99"]),
    )
    r = client.post(
        f"{FARHANA}/ask", json={"question": "Payroll kobe run korte hoy?"}, headers=as_("nabila")
    )
    assert r.json()["answered"] is False


def test_retrieval_ranks_the_matching_duty_first():
    from types import SimpleNamespace

    from shetu_api.models import Evidence, Speaker
    from shetu_api.retrieval import search

    def duty(pos, title, quote):
        return SimpleNamespace(
            position=pos,
            title=title,
            frequency="monthly",
            hours_per_week=2.0,
            detail="",
            quote=quote,
            confirmed=True,
            evidence=Evidence.SAID,
        )

    leave = SimpleNamespace(
        duties=[
            duty(0, "Donor report", "donor report pathai"),
            duty(1, "Monthly payroll run", "payroll run kori"),
        ],
        turns=[
            SimpleNamespace(seq=1, speaker=Speaker.EMPLOYEE, text="25 tarikh e payroll run kori")
        ],
        job_description="Prepare financial statements",
    )
    hits = search(leave, "payroll kobe?")
    assert hits and "payroll" in hits[0].text.lower()
    assert search(leave, "guest wifi password") == []


def _tax_leave():
    from types import SimpleNamespace

    from shetu_api.models import Evidence, Speaker

    def duty(pos, title, quote):
        return SimpleNamespace(
            position=pos,
            title=title,
            frequency="quarterly",
            hours_per_week=1.0,
            detail="",
            quote=quote,
            confirmed=True,
            evidence=Evidence.SAID,
        )

    return SimpleNamespace(
        duties=[
            duty(0, "Quarterly VAT and TDS certificate collection", "VAT certificate collect kori"),
            duty(1, "Yearly audit preparation folder", "audit er folder gochai"),
        ],
        turns=[SimpleNamespace(seq=1, speaker=Speaker.EMPLOYEE, text="Ami shob likhechi")],
        job_description="",
    )


class _ToyEmbedder:
    """Puts every text on two axes, tax paperwork and audit, by the words it contains."""

    min_cosine = 0.5

    def embed(self, texts):
        tax = ("vat", "tds", "tax", "supplier", "paperwork")
        audit = ("audit", "reviewer", "folder")
        return [
            [
                float(sum(w in t.lower() for w in tax)),
                float(sum(w in t.lower() for w in audit)),
                0.0,
            ]
            for t in texts
        ]


def test_retrieval_finds_a_reworded_question_with_embeddings_and_keeps_refusing():
    from shetu_api.retrieval import search

    leave = _tax_leave()
    question = "Which paperwork do suppliers owe us?"  # shares no keyword with the duty
    assert search(leave, question) == []
    hits = search(leave, question, embedder=_ToyEmbedder())
    assert hits and "VAT" in hits[0].text
    assert search(leave, "guest wifi password", embedder=_ToyEmbedder()) == []


def test_retrieval_falls_back_to_keywords_when_the_embedder_fails():
    from shetu_api.retrieval import search

    class Broken:
        min_cosine = 0.5

        def embed(self, texts):
            raise RuntimeError("embedding service is down")

    hits = search(_tax_leave(), "VAT certificate kon vendor?", embedder=Broken())
    assert hits and "VAT" in hits[0].text


def test_manager_starts_a_new_leave_and_hr_resets_the_demo(client):
    from datetime import date, timedelta

    start = date.today() + timedelta(days=30)
    body = {
        "employee_id": "karim",
        "starts_on": start.isoformat(),
        "ends_on": (start + timedelta(weeks=12)).isoformat(),
        "job_description": "Accounts Officer\n- Reconcile bank accounts monthly.",
    }
    r = client.post("/api/v1/leaves", json=body, headers=as_("rafiq"))
    assert r.status_code == 201, r.text
    leave = r.json()
    assert leave["employee"]["id"] == "karim" and leave["manager"]["id"] == "rafiq"
    assert leave["status"] == "planning" and leave["duties"] == []
    assert any(p["id"] == "sumaiya" for p in leave["team"])
    # Karim sees his own leave; the log records who started it, with no reason.
    ids = [lv["id"] for lv in client.get("/api/v1/leaves", headers=as_("karim")).json()]
    assert leave["id"] in ids
    log = client.get(f"/api/v1/leaves/{leave['id']}/audit", headers=as_("rafiq")).json()
    assert log[0]["action"] == "leave_created" and "reason" not in log[0]["detail"]

    # One open leave per person, only managers, only their own organization, sensible dates.
    assert client.post("/api/v1/leaves", json=body, headers=as_("rafiq")).status_code == 409
    nusrat = body | {"employee_id": "nusrat"}
    assert client.post("/api/v1/leaves", json=nusrat, headers=as_("rafiq")).status_code == 409
    sumaiya = body | {"employee_id": "sumaiya"}
    assert client.post("/api/v1/leaves", json=sumaiya, headers=as_("karim")).status_code == 403
    assert client.post("/api/v1/leaves", json=sumaiya, headers=as_("selina")).status_code == 422
    hr = body | {"employee_id": "farzana"}
    assert client.post("/api/v1/leaves", json=hr, headers=as_("rafiq")).status_code == 422
    past = sumaiya | {"starts_on": (date.today() - timedelta(days=1)).isoformat()}
    assert client.post("/api/v1/leaves", json=past, headers=as_("rafiq")).status_code == 422
    short = sumaiya | {"ends_on": (start + timedelta(days=3)).isoformat()}
    assert client.post("/api/v1/leaves", json=short, headers=as_("rafiq")).status_code == 422

    # Reset: HR only; the new leave is gone and the demo leaves are back.
    assert client.post("/api/v1/demo/reset", headers=as_("rafiq")).status_code == 403
    assert client.post("/api/v1/demo/reset", headers=as_("farzana")).status_code == 204
    after = [lv["id"] for lv in client.get("/api/v1/leaves", headers=as_("farzana")).json()]
    assert leave["id"] not in after and "leave-nusrat" in after


def test_signing_authority_rule_and_why_evidence(client):
    # Mahmud's seeded plan: PO approvals under Tk 50,000 go to Sumaiya, who can sign Tk 50,000.
    leave = client.get("/api/v1/leaves/leave-mahmud", headers=as_("rafiq")).json()
    r10 = next(f for f in leave["findings"] if f["rule"] == "R10")
    assert r10["ok"]
    po = next(d for d in leave["duties"] if d["signing_needed"])
    fit = next(f for f in leave["fit"] if f["duty_id"] == po["id"])
    assert fit["person_id"] == "sumaiya" and fit["signing_limit"] == 50_000
    assert fit["spare_hours"] == 5 and fit["hours_this_leave"] == 2

    # Raise the amount above Sumaiya's limit: R10 fails and approval locks.
    patch = {"signing_needed": 80_000}
    assert (
        client.patch(f"/api/v1/duties/{po['id']}", json=patch, headers=as_("sumaiya")).status_code
        == 403
    )
    after = client.patch(f"/api/v1/duties/{po['id']}", json=patch, headers=as_("rafiq")).json()
    r10 = next(f for f in after["findings"] if f["rule"] == "R10")
    assert not r10["ok"] and "Sumaiya Akter can sign up to Tk 50,000" in r10["message"]
    assert after["can_approve"] is False
    # The manager may set only the signing amount; the Role Map itself stays the employee's.
    title = {"title": "Something else"}
    assert (
        client.patch(f"/api/v1/duties/{po['id']}", json=title, headers=as_("rafiq")).status_code
        == 403
    )
    cleared = client.patch(
        f"/api/v1/duties/{po['id']}", json={"signing_needed": 0}, headers=as_("rafiq")
    )
    assert (
        next(d for d in cleared.json()["duties"] if d["id"] == po["id"])["signing_needed"] is None
    )


def test_why_evidence_lists_similar_past_cover(client):
    leave = client.get("/api/v1/leaves/leave-farhana", headers=as_("rafiq")).json()
    assert leave["fit"] and all("covered_before" in f for f in leave["fit"])
    assert all("score" not in f for f in leave["fit"])


def test_cover_colleagues_get_signed_links_and_an_outbox_message(client):
    # Farhana is on leave now; her plan is approved. Rafiq sees one message per cover colleague.
    assert (
        client.get("/api/v1/leaves/leave-farhana/outbox", headers=as_("farhana")).status_code == 403
    )
    box = client.get("/api/v1/leaves/leave-farhana/outbox", headers=as_("rafiq")).json()
    to = {m["person_id"] for m in box}
    assert to == {"nabila", "karim", "arman"} and "farhana" not in to  # nothing to her (R5)
    karim = next(m for m in box if m["person_id"] == "karim")
    assert "Bank reconciliation" in karim["body"] and karim["link"].startswith("/cover/")
    assert (
        client.get("/api/v1/leaves/leave-farhana/outbox", headers=as_("farzana")).status_code == 200
    )

    # The link works with no account, and shows only Karim's own duties.
    token = karim["link"].removeprefix("/cover/")
    brief = client.get(f"/api/v1/cover/{token}").json()
    assert brief["person_name"] == "Karim Hossain" and brief["employee_name"] == "Farhana Islam"
    assert [d["title"] for d in brief["duties"]] == ["Bank reconciliation, operating account"]
    reply = client.post(
        f"/api/v1/cover/{token}/ask", json={"question": "Reconciliation kobe korte hoy?"}
    )
    assert reply.status_code == 200

    # A changed or forged link opens nothing.
    leave_id, person, expires, sig = token.split(".")
    for bad in (
        f"{leave_id}.nabila.{expires}.{sig}",
        f"{leave_id}.{person}.{int(expires) + 1}.{sig}",
        "leave-nusrat.karim.9999999999.x",
        "nonsense",
    ):
        assert client.get(f"/api/v1/cover/{bad}").status_code == 404
    # A plan still waiting for approval sends nothing.
    assert client.get("/api/v1/leaves/leave-mahmud/outbox", headers=as_("rafiq")).json() == []


def test_cover_link_expires_after_hand_back(client):
    import time

    from shetu_api.auth import _sign
    from shetu_api.cover_links import _payload, verify_cover_token

    past = int(time.time()) - 60
    token = f"leave-farhana.karim.{past}.{_sign(_payload('leave-farhana', 'karim', past))}"
    assert verify_cover_token(token, time.time()) is None
    assert client.get(f"/api/v1/cover/{token}").status_code == 404


def test_return_fit_phases_duties_back_and_needs_both_people(client):
    path = "/api/v1/leaves/leave-imran/return"
    view = client.get(path, headers=as_("imran")).json()
    assert view["needs"] is None and view["fit"]["ok"] and view["can_close"]
    assert view["first_weeks_hours"] == 7  # budget review 3 + donor portal 2 + field visits 2

    # Only Imran says what they can take on; no reason is asked.
    needs = {"hours_per_week": 3, "phase_weeks": 4, "no_travel": True}
    assert client.put(f"{path}/needs", json=needs, headers=as_("rafiq")).status_code == 403
    view = client.put(f"{path}/needs", json=needs, headers=as_("imran")).json()
    assert not view["fit"]["ok"] and not view["can_close"]
    assert "7 h/wk comes back at once" in view["fit"]["message"]
    assert "Field visits" in view["fit"]["message"]
    # Travel first, then the heaviest duty, each staying with the colleague who covered it.
    titles = [s["duty_title"] for s in view["suggestions"]]
    assert titles == ["Field visits to sub-grantee offices", "Quarterly grant budget review"]
    assert [s["holder_id"] for s in view["suggestions"]] == ["jannat", "arman"]

    # Rafiq cannot approve a plan that does not fit yet; closing is blocked too.
    assert client.post(f"{path}/phase/approve", headers=as_("rafiq")).status_code == 409
    assert client.post("/api/v1/leaves/leave-imran/close", headers=as_("rafiq")).status_code == 409

    view = client.post(f"{path}/phase", headers=as_("imran")).json()
    assert view["fit"]["ok"] and view["first_weeks_hours"] == 2 and not view["can_close"]
    phased = [i for i in view["items"] if i["phase_until"]]
    assert len(phased) == 2 and all(i["holder_id"] in {"jannat", "arman"} for i in phased)
    assert client.post("/api/v1/leaves/leave-imran/close", headers=as_("rafiq")).status_code == 409

    view = client.post(f"{path}/phase/approve", headers=as_("rafiq")).json()
    assert view["phase_approved"] and view["can_close"]
    assert client.post("/api/v1/leaves/leave-imran/close", headers=as_("rafiq")).status_code == 200


def test_r11_return_fit_rule_and_suggestions():
    from shetu_api.domain.rules import ReturningDuty, ReturnNeeds, check_return_fit, suggest_phasing

    duties = [
        ReturningDuty("a", "Payroll", 4, False, "nabila", False),
        ReturningDuty("b", "Field visit, Bogura", 1, True, "karim", False),
        ReturningDuty("c", "Filing", 1, False, None, False),
    ]
    assert check_return_fit(None, duties).ok
    assert check_return_fit(ReturnNeeds(10, 4, False), duties).ok
    assert not check_return_fit(ReturnNeeds(10, 4, True), duties).ok  # travel
    assert not check_return_fit(ReturnNeeds(2, 4, False), duties).ok  # 6 h > 2 h
    picks = suggest_phasing(ReturnNeeds(2, 4, True), duties)
    assert [p.item_id for p in picks] == ["b", "a"]  # travel first, then heaviest; "c" has no cover


def test_interview_language_switch_reasks_the_open_question(client: TestClient) -> None:
    from shetu_api.ai.tasks import LANGUAGE_RULE

    me = as_("nusrat")
    url = f"{NUSRAT}/interview/language"
    assert client.put(url, headers=as_("rafiq"), json={"language": "english"}).status_code == 403
    assert client.put(url, headers=me, json={"language": "klingon"}).status_code == 422

    # Before the interview starts the choice is only stored.
    r = client.put(url, headers=me, json={"language": "bangla"})
    assert r.status_code == 200 and r.json()["interview_language"] == "bangla"
    assert r.json()["turns"] == []

    # With a question open, switching asks it again: still one question, not two.
    client.post(f"{NUSRAT}/interview/start", headers=me)
    r = client.put(url, headers=me, json={"language": "english"})
    turns = r.json()["turns"]
    assert r.json()["interview_language"] == "english"
    assert [t["speaker"] for t in turns] == ["shetu"]

    assert set(LANGUAGE_RULE) == {"english", "bangla", "banglish"}


def test_interview_language_reaches_the_prompt() -> None:
    from shetu_api.ai import tasks
    from shetu_api.ai.schemas import NextQuestion

    seen: list[str] = []

    class Spy:
        def run(self, *, task, system, prompt, schema):  # type: ignore[no-untyped-def]
            seen.append(system)
            return NextQuestion(question="q", area="recurring_reports", done=False)

    for lang in ("auto", "english", "bangla", "banglish"):
        tasks.next_question(Spy(), job_description="", turns=[], duty_titles=[], language=lang)  # type: ignore[arg-type]
    assert "LANGUAGE (" not in seen[0]
    assert "plain English only" in seen[1]
    assert "Bangla script only" in seen[2]
    assert "Banglish only" in seen[3]


def test_retrieval_keeps_bangla_words_whole():
    from shetu_api.retrieval import _tokens

    # A Bangla word must stay one token; splitting at vowel signs leaves fragments that match
    # unrelated passages.
    assert "অক্সিজেন" in _tokens("অক্সিজেন সিলিন্ডার কে অর্ডার করে?")
    assert all(len(t) > 1 for t in _tokens("অক্সিজেন সিলিন্ডার"))


def test_openrouter_provider_needs_a_key_and_uses_the_openai_compatible_api():
    import pytest

    from shetu_api.ai.gateway import AIError, _single
    from shetu_api.config import Settings

    with pytest.raises(AIError, match="SHETU_OPENROUTER_API_KEY"):
        _single("openrouter", Settings(openrouter_api_key=None))
    provider = _single("openrouter", Settings(openrouter_api_key="test-key-not-real"))
    assert provider.name == "openrouter"


def test_model_clients_are_built_at_startup(client: TestClient) -> None:
    """Nobody's first click after a restart should wait for the model libraries to load."""
    assert get_gateway.cache_info().currsize == 1
