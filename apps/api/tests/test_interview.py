"""The interview's evidence: written duties are checked too, and no answer is lost."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from shetu_api.ai import tasks
from shetu_api.ai.gateway import AIError
from shetu_api.ai.schemas import ExtractedDuties, ExtractedDuty
from tests.conftest import as_

NUSRAT = "/api/v1/leaves/leave-nusrat"
ME = "nusrat"


def _duty(title: str, evidence: Any, quote: str | None) -> ExtractedDuty:
    return ExtractedDuty(
        title=title,
        detail="",
        frequency="monthly",
        hours_per_week=1,
        evidence=evidence,
        quote=quote,
    )


def _reply(client: TestClient, text: str) -> Any:
    return client.post(f"{NUSRAT}/interview/reply", headers=as_(ME), json={"text": text})


def test_a_written_duty_without_its_line_becomes_a_question(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = [
        _duty("External audit support", "documented", "Support annual external audit."),
        _duty("Office party planning", "documented", "Plan the annual office party"),
        _duty("Payroll check", "said", "ami payroll check kori"),
    ]
    monkeypatch.setattr(tasks, "extract_duties", lambda *a, **k: ExtractedDuties(duties=found))
    client.post(f"{NUSRAT}/interview/start", headers=as_(ME))
    detail = _reply(client, "Ami payroll check kori protimash e").json()
    audit, party, payroll = detail["duties"]
    assert (audit["evidence"], audit["quote"]) == ("documented", "Support annual external audit.")
    assert party["evidence"] == "suggested" and "job description (R1)" in party["flag"]
    assert payroll["evidence"] == "said"
    r2 = next(f for f in detail["findings"] if f["rule"] == "R2")
    assert not r2["ok"] and r2["refs"] == [party["id"]]


def test_an_answer_survives_a_failed_ai_step(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*a: object, **k: object) -> ExtractedDuties:
        raise AIError("no provider answered")

    client.post(f"{NUSRAT}/interview/start", headers=as_(ME))
    with monkeypatch.context() as m:
        m.setattr(tasks, "extract_duties", fail)
        for _ in range(2):  # sending it again does not write it twice
            assert _reply(client, "Ami VAT certificate collect kori").status_code == 502
    turns = client.get(NUSRAT, headers=as_(ME)).json()["turns"]
    assert [t["speaker"] for t in turns] == ["shetu", "employee"]
    assert turns[1]["text"] == "Ami VAT certificate collect kori"

    # After a reload the interview picks up from the saved answer.
    detail = client.post(f"{NUSRAT}/interview/start", headers=as_(ME)).json()
    assert [t["speaker"] for t in detail["turns"]] == ["shetu", "employee", "shetu"]
    assert detail["duties"]
