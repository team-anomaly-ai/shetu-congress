"""HTTP routes, version 1. Permissions are checked here on every call (rule R9)."""

import hmac
import re
import time
from collections.abc import Callable
from datetime import timedelta
from functools import partial
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from shetu_api import handover_graph, quota, returns, services
from shetu_api.ai import tasks
from shetu_api.ai.gateway import AIError, Gateway, get_embedder, get_gateway
from shetu_api.ai.schemas import ReturnExplanation
from shetu_api.audit_text import sentence
from shetu_api.auth import Me, SessionDep, can_view, is_cover_on, is_hr_of, issue_token, require
from shetu_api.config import get_settings
from shetu_api.cover_links import approver_name, brief, held_duties, outbox, verify_cover_token
from shetu_api.models import (
    AuditEvent,
    ChangeRequest,
    Duty,
    Leave,
    LeaveStatus,
    Person,
    ReturnItem,
    Role,
    Speaker,
)
from shetu_api.quota import check_ai_quota
from shetu_api.retrieval import search
from shetu_api.schemas import (
    ApproveIn,
    AssignmentPatch,
    AuditOut,
    AvailabilityIn,
    AwayItemOut,
    ChangeCorrectionIn,
    ChangeDecision,
    ChangeIn,
    ChangeOut,
    CoverBrief,
    CoverChangeReply,
    DutyPatch,
    FindingOut,
    HandoverQuestion,
    HandoverReply,
    InterviewLanguageIn,
    InterviewReply,
    LeaveDetail,
    LeaveEndIn,
    LeaveIn,
    LeaveSummary,
    MandatoryLeaveReport,
    OutboxMessage,
    PersonOut,
    ReturnDecision,
    ReturnNeedsIn,
    ReturnProposalIn,
    ReturnView,
    SessionIn,
    SessionOut,
    SourceOut,
)
from shetu_api.seed import reset

router = APIRouter(prefix="/api/v1")
GatewayDep = Annotated[Gateway, Depends(get_gateway)]


def _leave(session: SessionDep, leave_id: str) -> Leave:
    leave = session.get(Leave, leave_id)
    if leave is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave not found.")
    return leave


def _ai[**P, R](fn: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
    """Run a step that calls the model; a model failure becomes a 502 with a clear message, and a
    plan that someone else changed meanwhile a 409."""
    try:
        return fn(*args, **kwargs)
    except AIError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"The AI step failed: {exc}") from exc
    except services.PlanChangedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except services.UnknownChoiceError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


def _step[**P, R](fn: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
    """Run a step of the return; one that does not fit the state becomes a 409 with its reason."""
    try:
        return fn(*args, **kwargs)
    except returns.ReturnConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


def _manager(leave: Leave, me: Person) -> None:
    require(me.id == leave.manager_id, "Only this leave's manager can do that.")


def _employee(leave: Leave, me: Person) -> None:
    require(me.id == leave.employee_id, "Only the employee on leave can do that.")


def _approver(leave: Leave, me: Person) -> None:
    """R9 and R12: the leave's manager or HR approves, never the person who prepared the plan."""
    require(
        me.id == leave.manager_id or is_hr_of(me, leave),
        "Only this leave's manager or HR can approve a plan.",
    )


def _planning(leave: Leave) -> None:
    """The Role Map and the interview belong to the planning stage; later changes go through the
    plan or the change requests, which are audited and re-checked by the rules."""
    if leave.status != LeaveStatus.PLANNING:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This can only be changed before the cover plan is approved."
        )


def _plan_open(leave: Leave) -> None:
    """The cover plan can be changed until the leave closes: preparing the return does not end it."""
    if leave.status == LeaveStatus.CLOSED:
        raise HTTPException(status.HTTP_409_CONFLICT, "The cover plan is closed for changes.")


def _reporting(leave: Leave) -> None:
    if problem := services.report_problem(leave):
        raise HTTPException(status.HTTP_409_CONFLICT, problem)


def _demo_only() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found.")


# --- people and leaves ---------------------------------------------------------------------------


@router.get("/personas", response_model=list[PersonOut], tags=["People"])
def personas(session: SessionDep) -> list[Person]:
    _demo_only()  # SECURITY: the list of everyone is a demo convenience, not for a real deployment
    return list(
        session.scalars(select(Person).order_by(Person.organization, Person.role, Person.name))
    )


@router.post("/session", response_model=SessionOut, tags=["People"])
def sign_in(body: SessionIn, session: SessionDep) -> SessionOut:
    """Sign in with a username and password. Returns a signed token for `Authorization: Bearer`."""
    if not get_settings().demo_mode:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Sign-in with the demo password is switched off. Use the organization's own sign-in.",
        )
    person = session.get(Person, body.username.strip().lower())
    password_ok = hmac.compare_digest(body.password.encode(), get_settings().demo_password.encode())
    if person is None or not password_ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password.")
    return SessionOut(token=issue_token(person.id), person=PersonOut.model_validate(person))


@router.get("/leaves", response_model=list[LeaveSummary], tags=["Leaves"])
def list_leaves(session: SessionDep, me: Me) -> list[Leave]:
    leaves = session.scalars(select(Leave).order_by(Leave.starts_on)).all()
    return [lv for lv in leaves if can_view(session, lv, me)]


@router.post(
    "/leaves", response_model=LeaveDetail, status_code=status.HTTP_201_CREATED, tags=["Leaves"]
)
def create_leave(body: LeaveIn, session: SessionDep, me: Me) -> LeaveDetail:
    """A manager starts a leave for someone in their organization. No reason is asked or stored."""
    require(me.role == Role.MANAGER, "Only a manager can start a leave.")
    employee = session.get(Person, body.employee_id)
    if employee is None or employee.organization != me.organization or employee.id == me.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose someone in your team.")
    if employee.role in (Role.MANAGER, Role.HR):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose someone in your team.")
    today = services.today()
    if body.starts_on < today:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The leave cannot start in the past."
        )
    days = (body.ends_on - body.starts_on).days + 1
    if days < 7 or days > 730:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "A leave must last between 1 week and 2 years."
        )
    open_leave = session.scalar(
        select(Leave.id).where(Leave.employee_id == employee.id, Leave.status != LeaveStatus.CLOSED)
    )
    if open_leave is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"{employee.name} already has a leave that is not closed."
        )
    leave = Leave(
        employee_id=employee.id,
        manager_id=me.id,
        starts_on=body.starts_on,
        ends_on=body.ends_on,
        job_description=body.job_description.strip(),
    )
    session.add(leave)
    session.flush()
    services.audit(
        session,
        me,
        "leave_created",
        leave,
        starts_on=body.starts_on.isoformat(),
        ends_on=body.ends_on.isoformat(),
        weeks=round(days / 7),
    )
    session.commit()
    session.refresh(leave)
    return services.leave_detail(session, leave)


@router.put("/leaves/{leave_id}/end", response_model=LeaveDetail, tags=["Leaves"])
def change_leave_end(leave_id: str, body: LeaveEndIn, session: SessionDep, me: Me) -> LeaveDetail:
    """The manager moves the last day, for a leave that gets longer or shorter, also while the return
    is prepared. Added days need an approved cover plan. For an early return the last day can be
    yesterday, so that the leave can close today. No reason is asked or stored."""
    leave = _leave(session, leave_id)
    _manager(leave, me)
    services.lock_leave(session, leave)  # not while someone is approving this plan
    _plan_open(leave)
    days = (body.ends_on - leave.starts_on).days + 1
    if days < 7 or days > 730:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "A leave must last between 1 week and 2 years."
        )
    if body.ends_on < services.today_for(leave) - timedelta(days=1):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The last day cannot be earlier than yesterday."
        )
    if body.ends_on != leave.ends_on:
        services.change_end(session, leave, body.ends_on, me)
    return services.leave_detail(session, leave)


@router.post("/demo/reset", status_code=status.HTTP_204_NO_CONTENT, tags=["Demo"])
def demo_reset(session: SessionDep, me: Me) -> None:
    """HR only: delete every leave and restore the synthetic demo data."""
    _demo_only()
    require(me.role == Role.HR, "Only HR can reset the demo.")
    reset(session)
    session.commit()
    quota.reset()


@router.get("/leaves/{leave_id}", response_model=LeaveDetail, tags=["Leaves"])
def get_leave(leave_id: str, session: SessionDep, me: Me) -> LeaveDetail:
    leave = _leave(session, leave_id)
    require(can_view(session, leave, me), "You are not part of this leave.")
    return services.leave_detail(session, leave)


@router.get("/leaves/{leave_id}/audit", response_model=list[AuditOut], tags=["Leaves"])
def audit_log(leave_id: str, session: SessionDep, me: Me) -> list[AuditOut]:
    leave = _leave(session, leave_id)
    require(
        me.id == leave.manager_id or is_hr_of(me, leave),
        "Only the manager or HR can read the log.",
    )
    events = session.scalars(
        select(AuditEvent).where(AuditEvent.leave_id == leave.id).order_by(AuditEvent.at)
    )
    names = {p.id: p.name for p in session.scalars(select(Person))}
    titles = {d.id: d.title for d in leave.duties}
    return [
        AuditOut(
            actor_id=e.actor_id,
            action=e.action,
            detail=e.detail,
            at=e.at,
            summary=sentence(e.action, e.detail, names.get(e.actor_id, e.actor_id), names, titles),
        )
        for e in events
    ]


# --- mandatory annual leave (manager, HR) --------------------------------------------------------


@router.get("/compliance/mandatory-leave", response_model=MandatoryLeaveReport, tags=["Compliance"])
def mandatory_leave(session: SessionDep, me: Me, year: int | None = None) -> MandatoryLeaveReport:
    """Who has scheduled the year's mandatory leave. Counts days only; no reason is ever known."""
    require(me.role in (Role.MANAGER, Role.HR), "Only a manager or HR can see this.")
    return services.mandatory_leave_report(session, me, year or services.today().year)


# --- interview (employee) ------------------------------------------------------------------------


@router.post("/leaves/{leave_id}/interview/start", response_model=LeaveDetail, tags=["Interview"])
def interview_start(leave_id: str, session: SessionDep, me: Me, gw: GatewayDep) -> LeaveDetail:
    leave = _leave(session, leave_id)
    _employee(leave, me)
    _planning(leave)
    check_ai_quota(me.id)
    _ai(services.start_interview, session, gw, leave)
    return services.leave_detail(session, leave)


@router.post("/leaves/{leave_id}/interview/reply", response_model=LeaveDetail, tags=["Interview"])
def interview_reply(
    leave_id: str, body: InterviewReply, session: SessionDep, me: Me, gw: GatewayDep
) -> LeaveDetail:
    leave = _leave(session, leave_id)
    _employee(leave, me)
    _planning(leave)
    check_ai_quota(me.id)
    _ai(services.reply_interview, session, gw, leave, body.text)
    return services.leave_detail(session, leave)


@router.put("/leaves/{leave_id}/interview/language", response_model=LeaveDetail, tags=["Interview"])
def interview_language(
    leave_id: str, body: InterviewLanguageIn, session: SessionDep, me: Me, gw: GatewayDep
) -> LeaveDetail:
    """Choose the language Shetu asks in. An unanswered question is asked again in it."""
    leave = _leave(session, leave_id)
    _employee(leave, me)
    _planning(leave)
    if leave.turns and leave.turns[-1].speaker == Speaker.SHETU:
        check_ai_quota(me.id)
    _ai(services.set_interview_language, session, gw, leave, body.language)
    return services.leave_detail(session, leave)


@router.patch("/duties/{duty_id}", response_model=LeaveDetail, tags=["Interview"])
def patch_duty(duty_id: str, body: DutyPatch, session: SessionDep, me: Me) -> LeaveDetail:
    duty = session.get(Duty, duty_id)
    if duty is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Duty not found.")
    changes = body.model_dump(exclude_none=True)
    # The Role Map is the employee's. The manager may only set how much a duty needs signed.
    manager_only_signing = me.id == duty.leave.manager_id and set(changes) == {"signing_needed"}
    if not manager_only_signing:
        _employee(duty.leave, me)
    session.refresh(duty.leave, with_for_update=True)  # not while someone is approving this plan
    _planning(duty.leave)
    changed = [
        f
        for f, v in changes.items()
        if getattr(duty, f) != (None if f == "signing_needed" and v == 0 else v)
    ]
    for field, value in changes.items():
        setattr(duty, field, value)
    if body.signing_needed == 0:
        duty.signing_needed = None
    if body.title is not None:
        duty.quote, duty.flag = duty.quote, None
    if changed:
        _audit_duty(session, me, duty, changed, manager_only_signing)
    session.commit()
    return services.leave_detail(session, duty.leave)


# What the audit log calls each editable field of a duty.
_DUTY_FIELDS = {
    "title": "title",
    "hours_per_week": "hours a week",
    "confirmed": "confirmation",
    "signing_needed": "signing amount",
}


def _audit_duty(
    session: Session, me: Person, duty: Duty, changed: list[str], signing_only: bool
) -> None:
    """A change to a duty changes what can be approved, so every one leaves a trace."""
    action = "duty.edited"
    if signing_only:
        action = "duty.signing_set"
    elif changed == ["confirmed"] and duty.confirmed:
        action = "duty.confirmed"
    services.audit(
        session,
        me,
        action,
        duty.leave,
        duty_id=duty.id,
        duty_title=duty.title,
        fields=[_DUTY_FIELDS[f] for f in changed],
        signing_needed=duty.signing_needed,
    )


@router.delete("/duties/{duty_id}", response_model=LeaveDetail, tags=["Interview"])
def delete_duty(duty_id: str, session: SessionDep, me: Me) -> LeaveDetail:
    duty = session.get(Duty, duty_id)
    if duty is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Duty not found.")
    leave = duty.leave
    _employee(leave, me)
    session.refresh(leave, with_for_update=True)  # not while someone is approving this plan
    _planning(leave)
    services.audit(session, me, "duty.removed", leave, duty_id=duty.id, duty_title=duty.title)
    session.delete(duty)
    session.commit()
    return services.leave_detail(session, leave)


# --- cover plan (manager) ------------------------------------------------------------------------


@router.post("/leaves/{leave_id}/cover/propose", response_model=LeaveDetail, tags=["Cover plan"])
def cover_propose(leave_id: str, session: SessionDep, me: Me, gw: GatewayDep) -> LeaveDetail:
    leave = _leave(session, leave_id)
    _manager(leave, me)
    _planning(leave)  # proposing replaces every assignment, so never on an approved plan
    check_ai_quota(me.id)
    _ai(services.propose_cover, session, gw, leave, me)
    return services.leave_detail(session, leave)


@router.put(
    "/leaves/{leave_id}/availability/{person_id}", response_model=LeaveDetail, tags=["Cover plan"]
)
def put_availability(
    leave_id: str, person_id: str, body: AvailabilityIn, session: SessionDep, me: Me
) -> LeaveDetail:
    leave = _leave(session, leave_id)
    _manager(leave, me)
    if leave.status == LeaveStatus.CLOSED:
        raise HTTPException(status.HTTP_409_CONFLICT, "This leave is closed.")
    require(person_id != leave.employee_id, "The person on leave has no spare hours to give.")
    if person_id not in {p.id for p in services.team(session, leave)}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose someone from this team.")
    services.set_availability(session, leave, person_id, body.hours_per_week, me)
    return services.leave_detail(session, leave)


@router.patch("/assignments/{assignment_id}", response_model=LeaveDetail, tags=["Cover plan"])
def patch_assignment(
    assignment_id: str, body: AssignmentPatch, session: SessionDep, me: Me
) -> LeaveDetail:
    from shetu_api.models import Assignment, AssignmentStatus

    a = session.get(Assignment, assignment_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Assignment not found.")
    leave = a.duty.leave
    _manager(leave, me)
    services.lock_leave(session, leave)  # not while someone is approving this plan
    _plan_open(leave)
    a = session.get(Assignment, assignment_id)
    if a is None:  # a new proposal replaced the plan in the meantime
        raise HTTPException(status.HTTP_409_CONFLICT, "The plan changed. Read it again.")
    if body.cover_person_id is not None and body.cover_person_id not in {
        p.id for p in services.team(session, leave)
    }:
        # SECURITY: cover comes from this team only, never from another organization or the
        # person on leave.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose someone from this team.")
    a.cover_person_id, a.status = body.cover_person_id, AssignmentStatus.PROPOSED
    a.rationale = "Changed by the manager."
    services.audit(
        session, me, "assignment.changed", leave, duty_id=a.duty_id, to=body.cover_person_id
    )
    session.commit()
    return services.leave_detail(session, leave)


@router.post(
    "/leaves/{leave_id}/cover/approve",
    response_model=LeaveDetail,
    responses={409: {"model": list[FindingOut]}},
    tags=["Cover plan"],
)
def cover_approve(leave_id: str, body: ApproveIn, session: SessionDep, me: Me) -> LeaveDetail:
    leave = _leave(session, leave_id)
    _approver(leave, me)
    _plan_open(leave)
    try:
        failing = services.approve_plan(session, leave, me, body.plan_version)
    except services.PlanChangedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    if failing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            [f.model_dump() for f in services.findings_out(failing)] or "Nothing to approve yet.",
        )
    return services.leave_detail(session, leave)


# --- changes during leave ------------------------------------------------------------------------


@router.get("/leaves/{leave_id}/changes", response_model=list[ChangeOut], tags=["Changes"])
def list_changes(leave_id: str, session: SessionDep, me: Me) -> list[ChangeOut]:
    leave = _leave(session, leave_id)
    require(can_view(session, leave, me), "You are not part of this leave.")
    newest = sorted(leave.changes, key=lambda c: c.created_at, reverse=True)
    return [services.change_out(session, c) for c in newest]


@router.post("/leaves/{leave_id}/changes", response_model=ChangeOut, tags=["Changes"])
def post_change(
    leave_id: str, body: ChangeIn, session: SessionDep, me: Me, gw: GatewayDep
) -> ChangeOut:
    leave = _leave(session, leave_id)
    require(
        me.id == leave.manager_id or is_cover_on(session, leave, me),
        "Only the manager or a covering colleague can report a change.",
    )
    _reporting(leave)
    check_ai_quota(me.id)
    change: ChangeRequest = _ai(
        services.report_change, session, gw, leave, body.text, me, duty_id=body.duty_id
    )
    return services.change_out(session, change)


@router.patch("/changes/{change_id}", response_model=LeaveDetail, tags=["Changes"])
def change_correction(
    change_id: str, body: ChangeCorrectionIn, session: SessionDep, me: Me
) -> LeaveDetail:
    """The manager corrects what a waiting report is about, before deciding it."""
    change = session.get(ChangeRequest, change_id)
    if change is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Change not found.")
    _manager(change.leave, me)
    _ai(services.correct_change, session, change, body, me)
    return services.leave_detail(session, change.leave)


@router.get("/leaves/{leave_id}/away", response_model=list[AwayItemOut], tags=["Return"])
def away(leave_id: str, session: SessionDep, me: Me) -> list[AwayItemOut]:
    """What changed while the employee was away, once they are due back."""
    leave = _leave(session, leave_id)
    require(
        me.id in (leave.employee_id, leave.manager_id) or is_hr_of(me, leave),
        "Only the employee, their manager or HR can see this.",
    )
    if leave.status not in (LeaveStatus.RETURNING, LeaveStatus.CLOSED):
        return []
    return services.while_away(session, leave)


@router.post("/changes/{change_id}/decision", response_model=LeaveDetail, tags=["Changes"])
def change_decision(
    change_id: str, body: ChangeDecision, session: SessionDep, me: Me
) -> LeaveDetail:
    change = session.get(ChangeRequest, change_id)
    if change is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Change not found.")
    _manager(change.leave, me)
    if problem := services.change_problem(session, change, body.approve, body.revision):
        raise HTTPException(status.HTTP_409_CONFLICT, problem)
    try:
        services.decide_change(session, change, body.approve, me)
    except services.PlanChangedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return services.leave_detail(session, change.leave)


# --- return --------------------------------------------------------------------------------------


@router.post("/leaves/{leave_id}/demo/fast-forward", response_model=ReturnView, tags=["Return"])
def demo_fast_forward(leave_id: str, session: SessionDep, me: Me) -> ReturnView:
    """Demo only: put this one leave on its return day. If the return is not open yet, this opens it
    and plays scripted proposals through the real steps."""
    _demo_only()
    leave = _leave(session, leave_id)
    _manager(leave, me)
    _step(returns.demo_jump, session, leave, me)
    session.refresh(leave)
    return returns.return_view(leave)


@router.post("/leaves/{leave_id}/return/open", response_model=ReturnView, tags=["Return"])
def open_return(leave_id: str, session: SessionDep, me: Me) -> ReturnView:
    """The manager opens the return check during the last days of the leave. It compares the job
    with what was recorded while the employee was away."""
    leave = _leave(session, leave_id)
    _manager(leave, me)
    _step(returns.open_return, session, leave, me, services.today())
    return returns.return_view(leave)


@router.get("/leaves/{leave_id}/return", response_model=ReturnView, tags=["Return"])
def get_return(leave_id: str, session: SessionDep, me: Me) -> ReturnView:
    leave = _leave(session, leave_id)
    require(can_view(session, leave, me), "You are not part of this leave.")
    return returns.return_view(leave)


@router.post("/leaves/{leave_id}/return/explain", response_model=ReturnExplanation, tags=["Return"])
def explain_return(leave_id: str, session: SessionDep, me: Me, gw: GatewayDep) -> ReturnExplanation:
    leave = _leave(session, leave_id)
    _employee(leave, me)
    if not leave.return_items:  # with nothing to compare, a model says nothing changed
        raise HTTPException(status.HTTP_409_CONFLICT, "There is no return check to explain yet.")
    people = services.names(session, leave)
    check_ai_quota(me.id)
    result: ReturnExplanation = _ai(
        tasks.explain_return,
        gw,
        employee_name=leave.employee.name,
        comparison=returns.comparison(leave, people),
    )
    return result


@router.post("/return-items/{item_id}/decision", response_model=ReturnView, tags=["Return"])
def return_decision(item_id: str, body: ReturnDecision, session: SessionDep, me: Me) -> ReturnView:
    item = session.get(ReturnItem, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Return item not found.")
    _employee(item.leave, me)
    _step(returns.decide_return, session, item, body.decision, body.note, body.revision, me)
    session.refresh(item.leave)
    return returns.return_view(item.leave)


@router.post("/return-items/{item_id}/proposal", response_model=ReturnView, tags=["Return"])
def return_proposal(
    item_id: str, body: ReturnProposalIn, session: SessionDep, me: Me
) -> ReturnView:
    """The manager proposes what happens to one duty; the employee then answers."""
    item = session.get(ReturnItem, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Return item not found.")
    _manager(item.leave, me)
    _step(returns.propose_return, session, item, body, me)
    session.refresh(item.leave)
    return returns.return_view(item.leave)


def _returning(session: SessionDep, leave_id: str) -> Leave:
    leave = _leave(session, leave_id)
    if leave.status != LeaveStatus.RETURNING:
        raise HTTPException(status.HTTP_409_CONFLICT, "This leave is not at the return stage.")
    return leave


@router.put("/leaves/{leave_id}/return/needs", response_model=ReturnView, tags=["Return"])
def put_return_needs(leave_id: str, body: ReturnNeedsIn, session: SessionDep, me: Me) -> ReturnView:
    """The employee says what they can take on at first (hours, how many weeks, travel)."""
    leave = _returning(session, leave_id)
    _employee(leave, me)
    _step(returns.set_return_needs, session, leave, body, me)
    session.refresh(leave)
    return returns.return_view(leave)


@router.post("/leaves/{leave_id}/return/phase", response_model=ReturnView, tags=["Return"])
def accept_phasing(leave_id: str, session: SessionDep, me: Me) -> ReturnView:
    """The employee accepts the suggested phased return; the manager approves it next."""
    leave = _returning(session, leave_id)
    _employee(leave, me)
    _step(returns.apply_phasing, session, leave, me)
    session.refresh(leave)
    return returns.return_view(leave)


@router.post("/leaves/{leave_id}/return/phase/approve", response_model=ReturnView, tags=["Return"])
def approve_phasing(leave_id: str, session: SessionDep, me: Me) -> ReturnView:
    """The manager approves the phased return (R9). It must fit the employee (R11) and the
    colleagues who keep a duty longer (R4, R5, R7, R10)."""
    leave = _returning(session, leave_id)
    _manager(leave, me)
    if problem := _step(returns.approve_phasing, session, leave, me):
        raise HTTPException(
            status.HTTP_409_CONFLICT, services.findings_out([problem])[0].model_dump()
        )
    session.refresh(leave)
    return returns.return_view(leave)


@router.post(
    "/leaves/{leave_id}/close",
    response_model=LeaveDetail,
    responses={409: {"model": FindingOut}},
    tags=["Return"],
)
def close(leave_id: str, session: SessionDep, me: Me) -> LeaveDetail:
    leave = _leave(session, leave_id)
    _manager(leave, me)
    finding = returns.close_leave(session, leave, me)
    if not finding.ok:
        raise HTTPException(
            status.HTTP_409_CONFLICT, services.findings_out([finding])[0].model_dump()
        )
    return services.leave_detail(session, leave)


REFUSAL = (
    "This is not in the handover. Your question has been passed to the manager; "
    "the person on leave will not be contacted."
)
COVER_REFUSAL = (
    "This is not in the handover for your duties. Your question has been passed to the manager; "
    "the person on leave will not be contacted."
)


@router.post("/leaves/{leave_id}/ask", response_model=HandoverReply, tags=["During leave"])
def ask_handover(
    leave_id: str, body: HandoverQuestion, session: SessionDep, me: Me, gw: GatewayDep
) -> HandoverReply:
    """Ask the handover: retrieval over this leave's own sources, then an answer that cites them.

    Retrieval is plain code (keyword search plus, when configured, embeddings). The model only
    writes the answer, and only from the retrieved passages; an answer without a valid citation
    is refused. A refused question goes to the
    manager through the audit log, never to the person on leave (rule R5).
    """
    leave = _leave(session, leave_id)
    require(can_view(session, leave, me), "You are not part of this leave.")
    return _answer(session, gw, leave, me, body.question, linked=True)


def _describe_passages(gw: Gateway, passages: list[tuple[str, str]]) -> list[str]:
    return tasks.contextualize(gw, passages=passages)


def _answer(
    session: Session,
    gw: Gateway,
    leave: Leave,
    me: Person,
    question: str,
    linked: bool = False,
    holder: str | None = None,
) -> HandoverReply:
    describe = None
    if get_settings().contextual_retrieval:
        describe = partial(_describe_passages, gw)
    found = search(leave, question, embedder=get_embedder(), contextualize=describe, holder=holder)
    if linked:  # who holds which duty, from the leave's own records (signed-in viewers only)
        names = {p.id: p.name for p in session.scalars(select(Person))}
        found = handover_graph.expand(handover_graph.build(leave, names), question, found)
    answer = None
    if found:
        check_ai_quota(me.id)
        answer = _ai(
            tasks.answer_handover,
            gw,
            question=question,
            passages=[(p.ref, p.label, p.text) for p in found],
        )
    by_ref = {p.ref: p for p in found}
    # Models write citations as "P1", "[P1]" or "p1"; keep only references that were retrieved.
    refs = [m.upper() for c in (answer.cited if answer else []) for m in re.findall(r"[Pp]\d+", c)]
    cited = [by_ref[r] for r in dict.fromkeys(refs) if r in by_ref]
    reason = (
        "nothing relevant in the handover"
        if not found
        else "the model found no answer in the passages"
        if not answer
        or not answer.answerable
        or len(answer.answer.strip()) < 12
        or answer.answer.strip().lower() in {"true", "false", "yes", "no", "none", "null"}
        else "the answer cited no retrieved passage"
        if not cited
        else None
    )
    if reason:
        services.audit(
            session,
            me,
            "handover_question_escalated",
            leave,
            question=question,
            reason=reason,
            retrieved=[p.label for p in found],
            model_reply=answer.model_dump() if answer else None,
        )
        session.commit()
        refusal = COVER_REFUSAL if holder else REFUSAL
        return HandoverReply(answered=False, answer=refusal, sources=[])
    assert answer is not None  # reason is None only when an answer exists
    services.audit(
        session,
        me,
        "handover_question_answered",
        leave,
        question=question,
        cited=[p.ref for p in cited],
    )
    session.commit()
    return HandoverReply(
        answered=True,
        answer=answer.answer.strip(),
        sources=[SourceOut(ref=p.ref, kind=p.kind, label=p.label, text=p.text) for p in cited],
    )


# --- cover colleagues: signed links, no account ----------------------------------------------------


def _cover(session: SessionDep, token: str) -> tuple[Leave, Person]:
    found = verify_cover_token(token, time.time())
    leave = session.get(Leave, found[0]) if found else None
    person = session.get(Person, found[1]) if found else None
    if leave is None or person is None or not held_duties(leave, person.id):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "This link is no longer active. The cover may have ended or changed.",
        )
    return leave, person


@router.get("/leaves/{leave_id}/outbox", response_model=list[OutboxMessage], tags=["Cover plan"])
def leave_outbox(leave_id: str, session: SessionDep, me: Me) -> list[OutboxMessage]:
    """The messages Shetu would email each cover colleague once the plan is approved."""
    leave = _leave(session, leave_id)
    require(
        me.id == leave.manager_id or is_hr_of(me, leave), "Only the manager or HR can see this."
    )
    return outbox(session, leave)


@router.get("/cover/{token}", response_model=CoverBrief, tags=["Cover link"])
def cover_brief(token: str, session: SessionDep) -> CoverBrief:
    """A cover colleague's own duties, through a signed link. No account needed."""
    leave, person = _cover(session, token)
    return brief(leave, person, approver_name(session, leave))


@router.post("/cover/{token}/changes", response_model=CoverChangeReply, tags=["Cover link"])
def cover_change(
    token: str, body: ChangeIn, session: SessionDep, gw: GatewayDep
) -> CoverChangeReply:
    """Report a change from a cover link. It waits for the manager like any other change."""
    leave, person = _cover(session, token)
    _reporting(leave)
    check_ai_quota(person.id)
    change: ChangeRequest = _ai(
        services.report_change,
        session,
        gw,
        leave,
        body.text,
        person,
        own_only=True,
        duty_id=body.duty_id,
    )
    return CoverChangeReply(
        summary=change.parsed["summary"],
        decided_by=leave.manager.name,
        duty_title=change.parsed.get("duty_title"),
        read=not change.parsed.get("unread"),
    )


@router.post("/cover/{token}/ask", response_model=HandoverReply, tags=["Cover link"])
def cover_ask(
    token: str, body: HandoverQuestion, session: SessionDep, gw: GatewayDep
) -> HandoverReply:
    """Ask the handover from a cover link. It searches only what the handover says about the duties
    that link holds. Refused questions go to the manager, never to the employee."""
    # SECURITY: holder stops a link, which needs no account, from reading about a colleague's duties.
    leave, person = _cover(session, token)
    return _answer(session, gw, leave, person, body.question, holder=person.id)
