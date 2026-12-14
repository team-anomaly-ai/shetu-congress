"""What happens to the return decisions when something else in the leave changes.

The return is prepared while the leave still runs, so a report can be approved, a colleague can drop
out and the last day can move after the employee has answered. Each of these puts the duty back to
a state that is true, and raises its revision so that an answer to the older text does not count.
"""

from datetime import date

from shetu_api.models import ChangeStatus, Leave, ReturnItem, ReturnOutcome

UNCHANGED = "Returns to the employee unchanged."


def recorded_changes(leave: Leave) -> dict[str, list[str]]:
    """duty id -> every approved report that the way it is done changed, oldest first."""
    out: dict[str, list[str]] = {}
    for c in sorted(leave.changes, key=lambda c: c.created_at.replace(tzinfo=None)):
        if c.status == ChangeStatus.APPROVED and c.parsed.get("kind") == "duty_changed":
            text = str(c.parsed.get("summary") or c.raw_text)
            out.setdefault(str(c.parsed.get("duty_id")), []).append(text)
    return out


def back_to_employee(leave: Leave, item: ReturnItem, note: str = UNCHANGED) -> None:
    """The duty returns on day one. If a change to it was recorded, it returns as a changed duty and
    waits for the employee: nobody can call it unchanged."""
    if item.phase_until is not None:
        leave.return_phase_approved = False
    changes = recorded_changes(leave).get(item.duty_id)
    item.outcome = ReturnOutcome.CHANGED if changes else ReturnOutcome.RETURNS
    item.note = " ".join(changes) if changes else note
    item.holder_id, item.phase_until = None, None
    item.employee_agreed, item.employee_note = None if changes else True, ""


def duty_changed(leave: Leave, duty_id: str, summary: str) -> None:
    """A report was approved after the comparison was made: add it, and ask the employee."""
    for item in leave.return_items:
        if item.duty_id != duty_id:
            continue
        says_unchanged = item.outcome == ReturnOutcome.RETURNS and (
            item.phase_until is None or item.note == UNCHANGED
        )
        item.note = summary if says_unchanged else f"{item.note} {summary}"
        if item.outcome == ReturnOutcome.RETURNS:
            item.outcome = ReturnOutcome.CHANGED
        item.employee_agreed, item.employee_note = None, ""
        item.revision += 1


def colleague_lost(leave: Leave, duty_id: str, person_id: str | None, start: date) -> None:
    """A colleague can no longer hold the duty from this day, so they cannot keep it after the leave
    either. person_id None: whoever holds it."""
    for item in leave.return_items:
        if item.duty_id != duty_id or item.holder_id is None:
            continue
        if person_id is not None and person_id != item.holder_id:
            continue
        if item.phase_until is not None and item.phase_until <= start:  # it is back by then
            continue
        back_to_employee(
            leave, item, "Returns to the employee: the colleague can no longer hold it."
        )
        item.revision += 1


def withdraw_restarts(leave: Leave) -> int:
    """Duties that were to come back later come back on day one until a new date is agreed."""
    leave.return_phase_approved = False
    phased = [i for i in leave.return_items if i.phase_until is not None]
    for i in phased:
        i.phase_until, i.holder_id = None, None
        if i.outcome == ReturnOutcome.RETURNS:
            i.employee_agreed, i.employee_note, i.note = True, "", UNCHANGED
        i.revision += 1
    return len(phased)
