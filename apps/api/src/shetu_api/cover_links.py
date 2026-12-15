"""Signed links for cover colleagues, and the messages that carry them.

Cover colleagues do not need a Shetu account. When a plan is approved, each one gets a message with
a link signed with HMAC-SHA256. The link opens only their own duties on that one leave, and stops
working after the hand-back date. Nothing is ever sent to the person on leave (rule R5).

The demo does not send email: the outbox shows exactly what would be sent.
"""

import hmac
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from shetu_api.auth import _sign
from shetu_api.domain.rules import taka
from shetu_api.models import AssignmentStatus, AuditEvent, Evidence, Leave, Person
from shetu_api.schemas import CoverBrief, CoverDutyOut, OutboxMessage


def _payload(leave_id: str, person_id: str, expires: int) -> str:
    return f"cover:{leave_id}.{person_id}.{expires}"


def kept_until(leave: Leave) -> dict[tuple[str, str], date]:
    """(duty, colleague) -> the last day, for duties that both people agreed come back later."""
    return {
        (i.duty_id, i.holder_id): i.phase_until - timedelta(days=1)
        for i in leave.return_items
        if leave.return_phase_approved and i.phase_until and i.holder_id
    }


def link_expiry(leave: Leave) -> int:
    """The end of the hand-back day, or of the last extended duty, as a Unix time."""
    hand_back = leave.ends_on + timedelta(days=leave.handback_days)
    last = max([hand_back, *kept_until(leave).values()])
    return int(datetime.combine(last, time.max, tzinfo=UTC).timestamp())


def issue_cover_token(leave: Leave, person_id: str) -> str:
    expires = link_expiry(leave)
    sig = _sign(_payload(leave.id, person_id, expires))
    return f"{leave.id}.{person_id}.{expires}.{sig}"


def verify_cover_token(token: str, now: float) -> tuple[str, str] | None:
    """Returns (leave_id, person_id) for a valid, unexpired link; otherwise None."""
    parts = token.split(".")
    if len(parts) != 4 or not parts[2].isdigit():
        return None
    leave_id, person_id, expires, sig = parts
    if not hmac.compare_digest(sig, _sign(_payload(leave_id, person_id, int(expires)))):
        return None
    if int(expires) < now:
        return None
    return leave_id, person_id


def held_duties(leave: Leave, person_id: str) -> list[CoverDutyOut]:
    """Approved duties this person holds on this leave, with the employee's own words."""
    out = []
    kept = kept_until(leave)
    for d in leave.duties:
        for a in d.assignments:
            if a.cover_person_id == person_id and a.status == AssignmentStatus.APPROVED:
                out.append(
                    CoverDutyOut(
                        duty_id=d.id,
                        title=d.title,
                        detail=d.detail,
                        frequency=d.frequency,
                        hours_per_week=d.hours_per_week,
                        signing_needed=d.signing_needed,
                        quote=d.quote if d.evidence == Evidence.SAID else None,
                        starts_on=a.starts_on,
                        ends_on=max(a.ends_on, kept.get((d.id, person_id), a.ends_on)),
                    )
                )
    return out


def approver_name(session: Session, leave: Leave) -> str | None:
    """Who approved the plan, from the latest approval in the audit log (the manager or HR)."""
    event = session.scalars(
        select(AuditEvent)
        .where(AuditEvent.leave_id == leave.id, AuditEvent.action == "cover.approved")
        .order_by(AuditEvent.at.desc())
        .limit(1)
    ).first()
    approver = session.get(Person, event.actor_id) if event else None
    return approver.name if approver else None


def brief(leave: Leave, person: Person, approved_by: str | None = None) -> CoverBrief:
    duties = held_duties(leave, person.id)
    return CoverBrief(
        person_name=person.name,
        person_title=person.job_title,
        organization=person.organization,
        employee_name=leave.employee.name,
        manager_name=leave.manager.name,
        approved_by_name=approved_by,
        starts_on=leave.starts_on,
        ends_on=leave.ends_on,
        hand_back_by=leave.ends_on + timedelta(days=leave.handback_days),
        status=leave.status,
        duties=duties,
        hours_per_week=sum(d.hours_per_week for d in duties),
    )


def _first(name: str) -> str:
    return name.removeprefix("Dr. ").split()[0]


def outbox(session: Session, leave: Leave) -> list[OutboxMessage]:
    """One message per cover colleague with approved duties. Plain text, written by code."""
    holders = sorted(
        {
            a.cover_person_id
            for d in leave.duties
            for a in d.assignments
            if a.cover_person_id and a.status == AssignmentStatus.APPROVED
        }
    )
    messages = []
    for pid in holders:
        person = session.get(Person, pid)
        if person is None:
            continue
        duties = held_duties(leave, pid)
        hours = sum(d.hours_per_week for d in duties)
        employee, manager = _first(leave.employee.name), leave.manager.name
        approver = approver_name(session, leave) or manager
        lines = [
            f"Dear {_first(person.name)},",
            "",
            f"{employee} will be away from {_d(leave.starts_on)} to {_d(leave.ends_on)}. "
            f"{approver} has approved the cover plan, and you will hold "
            f"{len(duties)} {'duty' if len(duties) == 1 else 'duties'} "
            f"(about {hours:g} hours a week):",
            "",
        ]
        for d in duties:
            extra = f"; signs up to {taka(d.signing_needed)}" if d.signing_needed else ""
            lines.append(f"- {d.title}: {d.frequency}, about {d.hours_per_week:g} h/wk{extra}")
        lines += [
            "",
            f"Every duty is temporary and ends by {_d(leave.ends_on)}; "
            f"hand anything back by {_d(leave.ends_on + timedelta(days=leave.handback_days))}.",
            "",
            "The link below shows your duties in full, in "
            f"{employee}'s own words, and answers questions from the handover. You do not need "
            "an account, and it always shows the current plan.",
            "",
            f"Please do not contact {employee} about work while they are away. "
            f"If something is missing, the link passes your question to {manager}.",
            "",
            "Shetu, on behalf of " + manager,
        ]
        messages.append(
            OutboxMessage(
                person_id=pid,
                to_name=person.name,
                to_title=person.job_title,
                subject=f"You are covering for {employee}, {_d(leave.starts_on)} to "
                f"{_d(leave.ends_on)}",
                body="\n".join(lines),
                link=f"/cover/{issue_cover_token(leave, pid)}",
            )
        )
    return messages


def _d(day: date) -> str:
    return f"{day.day} {day:%b %Y}"
