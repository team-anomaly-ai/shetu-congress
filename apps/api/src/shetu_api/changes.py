"""Which duty a reported change is about, and whether approving it would do what it says.

The model's reading of a report is a suggestion. Code checks it against the duties and people it was
given, and a change that moves work or reaches the return check cannot be approved until it names a
duty and, where it matters, a colleague who holds it. A person can always correct the reading.
"""

from collections.abc import Mapping
from datetime import date
from typing import Any, Literal

from shetu_api.models import Duty, Leave

# Approving these changes what happens to a duty, so they need to know which one.
DUTY_KINDS = ("cover_unavailable", "duty_changed")

Effect = Literal["plan", "return", "record"]
# Who or what linked the report to its duty.
Match = Literal["reporter", "manager", "model", "title", "only_duty"]


def effect_of(kind: str) -> Effect:
    """plan: approving takes work off a colleague. return: approving puts the change in the return
    check. record: approving keeps a note and changes nothing."""
    if kind == "cover_unavailable":
        return "plan"
    return "return" if kind == "duty_changed" else "record"


def match_duty(
    refs: Mapping[str, Duty],
    text: str,
    *,
    kind: str,
    read_ref: str | None,
    chosen: Duty | None,
    own_only: bool,
) -> tuple[Duty | None, Match | None]:
    """The duty a report is about, or none when that is not certain.

    The reporter's own choice wins. Otherwise the model's reference counts only if it is one of the
    duties it was given. A duty title written out in the report settles a missing reference, and
    casts doubt on a different one."""
    if chosen is not None:
        return chosen, "reporter"
    read = refs.get(read_ref or "")
    if kind not in DUTY_KINDS:
        return read, "model" if read else None
    words = text.casefold()
    named = [d for d in refs.values() if d.title.casefold() in words]
    if len(named) > 1 or (read and named and named[0] is not read):
        return None, None  # two duties could be meant: a person decides
    if read:
        return read, "model"
    if named:
        return named[0], "title"
    if own_only and len(refs) == 1:
        return next(iter(refs.values())), "only_duty"
    return None, None


def holders(duty: Duty, start: date) -> set[str]:
    """Everyone who has this duty in the plan from that day on."""
    return {a.cover_person_id for a in duty.assignments if a.cover_person_id and a.ends_on >= start}


def affected_person(duty: Duty, parsed: Mapping[str, Any], start: date) -> str | None:
    """The colleague a cover_unavailable report is about. The one named, or else the only person
    who holds the duty from that day; None when it could be more than one."""
    named = parsed.get("person_id")
    if named:
        return str(named)
    holding = holders(duty, start)
    return next(iter(holding)) if len(holding) == 1 else None


def blocker(
    leave: Leave, parsed: Mapping[str, Any], today: date, names: Mapping[str, str]
) -> str | None:
    """Why this change cannot be approved as it reads now, or None."""
    if parsed.get("unread"):
        return "Shetu could not read this report. Say what kind of change it is."
    kind = parsed.get("kind")
    if kind not in DUTY_KINDS:
        return None
    duty = next((d for d in leave.duties if d.id == parsed.get("duty_id")), None)
    if duty is None:
        if parsed.get("duty_moved"):
            return (
                "The plan for this responsibility changed while the report was being read. Choose "
                "it again, or mark it as a general note."
            )
        return "Choose the responsibility this is about, or mark it as a general note."
    if kind != "cover_unavailable":
        return None
    said = parsed.get("effective_from")
    holding = holders(duty, date.fromisoformat(said) if said else today)
    if not holding:
        return (
            "Nobody covers this responsibility from that date. Check the date, or mark it as a "
            "general note."
        )
    person = parsed.get("person_id")
    if person and person not in holding:
        who = names.get(person, "That person")
        return (
            f"{who} does not cover this responsibility from that date. Choose who can no longer "
            "hold it."
        )
    if not person and len(holding) > 1:
        return "More than one colleague covers this. Choose who can no longer hold it."
    return None
