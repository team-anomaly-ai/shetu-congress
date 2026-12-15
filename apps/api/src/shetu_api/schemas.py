"""Request and response models for the HTTP API."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from shetu_api.ai.schemas import ReturnExplanation
from shetu_api.domain.rules import MAX_PHASE_WEEKS
from shetu_api.models import (
    AssignmentStatus,
    ChangeStatus,
    DutySource,
    Evidence,
    InterviewLanguage,
    LeaveStatus,
    ReturnOutcome,
    Role,
    Speaker,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PersonOut(ORM):
    id: str
    name: str
    job_title: str
    team: str
    organization: str
    role: Role
    skills: list[str]
    signing_limit: int


class DutyOut(ORM):
    id: str
    title: str
    detail: str
    frequency: str
    hours_per_week: float
    evidence: Evidence
    quote: str | None
    source: DutySource
    confirmed: bool
    flag: str | None
    signing_needed: int | None


class AssignmentOut(ORM):
    id: str
    duty_id: str
    cover_person_id: str | None
    starts_on: date
    ends_on: date
    status: AssignmentStatus
    rationale: str


class AvailabilityOut(ORM):
    person_id: str
    hours_per_week: float
    answered_on: date


class CommitmentOut(BaseModel):
    """Cover a colleague already holds on another leave."""

    employee_name: str
    hours_per_week: float
    starts_on: date
    ends_on: date


class CapacityOut(BaseModel):
    """One colleague's hours during this leave. Facts about time, never a rating."""

    person_id: str
    total: float | None = Field(
        description="All the weekly hours they can spare, for every leave together. Null: not asked."
    )
    answered_on: date | None
    ask_again: bool = Field(description="No answer yet, or it is too old to approve a plan on.")
    here: float = Field(description="Hours in this plan, on their busiest day.")
    elsewhere: float = Field(description="Hours already held on other leaves, on that same day.")
    remaining: float | None = Field(description="total - here - elsewhere; below zero is too much.")
    commitments: list[CommitmentOut]


class TurnOut(ORM):
    speaker: Speaker
    text: str


class FindingOut(BaseModel):
    rule: str
    ok: bool
    message: str
    refs: list[str]


class LeaveSummary(ORM):
    id: str
    employee: PersonOut
    manager: PersonOut
    starts_on: date
    ends_on: date
    handback_days: int
    status: LeaveStatus
    demo_today: date | None = Field(
        default=None, description="Demo only: the simulated day this one leave is on."
    )


class FitOut(BaseModel):
    """Evidence behind one cover choice. Facts only: no score, no ranking."""

    duty_id: str
    person_id: str
    skills_matched: list[str]
    hours_this_leave: float
    hours_elsewhere: float
    spare_hours: float | None
    signing_needed: int | None
    signing_limit: int
    covered_before: list[str]


class LeaveDetail(LeaveSummary):
    job_description: str
    interview_language: InterviewLanguage
    duties: list[DutyOut]
    assignments: list[AssignmentOut]
    availability: list[AvailabilityOut]
    turns: list[TurnOut]
    team: list[PersonOut]
    findings: list[FindingOut]
    can_approve: bool
    interview_done: bool
    fit: list[FitOut]
    capacity: list[CapacityOut]
    plan_maker: PersonOut | None = None
    plan_version: str = Field(description="Changes with the plan. Send it back to approve.")
    ended: bool = Field(description="The last day has passed: the employee is due back.")


class ApproveIn(BaseModel):
    """Approval is for the plan the approver read, not for whatever it has become since."""

    plan_version: str


class ChangeOut(ORM):
    id: str
    raw_text: str
    parsed: dict[str, Any]
    status: ChangeStatus
    created_by_id: str
    created_at: datetime
    # plan: approving takes work off a colleague. return: it goes into the return check.
    # record: it is noted and nothing else changes.
    effect: Literal["plan", "return", "record"] = "record"
    # Why it cannot be approved as it reads now. None when it can, or when it is decided.
    blocker: str | None = None


class AwayItemOut(BaseModel):
    """One thing that happened during the leave."""

    at: datetime
    kind: Literal["change", "question"]
    text: str
    by: str | None
    status: ChangeStatus | None


class ReturnItemOut(BaseModel):
    id: str
    duty_id: str
    duty_title: str
    hours_per_week: float
    covered_by: list[str] = Field(description="Who held it during the leave, in order.")
    outcome: ReturnOutcome
    holder_id: str | None
    note: str
    employee_agreed: bool | None = Field(description="Null: not answered. False: disputed.")
    employee_note: str
    phase_until: date | None
    revision: int = Field(description="Send it back with a proposal or an answer.")


class ReturnNeedsIn(BaseModel):
    """What the employee can take on at first. Optional, and never asks why."""

    hours_per_week: float | None = Field(default=None, ge=0, le=60)
    phase_weeks: int = Field(default=0, ge=0, le=MAX_PHASE_WEEKS)
    no_travel: bool = False


class PhaseSuggestionOut(BaseModel):
    item_id: str
    duty_title: str
    holder_id: str
    reason: str


class ReturnView(BaseModel):
    items: list[ReturnItemOut]
    opens_on: date
    open_problem: str | None = Field(description="Why the return check cannot open today.")
    finding: FindingOut
    can_close: bool
    close_problem: str | None = Field(description="Why the leave cannot close now.")
    cover_open: list[str] = Field(
        description="Duties with days of the leave that have no approved cover."
    )
    needs: ReturnNeedsIn | None
    first_weeks_hours: float
    fit: FindingOut
    suggestions: list[PhaseSuggestionOut]
    phase_approved: bool


class AuditOut(ORM):
    actor_id: str
    action: str
    detail: dict[str, Any]
    at: datetime
    summary: str = Field(description="What happened, as one sentence written by code.")


# --- requests ------------------------------------------------------------------------------------


class InterviewReply(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class DutyPatch(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    hours_per_week: float | None = Field(default=None, ge=0, le=40)
    confirmed: bool | None = None
    signing_needed: int | None = Field(
        default=None, ge=0, le=1_000_000_000, description="Tk; 0 clears it."
    )


class AvailabilityIn(BaseModel):
    hours_per_week: float = Field(ge=0, le=40)


class AssignmentPatch(BaseModel):
    cover_person_id: str | None


class InterviewLanguageIn(BaseModel):
    """The language Shetu asks in. "auto" matches whatever the employee writes."""

    language: InterviewLanguage


class ChangeIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)
    # The responsibility the reporter picked, if they picked one.
    duty_id: str | None = None


class ChangeCorrectionIn(BaseModel):
    """What the manager says a reported change is about. revision: the reading being corrected."""

    kind: Literal["cover_unavailable", "duty_changed", "new_duty", "date_change", "other"]
    duty_id: str | None = None
    person_id: str | None = None
    effective_from: date | None = None
    summary: str = Field(min_length=3, max_length=500)
    revision: int


class CoverChangeReply(BaseModel):
    summary: str
    decided_by: str
    # The responsibility it was linked to; None means the manager will choose it.
    duty_title: str | None = None
    # False when the model could not read it; it is then recorded as written.
    read: bool = True


class ChangeDecision(BaseModel):
    approve: bool
    # The reading that was approved. A report the manager has corrected needs its number.
    revision: int | None = None


class ReturnDecision(BaseModel):
    """agree: to the proposal. return: the duty comes back as it was. dispute: say what is wrong."""

    decision: Literal["agree", "return", "dispute"]
    note: str = Field(default="", max_length=1000)
    revision: int


class ReturnProposalIn(BaseModel):
    """What the manager proposes for one duty. Anything but "returns" needs the employee's answer."""

    outcome: Literal["returns", "changed", "stays_with_cover", "extended"]
    holder_id: str | None = Field(
        default=None, description="Who keeps it. Default: whoever covered it last."
    )
    until: date | None = Field(default=None, description="For extended: the day it comes back.")
    note: str = Field(default="", max_length=1000)
    revision: int


__all__ = ["ReturnExplanation"]


class SessionIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class SessionOut(BaseModel):
    token: str
    person: PersonOut


class HandoverQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class SourceOut(BaseModel):
    ref: str
    kind: str
    label: str
    text: str


class HandoverReply(BaseModel):
    answered: bool
    answer: str
    sources: list[SourceOut]


class LeaveIn(BaseModel):
    """A new leave, started by the manager. The reason for the leave is never asked for."""

    employee_id: str = Field(min_length=1, max_length=32)
    starts_on: date
    ends_on: date
    job_description: str = Field(default="", max_length=4000)


class LeaveEndIn(BaseModel):
    """A new last day of the leave. Nothing asks why it moved."""

    ends_on: date


class MandatoryLeaveRow(BaseModel):
    person: PersonOut
    status: Literal["scheduled", "short", "missing"]
    days: int
    leave_id: str | None
    starts_on: date | None
    ends_on: date | None
    plan: Literal["none", "proposed", "approved"]


class MandatoryLeaveReport(BaseModel):
    """Who has scheduled the year's mandatory leave. Never says why anyone is away."""

    year: int
    required_days: int
    scheduled: int
    short: int
    missing: int
    rows: list[MandatoryLeaveRow]


class CoverDutyOut(BaseModel):
    duty_id: str
    title: str
    detail: str
    frequency: str
    hours_per_week: float
    signing_needed: int | None
    quote: str | None
    starts_on: date
    ends_on: date


class CoverBrief(BaseModel):
    """What a cover colleague sees through their signed link. No account needed."""

    person_name: str
    person_title: str
    organization: str
    employee_name: str
    manager_name: str
    # Who actually approved the plan: the manager or HR, from the audit log. None if not recorded.
    approved_by_name: str | None = None
    starts_on: date
    ends_on: date
    hand_back_by: date
    status: LeaveStatus
    duties: list[CoverDutyOut]
    hours_per_week: float


class OutboxMessage(BaseModel):
    """A message Shetu would email. The demo shows it instead of sending it."""

    person_id: str
    to_name: str
    to_title: str
    subject: str
    body: str
    link: str
