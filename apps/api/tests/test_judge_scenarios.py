"""The synthetic scenarios a judge is shown tell the story they are meant to tell."""

from fastapi.testclient import TestClient

from shetu_api.returns import comparison
from tests.conftest import as_

IMRAN = "/api/v1/leaves/leave-imran"
SHEETS = "Sub-grantee offices now send their expense sheets on the 5th, not the 1st."


def test_imrans_recorded_change_reaches_his_return_check(client: TestClient) -> None:
    """The approved report about the sub-grantee expense checks is in the return check Imran reads,
    and he sees it next to the colleague who keeps the duty."""
    view = client.get(f"{IMRAN}/return", headers=as_("imran")).json()
    item = next(i for i in view["items"] if i["duty_title"] == "Sub-grantee expense checks")
    assert item["outcome"] == "stays_with_cover" and item["holder_id"] == "jannat"
    assert SHEETS in item["note"] and "agreed" in item["note"]
    assert item["employee_agreed"] is True  # he agreed; the leave can still close
    others = [i for i in view["items"] if i is not item]
    assert others and all(SHEETS not in i["note"] for i in others)


def test_imrans_return_comparison_given_to_the_explainer_carries_the_change(
    client: TestClient,
) -> None:
    from shetu_api.db import get_sessionmaker
    from shetu_api.models import Leave

    with get_sessionmaker()() as s:
        leave = s.get(Leave, "leave-imran")
        assert leave is not None
        rows = comparison(leave, {"jannat": "Jannat Ferdous"})
    expense = next(r for r in rows if r["duty"] == "Sub-grantee expense checks")
    assert expense["holder"] == "Jannat Ferdous" and SHEETS in expense["note"]


def test_imran_can_still_close_after_agreeing(client: TestClient) -> None:
    view = client.get(f"{IMRAN}/return", headers=as_("imran")).json()
    assert view["finding"]["ok"] and "5th" in str(view["items"])
