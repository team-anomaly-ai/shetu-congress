"""The return: open the check, settle every duty with two people, then close the leave.

A leave's duties cannot be edited once its plan is approved, so the duty rows are the job as the
employee left it. Opening the return check makes one decision per duty from what was recorded:

- a duty with an approved "duty changed" report waits for the employee's answer;
- every other duty returns unchanged, which takes nothing away and needs no answer.

After that the manager may propose something else for a duty and the employee answers. Each proposal
has a revision number and an answer names the one it is for, so nobody agrees to a text that
changed after they read it. The demo jump goes through these same functions.
"""

from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from shetu_api.domain import rules
from shetu_api.models import (
    AssignmentStatus,
    ChangeStatus,
    Duty,
    Leave,
    LeaveStatus,
    Person,
    ReturnItem,
    ReturnOutcome,
)
from shetu_api.schemas import (
    PhaseSuggestionOut,
    ReturnItemOut,
    ReturnNeedsIn,
    ReturnProposalIn,
    ReturnView,
)
from shetu_api.services import (
    audit,
    availability_facts,
    duty_facts,
    findings_out,
    held_elsewhere,
    lock_people,
    names,
    others_away,
    team,
    today,
    window,
)

DAY = timedelta(days=1)
UNCHANGED = "Returns to the employee unchanged."


class ReturnConflictError(Exception):
    """The step does not fit the state of the return. The message is for the person who tried."""


# --- what the records say ------------------------------------------------------------------------


def covered_by(duty: Duty) -> list[str]:
    """Everyone who held this duty by an approved assignment; the last one in the list holds it
    now."""
    held = sorted(
        (a.starts_on, a.ends_on, a.cover_person_id)
        for a in duty.assignments
        if a.status == AssignmentStatus.APPROVED and a.cover_person_id
    )
    latest_first = dict.fromkeys(person for _, _, person in reversed(held))
    return list(latest_first)[::-1]


def last_holder(duty: Duty) -> str | None:
    held = covered_by(duty)
    return held[-1] if held else None


def opens_on(leave: Leave) -> date:
    """The return can be prepared during the last days of the leave, as many as the hand-back
    window has."""
    return max(leave.starts_on, leave.ends_on - timedelta(days=leave.handback_days))


def open_problem(leave: Leave, on: date | None) -> str | None:
    """Why the return check cannot open on this day, or None. No day: the demo jump."""
    if leave.status != LeaveStatus.ACTIVE:
        return "Only a running leave with an approved plan has a return to prepare."
    if on is not None and on < opens_on(leave):
        return f"The return check opens on {opens_on(leave):%d %b %Y}."
    if any(c.status == ChangeStatus.PROPOSED for c in leave.changes):
        return "Decide the open changes first, so the employee sees what really changed."
    return None


def facts(leave: Leave) -> list[rules.ReturnFact]:
    return [
        rules.ReturnFact(
            i.duty_id,
            i.duty.title,
            i.outcome == ReturnOutcome.STAYS_WITH_COVER,
            i.employee_agreed,
            needs_answer=i.outcome != ReturnOutcome.RETURNS or i.phase_until is not None,
        )
        for i in leave.return_items
    ]


def return_guard(leave: Leave) -> rules.Finding:
    """R8 for this leave: at the return stage every planned duty needs a decision, and nothing that
    differs from the original job is settled without the employee's answer."""
    items = facts(leave)
    guard = rules.check_return(items)
    if guard.ok and leave.status == LeaveStatus.RETURNING:
        complete = rules.check_return_complete(duty_facts(leave), items)
        return guard if complete.ok else complete
    return guard


def return_needs(leave: Leave) -> rules.ReturnNeeds | None:
    if leave.return_phase_weeks == 0:
        return None
    return rules.ReturnNeeds(leave.return_hours, leave.return_phase_weeks, leave.return_no_travel)


def returning_duties(leave: Leave) -> list[rules.ReturningDuty]:
    """Duties coming back to the employee (not those staying with a colleague for good)."""
    return [
        rules.ReturningDuty(
            i.id,
            i.duty.title,
            i.duty.hours_per_week,
            rules.needs_travel(i.duty.title, i.duty.detail),
            last_holder(i.duty),
            i.phase_until is not None,
        )
        for i in leave.return_items
        if i.outcome != ReturnOutcome.STAYS_WITH_COVER
    ]


def return_view(leave: Leave) -> ReturnView:
    guard = return_guard(leave)
    needs = return_needs(leave)
    duties = returning_duties(leave)
    fit = rules.check_return_fit(needs, duties)
    suggestions = rules.suggest_phasing(needs, duties) if needs and not fit.ok else []
    phased = any(i.phase_until for i in leave.return_items)
    return ReturnView(
        items=[
            ReturnItemOut(
                id=i.id,
                duty_id=i.duty_id,
                duty_title=i.duty.title,
                hours_per_week=i.duty.hours_per_week,
                covered_by=covered_by(i.duty),
                outcome=i.outcome,
                holder_id=i.holder_id,
                note=i.note,
                employee_agreed=i.employee_agreed,
                employee_note=i.employee_note,
                phase_until=i.phase_until,
                revision=i.revision,
            )
            for i in sorted(leave.return_items, key=lambda i: i.duty.position)
        ],
        opens_on=opens_on(leave),
        open_problem=open_problem(leave, today()),
        finding=findings_out([guard])[0],
        can_close=leave.status == LeaveStatus.RETURNING
        and guard.ok
        and fit.ok
        and (not phased or leave.return_phase_approved),
        needs=ReturnNeedsIn(
            hours_per_week=needs.hours_per_week,
            phase_weeks=needs.phase_weeks,
            no_travel=needs.no_travel,
        )
        if needs
        else None,
        first_weeks_hours=sum(d.hours_per_week for d in duties if not d.phased),
        fit=findings_out([fit])[0],
        suggestions=[
            PhaseSuggestionOut(
                item_id=x.item_id, duty_title=x.title, holder_id=x.holder_id, reason=x.reason
            )
            for x in suggestions
        ],
        phase_approved=leave.return_phase_approved,
    )


def comparison(leave: Leave, people: dict[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "duty": i.duty.title,
            "outcome": i.outcome.value,
            "holder": people.get(i.holder_id or ""),
            "note": i.note,
            "employee_agreed": i.employee_agreed,
        }
        for i in leave.return_items
    ]


# --- steps ---------------------------------------------------------------------------------------


def open_return(session: Session, leave: Leave, actor: Person, on: date | None) -> None:
    """Start the return check from the records. on: today, or None for the demo jump."""
    session.refresh(leave, with_for_update=True)
    if problem := open_problem(leave, on):
        raise ReturnConflictError(problem)
    changed: dict[str, list[str]] = {}
    for c in sorted(leave.changes, key=lambda c: c.created_at.replace(tzinfo=None)):
        if c.status == ChangeStatus.APPROVED and c.parsed.get("kind") == "duty_changed":
            text = str(c.parsed.get("summary") or c.raw_text)
            changed.setdefault(str(c.parsed.get("duty_id")), []).append(text)
    planned = {d.id for d in rules.duties_in_plan(duty_facts(leave))}
    for duty in leave.duties:
        if duty.id not in planned:
            continue
        notes = changed.get(duty.id)
        session.add(
            ReturnItem(
                leave_id=leave.id,
                duty_id=duty.id,
                outcome=ReturnOutcome.CHANGED if notes else ReturnOutcome.RETURNS,
                note=" ".join(notes) if notes else UNCHANGED,
                employee_agreed=None if notes else True,
            )
        )
    leave.status = LeaveStatus.RETURNING
    audit(
        session,
        actor,
        "return.opened",
        leave,
        duties=len(planned),
        changed=len(planned & changed.keys()),
    )
    session.commit()
    session.refresh(leave)


def _open_item(session: Session, item: ReturnItem, revision: int) -> None:
    """One step at a time on a leave, and only on the proposal the person was looking at."""
    session.refresh(item.leave, with_for_update=True)
    session.refresh(item)
    if item.leave.status != LeaveStatus.RETURNING:
        raise ReturnConflictError("This leave is not at the return stage.")
    if item.revision != revision:
        raise ReturnConflictError(
            "This duty changed since you opened it. Read it again, then decide."
        )


def propose_return(
    session: Session, item: ReturnItem, body: ReturnProposalIn, actor: Person
) -> None:
    """The manager proposes what happens to one duty. Any earlier answer no longer counts."""
    _open_item(session, item, body.revision)
    leave, duty = item.leave, item.duty
    holder: str | None = None
    until: date | None = None
    if body.outcome in ("stays_with_cover", "extended"):
        holder = body.holder_id or last_holder(duty)
        person = next((p for p in team(session, leave) if p.id == holder), None)
        if person is None:
            raise ReturnConflictError("Choose a colleague from this team to hold the duty.")
        if duty.signing_needed and person.signing_limit < duty.signing_needed:  # R10
            raise ReturnConflictError(
                f"This duty needs {rules.taka(duty.signing_needed)}; "
                f"{person.name} cannot sign that amount."
            )
    if body.outcome == "extended":
        until = body.until
        last = leave.ends_on + DAY + timedelta(weeks=rules.MAX_PHASE_WEEKS)
        if until is None or not leave.ends_on + DAY < until <= last:
            raise ReturnConflictError(f"Choose a day after the leave ends and by {last:%d %b %Y}.")
    if body.outcome != "returns" and not body.note.strip():
        raise ReturnConflictError("Say why, so the employee can decide.")
    if until or item.phase_until:  # duties that come back later are approved as one set
        leave.return_phase_approved = False
    item.outcome = (
        ReturnOutcome.RETURNS if body.outcome == "extended" else ReturnOutcome(body.outcome)
    )
    item.holder_id, item.phase_until = holder, until
    item.note = body.note.strip() or UNCHANGED
    item.employee_agreed = True if body.outcome == "returns" else None
    item.employee_note = ""
    item.revision += 1
    audit(
        session,
        actor,
        "return.proposed",
        leave,
        duty_id=duty.id,
        outcome=body.outcome,
        person_id=holder,
        until=until.isoformat() if until else None,
    )
    session.commit()


def decide_return(
    session: Session, item: ReturnItem, decision: str, note: str, revision: int, actor: Person
) -> None:
    """The employee's answer to one duty: agree, take it back, or say what is wrong."""
    _open_item(session, item, revision)
    if item.outcome == ReturnOutcome.RETURNS and item.phase_until is None:
        raise ReturnConflictError("This duty already returns to you unchanged.")
    if decision == "agree":
        item.employee_agreed, item.employee_note = True, ""
    elif decision == "dispute":
        if not note.strip():
            raise ReturnConflictError("Say what is wrong, so the manager can fix it.")
        item.employee_agreed, item.employee_note = False, note.strip()
    else:
        if item.outcome == ReturnOutcome.CHANGED:
            raise ReturnConflictError(
                "This duty is already yours. Agree to the change or dispute it."
            )
        if item.phase_until:
            item.leave.return_phase_approved = False
        item.outcome, item.holder_id, item.phase_until = ReturnOutcome.RETURNS, None, None
        item.employee_agreed, item.employee_note = True, ""
        item.note = "Returns to the employee, as the handover agreed."
    item.revision += 1
    audit(session, actor, f"return.{decision}", item.leave, duty_id=item.duty_id)
    session.commit()


def set_return_needs(session: Session, leave: Leave, needs: ReturnNeedsIn, actor: Person) -> None:
    """The employee says what they can take on at first. Any earlier phasing starts over."""
    session.refresh(leave, with_for_update=True)  # not while the manager approves the old one
    leave.return_hours = needs.hours_per_week if needs.phase_weeks else None
    leave.return_phase_weeks = needs.phase_weeks
    leave.return_no_travel = needs.no_travel and needs.phase_weeks > 0
    leave.return_phase_approved = False
    for i in leave.return_items:
        if i.phase_until is not None:
            i.phase_until, i.holder_id = None, None
            if i.outcome == ReturnOutcome.RETURNS:
                i.employee_agreed, i.employee_note = True, ""
            i.revision += 1
    audit(session, actor, "return.needs_set", leave, weeks=needs.phase_weeks)
    session.commit()


def apply_phasing(session: Session, leave: Leave, actor: Person) -> int:
    """The employee accepts Shetu's suggestion: those duties stay with cover a little longer. A
    change to a duty that they have not answered still waits for its own answer."""
    session.refresh(leave, with_for_update=True)  # not while the manager approves the old one
    needs = return_needs(leave)
    if needs is None:
        return 0
    until = leave.ends_on + timedelta(days=1 + 7 * needs.phase_weeks)
    chosen = rules.suggest_phasing(needs, returning_duties(leave))
    by_id = {i.id: i for i in leave.return_items}
    for x in chosen:
        item = by_id[x.item_id]
        item.phase_until, item.holder_id = until, x.holder_id
        item.revision += 1
    leave.return_phase_approved = False
    audit(session, actor, "return.phasing_accepted", leave, duties=len(chosen))
    session.commit()
    return len(chosen)


def approve_phasing(session: Session, leave: Leave, actor: Person) -> rules.Finding | None:
    """The manager accepts the duties that come back later. It needs to fit the employee (R11) and
    the colleagues who keep a duty longer: they are there on all those days (R5), they have the
    hours next to everything else they cover (R4) by a recent answer (R7), and they may sign for it
    (R10). Returns what is in the way."""
    session.refresh(leave, with_for_update=True)
    fit = rules.check_return_fit(return_needs(leave), returning_duties(leave))
    if not fit.ok:
        return fit
    first = leave.ends_on + DAY
    kept = [
        rules.AssignmentFact(i.duty_id, i.holder_id, first, i.phase_until - DAY)
        for i in leave.return_items
        if i.phase_until
    ]
    if kept:
        lock_people(session, (a.person_id for a in kept))
        duties, who = duty_facts(leave), names(session, leave)
        last = max(a.ends_on for a in kept)
        answers = availability_facts(session, (a.person_id for a in kept if a.person_id))
        for finding in (
            rules.check_no_work_to_absent(
                window(leave), kept, others_away(session, leave, until=last), who
            ),
            rules.check_capacity(
                rules.LeaveWindow(leave.employee_id, first, last),
                duties,
                kept,
                answers,
                who,
                [h.fact for h in held_elsewhere(session, leave)],
            ),
            rules.check_stale(answers, today(), names=who),
            rules.check_signing(
                duties, kept, {p.id: p.signing_limit for p in team(session, leave)}, who
            ),
        ):
            if not finding.ok:
                return finding
    leave.return_phase_approved = True
    audit(session, actor, "return.phasing_approved", leave)
    session.commit()
    return None


def close_leave(session: Session, leave: Leave, actor: Person) -> rules.Finding:
    """Close only when every duty is settled, the return fits and any later restart is approved."""
    session.refresh(leave, with_for_update=True)
    if leave.status != LeaveStatus.RETURNING:
        return rules.Finding(
            rules.Rule.R8_RETURN_GUARD, False, "A leave closes only from its return check."
        )
    guard = return_guard(leave)
    if not guard.ok:
        return guard
    fit = rules.check_return_fit(return_needs(leave), returning_duties(leave))
    if not fit.ok:
        return fit
    if any(i.phase_until for i in leave.return_items) and not leave.return_phase_approved:
        return rules.Finding(
            rules.Rule.R11_RETURN_FIT, False, "The manager has not approved the phased return."
        )
    leave.status = LeaveStatus.CLOSED
    audit(session, actor, "leave.closed", leave)
    session.commit()
    return guard


# First duty, second duty, third duty: what is proposed, why, and whether the employee answers.
DEMO_SCRIPT = (
    ("changed", "How this is done changed during the leave: a new reporting template.", True),
    ("stays_with_cover", "The employee agreed in month 4 that this can stay.", True),
    ("stays_with_cover", "Kept by the cover person. Nobody asked the employee.", False),
)


def demo_jump(session: Session, leave: Leave, actor: Person) -> None:
    """Demo only: open the return today and play three scripted proposals through the real steps.
    The third one waits for the employee, so the return guard (R8) has something to stop. The audit
    log says that the answers were scripted."""
    if problem := open_problem(leave, None):
        raise ReturnConflictError(problem)
    audit(session, actor, "demo.jumped", leave)
    open_return(session, leave, actor, on=None)
    items = sorted(leave.return_items, key=lambda i: i.duty.position)
    for item, (outcome, note, answered) in zip(items, DEMO_SCRIPT, strict=False):
        if item.outcome != ReturnOutcome.CHANGED:  # a change that was really recorded stays
            body = ReturnProposalIn.model_validate(
                {"outcome": outcome, "note": note, "revision": item.revision}
            )
            try:
                propose_return(session, item, body, actor)
            except (
                ReturnConflictError
            ):  # nobody holds it, or they may not sign for it: it just returns
                continue
        if answered:
            decide_return(session, item, "agree", "", item.revision, leave.employee)
