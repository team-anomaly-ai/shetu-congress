"""Two or more tests per rule: one that passes and one that fails, plus boundaries."""

from datetime import date, timedelta

import pytest

from shetu_api.domain import rules
from shetu_api.domain.rules import (
    AssignmentFact,
    AvailabilityFact,
    Commitment,
    DutyFact,
    LeaveWindow,
    ReturnFact,
)

START = date(2027, 1, 4)  # a Monday
LEAVE = LeaveWindow("nusrat", START, START + timedelta(weeks=8) - timedelta(days=1))


def duty(
    id_: str,
    hours: float = 2,
    evidence: str = "said",
    confirmed: bool = False,
    quote: str | None = None,
) -> DutyFact:
    return DutyFact(id_, f"Duty {id_}", hours, evidence, confirmed, quote)


def assign(
    duty_id: str, person: str | None, start: date = LEAVE.starts_on, end: date = LEAVE.ends_on
) -> AssignmentFact:
    return AssignmentFact(duty_id, person, start, end)


# R1 ---------------------------------------------------------------------------------------------


def test_r1_quote_found_ignoring_case_spacing_and_quotes() -> None:
    transcript = "EMPLOYEE: Ami  protimash er 10 tarikh er age Donor A er expense reconcile kori."
    assert rules.quote_is_grounded("“protimash er 10 tarikh er AGE donor a”", transcript)


JD = """Lecturer, CSE
- Hold weekly office hours.
- শিক্ষার্থীদের থিসিস তত্ত্বাবধান করা।
- Approve payments up to Tk 2,00,000 \u2013 and keep records.
- Payroll"""


@pytest.mark.parametrize(
    ("claimed", "quote", "evidence"),
    [
        ("said", "ami payroll check kori", "said"),
        ("said", "I approve all payments", "suggested"),  # invented
        ("said", None, "suggested"),
        ("documented", "Hold weekly office hours", "documented"),
        ("documented", "শিক্ষার্থীদের থিসিস তত্ত্বাবধান করা", "documented"),
        ("documented", "up to Tk 2,00,000 - and keep records", "documented"),  # another dash
        ("documented", "Payroll", "documented"),  # one word, but the whole line
        ("documented", "Supervise student theses", "suggested"),  # a translation is not a quote
        ("documented", "office", "suggested"),  # one word out of a line proves nothing
        ("documented", "old weekly office", "suggested"),  # starts inside a word
        ("documented", "", "suggested"),
        ("documented", "ami payroll check kori", "said"),  # real words, wrong source
        ("said", "Hold weekly office hours", "documented"),
        ("suggested", "Hold weekly office hours", "suggested"),  # the model is not sure: ask
    ],
)
def test_r1_evidence_is_labelled_by_where_the_words_are(
    claimed: str, quote: str | None, evidence: str
) -> None:
    label, kept, flag = rules.check_evidence(claimed, quote, "Ami payroll check kori.", JD)
    assert label == evidence
    assert kept == (quote if evidence != "suggested" else None)
    assert (flag is not None) == (evidence == "suggested" and claimed != "suggested")


def test_r1_bangla_quote_matches_after_unicode_normalization() -> None:
    assert rules.quote_is_grounded("ব্যাংকের আরএম", "ব্যাংকের   আরএম শুধু আমাকে ফোন দেয়")


# R2 ---------------------------------------------------------------------------------------------


def test_r2_unconfirmed_suggestion_is_left_out_of_plan() -> None:
    ds = [duty("d1"), duty("d2", evidence="suggested")]
    assert [d.id for d in rules.duties_in_plan(ds)] == ["d1"]
    assert rules.check_confirmation(ds).ok is False


def test_r2_confirmed_suggestion_counts() -> None:
    ds = [duty("d2", evidence="suggested", confirmed=True)]
    assert [d.id for d in rules.duties_in_plan(ds)] == ["d2"]
    assert rules.check_confirmation(ds).ok is True


# R3 ---------------------------------------------------------------------------------------------


def test_r3_full_coverage_passes() -> None:
    assert rules.check_coverage(LEAVE, [duty("d1")], [assign("d1", "karim")]).ok


def test_r3_unassigned_duty_fails() -> None:
    f = rules.check_coverage(LEAVE, [duty("d1")], [assign("d1", None)])
    assert not f.ok and f.refs == ("d1",)


def test_r3_gap_between_two_assignments_is_found() -> None:
    mid = START + timedelta(days=20)
    f = rules.check_coverage(
        LEAVE,
        [duty("d1")],
        [assign("d1", "karim", end=mid), assign("d1", "tanvir", start=mid + timedelta(days=3))],
    )
    assert not f.ok
    assert (mid + timedelta(days=1)).strftime("%d %b") in f.message


def test_r3_consecutive_assignments_leave_no_gap() -> None:
    mid = START + timedelta(days=20)
    f = rules.check_coverage(
        LEAVE,
        [duty("d1")],
        [assign("d1", "karim", end=mid), assign("d1", "tanvir", start=mid + timedelta(days=1))],
    )
    assert f.ok


# R4 ---------------------------------------------------------------------------------------------


def test_r4_load_at_exact_availability_passes() -> None:
    ds = [duty("d1", 4), duty("d2", 2)]
    f = rules.check_capacity(
        LEAVE,
        ds,
        [assign("d1", "karim"), assign("d2", "karim")],
        [AvailabilityFact("karim", 6, START)],
    )
    assert f.ok


def test_r4_overload_reports_hours_and_weeks() -> None:
    ds = [duty("d1", 4), duty("d2", 3), duty("d3", 2)]
    f = rules.check_capacity(
        LEAVE,
        ds,
        [assign(d.id, "karim") for d in ds],
        [AvailabilityFact("karim", 6, START)],
        names={"karim": "Karim"},
    )
    assert not f.ok
    assert "Karim: up to 9 h a week needed, 6 h available, weeks 1 to 8" in f.message


def test_r4_missing_availability_fails() -> None:
    f = rules.check_capacity(LEAVE, [duty("d1")], [assign("d1", "karim")], [])
    assert not f.ok and "no availability answer" in f.message


def test_r4_overload_only_in_overlapping_weeks() -> None:
    week3 = START + timedelta(weeks=2)
    ds = [duty("d1", 4), duty("d2", 4)]
    f = rules.check_capacity(
        LEAVE,
        ds,
        [assign("d1", "karim"), assign("d2", "karim", start=week3, end=week3 + timedelta(days=6))],
        [AvailabilityFact("karim", 6, START)],
    )
    assert not f.ok and "weeks 3." in f.message


# R5 ---------------------------------------------------------------------------------------------


def test_r5_assignment_to_person_on_leave_fails() -> None:
    assert not rules.check_no_work_to_absent(LEAVE, [assign("d1", "nusrat")]).ok


def test_r5_assignment_to_colleague_passes() -> None:
    assert rules.check_no_work_to_absent(LEAVE, [assign("d1", "karim")]).ok


# R6 ---------------------------------------------------------------------------------------------


def test_r6_ending_on_last_handback_day_passes() -> None:
    assert rules.check_assignments_end(
        LEAVE, [assign("d1", "karim", end=LEAVE.latest_assignment_end)]
    ).ok


def test_r6_one_day_past_handback_fails() -> None:
    late = LEAVE.latest_assignment_end + timedelta(days=1)
    assert not rules.check_assignments_end(LEAVE, [assign("d1", "karim", end=late)]).ok


# R7 ---------------------------------------------------------------------------------------------


def test_r7_thirty_day_old_answer_is_still_fresh() -> None:
    today = date(2027, 1, 31)
    assert rules.check_stale([AvailabilityFact("karim", 6, today - timedelta(days=30))], today).ok


def test_r7_older_answer_must_be_asked_again() -> None:
    today = date(2027, 1, 31)
    f = rules.check_stale(
        [AvailabilityFact("karim", 6, today - timedelta(days=31))], today, names={"karim": "Karim"}
    )
    assert not f.ok and "Karim" in f.message


# R8 ---------------------------------------------------------------------------------------------


def test_r8_duty_kept_without_agreement_blocks_closing() -> None:
    f = rules.check_return([ReturnFact("d1", "Petty cash", True, None)])
    assert not f.ok and "Petty cash" in f.message


def test_r8_agreed_or_returned_duties_pass() -> None:
    f = rules.check_return(
        [ReturnFact("d1", "VAT", True, True), ReturnFact("d2", "Bank", False, None)]
    )
    assert f.ok


# Plan --------------------------------------------------------------------------------------------


def test_evaluate_plan_runs_every_plan_rule() -> None:
    found = rules.evaluate_plan(
        LEAVE, [duty("d1")], [assign("d1", "karim")], [AvailabilityFact("karim", 6, START)], START
    )
    assert [f.rule.value for f in found] == ["R2", "R3", "R4", "R5", "R6", "R7", "R10"]
    assert all(f.ok for f in found)


def test_r10_signing_duty_needs_someone_allowed_to_sign_that_amount() -> None:
    pay = DutyFact("pay", "Vendor payment approvals", 2, "said", True, "x", signing_needed=200_000)
    limits = {"karim": 100_000, "arman": 300_000}
    names = {"karim": "Karim", "tanvir": "Tanvir"}
    low = rules.check_signing([pay], [assign("pay", "karim")], limits, names)
    assert not low.ok and low.refs == ("pay",)
    assert "Tk 2,00,000" in low.message and "Karim can sign up to Tk 1,00,000" in low.message
    none = rules.check_signing([pay], [assign("pay", "tanvir")], limits, names)
    assert not none.ok and "Tanvir cannot sign" in none.message
    assert rules.check_signing([pay], [assign("pay", "arman")], limits).ok
    # Duties without a signing amount, and unassigned duties, are left to other rules.
    assert rules.check_signing([duty("d1")], [assign("d1", "tanvir")], limits).ok
    assert rules.check_signing([pay], [assign("pay", None)], limits).ok


def test_taka_uses_lakh_grouping() -> None:
    assert rules.taka(500) == "Tk 500"
    assert rules.taka(50_000) == "Tk 50,000"
    assert rules.taka(200_000) == "Tk 2,00,000"
    assert rules.taka(10_000_000) == "Tk 1,00,00,000"


def test_r12_maker_cannot_approve_own_plan() -> None:
    names = {"rafiq": "Rafiq Ahmed", "farzana": "Farzana Haque"}
    blocked = rules.check_maker_checker("rafiq", "rafiq", names)
    assert not blocked.ok and "Rafiq Ahmed prepared this plan" in blocked.message
    # A different person may approve; with no approver named the rule only explains itself.
    assert rules.check_maker_checker("rafiq", "farzana", names).ok
    assert rules.check_maker_checker("rafiq", None, names).ok


def test_r12_is_part_of_the_plan_only_once_someone_prepared_it() -> None:
    kwargs = dict(
        leave=rules.LeaveWindow("e", date(2027, 1, 3), date(2027, 6, 27), 14),
        duties=[],
        assignments=[],
        availability=[],
        today=date(2026, 12, 10),
    )
    without = rules.evaluate_plan(**kwargs)
    with_maker = rules.evaluate_plan(**kwargs, maker_id="rafiq", approver_id="rafiq")
    assert all(f.rule != rules.Rule.R12_MAKER_CHECKER for f in without)
    r12 = [f for f in with_maker if f.rule == rules.Rule.R12_MAKER_CHECKER]
    assert len(r12) == 1 and not r12[0].ok


def test_r4_a_midweek_handover_is_not_counted_twice() -> None:
    """Two people, or one person in two parts, share a week. Nobody works both halves at once."""
    cut = LEAVE.starts_on + timedelta(days=9)  # the middle of week 2
    halves = [
        AssignmentFact("d1", "karim", LEAVE.starts_on, cut),
        AssignmentFact("d1", "karim", cut + timedelta(days=1), LEAVE.ends_on),
    ]
    d = [duty("d1", hours=5)]
    today = LEAVE.starts_on
    assert rules.check_capacity(LEAVE, d, halves, [AvailabilityFact("karim", 5, today)]).ok
    late = rules.check_capacity(LEAVE, d, halves, [AvailabilityFact("karim", 4, today)])
    assert not late.ok and "5 h a week needed" in late.message


def test_r7_ignores_an_old_answer_from_someone_not_in_the_plan() -> None:
    old = LEAVE.starts_on - timedelta(days=60)
    found = rules.evaluate_plan(
        LEAVE,
        [duty("d1")],
        [assign("d1", "karim")],
        [AvailabilityFact("karim", 40, LEAVE.starts_on), AvailabilityFact("tanvir", 5, old)],
        LEAVE.starts_on,
    )
    assert next(f for f in found if f.rule == rules.Rule.R7_STALE_FACT).ok


# R4 across leaves -------------------------------------------------------------------------------

CAP_8 = [AvailabilityFact("karim", 8, START)]
PLAN = [assign("d1", "karim")]  # 5 h a week for the whole leave


def held(hours: float, start: date, end: date, duty_id: str = "x1") -> Commitment:
    return Commitment("karim", duty_id, hours, start, end)


def capacity(*commitments: Commitment, plan: list[AssignmentFact] | None = None) -> rules.Finding:
    return rules.check_capacity(
        LEAVE, [duty("d1", hours=5)], plan or PLAN, CAP_8, commitments=commitments
    )


def test_r4_counts_cover_already_held_on_another_leave() -> None:
    assert capacity(held(3, LEAVE.starts_on, LEAVE.ends_on)).ok  # 5 + 3 is exactly 8
    f = capacity(held(4, LEAVE.starts_on, LEAVE.ends_on))
    assert not f.ok and "9 h a week needed (5 h here, 4 h already covering" in f.message


def test_r4_ignores_cover_that_ends_before_or_starts_after() -> None:
    day = timedelta(days=1)
    before = held(8, LEAVE.starts_on - 30 * day, LEAVE.starts_on - day)
    after = held(8, LEAVE.ends_on + day, LEAVE.ends_on + 30 * day, "x2")
    assert capacity(before, after).ok
    assert not capacity(held(8, LEAVE.starts_on - 30 * day, LEAVE.starts_on)).ok  # one shared day


def test_r4_names_only_the_weeks_that_overlap() -> None:
    last = LEAVE.starts_on + timedelta(days=16)  # a Wednesday, in week 3
    assert "weeks 1 to 3." in capacity(held(4, LEAVE.starts_on, last)).message


def test_r4_two_commitments_that_follow_each_other_are_not_added_up() -> None:
    cut = LEAVE.starts_on + timedelta(days=9)  # mid-week
    first = held(3, LEAVE.starts_on, cut)
    second = held(3, cut + timedelta(days=1), LEAVE.ends_on, "x2")
    assert capacity(first, second).ok
    assert not capacity(first, held(3, cut, LEAVE.ends_on, "x2")).ok  # both on the same day


def test_r4_counts_one_duty_once_however_many_records_name_it() -> None:
    same = held(3, LEAVE.starts_on, LEAVE.ends_on)
    assert capacity(same, same).ok


def test_r4_includes_hand_over_days_after_the_leave() -> None:
    late = [assign("d1", "karim", end=LEAVE.latest_assignment_end)]
    busy = held(4, LEAVE.ends_on + timedelta(days=1), LEAVE.latest_assignment_end)
    assert not capacity(busy, plan=late).ok
    assert capacity(busy).ok


def test_r4_does_not_blame_this_plan_for_weeks_it_does_not_use() -> None:
    half = [assign("d1", "karim", end=LEAVE.starts_on + timedelta(days=6))]
    assert capacity(held(9, LEAVE.starts_on + timedelta(days=14), LEAVE.ends_on), plan=half).ok


def test_r7_an_approved_plan_does_not_go_stale() -> None:
    old = [AvailabilityFact("karim", 40, START - timedelta(days=60))]
    for pending, ok in ((set(), True), ({"karim"}, False)):
        found = rules.evaluate_plan(LEAVE, [duty("d1")], PLAN, old, START, pending=pending)
        assert next(f for f in found if f.rule == rules.Rule.R7_STALE_FACT).ok is ok
