"""Deterministic rules. The model proposes; these functions decide whether a plan is acceptable.

Every function is pure: plain data in, findings out. No database, no network, no model calls.
Rule R9 (only the manager or HR approves) is an authorization rule and lives in the
API layer. R12 (the person who prepared a plan cannot approve it) is a pure check here.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import StrEnum


class Rule(StrEnum):
    R1_QUOTE = "R1"
    R2_CONFIRMATION = "R2"
    R3_COVERAGE = "R3"
    R4_CAPACITY = "R4"
    R5_NO_WORK_TO_ABSENT = "R5"
    R6_ASSIGNMENT_ENDS = "R6"
    R7_STALE_FACT = "R7"
    R8_RETURN_GUARD = "R8"
    R10_SIGNING = "R10"
    R11_RETURN_FIT = "R11"
    R12_MAKER_CHECKER = "R12"


@dataclass(frozen=True)
class Finding:
    rule: Rule
    ok: bool
    message: str
    refs: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class LeaveWindow:
    employee_id: str
    starts_on: date
    ends_on: date
    handback_days: int = 14

    @property
    def latest_assignment_end(self) -> date:
        return self.ends_on + timedelta(days=self.handback_days)


@dataclass(frozen=True)
class DutyFact:
    id: str
    title: str
    hours_per_week: float
    evidence: str  # "said" | "documented" | "suggested"
    confirmed: bool
    quote: str | None = None
    signing_needed: int | None = None


@dataclass(frozen=True)
class AssignmentFact:
    duty_id: str
    person_id: str | None
    starts_on: date
    ends_on: date


@dataclass(frozen=True)
class Commitment:
    """Approved cover a person already holds on another leave."""

    person_id: str
    duty_id: str
    hours_per_week: float
    starts_on: date
    ends_on: date


@dataclass(frozen=True)
class AvailabilityFact:
    """Spare capacity: all the extra weekly hours a person can take on, before any temporary cover
    they already hold. One figure per person, not one per leave."""

    person_id: str
    hours_per_week: float
    answered_on: date


@dataclass(frozen=True)
class ReturnFact:
    duty_id: str
    title: str
    stays_with_cover: bool
    employee_agreed: bool | None  # None: not answered. False: the employee disputes it.
    needs_answer: bool = False  # something else differs from the original job: how, or when


# --- R1 ------------------------------------------------------------------------------------------

_WS = re.compile(r"\s+")
_SAME = {
    **dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2212"), "-"),
    **dict.fromkeys(map(ord, "\u201c\u201d"), '"'),
    **dict.fromkeys(map(ord, "\u2018\u2019"), "'"),
    **dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff")),
}
QUOTE_MARKS = "\"'\u201c\u201d\u2018\u2019"  # straight and curly quotes


def normalize(text: str) -> str:
    """Normalize for quote matching: Unicode NFKC, case-folded, whitespace collapsed, one kind of
    dash and quote mark, no invisible characters (Bangla text often carries joiners)."""
    folded = unicodedata.normalize("NFKC", text).casefold().translate(_SAME)
    return _WS.sub(" ", folded).strip().strip(QUOTE_MARKS)


def quote_is_grounded(quote: str | None, source: str) -> bool:
    """The quote's words stand in the source, in that order. One word alone is no evidence, unless
    it is a whole line of the source."""
    words = normalize(quote or "").rstrip(".,;:।")
    if not words:
        return False
    if " " not in words:
        return words in {normalize(ln).strip(" -•.") for ln in source.splitlines()}
    # Whole words only. The regex \w misses Bangla vowel signs, so a letter or a mark counts as a word.
    text = f" {normalize(source)} "
    at = text.find(words)
    while at != -1:
        if not (_in_word(text[at - 1]) or _in_word(text[at + len(words)])):
            return True
        at = text.find(words, at + 1)
    return False


def _in_word(char: str) -> bool:
    return unicodedata.category(char)[0] in "LMN"


def check_evidence(
    claimed: str, quote: str | None, transcript: str, job_description: str
) -> tuple[str, str | None, str | None]:
    """R1: (evidence, quote, flag) for a duty the model extracted. "said" needs the employee's
    words and "documented" a line of the job description. Words found in the other source only are
    labelled by where they really are. Words found nowhere make the duty a suggestion, which the
    employee has to answer (R2).

    This proves that the words exist, not that they describe the duty: the words are shown next to
    it so that a person can judge that.
    """
    if claimed == "suggested":
        return "suggested", None, None
    said = quote_is_grounded(quote, transcript)
    written = quote_is_grounded(quote, job_description)
    if claimed == "said" and said:
        return "said", quote, None
    if written:
        return "documented", quote, None
    if said:
        return "said", quote, None
    where = "interview" if claimed == "said" else "job description"
    return "suggested", None, f"Quote not found in the {where} (R1)."


# --- R2 ------------------------------------------------------------------------------------------


def duties_in_plan(duties: Iterable[DutyFact]) -> list[DutyFact]:
    """R2: suggested duties count only after the employee confirms them."""
    return [d for d in duties if d.evidence != "suggested" or d.confirmed]


def check_confirmation(duties: Sequence[DutyFact]) -> Finding:
    pending = [d for d in duties if d.evidence == "suggested" and not d.confirmed]
    if not pending:
        return Finding(Rule.R2_CONFIRMATION, True, "Every suggested duty has been answered.")
    titles = ", ".join(d.title for d in pending)
    return Finding(
        Rule.R2_CONFIRMATION,
        False,
        (
            f"{len(pending)} suggested duties still need"
            if len(pending) > 1
            else "1 suggested duty still needs"
        )
        + f" the employee's answer: {titles}.",
        tuple(d.id for d in pending),
    )


# --- R3 ------------------------------------------------------------------------------------------


def _uncovered(
    window_start: date, window_end: date, spans: Sequence[tuple[date, date]]
) -> list[tuple[date, date]]:
    cursor = window_start
    gaps: list[tuple[date, date]] = []
    for start, end in sorted(spans):
        if end < cursor:
            continue
        if start > cursor:
            gaps.append((cursor, min(start - timedelta(days=1), window_end)))
        cursor = max(cursor, end + timedelta(days=1))
        if cursor > window_end:
            break
    if cursor <= window_end:
        gaps.append((cursor, window_end))
    return gaps


def check_coverage(
    leave: LeaveWindow, duties: Sequence[DutyFact], assignments: Sequence[AssignmentFact]
) -> Finding:
    """R3: every duty in the plan has an owner for every day of the leave."""
    problems: list[str] = []
    refs: list[str] = []
    for d in duties_in_plan(duties):
        spans = [
            (a.starts_on, a.ends_on)
            for a in assignments
            if a.duty_id == d.id and a.person_id is not None
        ]
        gaps = _uncovered(leave.starts_on, leave.ends_on, spans)
        if gaps:
            refs.append(d.id)
            first = gaps[0]
            problems.append(f"{d.title} has no owner from {first[0]:%d %b} to {first[1]:%d %b %Y}")
    if not problems:
        return Finding(
            Rule.R3_COVERAGE, True, "Every duty has an owner for every day of the leave."
        )
    return Finding(Rule.R3_COVERAGE, False, "; ".join(problems) + ".", tuple(refs))


# --- R4 ------------------------------------------------------------------------------------------


def _weeks(first: date, last: date) -> list[tuple[int, date, date]]:
    weeks = []
    start, n = first, 1
    while start <= last:
        weeks.append((n, start, min(start + timedelta(days=6), last)))
        start, n = start + timedelta(days=7), n + 1
    return weeks


def _ranges(nums: list[int]) -> str:
    """[1, 2, 3, 7] -> '1 to 3, 7'."""
    parts: list[str] = []
    start = prev = nums[0]
    for n in nums[1:]:
        if n == prev + 1:
            prev = n
            continue
        parts.append(str(start) if start == prev else f"{start} to {prev}")
        start = prev = n
    parts.append(str(start) if start == prev else f"{start} to {prev}")
    return ", ".join(parts)


@dataclass(frozen=True)
class Load:
    """Weekly hours one person holds on the busiest day of a period: in this plan and elsewhere."""

    here: float
    elsewhere: float

    @property
    def total(self) -> float:
        return self.here + self.elsewhere


def busiest(
    person_id: str,
    hours: dict[str, float],
    assignments: Sequence[AssignmentFact],
    commitments: Sequence[Commitment],
    first: date,
    last: date,
) -> Load:
    """Days, not whole weeks, so a duty handed over mid-week is not counted for both halves. A duty
    counts once a day however many records name it. Load only rises on a day when something starts,
    so those days and the first one are enough."""
    mine = [a for a in assignments if a.person_id == person_id and a.duty_id in hours]
    other = [c for c in commitments if c.person_id == person_id and c.duty_id not in hours]
    starts = [a.starts_on for a in mine] + [c.starts_on for c in other]
    days = {first} | {day for day in starts if first < day <= last}
    loads = []
    for day in sorted(days):
        here = {a.duty_id for a in mine if a.starts_on <= day <= a.ends_on}
        away = {c.duty_id: c.hours_per_week for c in other if c.starts_on <= day <= c.ends_on}
        loads.append(Load(sum(hours[d] for d in here), sum(away.values())))
    return max(loads, key=lambda load: load.total)


def plan_span(leave: LeaveWindow, assignments: Sequence[AssignmentFact]) -> tuple[date, date]:
    """The leave, and any hand-over time after it that the plan also uses."""
    return leave.starts_on, max([leave.ends_on, *(a.ends_on for a in assignments)])


def check_capacity(
    leave: LeaveWindow,
    duties: Sequence[DutyFact],
    assignments: Sequence[AssignmentFact],
    availability: Sequence[AvailabilityFact],
    names: dict[str, str] | None = None,
    commitments: Sequence[Commitment] = (),
) -> Finding:
    """R4: no cover person carries more weekly hours than they said they can spare in total, with
    the cover they already hold on other leaves counted first."""
    names = names or {}
    hours = {d.id: d.hours_per_week for d in duties_in_plan(duties)}
    avail = {a.person_id: a.hours_per_week for a in availability}
    people = sorted({a.person_id for a in assignments if a.person_id and a.duty_id in hours})
    first, last = plan_span(leave, assignments)
    problems: list[str] = []
    refs: list[str] = []
    for pid in people:
        name = names.get(pid, pid)
        if pid not in avail:
            problems.append(f"{name}: no availability answer yet")
            refs.append(pid)
            continue
        over: list[int] = []
        peak = Load(0, 0)
        for n, ws, we in _weeks(first, last):
            load = busiest(pid, hours, assignments, commitments, ws, we)
            # Only a week that uses this plan can be fixed by changing this plan.
            if load.here and load.total > avail[pid]:
                over.append(n)
                peak = max(peak, load, key=lambda x: x.total)
        if over:
            refs.append(pid)
            split = (
                f" ({peak.here:g} h here, {peak.elsewhere:g} h already covering other leave)"
                if peak.elsewhere
                else ""
            )
            problems.append(
                f"{name}: up to {peak.total:g} h a week needed{split}, {avail[pid]:g} h available, "
                f"weeks {_ranges(over)}"
            )
    if not problems:
        return Finding(
            Rule.R4_CAPACITY, True, "No one is asked for more hours than they can spare."
        )
    return Finding(Rule.R4_CAPACITY, False, "; ".join(problems) + ".", tuple(refs))


# --- R5 ------------------------------------------------------------------------------------------


def check_no_work_to_absent(
    leave: LeaveWindow,
    assignments: Sequence[AssignmentFact],
    others_away: Sequence[LeaveWindow] = (),
    names: dict[str, str] | None = None,
) -> Finding:
    """R5: nothing is assigned to someone while they are away: the person on this leave, or a
    colleague whose own leave overlaps the cover."""
    bad = [
        a
        for a in assignments
        if a.person_id == leave.employee_id
        and a.starts_on <= leave.ends_on
        and a.ends_on >= leave.starts_on
    ]
    problems = [f"{len(bad)} duties are assigned to the person on leave"] if bad else []
    refs = [a.duty_id for a in bad]
    for other in others_away:
        clash = [
            a.duty_id
            for a in assignments
            if a.person_id == other.employee_id
            and a.starts_on <= other.ends_on
            and a.ends_on >= other.starts_on
        ]
        if clash:
            who = (names or {}).get(other.employee_id, other.employee_id)
            problems.append(
                f"{who} is away from {other.starts_on:%d %b} to {other.ends_on:%d %b %Y} "
                "and cannot cover then"
            )
            refs += clash
    if not problems:
        return Finding(Rule.R5_NO_WORK_TO_ABSENT, True, "Nothing is sent to anyone who is away.")
    return Finding(
        Rule.R5_NO_WORK_TO_ABSENT, False, "; ".join(problems) + ".", tuple(dict.fromkeys(refs))
    )


# --- R6 ------------------------------------------------------------------------------------------


def check_assignments_end(leave: LeaveWindow, assignments: Sequence[AssignmentFact]) -> Finding:
    """R6: every temporary assignment ends by the return date plus the handback window."""
    limit = leave.latest_assignment_end
    late = [a for a in assignments if a.ends_on > limit]
    if not late:
        return Finding(Rule.R6_ASSIGNMENT_ENDS, True, f"Every assignment ends by {limit:%d %b %Y}.")
    return Finding(
        Rule.R6_ASSIGNMENT_ENDS,
        False,
        f"{len(late)} assignments run past {limit:%d %b %Y}. Temporary cover must end.",
        tuple(a.duty_id for a in late),
    )


# --- R7 ------------------------------------------------------------------------------------------


def check_stale(
    availability: Sequence[AvailabilityFact],
    today: date,
    max_age_days: int = 30,
    names: dict[str, str] | None = None,
) -> Finding:
    """R7: availability answers older than the limit must be asked again before use."""
    names = names or {}
    stale = [a for a in availability if (today - a.answered_on).days > max_age_days]
    if not stale:
        return Finding(Rule.R7_STALE_FACT, True, "Every availability answer is recent.")
    who = ", ".join(names.get(a.person_id, a.person_id) for a in stale)
    return Finding(
        Rule.R7_STALE_FACT,
        False,
        f"Ask again: availability for {who} is more than {max_age_days} days old.",
        tuple(a.person_id for a in stale),
    )


# --- R8 ------------------------------------------------------------------------------------------


def check_return_complete(duties: Sequence[DutyFact], items: Sequence[ReturnFact]) -> Finding:
    """R8, first half: every duty of the approved plan has exactly one return decision. A duty
    nobody decided about is how a job comes back smaller without anyone noticing."""
    count = Counter(i.duty_id for i in items)
    planned = duties_in_plan(duties)
    wrong = [d for d in planned if count[d.id] != 1]
    if planned and not wrong:
        return Finding(Rule.R8_RETURN_GUARD, True, "Every duty has a return decision.")
    titles = ", ".join(d.title for d in wrong) or "the Role Map is empty"
    return Finding(
        Rule.R8_RETURN_GUARD,
        False,
        f"Without one clear return decision: {titles}. The leave cannot close.",
        tuple(d.id for d in wrong),
    )


def check_return(items: Sequence[ReturnFact]) -> Finding:
    """R8: nothing moves to someone else for good, and no duty comes back different or later,
    without the employee's agreement."""
    unsettled = [
        i for i in items if (i.stays_with_cover or i.needs_answer) and i.employee_agreed is not True
    ]
    if not unsettled:
        return Finding(
            Rule.R8_RETURN_GUARD,
            True,
            "Nothing has moved for good without the employee's agreement.",
        )
    disputed = [i for i in unsettled if i.employee_agreed is False]
    moved = [i for i in unsettled if i.stays_with_cover and i.employee_agreed is None]
    waiting = [i for i in unsettled if not i.stays_with_cover and i.employee_agreed is None]
    groups = (
        ("Moved for good without the employee's agreement", moved),
        ("Waiting for the employee's answer", waiting),
        ("Disputed by the employee", disputed),
    )
    parts = [f"{label}: {', '.join(i.title for i in g)}." for label, g in groups if g]
    return Finding(
        Rule.R8_RETURN_GUARD,
        False,
        " ".join(parts) + " The leave cannot close.",
        tuple(i.duty_id for i in unsettled),
    )


def check_return_due(ends_on: date, today: date) -> Finding:
    """R8: a leave closes when the employee is due back, not while they are still away, because
    closing ends the temporary cover. For an earlier return the last day is moved first."""
    back = ends_on + timedelta(days=1)
    if today >= back:
        return Finding(Rule.R8_RETURN_GUARD, True, "The employee is due back.")
    return Finding(
        Rule.R8_RETURN_GUARD,
        False,
        f"The employee is away until {ends_on:%d %b %Y}, so the leave can close from "
        f"{back:%d %b %Y}. If they return earlier, change the last day first.",
    )


# --- R11 -----------------------------------------------------------------------------------------

# The longest a duty may stay with its cover person after the leave, with both people agreeing. An
# approved later restart is the one exception to the hand-back limit of R6.
MAX_PHASE_WEEKS = 12

TRAVEL_WORDS = ("field", "visit", "travel", "site", "outstation", "tour")


def needs_travel(title: str, detail: str = "") -> bool:
    text = f"{title} {detail}".lower()
    return any(re.search(r"\b" + w, text) for w in TRAVEL_WORDS)


@dataclass(frozen=True)
class ReturnNeeds:
    hours_per_week: float | None  # what the employee can take on at first; None = no limit
    phase_weeks: int  # how long the lighter start lasts
    no_travel: bool


@dataclass(frozen=True)
class ReturningDuty:
    item_id: str
    title: str
    hours_per_week: float
    travel: bool
    holder_id: str | None  # who covered it, and could keep it a little longer
    phased: bool  # already set to come back later


@dataclass(frozen=True)
class PhaseSuggestion:
    item_id: str
    title: str
    holder_id: str
    reason: str


def _first_weeks_load(duties: Sequence[ReturningDuty]) -> float:
    return sum(d.hours_per_week for d in duties if not d.phased)


def check_return_fit(needs: ReturnNeeds | None, duties: Sequence[ReturningDuty]) -> Finding:
    """R11: what comes back on day one fits what the employee said they can take on at first."""
    if needs is None or needs.phase_weeks == 0:
        return Finding(Rule.R11_RETURN_FIT, True, "No return needs given; everything comes back.")
    now = [d for d in duties if not d.phased]
    problems, refs = [], []
    load = _first_weeks_load(duties)
    if needs.hours_per_week is not None and load > needs.hours_per_week:
        problems.append(
            f"{load:g} h/wk comes back at once; the first {needs.phase_weeks} weeks allow "
            f"{needs.hours_per_week:g}"
        )
        refs += [d.item_id for d in now]
    if needs.no_travel:
        travel = [d for d in now if d.travel]
        if travel:
            problems.append("travel in the first weeks: " + ", ".join(d.title for d in travel))
            refs += [d.item_id for d in travel]
    if not problems:
        return Finding(Rule.R11_RETURN_FIT, True, "What comes back first fits the return needs.")
    return Finding(
        Rule.R11_RETURN_FIT, False, "; ".join(problems) + ".", tuple(dict.fromkeys(refs))
    )


def suggest_phasing(needs: ReturnNeeds, duties: Sequence[ReturningDuty]) -> list[PhaseSuggestion]:
    """Which duties to keep with their cover person a little longer so the first weeks fit.

    Travel first (when travel is ruled out), then the heaviest duties, until the load fits.
    Only duties with a known cover person can stay; the rest must come back.
    """
    weeks = needs.phase_weeks
    out: list[PhaseSuggestion] = []
    keep = [d for d in duties if not d.phased and d.holder_id]
    if needs.no_travel:
        for d in keep:
            if d.travel:
                assert d.holder_id is not None
                out.append(PhaseSuggestion(d.item_id, d.title, d.holder_id, "involves travel"))
    chosen = {s.item_id for s in out}
    load = sum(d.hours_per_week for d in duties if not d.phased and d.item_id not in chosen)
    cap = needs.hours_per_week
    for d in sorted(keep, key=lambda x: -x.hours_per_week):
        if cap is None or load <= cap:
            break
        if d.item_id in chosen:
            continue
        assert d.holder_id is not None
        out.append(
            PhaseSuggestion(
                d.item_id,
                d.title,
                d.holder_id,
                f"{d.hours_per_week:g} h/wk; back after {weeks} weeks",
            )
        )
        load -= d.hours_per_week
    return out


# --- R10 -----------------------------------------------------------------------------------------


def taka(amount: int) -> str:
    """Tk 2,00,000 style (South Asian grouping)."""
    digits = str(amount)
    if len(digits) <= 3:
        return f"Tk {digits}"
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return f"Tk {','.join(groups)},{tail}"


def check_signing(
    duties: Sequence[DutyFact],
    assignments: Sequence[AssignmentFact],
    limits: dict[str, int],
    names: dict[str, str] | None = None,
) -> Finding:
    """R10: a duty that needs a signature goes only to someone allowed to sign that amount."""
    names = names or {}
    needs = {d.id: (d.title, d.signing_needed) for d in duties_in_plan(duties) if d.signing_needed}
    problems, refs = [], []
    for a in assignments:
        if a.duty_id not in needs or a.person_id is None:
            continue
        title, needed = needs[a.duty_id]
        assert needed is not None
        limit = limits.get(a.person_id, 0)
        if limit < needed:
            who = names.get(a.person_id, a.person_id)
            can = f"can sign up to {taka(limit)}" if limit else "cannot sign"
            problems.append(f"{title} needs {taka(needed)}; {who} {can}")
            refs.append(a.duty_id)
    if not problems:
        return Finding(
            Rule.R10_SIGNING,
            True,
            "Everyone holding a signing duty is allowed to sign that amount.",
        )
    return Finding(Rule.R10_SIGNING, False, "; ".join(problems) + ".", tuple(refs))


def check_maker_checker(
    maker_id: str | None, approver_id: str | None, names: dict[str, str] | None = None
) -> Finding:
    """R12: the person who prepared the cover plan cannot also approve it.

    The maker is anyone who proposed the plan, changed an assignment or moved the last day since
    the last approval. With no approver given (the plan
    is only being shown) the finding explains the rule; with an approver it blocks self-approval.
    """
    who = (names or {}).get(maker_id or "", "The person who prepared the plan")
    if maker_id is not None and approver_id == maker_id:
        return Finding(
            Rule.R12_MAKER_CHECKER,
            False,
            f"{who} prepared this plan, so a different person must approve it.",
        )
    return Finding(
        Rule.R12_MAKER_CHECKER,
        True,
        f"Prepared by {who}. A different person approves it.",
    )


def evaluate_plan(
    leave: LeaveWindow,
    duties: Sequence[DutyFact],
    assignments: Sequence[AssignmentFact],
    availability: Sequence[AvailabilityFact],
    today: date,
    names: dict[str, str] | None = None,
    signing_limits: dict[str, int] | None = None,
    maker_id: str | None = None,
    approver_id: str | None = None,
    others_away: Sequence[LeaveWindow] = (),
    commitments: Sequence[Commitment] = (),
    pending: Collection[str] | None = None,
) -> list[Finding]:
    """All checks a cover plan must pass before a manager can approve it.

    pending: the people whose cover still waits for approval (everyone, when not given). Only their
    answers must be fresh (R7): a six-month plan that was approved on fresh answers stays valid.
    """
    waiting = {a.person_id for a in assignments} if pending is None else pending
    used = [a for a in availability if a.person_id in waiting]
    found = [
        check_confirmation(duties),
        check_coverage(leave, duties, assignments),
        check_capacity(leave, duties, assignments, availability, names, commitments),
        check_no_work_to_absent(leave, assignments, others_away, names),
        check_assignments_end(leave, assignments),
        check_stale(used, today, names=names),
        check_signing(duties, assignments, signing_limits or {}, names),
    ]
    if maker_id is not None:
        found.append(check_maker_checker(maker_id, approver_id, names))
    return found
