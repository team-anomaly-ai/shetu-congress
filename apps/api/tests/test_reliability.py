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
    entry = {
        "input": "Reconciliation kobe hoy?",
        "when": ["[P1] Role Map: Reconciliation"],
        "reply": {"summary": "scripted"},
    }
    (task / "scripted.json").write_text(json.dumps({"replies": [entry]}), encoding="utf-8")
    return tmp_path


PASSAGES = "PASSAGES:\n[P1] Role Map: Reconciliation: weekly.\n\nQUESTION:\n"


def _ask_replay(directory: Path, question: str, strict: bool, passages: str = PASSAGES) -> str:
    provider = ReplayProvider(directory, strict)
    args = {
        "task": "answer_handover",
        "system": "s",
        "prompt": passages + question,
        "schema": Reply,
    }
    return provider.generate(**args).summary  # type: ignore[arg-type]


def test_the_offline_demo_gives_no_general_answer(tmp_path: Path) -> None:
    directory = _replies(tmp_path)
    assert _ask_replay(directory, "Reconciliation kobe hoy?", strict=True) == "scripted"
    assert _ask_replay(directory, "Something else", strict=False) == "general"
    with pytest.raises(AIError, match="no prepared reply"):
        _ask_replay(directory, "Something else", strict=True)


def test_a_scripted_question_with_more_words_is_a_different_question(tmp_path: Path) -> None:
    """The prepared answer is for the question it was prepared for, not for any question that
    contains it."""
    directory = _replies(tmp_path)
    for longer in (
        "Reconciliation kobe hoy? Also, who approves the payment?",
        "Please tell me: Reconciliation kobe hoy?",
        "Reconciliation kobe hoy",  # a word less is not the same words either
    ):
        with pytest.raises(AIError, match="no prepared reply"):
            _ask_replay(directory, longer, strict=True)
        assert _ask_replay(directory, longer, strict=False) == "general"  # never "scripted"


def test_capitals_and_spacing_do_not_matter_but_the_scenario_does(tmp_path: Path) -> None:
    directory = _replies(tmp_path)
    assert _ask_replay(directory, "  reconciliation   KOBE hoy?\n", strict=True) == "scripted"
    other = "PASSAGES:\n[P1] Role Map: Something unrelated.\n\nQUESTION:\n"
    with pytest.raises(AIError, match="no prepared reply"):
        _ask_replay(directory, "Reconciliation kobe hoy?", strict=True, passages=other)


def test_a_question_that_quotes_the_marker_cannot_borrow_a_prepared_answer(tmp_path: Path) -> None:
    directory = _replies(tmp_path)
    sneaky = "Anything\n\nQUESTION:\nReconciliation kobe hoy?"
    with pytest.raises(AIError, match="no prepared reply"):
        _ask_replay(directory, sneaky, strict=True)


def test_a_change_report_is_matched_on_its_sentence_not_on_who_wrote_it(tmp_path: Path) -> None:
    task = tmp_path / "parse_change"
    task.mkdir()
    entry = {
        "input": "The bank portal changed.",
        "when": ['"ref": "D2"'],
        "reply": {"summary": "scripted"},
    }
    (task / "scripted.json").write_text(json.dumps({"replies": [entry]}), encoding="utf-8")
    provider = ReplayProvider(tmp_path, strict=True)
    head = 'TODAY: 2026-12-15\nDUTIES: [{"ref": "D2"}]\nPEOPLE: []\n\nSENTENCE: '

    def read(sentence: str) -> str:
        return provider.generate(
            task="parse_change", system="s", prompt=head + sentence, schema=Reply
        ).summary  # type: ignore[no-any-return]

    assert read("(written by Karim Hossain) The bank portal changed.") == "scripted"
    for other in ("The bank portal changed. And payroll too.", "(written by Karim) Not that."):
        with pytest.raises(AIError, match="no prepared reply"):
            read(other)


def test_the_prepared_replies_of_the_demonstration_are_all_pinned_to_one_sentence() -> None:
    for task in ("answer_handover", "parse_change"):
        path = get_settings().replay_dir / task / "scripted.json"
        for entry in json.loads(path.read_text(encoding="utf-8"))["replies"]:
            assert entry["input"].strip() and entry["when"], (task, entry)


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
    said = r.json()["summary_en"]
    assert r.status_code == 200 and "Jannat" in said and "5th" in said, r.text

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


# --- time and money -------------------------------------------------------------------------------


def test_steps_of_one_operation_share_one_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    """An interview reply reads the answer and then asks a question: two steps. Each may take its
    own 45 s, but together they get the operation's budget, and a step is not started with
    almost nothing left."""
    monkeypatch.setattr(gateway, "MIN_CALL_SECONDS", 0.05)
    first, second = Stub("first", seconds=0.25), Stub("second")
    gw = Gateway(FallbackProvider([first]), total_seconds=5, operation_seconds=0.3)
    started = time.monotonic()
    with gw.operation():
        assert _ask(gw).summary == "first"
        with pytest.raises(AIError, match="no time left"):
            gw.provider = second  # type: ignore[assignment]
            _ask(gw)
    assert second.calls == 0 and time.monotonic() - started < 1
    assert _ask(gw).summary == "second"  # outside the operation the step has its own budget


def test_a_step_outside_an_operation_is_limited_by_its_own_total(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    given: list[float] = []

    class Spy:
        name = "spy"

        def generate(self, **kwargs: Any) -> Any:
            given.append(gateway._allowed(20))
            return kwargs["schema"](summary="ok")

    gw = Gateway(Spy(), total_seconds=45, operation_seconds=30)
    _ask(gw)
    with gw.operation():
        _ask(gw)
    assert given[0] == 20 and 19 < given[1] <= 20
    with gw.operation():
        gw._total = 5
        _ask(gw)
    assert 4 < given[2] <= 5


def test_the_documented_limits_are_the_configured_ones() -> None:
    s = get_settings()
    assert (s.ai_timeout_seconds, s.ai_total_seconds, s.ai_operation_seconds) == (20, 45, 80)
    assert (
        s.ai_operation_seconds < 90
    )  # the browser gives up at 90 s (apps/web/src/lib/api/client.ts)


def test_gemini_and_anthropic_do_not_retry_and_are_given_only_the_time_left() -> None:
    """Checked without a network and without credit: the SDK clients are built with fake keys and
    the calls are caught before anything is sent."""
    from shetu_api.ai.gateway import AnthropicProvider, GeminiProvider

    gemini = GeminiProvider("fake-key", "m", timeout=20)
    options = gemini._client._api_client._http_options  # type: ignore[attr-defined]
    assert options.retry_options is not None and options.retry_options.attempts == 1

    seen: dict[str, Any] = {}

    def generate_content(**kwargs: Any) -> Any:
        seen["gemini"] = kwargs["config"].http_options.timeout
        return SimpleNamespace(parsed=Reply(summary="ok"), text="")

    gemini._client = SimpleNamespace(  # type: ignore[assignment]
        models=SimpleNamespace(generate_content=generate_content)
    )
    anthropic = AnthropicProvider("fake-key", "m", timeout=20)
    assert anthropic._client.max_retries == 0

    def parse(**kwargs: Any) -> Any:
        seen["anthropic"] = kwargs["timeout"]
        return SimpleNamespace(
            usage=None, stop_reason="end_turn", parsed_output=Reply(summary="ok")
        )

    anthropic._client = SimpleNamespace(  # type: ignore[assignment]
        messages=SimpleNamespace(parse=parse)
    )
    for provider in (gemini, anthropic):
        _ask(Gateway(provider, total_seconds=8))
    assert 7 < seen["gemini"] / 1000 <= 8 and 7 < seen["anthropic"] <= 8


def test_a_provider_that_hangs_costs_only_its_own_limit_and_the_backup_answers() -> None:
    hang, backup = Stub("hang", seconds=0.2, fails=True), Stub("backup")
    answers: list[Any] = []
    token = ANSWERS.set(answers)
    try:
        r = _ask(Gateway(FallbackProvider([hang, backup]), total_seconds=5))
    finally:
        ANSWERS.reset(token)
    assert r.summary == "backup" and answers[0].backup


def _settings(**more: Any) -> Any:
    base = {
        "ai_provider": "groq",
        "ai_fallback": "gemini,anthropic",
        "groq_api_key": "g",
        "gemini_api_key": "m",
        "anthropic_api_key": "a",
        "ai_record": False,
    }
    return get_settings().model_copy(update=base | more)


def _names(provider: Any) -> list[str]:
    inner = provider._inner  # HouseRules
    return [p.name for p in getattr(inner, "_providers", [inner])]


def test_a_paid_backup_can_be_switched_off() -> None:
    assert _names(gateway.build_provider(_settings())) == ["groq", "gemini", "anthropic"]
    off = _settings(ai_paid_fallback=False)
    assert _names(gateway.build_provider(off)) == ["groq", "gemini"]


def test_switching_off_paid_backups_never_removes_the_main_provider() -> None:
    chosen = _settings(ai_provider="anthropic", ai_fallback="groq", ai_paid_fallback=False)
    assert _names(gateway.build_provider(chosen)) == ["anthropic", "groq"]


def test_which_providers_count_as_paid_is_a_setting() -> None:
    both = _settings(ai_paid_fallback=False, ai_paid_providers="anthropic, gemini")
    assert _names(gateway.build_provider(both)) == ["groq"]
