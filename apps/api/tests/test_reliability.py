"""Model calls have a time limit, say who answered, and never pass a general reply off as an answer."""

import json
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from shetu_api.ai import gateway
from shetu_api.ai.gateway import (
    ANSWERS,
    AIError,
    FallbackProvider,
    Gateway,
    HouseRules,
    OpenAICompatibleProvider,
    ReplayProvider,
    get_gateway,
)
from shetu_api.ai.schemas import ReturnExplanation
from shetu_api.config import get_settings
from tests.conftest import approve, as_

FARHANA = "/api/v1/leaves/leave-farhana"


class Reply(BaseModel):
    summary: str


class Stub:
    """Takes `seconds`, then answers or fails."""

    def __init__(self, name: str, seconds: float = 0, fails: bool = False) -> None:
        self.name, self.seconds, self.fails = name, seconds, fails
        self.calls = 0

    def generate(self, **kwargs: Any) -> Any:
        self.calls += 1
        time.sleep(self.seconds)
        if self.fails:
            raise TimeoutError("too slow")
        return kwargs["schema"](summary=self.name)


def _ask(gw: Gateway) -> Any:
    return gw.run(task="t", system="s", prompt="p", schema=Reply)


def test_a_backup_is_asked_and_named(monkeypatch: pytest.MonkeyPatch) -> None:
    answers: list[Any] = []
    token = ANSWERS.set(answers)
    try:
        chain = FallbackProvider([Stub("groq", fails=True), Stub("gemini")])
        assert _ask(Gateway(chain)).summary == "gemini"
        assert _ask(Gateway(Stub("groq"))).summary == "groq"
    finally:
        ANSWERS.reset(token)
    assert [(a.provider, a.backup) for a in answers] == [("gemini", True), ("groq", False)]


def test_no_new_model_is_asked_once_the_time_is_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gateway, "MIN_CALL_SECONDS", 0.05)
    slow, never = Stub("slow", seconds=0.2, fails=True), Stub("never")
    with pytest.raises(AIError):
        _ask(Gateway(FallbackProvider([slow, never]), total_seconds=0.1))
    assert never.calls == 0


def test_a_call_is_given_no_more_than_the_time_that_is_left() -> None:
    provider = OpenAICompatibleProvider("groq", "http://test", "k", "m", timeout=20)
    given: list[float] = []

    def create(**kwargs: Any) -> Any:
        given.append(kwargs["timeout"])
        message = SimpleNamespace(content='{"summary": "ok"}')
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    provider._client = SimpleNamespace(  # type: ignore[assignment]
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    _ask(Gateway(provider))
    _ask(Gateway(provider, total_seconds=8))
    assert given[0] == 20 and 7 < given[1] <= 8


def test_the_live_clients_do_not_retry_on_their_own() -> None:
    provider = OpenAICompatibleProvider("groq", "http://test", "k", "m")
    assert provider._client.max_retries == 0
    assert get_settings().ai_timeout_seconds == 20 and get_settings().ai_total_seconds == 45


def test_the_response_says_who_wrote_the_reply(client: TestClient) -> None:
    r = client.post(f"{FARHANA}/changes", headers=as_("rafiq"), json={"text": "It changed."})
    assert r.headers["X-Shetu-AI"] == "replay"
    assert "X-Shetu-AI" not in client.get(FARHANA, headers=as_("rafiq")).headers


def _replies(tmp_path: Path) -> Path:
    task = tmp_path / "answer_handover"
    task.mkdir()
    (task / "default.json").write_text('{"summary": "general"}', encoding="utf-8")
    entry = {"when": ["kobe", "Reconciliation"], "reply": {"summary": "scripted"}}
    (task / "scripted.json").write_text(json.dumps({"replies": [entry]}), encoding="utf-8")
    return tmp_path


def test_the_offline_demo_gives_no_general_answer(tmp_path: Path) -> None:
    directory = _replies(tmp_path)

    def ask(prompt: str, strict: bool) -> str:
        provider = ReplayProvider(directory, strict)
        args = {"task": "answer_handover", "system": "s", "prompt": prompt, "schema": Reply}
        return provider.generate(**args).summary  # type: ignore[arg-type]

    assert ask("Reconciliation kobe hoy?", strict=True) == "scripted"
    assert ask("Something else", strict=False) == "general"
    with pytest.raises(AIError, match="no prepared reply"):
        ask("Something else", strict=True)


class _Says:
    name = "says"

    def __init__(self, *texts: str) -> None:
        self.texts = list(texts)

    def generate(self, *, task, system, prompt, schema):
        return schema(summary_en="ok", summary_bn=self.texts.pop(0))


def test_a_reply_with_a_stray_script_is_asked_for_again() -> None:
    gw = Gateway(HouseRules(_Says("শেষ으로", "শেষে")))
    r = gw.run(task="explain_return", system="s", prompt="p", schema=ReturnExplanation)
    assert r.summary_bn == "শেষে"


def test_a_stray_script_that_stays_is_an_error_and_one_from_the_input_is_allowed() -> None:
    gw = Gateway(HouseRules(_Says("으", "으")))
    with pytest.raises(AIError):
        gw.run(task="explain_return", system="s", prompt="p", schema=ReturnExplanation)
    gw = Gateway(HouseRules(_Says("東京")))
    r = gw.run(task="explain_return", system="s", prompt="東京", schema=ReturnExplanation)
    assert r.summary_bn == "東京"


def test_no_explanation_before_there_is_a_return_to_explain(client) -> None:
    r = client.post("/api/v1/leaves/leave-nusrat/return/explain", headers=as_("nusrat"))
    assert r.status_code == 409


@pytest.fixture
def offline(client):
    """The offline demonstration's own AI setting: prepared replies, no general answers."""
    strict = Gateway(ReplayProvider(get_settings().replay_dir, strict=True))
    client.app.dependency_overrides[get_gateway] = lambda: strict
    yield client
    client.app.dependency_overrides.pop(get_gateway)


def test_every_ai_step_in_the_demo_script_has_its_prepared_reply(offline) -> None:
    """docs/demo.md, step by step. If this fails, the script and the replies have drifted apart."""
    boss, imran, nusrat = as_("rafiq"), as_("imran"), as_("nusrat")
    farhana, leave = "/api/v1/leaves/leave-farhana", "/api/v1/leaves/leave-nusrat"

    for question in ("When is the monthly payroll run?", "Payroll kobe run korte hoy?"):
        r = offline.post(f"{farhana}/ask", json={"question": question}, headers=boss).json()
        assert r["answered"] and "payroll" in r["sources"][0]["text"].lower(), r
    wifi = {"question": "What is the office wifi password?"}
    r = offline.post(f"{farhana}/ask", json=wifi, headers=boss).json()
    assert r["answered"] is False

    for text, duty in (
        ("Bank reconciliation, operating account: it is now done in the new bank portal.", "Bank"),
        ("Advance settlement er form ta change hoyeche, notun form use korte hobe.", "Staff adv"),
    ):
        r = offline.post(f"{farhana}/changes", json={"text": text}, headers=boss).json()
        assert r["parsed"]["duty_title"].startswith(duty) and r["blocker"] is None, r

    r = offline.post("/api/v1/leaves/leave-imran/return/explain", headers=imran)
    assert r.status_code == 200 and "Jannat" in r.json()["summary_en"], r.text

    offline.post(f"{leave}/interview/start", headers=nusrat)
    said = {"text": "protimash er 10 tarikh er age Donor A er expense reconcile kori"}
    detail = offline.post(f"{leave}/interview/reply", headers=nusrat, json=said).json()
    for d in detail["duties"]:
        offline.patch(f"/api/v1/duties/{d['id']}", headers=nusrat, json={"confirmed": True})
    offline.post(f"{leave}/cover/propose", headers=boss)
    detail = offline.put(
        f"{leave}/availability/karim", headers=boss, json={"hours_per_week": 8}
    ).json()
    recon = next(d for d in detail["duties"] if d["title"].startswith("Monthly donor"))
    a = next(x for x in detail["assignments"] if x["duty_id"] == recon["id"])
    offline.patch(
        f"/api/v1/assignments/{a['id']}", headers=boss, json={"cover_person_id": "tanvir"}
    )
    assert approve(offline, leave, as_("farzana")).status_code == 200
    assert offline.post(f"{leave}/demo/fast-forward", headers=boss).status_code == 200
    r = offline.post(f"{leave}/return/explain", headers=nusrat)
    assert r.status_code == 200 and "Bank relationship contact" in r.json()["summary_en"], r.text


def test_health_lists_no_backup_for_prepared_replies(client, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ai_fallback", "gemini,anthropic")
    names = [c["name"] for c in client.get("/healthz").json()["checks"]]
    assert "Primary AI" in names and "Fallback AI" not in names
