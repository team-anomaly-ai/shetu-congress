"""One plain sentence for each audit entry, written by code from what was recorded.

The model writes none of this. An entry with little detail (an older one) still reads as a
sentence, only a more general one.
"""

from collections.abc import Mapping
from typing import Any

_QUESTION_CAP = 140


def _clip(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _QUESTION_CAP else text[: _QUESTION_CAP - 3].rstrip() + "..."


def _count(n: Any, word: str) -> str:
    return (
        f"{n} {word}" if n == 1 else f"{n} {word[:-1]}ies" if word.endswith("y") else f"{n} {word}s"
    )


def sentence(
    action: str,
    detail: Mapping[str, Any],
    actor: str,
    names: Mapping[str, str],
    titles: Mapping[str, str],
) -> str:
    """names: person id to name. titles: duty id to title, for the duties that still exist."""
    title = detail.get("duty_title") or titles.get(str(detail.get("duty_id")))
    duty = f"“{title}”" if title else "a duty"
    person = names.get(str(detail.get("person_id") or detail.get("to")), "a colleague")
    about = f": {_clip(detail['summary'])}" if detail.get("summary") else "."
    question = f"“{_clip(detail['question'])}”" if detail.get("question") else "a question"

    match action:
        case "leave_created":
            if "starts_on" in detail:
                return f"{actor} started the leave, {detail['starts_on']} to {detail['ends_on']}."
            return f"{actor} started the leave."
        case "duty.confirmed":
            return f"{actor} confirmed {duty} as part of the job."
        case "duty.edited":
            changed = ", ".join(detail.get("fields", []))
            return f"{actor} changed {duty}" + (f" ({changed})." if changed else ".")
        case "duty.removed":
            return f"{actor} removed {duty} from the Role Map."
        case "duty.signing_set":
            amount = detail.get("signing_needed")
            if amount:
                return f"{actor} set {duty} to need signing up to Tk {amount:,}."
            return f"{actor} removed the signing amount from {duty}."
        case "cover.proposed":
            if "count" in detail:
                return f"{actor} had cover proposed for {_count(detail['count'], 'duty')}."
            return f"{actor} had a cover plan proposed."
        case "availability.answered":
            if "hours" in detail:
                hours = f"{detail['hours']:g}"
                return f"{actor} recorded that {person} can spare {hours} hours a week."
            return f"{actor} recorded a colleague's spare hours."
        case "assignment.changed":
            return f"{actor} gave {duty} to {person}."
        case "cover.approved":
            maker = names.get(str(detail.get("prepared_by")))
            made = f" prepared by {maker}" if maker else ""
            return f"{actor} approved the cover plan{made}."
        case "change.reported":
            return f"{actor} reported a change{about}"
        case "change.corrected":
            what = f"is about {duty}" if detail.get("duty_id") else "is a general note"
            return f"{actor} corrected a reported change: it {what}."
        case "change.approved":
            return f"{actor} approved a change{about}"
        case "change.rejected":
            return f"{actor} rejected a change{about}"
        case "handover_question_answered":
            return f"{actor} asked {question} and got an answer from the handover."
        case "handover_question_escalated":
            why = f": {detail['reason']}" if detail.get("reason") else ""
            return f"{actor} asked {question}. It was not answered{why}."
        case "demo.jumped":
            day = f", {detail['to']}" if detail.get("to") else ""
            script = " The first answers were scripted." if detail.get("scripted", True) else ""
            return f"{actor} jumped to the return day{day} (demo).{script}"
        case "return.opened":
            n = detail.get("changed")
            more = f"; {_count(n, 'duty')} changed during the leave." if n else "."
            return f"{actor} opened the return check{more}"
        case "return.proposed":
            what = {
                "returns": f"returned {duty} to the employee unchanged",
                "changed": f"marked {duty} as changed",
                "stays_with_cover": f"proposed that {duty} stays with {person}",
                "extended": f"proposed that {person} keeps {duty} until {detail.get('until')}",
            }.get(str(detail.get("outcome")), f"proposed a change to {duty}")
            return f"{actor} {what}."
        case "return.dispute":
            return f"{actor} disputed the proposal for {duty}."
        case "return.needs_set":
            if "weeks" in detail:
                return f"{actor} set a lighter start of {_count(detail['weeks'], 'week')}."
            return f"{actor} set the return needs."
        case "return.phasing_accepted":
            if "duties" in detail:
                return f"{actor} accepted a later restart for {_count(detail['duties'], 'duty')}."
            return f"{actor} accepted the lighter start."
        case "return.phasing_approved":
            return f"{actor} approved the lighter start."
        case "return.agree":
            return f"{actor} agreed to the proposal for {duty}."
        case "return.return":
            return f"{actor} took {duty} back."
        case "leave.end_changed":
            return f"{actor} moved the last day from {detail.get('before')} to {detail.get('ends_on')}."
        case "leave.closed":
            simulated = detail.get("demo_today")
            when = f" on the simulated day {simulated} (demo)" if simulated else ""
            gaps = detail.get("cover_open")
            left = f" {_count(len(gaps), 'duty')} had days without approved cover." if gaps else ""
            return f"{actor} closed the leave{when}.{left}"
    return f"{actor}: {action.replace('.', ' ').replace('_', ' ')}."
