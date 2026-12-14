"""The seven AI tasks. Each builds a prompt from plain data and returns a validated object.

Two roles: the interviewer (next_question, extract_duties) and the planner (propose_cover,
parse_change, explain_return). The planner also answers from the handover (answer_handover) and
writes the search context for its passages (contextualize).
"""

import json
import re
from datetime import date
from functools import cache
from importlib import resources
from typing import Any

from shetu_api.ai.gateway import Gateway
from shetu_api.ai.schemas import (
    CoverProposal,
    ExtractedDuties,
    HandoverAnswer,
    NextQuestion,
    ParsedChange,
    PassageContexts,
    ReturnExplanation,
)


@cache
def prompt(name: str) -> str:
    return (resources.files("shetu_api.ai") / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def _transcript(turns: list[tuple[str, str]]) -> str:
    return "\n".join(f"{speaker.upper()}: {text}" for speaker, text in turns) or "(no turns yet)"


# The employee's chosen interview language, added to the system prompt so it outranks the
# prompt's own "match the employee" rule. "auto" adds nothing.
LANGUAGE_RULE = {
    "english": (
        "Write every question in plain English only, with no Bangla or Banglish words, even when "
        "the employee writes in Bangla or Banglish."
    ),
    "bangla": (
        "Write every question in Bangla script only (বাংলা হরফে), never in Latin letters, even "
        "when the employee writes in English or Banglish. Only names of systems, documents and "
        "organisations may stay in English. Do not copy any sentence from these instructions: "
        "build the question on the employee's last answer."
    ),
    "banglish": (
        "Write every question in Banglish only: Bangla in Latin letters with English work terms, "
        "never in Bangla script, even when the employee writes in Bangla script or English."
    ),
}


# AI NOTE: in "match me" mode a hosted Qwen model answered English speakers in Banglish (5 of 5
# tries, old and new prompt alike), because the prompt explains Banglish at length. So the choice
# is made here, in code, from the employee's last answers, and stated as an explicit language rule.
_BENGALI_SCRIPT = re.compile("[" + chr(0x0980) + "-" + chr(0x09FF) + "]")
# Banglish words that are not English words. Two or more across the last answers mean Banglish.
_BANGLISH_WORDS = frozenset(
    [
        "ami",
        "amar",
        "amake",
        "tumi",
        "apni",
        "kori",
        "korte",
        "korchi",
        "korbo",
        "korechi",
        "hoy",
        "hobe",
        "hoyeche",
        "ache",
        "nei",
        "ki",
        "kon",
        "koto",
        "kobe",
        "kothay",
        "kar",
        "kake",
        "jonno",
        "theke",
        "pathai",
        "pathai",
        "banai",
        "dei",
        "lage",
        "lagbe",
        "gulo",
        "ta",
        "er",
        "shob",
        "sob",
        "tarpor",
        "ekta",
        "ekhon",
        "hae",
        "haa",
        "tai",
        "ebong",
        "shudhu",
        "protimash",
        "mashe",
        "bochor",
        "kaj",
    ]
)


def detect_language(turns: list[tuple[str, str]]) -> str:
    """bangla, banglish or english from the employee's last three answers; auto when there are none."""
    answers = [text for speaker, text in turns if speaker == "employee" and text.strip()][-3:]
    if not answers:
        return "auto"
    joined = " ".join(answers)
    if _BENGALI_SCRIPT.search(joined):
        return "bangla"
    words = re.findall(r"[a-z]+", joined.lower())
    return "banglish" if sum(1 for w in words if w in _BANGLISH_WORDS) >= 2 else "english"


def interviewer_system(language: str) -> str:
    rule = LANGUAGE_RULE.get(language)
    base = prompt("interviewer")
    if not rule:
        return base
    # Stated first and last: smaller models follow the start and end of a prompt most closely.
    return f"LANGUAGE (chosen by the employee): {rule}\n\n{base}\nLANGUAGE, again: {rule}\n"


def next_question(
    gw: Gateway,
    *,
    job_description: str,
    turns: list[tuple[str, str]],
    duty_titles: list[str],
    language: str = "auto",
) -> NextQuestion:
    if language == "auto":
        language = detect_language(turns)  # match the employee, decided by code (see AI NOTE)
    body = (
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        f"DUTIES FOUND SO FAR:\n{json.dumps(duty_titles, ensure_ascii=False)}\n\n"
        f"TRANSCRIPT:\n{_transcript(turns)}\n\n"
        f"Questions asked so far: {sum(1 for s, _ in turns if s == 'shetu')}. Ask the next one."
    )
    return gw.run(
        task="next_question",
        system=interviewer_system(language),
        prompt=body,
        schema=NextQuestion,
    )


def extract_duties(
    gw: Gateway, *, job_description: str, turns: list[tuple[str, str]]
) -> ExtractedDuties:
    body = (
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        f"TRANSCRIPT (employee lines are the source for quotes):\n{_transcript(turns)}"
    )
    return gw.run(
        task="extract_duties", system=prompt("extractor"), prompt=body, schema=ExtractedDuties
    )


def propose_cover(
    gw: Gateway,
    *,
    employee: dict[str, Any],
    duties: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
) -> CoverProposal:
    body = (
        f"EMPLOYEE ON LEAVE (never assign to): {json.dumps(employee, ensure_ascii=False)}\n\n"
        f"DUTIES TO COVER:\n{json.dumps(duties, ensure_ascii=False, indent=1)}\n\n"
        f"CANDIDATES:\n{json.dumps(candidates, ensure_ascii=False, indent=1)}"
    )
    return gw.run(task="propose_cover", system=prompt("planner"), prompt=body, schema=CoverProposal)


def parse_change(
    gw: Gateway,
    *,
    text: str,
    today: date,
    duties: list[dict[str, Any]],
    people: list[dict[str, Any]],
) -> ParsedChange:
    body = (
        f"TODAY: {today.isoformat()}\n"
        f"DUTIES: {json.dumps(duties, ensure_ascii=False)}\n"
        f"PEOPLE: {json.dumps(people, ensure_ascii=False)}\n\n"
        f"SENTENCE: {text}"
    )
    return gw.run(
        task="parse_change", system=prompt("change_parser"), prompt=body, schema=ParsedChange
    )


def explain_return(
    gw: Gateway, *, employee_name: str, comparison: list[dict[str, Any]]
) -> ReturnExplanation:
    body = (
        f"EMPLOYEE: {employee_name}\n"
        f"COMPARISON (computed by code):\n{json.dumps(comparison, ensure_ascii=False, indent=1)}"
    )
    return gw.run(
        task="explain_return",
        system=prompt("return_explainer"),
        prompt=body,
        schema=ReturnExplanation,
    )


def answer_handover(
    gw: Gateway, *, question: str, passages: list[tuple[str, str, str]]
) -> HandoverAnswer:
    """passages: (ref, label, text). The planner role answers only from them."""
    listed = "\n".join(f"[{ref}] {label}: {text}" for ref, label, text in passages)
    body = f"PASSAGES:\n{listed}\n\nQUESTION:\n{question}"
    return gw.run(
        task="answer_handover", system=prompt("handover"), prompt=body, schema=HandoverAnswer
    )


def contextualize(gw: Gateway, *, passages: list[tuple[str, str]]) -> list[str]:
    """One line of search context for each (label, text) passage, in the same order.

    Used only to find passages (Contextual Retrieval). It is never shown to anyone and never given
    to the model that answers, so it cannot be cited as if a person had said it."""
    listed = "\n".join(f"[{n}] {label}: {text}" for n, (label, text) in enumerate(passages, 1))
    reply = gw.run(
        task="contextualize",
        system=prompt("contextualizer"),
        prompt=f"PASSAGES:\n{listed}",
        schema=PassageContexts,
    )
    # Models write the number as "3", "[3]" or "P3".
    by_number = {re.sub(r"\D", "", c.ref): c.context.strip() for c in reply.contexts}
    return [by_number.get(str(n), "")[:400] for n in range(1, len(passages) + 1)]
