"""Contextual Retrieval: model-written context helps find a passage and is never returned."""

from types import SimpleNamespace

import pytest

from shetu_api import retrieval
from shetu_api.models import Evidence, Speaker


def make_leave() -> SimpleNamespace:
    duty = SimpleNamespace(
        position=0,
        title="Bank relationship contact",
        frequency="weekly",
        hours_per_week=1.0,
        detail="",
        quote="The bank calls me first.",
        confirmed=True,
        evidence=Evidence.SAID,
    )
    turn = SimpleNamespace(seq=1, speaker=Speaker.EMPLOYEE, text="I also keep the audit folder.")
    return SimpleNamespace(duties=[duty], turns=[turn], job_description="Prepare donor reports")


@pytest.fixture(autouse=True)
def empty_caches() -> None:
    retrieval._CONTEXTS.clear()
    retrieval._FAILED.clear()


def about_the_lender(passages: list[tuple[str, str]]) -> list[str]:
    return ["The lender and its account." if "Bank" in label else "" for label, _ in passages]


def search(
    question: str, contextualize: retrieval.Contextualizer | None
) -> list[retrieval.Passage]:
    leave = make_leave()
    return retrieval.search(leave, question, contextualize=contextualize)  # type: ignore[arg-type]


def test_context_finds_a_passage_that_shares_no_word_with_the_question() -> None:
    assert search("Who handles the lender account?", None) == []
    assert search("Who handles the lender account?", about_the_lender)[0].label.startswith(
        "Role Map"
    )


def test_returned_text_is_the_original_so_context_cannot_be_cited() -> None:
    found = search("Who handles the lender account?", about_the_lender)
    assert "lender" not in found[0].text


def test_a_failing_model_leaves_keyword_search_working_and_is_not_retried_at_once() -> None:
    calls = []

    def broken(passages: list[tuple[str, str]]) -> list[str]:
        calls.append(1)
        raise RuntimeError("quota")

    assert search("Who is the bank contact?", broken)
    assert search("Who is the bank contact?", broken)
    assert len(calls) == 1


def test_contexts_are_written_once_for_unchanged_passages() -> None:
    calls = []

    def counted(passages: list[tuple[str, str]]) -> list[str]:
        calls.append(1)
        return about_the_lender(passages)

    search("Who handles the lender account?", counted)
    search("Who keeps the audit folder?", counted)
    assert len(calls) == 1


def test_the_wrong_number_of_contexts_is_ignored() -> None:
    assert search("Who handles the lender account?", lambda passages: ["lender"]) == []
