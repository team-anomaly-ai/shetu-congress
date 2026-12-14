"""Synthetic demo data. Every person, organization and figure here is invented.

Two cases run on the same engine: Nusrat (maternity leave, about 6 months) and Arif (study leave,
6 weeks). The leave type is never stored; it appears only in this comment.
"""

from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from shetu_api.db import Base
from shetu_api.models import (
    Availability,
    Leave,
    Person,
    Role,
)
from shetu_api.seed_history import seed_history

NGO = "Shapla Development Foundation (synthetic)"
UNI = "Meghna University (synthetic)"

PEOPLE = [
    (
        "nusrat",
        "Nusrat Jahan",
        "Senior Executive, Finance and Grants",
        "Finance",
        NGO,
        Role.EMPLOYEE,
        ["donor reporting", "reconciliation", "VAT and TDS"],
    ),
    (
        "rafiq",
        "Rafiq Ahmed",
        "Head of Finance",
        "Finance",
        NGO,
        Role.MANAGER,
        ["finance management"],
    ),
    (
        "karim",
        "Karim Hossain",
        "Accounts Officer",
        "Finance",
        NGO,
        Role.COVER,
        ["reconciliation", "vendor payments", "VAT and TDS"],
    ),
    (
        "sumaiya",
        "Sumaiya Akter",
        "Finance Officer",
        "Finance",
        NGO,
        Role.COVER,
        ["petty cash", "payroll", "field office accounts"],
    ),
    (
        "tanvir",
        "Tanvir Rahman",
        "Grants Officer",
        "Grants",
        NGO,
        Role.COVER,
        ["donor reporting", "grant compliance", "audit preparation"],
    ),
    ("farzana", "Farzana Haque", "HR Manager", "People", NGO, Role.HR, []),
    (
        "arif",
        "Arif Hasan",
        "Lecturer, Computer Science and Engineering",
        "CSE",
        UNI,
        Role.EMPLOYEE,
        ["software engineering", "lab systems"],
    ),
    ("selina", "Dr. Selina Kabir", "Head of Department, CSE", "CSE", UNI, Role.MANAGER, []),
    # HR is scoped to its own organization, so each organization needs its own, and a plan prepared
    # by a head of department has someone independent to approve it (rule R12).
    ("nasrin", "Nasrin Akter", "HR Officer, Registrar's Office", "Registrar", UNI, Role.HR, []),
    (
        "mehedi",
        "Mehedi Hasan",
        "Lecturer, CSE",
        "CSE",
        UNI,
        Role.COVER,
        ["databases", "lab systems"],
    ),
    (
        "ritu",
        "Ritu Chowdhury",
        "Senior Lecturer, CSE",
        "CSE",
        UNI,
        Role.COVER,
        ["thesis supervision", "exam committee"],
    ),
]

# Highest amount (Tk) each person may approve or sign. Anyone not listed cannot sign (rule R10).
SIGNING_LIMITS = {
    "rafiq": 1_000_000,
    "nusrat": 200_000,
    "arman": 300_000,
    "karim": 100_000,
    "imran": 100_000,
    "farhana": 100_000,
    "sumaiya": 50_000,
    "mahmud": 50_000,
}

NUSRAT_JD = """Senior Executive, Finance and Grants
- Prepare monthly financial statements for the programme budget.
- Approve vendor payments up to Tk 2,00,000 and maintain payment records.
- Prepare quarterly donor financial reports.
- Monitor budget against actuals and flag variances to the Head of Finance.
- Support annual external audit."""

ARIF_JD = """Lecturer, CSE
- Teach two undergraduate courses per trimester (Software Engineering, Software Engineering Lab).
- Hold weekly office hours.
- Set and grade assessments for assigned courses.
- Supervise final-year projects as assigned."""


def ensure_people(session: Session) -> int:
    """Add any demo person that is missing, and never change one that exists. A database seeded
    before a person was added to PEOPLE gets them on the next start, without a reset."""
    have = set(session.scalars(select(Person.id)))
    added = 0
    for pid, name, title, team, org, role, skills in PEOPLE:
        if pid not in have:
            session.add(
                Person(
                    id=pid,
                    name=name,
                    job_title=title,
                    team=team,
                    organization=org,
                    role=role,
                    skills=skills,
                )
            )
            added += 1
    if added:
        session.commit()
    return added


def seed(session: Session) -> bool:
    """Insert demo data if the database is empty. Returns True if it seeded."""
    if session.scalar(select(Person.id).limit(1)) is not None:
        return False
    for pid, name, title, team, org, role, skills in PEOPLE:
        session.add(
            Person(
                id=pid,
                name=name,
                job_title=title,
                team=team,
                organization=org,
                role=role,
                skills=skills,
            )
        )
    session.flush()

    start = date.today() + timedelta(days=26)
    session.add(
        Leave(
            id="leave-nusrat",
            employee_id="nusrat",
            manager_id="rafiq",
            starts_on=start,
            ends_on=start + timedelta(weeks=25),
            job_description=NUSRAT_JD,
        )
    )
    arif_start = date.today() + timedelta(days=40)
    session.add(
        Leave(
            id="leave-arif",
            employee_id="arif",
            manager_id="selina",
            starts_on=arif_start,
            ends_on=arif_start + timedelta(weeks=6) - timedelta(days=1),
            job_description=ARIF_JD,
        )
    )
    session.flush()
    # Sumaiya and Tanvir have answered lately. Karim's answer is old and he already covers for
    # Farhana (seed_history), so Shetu asks how much he can spare in total.
    for pid, hours in (("sumaiya", 5.0), ("tanvir", 6.0)):
        session.add(
            Availability(
                leave_id="leave-nusrat",
                person_id=pid,
                hours_per_week=hours,
                answered_by_id="rafiq",
                answered_on=date.today(),
            )
        )
    session.add(
        Availability(
            leave_id="leave-arif",
            person_id="ritu",
            hours_per_week=4.0,
            answered_by_id="selina",
            answered_on=date.today(),
        )
    )
    seed_history(session)
    for pid, limit in SIGNING_LIMITS.items():
        person = session.get(Person, pid)
        if person is not None:
            person.signing_limit = limit
    session.commit()
    return True


def reset(session: Session) -> None:
    """Delete every row and seed the demo again. Used before a live demo."""
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(delete(table))
    session.flush()
    session.expunge_all()
    seed(session)
