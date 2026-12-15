"""Use cases. Each function loads data, calls the AI where needed, runs the rules and saves."""

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Literal

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session

from shetu_api import changes
from shetu_api.ai import tasks
from shetu_api.ai.gateway import AIError, Gateway
from shetu_api.ai.schemas import ParsedChange
from shetu_api.config import get_settings
from shetu_api.domain import compliance, rules
from shetu_api.models import (
    Assignment,
    AssignmentStatus,
    AuditEvent,
    Availability,
    ChangeRequest,
    ChangeStatus,
    Duty,
    DutySource,
    Evidence,
    InterviewLanguage,
    Leave,
    LeaveStatus,
    Person,
    ReturnItem,
    Role,
    Speaker,
    TranscriptTurn,
)
from shetu_api.return_items import colleague_lost, duty_changed, withdraw_restarts
from shetu_api.schemas import (
    AwayItemOut,
    CapacityOut,
    ChangeCorrectionIn,
    ChangeOut,
    CommitmentOut,
    FindingOut,
    FitOut,
    LeaveDetail,
    MandatoryLeaveReport,
    MandatoryLeaveRow,
    PersonOut,
)

MAX_QUESTIONS = 12


def today() -> date:
    return date.today()


def today_for(leave: Leave) -> date:
    """The day this leave is on. The demo can jump one leave to its return day; that day decides only
    when its own return opens and closes. Capacity, absence and the age of answers use the real
    date, so a simulated return never frees anyone."""
    if leave.demo_today is not None and get_settings().demo_mode:
        return max(today(), leave.demo_today)
    return today()


def lock_leave(session: Session, leave: Leave) -> None:
    """One step at a time on a leave. Everything read before the lock may be old, so it is read
    again: check the stage after this call, not only before it."""
    session.expire_all()
    session.refresh(leave, with_for_update=True)


def not_over() -> ColumnElement[bool]:
    """SQL: a leave that still counts. One that was closed before its last day, which the demo date
    allows, keeps its colleagues busy and its employee away until that day."""
    return or_(Leave.status != LeaveStatus.CLOSED, Leave.ends_on >= today())


def audit(
    session: Session, actor: Person, action: str, leave: Leave | None = None, **detail: Any
) -> None:
    session.add(
        AuditEvent(
            actor_id=actor.id, action=action, leave_id=leave.id if leave else None, detail=detail
        )
    )


# --- facts for the rules -------------------------------------------------------------------------


def window(leave: Leave) -> rules.LeaveWindow:
    return rules.LeaveWindow(leave.employee_id, leave.starts_on, leave.ends_on, leave.handback_days)


def duty_facts(leave: Leave) -> list[rules.DutyFact]:
    return [
        rules.DutyFact(
            d.id,
            d.title,
            d.hours_per_week,
            d.evidence.value,
            d.confirmed,
            d.quote,
            d.signing_needed,
        )
        for d in leave.duties
    ]


def assignment_facts(leave: Leave) -> list[rules.AssignmentFact]:
    return [
        rules.AssignmentFact(a.duty_id, a.cover_person_id, a.starts_on, a.ends_on)
        for d in leave.duties
        for a in d.assignments
    ]


def availability_facts(session: Session, people: Iterable[str]) -> list[rules.AvailabilityFact]:
    """Each person's newest answer, whichever leave it was asked for. Same moment: the lower one."""
    newest: dict[str, rules.AvailabilityFact] = {}
    rows = session.execute(
        select(Availability.person_id, Availability.hours_per_week, Availability.answered_on)
        .where(Availability.person_id.in_(list(people)))
        .order_by(Availability.answered_at.desc(), Availability.hours_per_week)
    )
    for person_id, hours, answered_on in rows:
        newest.setdefault(person_id, rules.AvailabilityFact(person_id, hours, answered_on))
    return list(newest.values())


@dataclass(frozen=True)
class Held:
    """A commitment, with whose leave it is for."""

    fact: rules.Commitment
    employee_name: str


def held_elsewhere(session: Session, leave: Leave) -> list[Held]:
    """Approved cover on other leaves, read fresh from the database: the assignments, and after the
    leave any approved phased return. A plan that still waits for approval is nobody's commitment."""
    out = [
        Held(rules.Commitment(pid, duty_id, hours, starts, ends), name)
        for pid, duty_id, hours, starts, ends, name in session.execute(
            select(
                Assignment.cover_person_id,
                Duty.id,
                Duty.hours_per_week,
                Assignment.starts_on,
                Assignment.ends_on,
                Person.name,
            )
            .join(Duty, Assignment.duty_id == Duty.id)
            .join(Leave, Duty.leave_id == Leave.id)
            .join(Person, Leave.employee_id == Person.id)
            .where(
                Leave.id != leave.id,
                Leave.status != LeaveStatus.PLANNING,
                not_over(),
                Assignment.status == AssignmentStatus.APPROVED,
                Assignment.cover_person_id.is_not(None),
                Assignment.ends_on >= leave.starts_on,
            )
        )
        if pid
    ]
    for pid, duty_id, hours, ended, until, name in session.execute(
        select(
            ReturnItem.holder_id,
            Duty.id,
            Duty.hours_per_week,
            Leave.ends_on,
            ReturnItem.phase_until,
            Person.name,
        )
        .join(Duty, ReturnItem.duty_id == Duty.id)
        .join(Leave, ReturnItem.leave_id == Leave.id)
        .join(Person, Leave.employee_id == Person.id)
        .where(
            Leave.id != leave.id,
            Leave.return_phase_approved,
            ReturnItem.holder_id.is_not(None),
            ReturnItem.phase_until > leave.starts_on,
        )
    ):
        if pid is None or until is None:  # the query has left these out already
            continue
        day = timedelta(days=1)
        out.append(Held(rules.Commitment(pid, duty_id, hours, ended + day, until - day), name))
    return out


def lock_people(session: Session, people: Iterable[str | None]) -> None:
    """Two plans that use the same colleague are approved one after the other, so the second sees
    the first. Always in id order, so two approvals cannot wait for each other."""
    ids = sorted({p for p in people if p})
    session.execute(
        select(Person.id).where(Person.id.in_(ids)).order_by(Person.id).with_for_update()
    ).all()


def capacity_view(session: Session, leave: Leave) -> list[CapacityOut]:
    """Every colleague's hours during this leave, so the manager can see why one is full."""
    duties, plan = duty_facts(leave), assignment_facts(leave)
    hours = {d.id: d.hours_per_week for d in rules.duties_in_plan(duties)}
    first, last = rules.plan_span(window(leave), plan)
    people = team(session, leave)
    answers = {a.person_id: a for a in availability_facts(session, (p.id for p in people))}
    held = [h for h in held_elsewhere(session, leave) if h.fact.starts_on <= last]
    out = []
    for p in people:
        answer = answers.get(p.id)
        load = rules.busiest(p.id, hours, plan, [h.fact for h in held], first, last)
        spans: dict[tuple[str, date, date], float] = {}
        for h in held:
            if h.fact.person_id == p.id:
                key = (h.employee_name, h.fact.starts_on, h.fact.ends_on)
                spans[key] = spans.get(key, 0) + h.fact.hours_per_week
        out.append(
            CapacityOut(
                person_id=p.id,
                total=answer.hours_per_week if answer else None,
                answered_on=answer.answered_on if answer else None,
                ask_again=answer is None or not rules.check_stale([answer], today()).ok,
                here=load.here,
                elsewhere=load.elsewhere,
                remaining=answer.hours_per_week - load.total if answer else None,
                commitments=[
                    CommitmentOut(employee_name=n, hours_per_week=x, starts_on=s, ends_on=e)
                    for (n, s, e), x in sorted(spans.items(), key=lambda i: i[0][1])
                ],
            )
        )
    return out


def team(session: Session, leave: Leave) -> list[Person]:
    return list(
        session.scalars(
            select(Person)
            .where(
                Person.organization == leave.employee.organization,
                Person.id != leave.employee_id,
                Person.role.in_([Role.COVER, Role.EMPLOYEE]),
            )
            .order_by(Person.name)
        )
    )


def names(session: Session, leave: Leave) -> dict[str, str]:
    return {p.id: p.name for p in team(session, leave)} | {leave.employee_id: leave.employee.name}


def others_away(
    session: Session, leave: Leave, until: date | None = None
) -> list[rules.LeaveWindow]:
    """Other open leaves in the organization that overlap this one, with its hand-back window or
    up to a later day. Dates only (rule R5)."""
    rows = session.scalars(
        select(Leave)
        .join(Person, Leave.employee_id == Person.id)
        .where(
            Leave.id != leave.id,
            Person.organization == leave.employee.organization,
            not_over(),
            Leave.starts_on <= (until or window(leave).latest_assignment_end),
            Leave.ends_on >= leave.starts_on,
        )
        .order_by(Leave.starts_on)
    )
    return [window(lv) for lv in rows]


def findings_out(found: list[rules.Finding]) -> list[FindingOut]:
    return [
        FindingOut(rule=f.rule.value, ok=f.ok, message=f.message, refs=list(f.refs)) for f in found
    ]


# Every step that puts cover in a plan for someone to approve. Moving the last day proposes cover
# for the added days. Approving a reported change is not one: it only takes cover away.
PREPARES_COVER = ("cover.proposed", "assignment.changed", "leave.end_changed")


def plan_makers(session: Session, leave: Leave) -> list[str]:
    """Who prepared what waits for approval, the latest first (R12): everyone who changed the plan
    since it was last approved. If nothing changed since then, whoever prepared that plan."""
    makers: list[str] = []
    for actor, action in session.execute(
        select(AuditEvent.actor_id, AuditEvent.action)
        .where(
            AuditEvent.leave_id == leave.id,
            AuditEvent.action.in_((*PREPARES_COVER, "cover.approved")),
        )
        .order_by(AuditEvent.at.desc())
    ):
        if action != "cover.approved":
            makers.append(actor)
        elif makers:
            break
    return list(dict.fromkeys(makers))


def plan_maker_id(session: Session, leave: Leave) -> str | None:
    return next(iter(plan_makers(session, leave)), None)


class UnknownChoiceError(Exception):
    """A duty or person that is not one of the choices."""


class PlanChangedError(Exception):
    """Someone else changed the plan in the meantime. The message says what to do."""


def plan_version(leave: Leave) -> str:
    """A short fingerprint of the plan: dates, duties and who covers them when."""
    plan = [
        [leave.starts_on, leave.ends_on, leave.handback_days],
        sorted(
            [d.id, d.title, d.detail, d.frequency, d.hours_per_week, d.signing_needed, d.confirmed]
            for d in leave.duties
        ),
        sorted(
            [a.id, a.cover_person_id, a.starts_on, a.ends_on, a.status]
            for d in leave.duties
            for a in d.assignments
        ),
    ]
    return hashlib.sha256(json.dumps(plan, default=str).encode()).hexdigest()[:16]


def plan_findings(
    session: Session, leave: Leave, approver_id: str | None = None
) -> list[rules.Finding]:
    """The plan's rule checks. Pass the approver to enforce R12 against that person."""
    makers = plan_makers(session, leave)
    maker_id = approver_id if approver_id in makers else next(iter(makers), None)
    known = names(session, leave)
    if maker_id and maker_id not in known:  # the manager or HR is not part of the cover team
        maker = session.get(Person, maker_id)
        if maker:
            known[maker_id] = maker.name
    return rules.evaluate_plan(
        window(leave),
        duty_facts(leave),
        assignment_facts(leave),
        availability_facts(session, (p.id for p in team(session, leave))),
        today(),
        known,
        {p.id: p.signing_limit for p in team(session, leave)},
        maker_id=maker_id,
        approver_id=approver_id,
        others_away=others_away(session, leave),
        commitments=[h.fact for h in held_elsewhere(session, leave)],
        pending={
            a.cover_person_id
            for d in leave.duties
            for a in d.assignments
            if a.cover_person_id and a.status == AssignmentStatus.PROPOSED
        },
    )


_STOP = {"with", "from", "every", "monthly", "weekly", "yearly", "daily", "under", "about"}


def _words(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", text.lower())
    return {w.removesuffix("s") for w in words if len(w) > 3 and w not in _STOP}


def fit_evidence(session: Session, leave: Leave) -> list[FitOut]:
    """For every assigned duty: matching skills, load, signing limit and similar past cover."""
    people = {p.id: p for p in team(session, leave)}
    capacity = {c.person_id: c for c in capacity_view(session, leave)}
    past = session.execute(
        select(Assignment.cover_person_id, Duty.title, Person.name)
        .join(Duty, Assignment.duty_id == Duty.id)
        .join(Leave, Duty.leave_id == Leave.id)
        .join(Person, Leave.employee_id == Person.id)
        .where(Leave.id != leave.id, Assignment.cover_person_id.in_(people))
    ).all()
    out = []
    for d in leave.duties:
        duty_words = _words(f"{d.title} {d.detail}")
        for a in d.assignments:
            person = people.get(a.cover_person_id or "")
            if person is None:
                continue
            out.append(
                FitOut(
                    duty_id=d.id,
                    person_id=person.id,
                    skills_matched=[s for s in person.skills if _words(s) & duty_words],
                    hours_this_leave=capacity[person.id].here,
                    hours_elsewhere=capacity[person.id].elsewhere,
                    spare_hours=capacity[person.id].total,
                    signing_needed=d.signing_needed,
                    signing_limit=person.signing_limit,
                    covered_before=sorted(
                        {
                            f"{title} (for {name.split()[0]})"
                            for pid, title, name in past
                            if pid == person.id and _words(title) & duty_words
                        }
                    ),
                )
            )
    return out


def leave_detail(session: Session, leave: Leave) -> LeaveDetail:
    session.refresh(leave)
    found = plan_findings(session, leave)
    capacity = capacity_view(session, leave)
    maker = session.get(Person, plan_maker_id(session, leave) or "")
    turns = leave.turns
    asked = sum(1 for t in turns if t.speaker == Speaker.SHETU)
    return LeaveDetail.model_validate(
        {
            **{
                k: getattr(leave, k)
                for k in (
                    "id",
                    "starts_on",
                    "ends_on",
                    "handback_days",
                    "status",
                    "demo_today",
                    "job_description",
                    "interview_language",
                )
            },
            "employee": PersonOut.model_validate(leave.employee),
            "manager": PersonOut.model_validate(leave.manager),
            "duties": leave.duties,
            "assignments": [a for d in leave.duties for a in d.assignments],
            "availability": [
                {"person_id": c.person_id, "hours_per_week": c.total, "answered_on": c.answered_on}
                for c in capacity
                if c.total is not None
            ],
            "capacity": capacity,
            "turns": turns,
            "team": [PersonOut.model_validate(p) for p in team(session, leave)],
            "findings": findings_out(found),
            "can_approve": bool(leave.duties) and all(f.ok for f in found),
            "interview_done": asked >= MAX_QUESTIONS,
            "plan_maker": PersonOut.model_validate(maker) if maker else None,
            "fit": fit_evidence(session, leave),
            "plan_version": plan_version(leave),
            "ended": today_for(leave) > leave.ends_on,
        }
    )


# --- mandatory annual leave ----------------------------------------------------------------------


def mandatory_leave_report(session: Session, me: Person, year: int) -> MandatoryLeaveReport:
    """Everyone in the manager's or HR's organization: have they one block of leave this year?"""
    required = get_settings().mandatory_leave_days
    people = session.scalars(
        select(Person)
        .where(
            Person.organization == me.organization,
            Person.role.in_((Role.EMPLOYEE, Role.COVER)),
        )
        .order_by(Person.name)
    ).all()
    leaves_by_person: dict[str, list[Leave]] = {p.id: [] for p in people}
    for leave in session.scalars(select(Leave).where(Leave.employee_id.in_(leaves_by_person))):
        leaves_by_person[leave.employee_id].append(leave)
    rows: list[MandatoryLeaveRow] = []
    for person in people:
        leaves = leaves_by_person[person.id]
        result = compliance.mandatory_leave_status(
            [compliance.Span(lv.starts_on, lv.ends_on) for lv in leaves], year, required
        )
        best = next(
            (
                lv
                for lv in leaves
                if result.best
                and (lv.starts_on, lv.ends_on) == (result.best.starts_on, result.best.ends_on)
            ),
            None,
        )
        plan: Literal["none", "proposed", "approved"] = "none"
        if best is not None:
            if best.status != LeaveStatus.PLANNING:
                plan = "approved"
            elif any(d.assignments for d in best.duties):
                plan = "proposed"
        rows.append(
            MandatoryLeaveRow(
                person=PersonOut.model_validate(person),
                status=result.status,
                days=result.days,
                leave_id=best.id if best else None,
                starts_on=best.starts_on if best else None,
                ends_on=best.ends_on if best else None,
                plan=plan,
            )
        )

    def count(status: str) -> int:
        return sum(1 for r in rows if r.status == status)

    return MandatoryLeaveReport(
        year=year,
        required_days=required,
        scheduled=count("scheduled"),
        short=count("short"),
        missing=count("missing"),
        rows=rows,
    )


# --- interview -----------------------------------------------------------------------------------


def _turn_pairs(leave: Leave) -> list[tuple[str, str]]:
    return [(t.speaker.value, t.text) for t in leave.turns]


def _add_turn(session: Session, leave: Leave, speaker: Speaker, text: str) -> None:
    session.add(TranscriptTurn(leave_id=leave.id, seq=len(leave.turns), speaker=speaker, text=text))
    session.flush()
    session.refresh(leave)


def _next_question(
    session: Session, gw: Gateway, leave: Leave, turns: list[tuple[str, str]]
) -> str:
    titles = [d.title for d in leave.duties]
    session.commit()  # the call can take many seconds: no transaction and no lock while it runs
    return tasks.next_question(
        gw,
        job_description=leave.job_description,
        turns=turns,
        duty_titles=titles,
        language=leave.interview_language.value,
    ).question


def ask_next(session: Session, gw: Gateway, leave: Leave) -> None:
    question = _next_question(session, gw, leave, _turn_pairs(leave))
    _lock_while_planning(session, leave)
    _add_turn(session, leave, Speaker.SHETU, question)


def _lock_while_planning(session: Session, leave: Leave) -> None:
    """After a model call: read the leave again, under a lock, before anything is written. The
    interview belongs to the planning stage, and the plan may have been approved meanwhile."""
    lock_leave(session, leave)
    if leave.status != LeaveStatus.PLANNING:
        raise PlanChangedError(
            "The cover plan was approved in the meantime, so the Role Map stays as it was approved."
        )


def set_interview_language(
    session: Session, gw: Gateway, leave: Leave, language: InterviewLanguage
) -> None:
    """Switch the interview language. An unanswered question is asked again in the new language."""
    changed = leave.interview_language != language
    leave.interview_language = language
    last = leave.turns[-1] if leave.turns else None
    if changed and last is not None and last.speaker == Speaker.SHETU:
        open_id = last.id
        question = _next_question(session, gw, leave, _turn_pairs(leave)[:-1])
        _lock_while_planning(session, leave)
        if leave.turns[-1].id == open_id:  # not answered while Shetu was asking again
            session.delete(leave.turns[-1])
            session.flush()
            session.refresh(leave)
            _add_turn(session, leave, Speaker.SHETU, question)
    session.commit()


def start_interview(session: Session, gw: Gateway, leave: Leave) -> None:
    """Ask the first question, or pick up after an answer that the AI step failed on."""
    if not leave.turns:
        ask_next(session, gw, leave)
    elif leave.turns[-1].speaker == Speaker.EMPLOYEE:
        _continue(session, gw, leave)
    session.commit()


def reply_interview(session: Session, gw: Gateway, leave: Leave, text: str) -> None:
    """Keep the answer first: if the AI step fails, the employee's words are not lost, and sending
    the same answer again carries on from there."""
    last = leave.turns[-1] if leave.turns else None
    if last is None or (last.speaker, last.text) != (Speaker.EMPLOYEE, text):
        _add_turn(session, leave, Speaker.EMPLOYEE, text)
        session.commit()
    _continue(session, gw, leave)
    session.commit()


def _continue(session: Session, gw: Gateway, leave: Leave) -> None:
    with gw.operation():  # reading the answer and asking the next question share one time budget
        refresh_duties(session, gw, leave)
        if sum(1 for t in leave.turns if t.speaker == Speaker.SHETU) < MAX_QUESTIONS:
            ask_next(session, gw, leave)


def refresh_duties(session: Session, gw: Gateway, leave: Leave) -> None:
    """Re-extract duties from the whole transcript. Duties that are confirmed or already have
    cover are kept as they are."""
    turns = _turn_pairs(leave)
    session.commit()  # no transaction and no lock while the model reads
    extracted = tasks.extract_duties(gw, job_description=leave.job_description, turns=turns)
    _lock_while_planning(session, leave)
    employee_words = "\n".join(t.text for t in leave.turns if t.speaker == Speaker.EMPLOYEE)
    kept = {rules.normalize(d.title) for d in leave.duties if d.confirmed or d.assignments}
    for d in list(leave.duties):
        if not d.confirmed and not d.assignments:
            session.delete(d)
    session.flush()
    position = len(kept)
    for e in extracted.duties:
        if rules.normalize(e.title) in kept:
            continue
        label, quote, flag = rules.check_evidence(  # R1
            e.evidence, e.quote, employee_words, leave.job_description
        )
        evidence = Evidence(label)
        written = label == "documented" or (label == "suggested" and e.evidence == "documented")
        session.add(
            Duty(
                leave_id=leave.id,
                position=position,
                title=e.title,
                detail=e.detail,
                frequency=e.frequency,
                hours_per_week=e.hours_per_week,
                evidence=evidence,
                quote=quote,
                source=DutySource.JOB_DESCRIPTION if written else DutySource.INTERVIEW,
                confirmed=False,
                flag=flag,
                signing_needed=e.signs_up_to_bdt or None,
            )
        )
        position += 1
    session.flush()
    session.refresh(leave)


# --- cover plan ----------------------------------------------------------------------------------


def _refs(leave: Leave) -> dict[str, Duty]:
    planned = {d.id for d in rules.duties_in_plan(duty_facts(leave))}
    return {f"D{i}": d for i, d in enumerate((d for d in leave.duties if d.id in planned), start=1)}


def propose_cover(session: Session, gw: Gateway, leave: Leave, actor: Person) -> None:
    """Ask the model for a plan, then replace the old one if it is still the plan it was asked
    about. The call can take many seconds, so nothing is locked and no transaction is open while it
    runs: the plan is read again under a lock before anything is written."""
    refs = _refs(leave)
    away = {w.employee_id for w in others_away(session, leave)}
    people = [p for p in team(session, leave) if p.id not in away]
    free = {
        c.person_id: None if c.total is None else max(0.0, c.total - c.elsewhere)
        for c in capacity_view(session, leave)
    }
    asked_about = plan_version(leave)
    employee = {"id": leave.employee_id, "name": leave.employee.name}
    session.commit()  # end the read; what was loaded stays usable
    proposal = tasks.propose_cover(
        gw,
        employee=employee,
        duties=[
            {
                "ref": r,
                "title": d.title,
                "detail": d.detail,
                "hours_per_week": d.hours_per_week,
                "needs_signing_up_to_bdt": d.signing_needed,
            }
            for r, d in refs.items()
        ],
        candidates=[
            {
                "id": p.id,
                "name": p.name,
                "job_title": p.job_title,
                "skills": p.skills,
                "spare_hours_per_week": free.get(p.id),
                "signing_limit_bdt": p.signing_limit,
            }
            for p in people
        ],
    )
    valid_people = {p.id for p in people}
    chosen = {
        pa.duty_ref: (
            pa.cover_person_id if pa.cover_person_id in valid_people else None,
            pa.rationale,
        )
        for pa in proposal.assignments
    }
    lock_leave(session, leave)
    if leave.status != LeaveStatus.PLANNING:
        raise PlanChangedError(
            "The cover plan was approved while Shetu was writing a new proposal. The approved plan "
            "stays as it is."
        )
    if plan_version(leave) != asked_about:
        raise PlanChangedError(
            "The plan changed while Shetu was writing a proposal, so the proposal was dropped. "
            "Read the plan again, then propose if you still want to."
        )
    for d in refs.values():
        for a in list(d.assignments):
            session.delete(a)
    session.flush()
    for ref, duty in refs.items():
        person_id, rationale = chosen.get(ref, (None, "No proposal for this duty."))
        session.add(
            Assignment(
                duty_id=duty.id,
                cover_person_id=person_id,
                starts_on=leave.starts_on,
                ends_on=leave.ends_on,
                rationale=rationale,
            )
        )
    audit(session, actor, "cover.proposed", leave, count=len(refs))
    session.commit()


def set_availability(
    session: Session, leave: Leave, person_id: str, hours: float, actor: Person
) -> None:
    """Record what a colleague can spare in total. It replaces their earlier answer everywhere."""
    lock_people(session, [person_id])
    session.add(
        Availability(
            leave_id=leave.id,
            person_id=person_id,
            hours_per_week=hours,
            answered_by_id=actor.id,
            answered_on=today(),
        )
    )
    audit(session, actor, "availability.answered", leave, person_id=person_id, hours=hours)
    session.commit()


def approve_plan(
    session: Session, leave: Leave, actor: Person, version: str
) -> list[rules.Finding]:
    lock_leave(session, leave)  # one approval or edit of a plan at a time
    if leave.status == LeaveStatus.CLOSED:
        raise PlanChangedError("This leave is closed, so there is no plan to approve.")
    if plan_version(leave) != version:
        raise PlanChangedError("The plan changed since you opened it. Read it again, then approve.")
    lock_people(session, (a.cover_person_id for d in leave.duties for a in d.assignments))
    if not rules.duties_in_plan(duty_facts(leave)):
        return [
            rules.Finding(
                rules.Rule.R3_COVERAGE, False, "The Role Map is empty, so there is no plan yet."
            )
        ]
    found = plan_findings(session, leave, actor.id)
    failing = [f for f in found if not f.ok]
    if failing:
        return failing
    for d in leave.duties:
        for a in d.assignments:
            a.status = AssignmentStatus.APPROVED
    if leave.status == LeaveStatus.PLANNING:
        leave.status = LeaveStatus.ACTIVE
    audit(session, actor, "cover.approved", leave, prepared_by=plan_maker_id(session, leave))
    session.commit()
    return []


def change_end(session: Session, leave: Leave, ends_on: date, actor: Person) -> None:
    """Move the last day of a leave. Cover that is approved stays approved for the days it was
    approved for. Days that are added wait for approval like any other cover, with the same
    colleague proposed, because only they know whether they can go on. Duties that were to come back
    later were agreed for the old day, so they are agreed again."""
    old, leave.ends_on = leave.ends_on, ends_on
    for duty in leave.duties:
        for a in list(duty.assignments):
            if a.starts_on > ends_on:
                session.delete(a)
            elif a.ends_on > ends_on or (
                a.ends_on == old and a.status == AssignmentStatus.PROPOSED
            ):
                a.ends_on = ends_on
            elif a.ends_on == old and ends_on > old:
                session.add(
                    Assignment(
                        duty_id=duty.id,
                        cover_person_id=a.cover_person_id,
                        starts_on=old + timedelta(days=1),
                        ends_on=ends_on,
                        rationale="The leave was extended. The same colleague is proposed.",
                    )
                )
    audit(
        session,
        actor,
        "leave.end_changed",
        leave,
        before=old.isoformat(),
        ends_on=ends_on.isoformat(),
        restarts_withdrawn=withdraw_restarts(leave),
    )
    session.commit()


# --- changes during leave ------------------------------------------------------------------------

# A report can be decided in the same stages in which it can be made, so none is left hanging. The
# return is prepared while the leave still runs, so that stage is one of them.
REPORTING = (LeaveStatus.ACTIVE, LeaveStatus.RETURNING)


def report_problem(leave: Leave) -> str | None:
    if leave.status == LeaveStatus.CLOSED:
        return "This leave is closed, so there is nothing to change."
    if leave.status not in REPORTING:
        return "Changes can be reported once the cover plan is approved."
    return None


def _holds(duty: Duty, person_id: str) -> bool:
    return any(
        a.cover_person_id == person_id and a.status == AssignmentStatus.APPROVED
        for a in duty.assignments
    )


def report_change(
    session: Session,
    gw: Gateway,
    leave: Leave,
    text: str,
    actor: Person,
    own_only: bool = False,
    duty_id: str | None = None,
) -> ChangeRequest:
    """own_only: the report can be about the actor's own duties and nobody else's (a cover link).
    duty_id: the responsibility the reporter picked, if they picked one."""
    refs = _refs(leave)
    people = team(session, leave)
    if own_only:
        refs = {r: d for r, d in refs.items() if _holds(d, actor.id)}
        people = [actor]
    # A colleague who signed in may pick only a duty they hold. The manager may pick any.
    may_pick = {d.id for d in refs.values() if actor.id == leave.manager_id or _holds(d, actor.id)}
    if duty_id is not None and duty_id not in may_pick:
        raise UnknownChoiceError("Choose one of the responsibilities in the list.")
    shown = [
        {"ref": r, "title": d.title, "detail": d.detail[:240], "held_by": _held_by(d)}
        for r, d in refs.items()
    ]
    session.commit()  # no transaction is open while the model reads
    unread = False
    try:
        parsed = tasks.parse_change(
            gw,
            text=f"(written by {actor.name}) {text}",  # so "ami" or "I" has a name
            today=today(),
            duties=shown,
            people=[{"id": p.id, "name": p.name} for p in people],
        )
    except AIError:
        # The report is what matters. It is kept as written and a person reads it.
        unread = True
        parsed = ParsedChange(kind="other", summary=text)
    data = parsed.model_dump(mode="json")
    refs = _refs(leave)  # read again: the session was committed
    if own_only:
        refs = {r: d for r, d in refs.items() if _holds(d, actor.id)}
    duty, how = changes.match_duty(
        refs,
        text,
        kind=parsed.kind,
        read_ref=parsed.duty_ref,
        chosen=next((d for d in refs.values() if d.id == duty_id), None),
        own_only=own_only,
    )
    if data["person_id"] not in {p.id for p in people}:
        data["person_id"] = None  # not someone the model was given
    if own_only:
        # SECURITY: whatever the model read into the sentence, approving this can only take work
        # from the person who sent it.
        data["person_id"] = actor.id
    matched_id = duty.id if duty else None
    lock_leave(session, leave)  # it may have closed, or the duty moved on, in the meantime
    if problem := report_problem(leave):
        raise PlanChangedError(problem)
    if own_only and not any(_holds(d, actor.id) for d in leave.duties):
        raise PlanChangedError("You no longer cover a duty on this leave.")
    # The model took seconds. The duty the report was linked to is checked again, as it is now: it
    # must still be in the plan, and a colleague must still hold it. If it moved on, the words are
    # kept and the link is dropped, so a person picks the duty again; nothing is attached to a duty
    # the reporter no longer holds, and nothing is lost.
    now = {d.id: d for d in _refs(leave).values()}
    duty = now.get(matched_id) if matched_id else None
    # A cover link, or a duty the reporter picked, is limited to duties they hold. A signed-in
    # colleague whose words the model matched may name any duty, and the manager decides.
    must_hold = own_only or how == "reporter"
    if (
        duty is not None
        and must_hold
        and not (actor.id == leave.manager_id or _holds(duty, actor.id))
    ):
        duty = None
    duty_moved = matched_id is not None and duty is None
    if duty_moved:
        how = None
    data["duty_id"] = duty.id if duty else None
    data["duty_title"] = duty.title if duty else None
    data |= {"match": how, "unread": unread, "revision": 0, "duty_moved": duty_moved}
    change = ChangeRequest(leave_id=leave.id, raw_text=text, parsed=data, created_by_id=actor.id)
    session.add(change)
    audit(
        session,
        actor,
        "change.reported",
        leave,
        kind=parsed.kind,
        summary=parsed.summary,
        duty_moved=duty_moved,
    )
    session.commit()
    return change


def _held_by(duty: Duty) -> list[str]:
    return sorted(
        {
            a.cover_person_id
            for a in duty.assignments
            if a.cover_person_id and a.status == AssignmentStatus.APPROVED
        }
    )


def _names(session: Session) -> dict[str, str]:
    return {p.id: p.name for p in session.scalars(select(Person))}


def change_out(session: Session, change: ChangeRequest) -> ChangeOut:
    """A change as the screens show it: what approving does, and why it cannot yet be approved."""
    out = ChangeOut.model_validate(change)
    out.effect = changes.effect_of(str(change.parsed.get("kind")))
    if change.status == ChangeStatus.PROPOSED:
        out.blocker = changes.blocker(change.leave, change.parsed, today(), _names(session))
    return out


def correct_change(
    session: Session, change: ChangeRequest, body: ChangeCorrectionIn, actor: Person
) -> None:
    """The manager says what a report is really about. The words reported are never edited, and
    the first reading is kept beside the correction."""
    leave = change.leave
    lock_leave(session, leave)
    if change.status != ChangeStatus.PROPOSED:
        raise PlanChangedError("This change was already decided. Report a new change instead.")
    if problem := report_problem(leave):
        raise PlanChangedError(problem)
    before = dict(change.parsed)
    if body.revision != before.get("revision", 0):
        raise PlanChangedError("This report was corrected meanwhile. Read it again.")
    duty = next((d for d in _refs(leave).values() if d.id == body.duty_id), None)
    if body.duty_id is not None and duty is None:
        raise UnknownChoiceError("Choose one of the responsibilities of this leave.")
    if body.person_id is not None and body.person_id not in {p.id for p in team(session, leave)}:
        raise UnknownChoiceError("Choose someone from this team.")
    kept = ("kind", "duty_id", "duty_title", "person_id", "effective_from", "summary")
    change.parsed = before | {
        "read": before.get("read") or {k: before.get(k) for k in kept},
        "kind": body.kind,
        "duty_id": duty.id if duty else None,
        "duty_title": duty.title if duty else None,
        "person_id": body.person_id,
        "effective_from": body.effective_from.isoformat() if body.effective_from else None,
        "summary": body.summary.strip(),
        "match": "manager" if duty else None,
        "unread": False,
        "revision": body.revision + 1,
    }
    audit(
        session,
        actor,
        "change.corrected",
        leave,
        change_id=change.id,
        kind=body.kind,
        duty_id=duty.id if duty else None,
        summary=body.summary.strip(),
    )
    session.commit()


def while_away(session: Session, leave: Leave) -> list[AwayItemOut]:
    """What the employee missed, from the records: reported changes and unanswered questions.
    Written by code, so it cannot claim anything that did not happen."""
    who = {p.id: p.name for p in session.scalars(select(Person))}
    items = [
        AwayItemOut(
            at=c.created_at,
            kind="change",
            text=str(c.parsed.get("summary") or c.raw_text),
            by=who.get(c.created_by_id),
            status=c.status,
        )
        for c in leave.changes
    ]
    asked: set[str] = set()
    events = session.scalars(
        select(AuditEvent)
        .where(AuditEvent.leave_id == leave.id, AuditEvent.action == "handover_question_escalated")
        .order_by(AuditEvent.at)
    )
    for e in events:
        question = str(e.detail.get("question", "")).strip()
        if question and question.lower() not in asked:
            asked.add(question.lower())
            items.append(AwayItemOut(at=e.at, kind="question", text=question, by=None, status=None))
    return sorted(items, key=lambda i: i.at.replace(tzinfo=None))


def change_problem(
    session: Session, change: ChangeRequest, approve: bool, revision: int | None = None
) -> str | None:
    """Why this decision cannot be taken, or None. Each change is decided once, because approving
    one can take a duty off a colleague and a later "reject" would not give it back."""
    lock_leave(session, change.leave)
    if change.status != ChangeStatus.PROPOSED:
        return f"This change was already {change.status.value}. Report a new change instead."
    if approve and change.leave.status not in REPORTING:
        return "The leave is not running, so this change can only be rejected."
    if approve:
        # An approval counts only for the reading that was on the screen, checked against the
        # plan as it is now.
        if (revision or 0) != change.parsed.get("revision", 0):
            return "This report was corrected meanwhile. Read it again."
        return changes.blocker(change.leave, change.parsed, today(), _names(session))
    return None


def decide_change(session: Session, change: ChangeRequest, approve: bool, actor: Person) -> None:
    p = dict(change.parsed)
    duty = session.get(Duty, p["duty_id"]) if p.get("duty_id") else None
    start = date.fromisoformat(p["effective_from"]) if p.get("effective_from") else today()
    person: str | None = None
    if approve and p.get("kind") == "cover_unavailable" and duty is not None:
        # The colleague is named once, here, and used for the plan, the return check and the audit
        # record. A report that did not name them is resolved only when exactly one person holds
        # the duty; the check before this call already refused anything less certain.
        person = changes.affected_person(duty, p, start)
        if person is None:
            raise PlanChangedError("Choose who can no longer hold this responsibility.")
        p["person_id"] = person
        change.parsed = p
    change.status = ChangeStatus.APPROVED if approve else ChangeStatus.REJECTED
    if person is not None and duty is not None:
        for a in list(duty.assignments):
            if a.cover_person_id == person:
                if a.starts_on >= start:
                    a.cover_person_id, a.status = None, AssignmentStatus.PROPOSED
                elif a.ends_on >= start:
                    session.add(
                        Assignment(
                            duty_id=duty.id,
                            cover_person_id=None,
                            starts_on=start,
                            ends_on=a.ends_on,
                            rationale="Needs a new owner after a reported change.",
                        )
                    )
                    a.ends_on = start - timedelta(days=1)
        colleague_lost(change.leave, duty.id, person, start)
    if approve and p.get("kind") == "duty_changed" and p.get("duty_id"):
        duty_changed(change.leave, p["duty_id"], str(p.get("summary") or change.raw_text))
    action = "change.approved" if approve else "change.rejected"
    audit(
        session,
        actor,
        action,
        change.leave,
        change_id=change.id,
        summary=p.get("summary"),
        duty_id=p.get("duty_id"),
        person_id=person,
    )
    session.commit()
