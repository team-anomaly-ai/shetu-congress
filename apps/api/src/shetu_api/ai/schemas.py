"""Typed outputs for every AI task. Replies that do not validate are rejected."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Area = Literal[
    "recurring_reports",
    "approvals",
    "external_contacts",
    "seasonal_tasks",
    "informal_help",
    "tools_and_access",
    "what_breaks_first",
    "wrap_up",
]
Frequency = Literal["daily", "weekly", "monthly", "quarterly", "yearly", "ad_hoc"]


class NextQuestion(BaseModel):
    question: str = Field(description="One question, in the interview language.")
    area: Area
    done: bool = Field(description="True when every area has been covered.")


class ExtractedDuty(BaseModel):
    title: str = Field(description="Short name of the responsibility, 3 to 8 words.")
    detail: str
    frequency: Frequency
    hours_per_week: float = Field(ge=0, le=40, description="Average hours a week, estimated.")
    # Asked for before the label and always present: the model finds the words first, then says
    # where they are from. With the label first it often left the quote out.
    quote: str | None = Field(
        description="The source's exact words: the employee's for 'said', the job description "
        "line for 'documented'. Null only for 'suggested'.",
    )
    evidence: Literal["said", "documented", "suggested"]
    signs_up_to_bdt: int | None = Field(
        default=None,
        description="Only if a source states an approval or signing amount for this duty, in "
        "taka as a whole number (2 lakh = 200000). Null otherwise; never guess.",
    )


class ExtractedDuties(BaseModel):
    duties: list[ExtractedDuty]


class ProposedAssignment(BaseModel):
    duty_ref: str = Field(description="The duty's reference, e.g. D3.")
    cover_person_id: str
    rationale: str = Field(description="One sentence: why this person fits this duty.")


class CoverProposal(BaseModel):
    assignments: list[ProposedAssignment]


class PassageContext(BaseModel):
    ref: str = Field(description="The passage's number, as given.")
    context: str = Field(description="One or two short sentences that help a search find it.")


class PassageContexts(BaseModel):
    contexts: list[PassageContext]


class ParsedChange(BaseModel):
    # The model is asked for every key, so that leaving one out is not the easy reply. Code still
    # accepts a missing one and leaves the report for a person to resolve.
    model_config = ConfigDict(
        json_schema_extra={
            "required": ["kind", "duty_ref", "person_id", "effective_from", "summary"]
        }
    )

    kind: Literal["cover_unavailable", "duty_changed", "new_duty", "date_change", "other"]
    duty_ref: str | None = None
    person_id: str | None = None
    effective_from: date | None = None
    summary: str = Field(description="One plain sentence describing the change.")


class ReturnExplanation(BaseModel):
    summary_en: str
    summary_bn: str


class HandoverAnswer(BaseModel):
    # Every field is required: with defaults, some models omit the answer and the citations.
    answerable: bool = Field(description="true if the passages answer the question, else false")
    answer: str = Field(
        description="The answer itself, as one to three full sentences for the colleague. "
        "Empty only when answerable is false."
    )
    cited: list[str] = Field(description='References of the passages used, for example ["P1"]')
