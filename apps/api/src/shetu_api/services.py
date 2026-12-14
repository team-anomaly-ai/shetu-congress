"""Use cases. Each function loads data, calls the AI where needed, runs the rules and saves."""

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from shetu_api.ai import tasks
from shetu_api.ai.gateway import Gateway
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
    ReturnOutcome,
    Role,
    Speaker,
    TranscriptTurn,
)
from shetu_api.schemas import (
    AwayItemOut,
    CapacityOut,
    CommitmentOut,
    FindingOut,
    FitOut,
    LeaveDetail,
    MandatoryLeaveReport,
    MandatoryLeaveRow,
    PersonOut,
    PhaseSuggestionOut,
    ReturnItemOut,
    ReturnNeedsIn,
    ReturnView,
)

MAX_QUESTIONS = 12


def today() -> date:
    return date.today()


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
                Leave.status.in_((LeaveStatus.ACTIVE, LeaveStatus.RETURNING)),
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
            Leave.status != LeaveStatus.CLOSED,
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


def plan_maker_id(session: Session, leave: Leave) -> str | None:
    """Who prepared the cover plan: the last person to propose it or change an assignment (R12)."""
    return session.scalar(
        select(AuditEvent.actor_id)
        .where(
            AuditEvent.leave_id == leave.id,
            AuditEvent.action.in_(("cover.proposed", "assignment.changed")),
        )
        .order_by(AuditEvent.at.desc())
        .limit(1)
    )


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
    maker_id = plan_maker_id(session, leave)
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


def ask_next(session: Session, gw: Gateway, leave: Leave) -> None:
    q = tasks.next_question(
        gw,
        job_description=leave.job_description,
        turns=_turn_pairs(leave),
        duty_titles=[d.title for d in leave.duties],
        language=leave.interview_language.value,
    )
    _add_turn(session, leave, Speaker.SHETU, q.question)


def set_interview_language(
    session: Session, gw: Gateway, leave: Leave, language: InterviewLanguage
) -> None:
    """Switch the interview language. An unanswered question is asked again in the new language."""
    changed = leave.interview_language != language
    leave.interview_language = language
    session.flush()
    last = leave.turns[-1] if leave.turns else None
    if changed and last is not None and last.speaker == Speaker.SHETU:
        session.delete(last)
        session.flush()
        session.refresh(leave)
        ask_next(session, gw, leave)
    session.commit()


def start_interview(session: Session, gw: Gateway, leave: Leave) -> None:
    if not leave.turns:
        ask_next(session, gw, leave)
    session.commit()


def reply_interview(session: Session, gw: Gateway, leave: Leave, text: str) -> None:
    _add_turn(session, leave, Speaker.EMPLOYEE, text)
    refresh_duties(session, gw, leave)
    if sum(1 for t in leave.turns if t.speaker == Speaker.SHETU) < MAX_QUESTIONS:
        ask_next(session, gw, leave)
    session.commit()


def refresh_duties(session: Session, gw: Gateway, leave: Leave) -> None:
    """Re-extract duties from the whole transcript. Duties that are confirmed or already have
    cover are kept as they are."""
    extracted = tasks.extract_duties(
        gw, job_description=leave.job_description, turns=_turn_pairs(leave)
    )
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
        evidence, quote, flag = Evidence(e.evidence), e.quote, None
        if evidence == Evidence.SAID and not rules.quote_is_grounded(quote, employee_words):  # R1
            evidence, flag = Evidence.SUGGESTED, "Quote not found in the interview (R1)."
            quote = None
        source = (
            DutySource.INTERVIEW if evidence != Evidence.DOCUMENTED else DutySource.JOB_DESCRIPTION
        )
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
                source=source,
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
    session.expire_all()
    session.refresh(leave, with_for_update=True)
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


def approve_plan(session: Session, leave: Leave, actor: Person) -> list[rules.Finding]:
    session.refresh(leave, with_for_update=True)  # one approval or edit of a plan at a time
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


# --- changes during leave ------------------------------------------------------------------------


def report_change(
    session: Session,
    gw: Gateway,
    leave: Leave,
    text: str,
    actor: Person,
    own_only: bool = False,
) -> ChangeRequest:
    """own_only: the report can be about the actor's own duties and nobody else's (a cover link)."""
    refs = _refs(leave)
    people = team(session, leave)
    if own_only:
        refs = {
            r: d
            for r, d in refs.items()
            if any(
                a.cover_person_id == actor.id and a.status == AssignmentStatus.APPROVED
                for a in d.assignments
            )
        }
        people = [actor]
    parsed = tasks.parse_change(
        gw,
        text=f"(written by {actor.name}) {text}",  # so "ami" or "I" has a name
        today=today(),
        duties=[{"ref": r, "title": d.title} for r, d in refs.items()],
        people=[{"id": p.id, "name": p.name} for p in people],
    )
    data = parsed.model_dump(mode="json")
    duty = refs.get(parsed.duty_ref or "")
    if own_only:
        # SECURITY: whatever the model read into the sentence, approving this can only take work
        # from the person who sent it.
        data["person_id"] = actor.id
        if duty is None and len(refs) == 1 and parsed.kind == "cover_unavailable":
            duty = next(iter(refs.values()))
    data["duty_id"] = duty.id if duty else None
    data["duty_title"] = duty.title if duty else None
    change = ChangeRequest(leave_id=leave.id, raw_text=text, parsed=data, created_by_id=actor.id)
    session.add(change)
    audit(session, actor, "change.reported", leave, kind=parsed.kind, summary=parsed.summary)
    session.commit()
    return change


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


def change_problem(session: Session, change: ChangeRequest, approve: bool) -> str | None:
    """Why this decision cannot be taken, or None. Each change is decided once, because approving
    one can take a duty off a colleague and a later "reject" would not give it back."""
    session.refresh(change.leave, with_for_update=True)
    session.refresh(change, with_for_update=True)
    if change.status != ChangeStatus.PROPOSED:
        return f"This change was already {change.status.value}. Report a new change instead."
    if approve and change.leave.status != LeaveStatus.ACTIVE:
        return "The leave is not running, so this change can only be rejected."
    return None


def decide_change(session: Session, change: ChangeRequest, approve: bool, actor: Person) -> None:
    change.status = ChangeStatus.APPROVED if approve else ChangeStatus.REJECTED
    p = change.parsed
    if approve and p.get("kind") == "cover_unavailable" and p.get("duty_id"):
        duty = session.get(Duty, p["duty_id"])
        start = date.fromisoformat(p["effective_from"]) if p.get("effective_from") else today()
        if duty:
            for a in list(duty.assignments):
                if a.cover_person_id == p.get("person_id") or p.get("person_id") is None:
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
    action = "change.approved" if approve else "change.rejected"
    audit(session, actor, action, change.leave, change_id=change.id, summary=p.get("summary"))
    session.commit()


# --- return --------------------------------------------------------------------------------------


def return_needs(leave: Leave) -> rules.ReturnNeeds | None:
    if leave.return_phase_weeks == 0:
        return None
    return rules.ReturnNeeds(leave.return_hours, leave.return_phase_weeks, leave.return_no_travel)


def returning_duties(leave: Leave) -> list[rules.ReturningDuty]:
    """Duties coming back to the employee (not those staying with a colleague for good)."""
    out = []
    for i in leave.return_items:
        if i.outcome == ReturnOutcome.STAYS_WITH_COVER:
            continue
        holder = next((a.cover_person_id for a in i.duty.assignments if a.cover_person_id), None)
        out.append(
            rules.ReturningDuty(
                i.id,
                i.duty.title,
                i.duty.hours_per_week,
                rules.needs_travel(i.duty.title, i.duty.detail),
                holder,
                i.phase_until is not None,
            )
        )
    return out


def return_guard(leave: Leave) -> rules.Finding:
    """R8 for this leave: at the return stage every planned duty needs a decision, and nothing
    stays with a colleague for good without the employee's agreement."""
    facts = [
        rules.ReturnFact(
            i.duty_id, i.duty.title, i.outcome == ReturnOutcome.STAYS_WITH_COVER, i.employee_agreed
        )
        for i in leave.return_items
    ]
    guard = rules.check_return(facts)
    if guard.ok and leave.status == LeaveStatus.RETURNING:
        return rules.check_return_complete(duty_facts(leave), facts)
    return guard


def return_view(leave: Leave) -> ReturnView:
    items = [
        ReturnItemOut(
            id=i.id,
            duty_id=i.duty_id,
            duty_title=i.duty.title,
            outcome=i.outcome,
            holder_id=i.holder_id,
            note=i.note,
            employee_agreed=i.employee_agreed,
            phase_until=i.phase_until,
        )
        for i in leave.return_items
    ]
    guard = return_guard(leave)
    needs = return_needs(leave)
    duties = returning_duties(leave)
    fit = rules.check_return_fit(needs, duties)
    suggestions = rules.suggest_phasing(needs, duties) if needs and not fit.ok else []
    phased = any(i.phase_until for i in items)
    return ReturnView(
        items=items,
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
    audit(session, actor, "return.needs_set", leave, weeks=needs.phase_weeks)
    session.commit()


def apply_phasing(session: Session, leave: Leave, actor: Person) -> int:
    """The employee accepts Shetu's suggestion: those duties stay with cover a little longer."""
    session.refresh(leave, with_for_update=True)  # not while the manager approves the old one
    needs = return_needs(leave)
    if needs is None:
        return 0
    until = leave.ends_on + timedelta(days=1 + 7 * needs.phase_weeks)
    chosen = rules.suggest_phasing(needs, returning_duties(leave))
    by_id = {i.id: i for i in leave.return_items}
    for x in chosen:
        by_id[x.item_id].phase_until, by_id[x.item_id].holder_id = until, x.holder_id
    leave.return_phase_approved = False
    audit(session, actor, "return.phasing_accepted", leave, duties=len(chosen))
    session.commit()
    return len(chosen)


def approve_phasing(session: Session, leave: Leave, actor: Person) -> rules.Finding | None:
    """The manager accepts the lighter start. It needs to fit the employee (R11) and the colleagues
    who keep a duty longer: they are there on all those days (R5), they have the hours next to
    everything else they cover (R4) by a recent answer (R7), and they may sign for it (R10).
    Returns what is in the way."""
    session.refresh(leave, with_for_update=True)
    fit = rules.check_return_fit(return_needs(leave), returning_duties(leave))
    if not fit.ok:
        return fit
    day = timedelta(days=1)
    first = leave.ends_on + day
    kept = [
        rules.AssignmentFact(i.duty_id, i.holder_id, first, i.phase_until - day)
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


def decide_return(session: Session, item: ReturnItem, decision: str, actor: Person) -> None:
    if decision == "agree":
        item.employee_agreed = True
    else:
        item.outcome, item.holder_id, item.employee_agreed = ReturnOutcome.RETURNS, None, True
        item.note = "Returns to the employee, as the handover agreed."
    audit(session, actor, f"return.{decision}", item.leave, duty_id=item.duty_id)
    session.commit()


def close_leave(session: Session, leave: Leave, actor: Person) -> rules.Finding:
    session.refresh(leave, with_for_update=True)
    if leave.status != LeaveStatus.RETURNING:
        return rules.Finding(
            rules.Rule.R8_RETURN_GUARD, False, "A leave closes only from its return check."
        )
    finding = return_guard(leave)
    if finding.ok:
        fit = rules.check_return_fit(return_needs(leave), returning_duties(leave))
        if not fit.ok:
            return fit
        if any(i.phase_until for i in leave.return_items) and not leave.return_phase_approved:
            return rules.Finding(
                rules.Rule.R11_RETURN_FIT, False, "The manager has not approved the phased return."
            )
    if finding.ok:
        leave.status = LeaveStatus.CLOSED
        audit(session, actor, "leave.closed", leave)
        session.commit()
    return finding
