"""The audit log records changes to duties and reads as sentences."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from shetu_api.audit_text import sentence
from tests.conftest import as_

LEAVE = "/api/v1/leaves/leave-mahmud"
NAMES = {"karim": "Karim Hossain", "rafiq": "Rafiq Ahmed"}

ACTIONS = [
    "leave_created",
    "duty.confirmed",
    "duty.edited",
    "duty.removed",
    "duty.signing_set",
    "cover.proposed",
    "availability.answered",
    "assignment.changed",
    "cover.approved",
    "change.reported",
    "change.corrected",
    "change.approved",
    "change.rejected",
    "handover_question_answered",
    "handover_question_escalated",
    "return.needs_set",
    "return.phasing_accepted",
    "return.phasing_approved",
    "return.opened",
    "return.proposed",
    "return.agree",
    "return.dispute",
    "return.return",
    "leave.end_changed",
    "demo.jumped",
    "leave.closed",
]


@pytest.mark.parametrize("action", ACTIONS)
def test_every_action_reads_as_a_sentence_even_with_no_detail(action: str) -> None:
    text = sentence(action, {}, "Nusrat Jahan", NAMES, {})
    assert text.startswith("Nusrat Jahan ")
    assert text.endswith(".")
    assert action not in text


def test_the_audit_page_has_a_heading_for_every_action() -> None:
    """The page once showed "return.opened" as a heading. An action with a sentence needs one."""
    root = Path(__file__).parents[2]
    page = root / "web" / "src" / "app" / "(workspace)" / "audit" / "page.tsx"
    code = (root / "api" / "src" / "shetu_api" / "audit_text.py").read_text(encoding="utf-8")
    written = set(re.findall(r'case "([a-z_.]+)":', code))
    assert written >= set(ACTIONS)
    listed = page.read_text(encoding="utf-8").split("const actions")[1].split("\n};")[0]
    headed = set(re.findall(r'^\s+"?([a-z_.]+)"?: \[', listed, re.M))
    assert written - headed == set()


def test_the_sentence_names_the_duty_the_person_and_the_maker() -> None:
    titles = {"d1": "Payroll"}
    moved = sentence("assignment.changed", {"duty_id": "d1", "to": "karim"}, "Rafiq", NAMES, titles)
    assert moved == "Rafiq gave “Payroll” to Karim Hossain."
    approved = sentence("cover.approved", {"prepared_by": "rafiq"}, "Farzana", NAMES, {})
    assert approved == "Farzana approved the cover plan prepared by Rafiq Ahmed."


def test_a_long_question_is_cut_short() -> None:
    text = sentence("handover_question_answered", {"question": "why " * 100}, "A", NAMES, {})
    assert len(text) < 220


def summaries(client: TestClient) -> list[str]:
    return [e["summary"] for e in client.get(f"{LEAVE}/audit", headers=as_("rafiq")).json()]


def test_editing_removing_and_signing_a_duty_are_logged(client: TestClient) -> None:
    duties = client.get(LEAVE, headers=as_("mahmud")).json()["duties"]
    edited, removed = duties[0], duties[1]
    before = len(summaries(client))

    client.patch(
        f"/api/v1/duties/{edited['id']}", headers=as_("mahmud"), json={"hours_per_week": 7}
    )
    client.patch(
        f"/api/v1/duties/{edited['id']}", headers=as_("rafiq"), json={"signing_needed": 50000}
    )
    client.delete(f"/api/v1/duties/{removed['id']}", headers=as_("mahmud"))

    new = summaries(client)[before:]
    assert new == [
        f"Mahmud Hasan changed “{edited['title']}” (hours a week).",
        f"Rafiq Ahmed set “{edited['title']}” to need signing up to Tk 50,000.",
        f"Mahmud Hasan removed “{removed['title']}” from the Role Map.",
    ]


def test_saving_the_same_value_again_logs_nothing(client: TestClient) -> None:
    duty = client.get(LEAVE, headers=as_("mahmud")).json()["duties"][0]
    before = len(summaries(client))
    client.patch(
        f"/api/v1/duties/{duty['id']}",
        headers=as_("mahmud"),
        json={"hours_per_week": duty["hours_per_week"]},
    )
    assert len(summaries(client)) == before
