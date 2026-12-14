"""One return decision per duty: the migration may merge copies, never choose between answers."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text

BEFORE, AFTER = "e6b2d8f4a1c7", "f1a7c3d9e5b8"
PG = os.environ.get("SHETU_TEST_POSTGRES_URL", "")
Row = tuple[str, str, str, str | None, str, bool | None, str | None]
COLUMNS = "id, duty_id, outcome, holder_id, note, employee_agreed, phase_until"


@pytest.fixture(
    params=[
        "sqlite",
        pytest.param("postgresql", marks=pytest.mark.skipif(not PG, reason="needs PostgreSQL")),
    ]
)
def old(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Engine]:
    """A database of the version before, with one leave and two duties."""
    from shetu_api import config

    url, admin = f"sqlite:///{(tmp_path / 'old.db').as_posix()}", None
    if request.param == "postgresql":
        monkeypatch.setenv("SHETU_DATABASE_URL", PG)
        config.get_settings.cache_clear()
        admin = create_engine(config.get_settings().database_url, isolation_level="AUTOCOMMIT")
        with admin.connect() as c:
            c.execute(text("drop database if exists return_items_test with (force)"))
            c.execute(text("create database return_items_test"))
        url = PG.rsplit("/", 1)[0] + "/return_items_test"
    monkeypatch.setenv("SHETU_DATABASE_URL", url)
    config.get_settings.cache_clear()
    command.upgrade(Config("alembic.ini"), BEFORE)
    engine = create_engine(config.get_settings().database_url)
    with engine.begin() as c:
        for p in ("boss", "emp", "ann"):
            c.execute(
                text(
                    "insert into people (id, name, job_title, team, organization, role, skills)"
                    " values (:p, :p, 'x', 'x', 'x', 'cover', '[]')"
                ),
                {"p": p},
            )
        c.execute(
            text(
                "insert into leaves (id, employee_id, manager_id, starts_on, ends_on,"
                " handback_days, status, job_description, created_at) values ('l', 'emp', 'boss',"
                " '2026-06-01', '2026-12-01', 14, 'returning', '', '2026-05-01')"
            )
        )
        for d in ("d1", "d2"):
            c.execute(
                text(
                    "insert into duties (id, leave_id, position, title, detail, frequency,"
                    " hours_per_week, evidence, source, confirmed) values (:d, 'l', 0, :d, '',"
                    " 'weekly', 1, 'said', 'interview', true)"
                ),
                {"d": d},
            )
    yield engine
    engine.dispose()
    if admin is not None:
        with admin.connect() as c:
            c.execute(text("drop database return_items_test with (force)"))
        admin.dispose()
    config.get_settings.cache_clear()


def _add(engine: Engine, *rows: Row) -> None:
    with engine.begin() as c:
        for r in rows:
            c.execute(
                text(
                    f"insert into return_items (leave_id, {COLUMNS})"
                    " values ('l', :a, :b, :c, :d, :e, :f, :g)"
                ),
                dict(zip("abcdefg", r, strict=True)),
            )


def _state(engine: Engine) -> tuple[str, list[tuple[object, ...]]]:
    with engine.connect() as c:
        version = c.execute(text("select version_num from alembic_version")).scalar_one()
        rows = c.execute(text(f"select {COLUMNS} from return_items order by id")).all()
    return version, [tuple(r) for r in rows]


def _upgrade() -> None:
    command.upgrade(Config("alembic.ini"), AFTER)


ONE: Row = ("a", "d1", "returns", None, "Unchanged.", True, None)
TWO: Row = ("b", "d2", "stays_with_cover", "ann", "Agreed in May.", True, None)


def test_clean_decisions_are_left_alone(old: Engine) -> None:
    _add(old, ONE, TWO)
    before = _state(old)[1]
    _upgrade()
    assert _state(old) == (AFTER, before)


def test_copies_of_one_decision_become_one(old: Engine) -> None:
    _add(old, TWO, ("c", *TWO[1:]), ("a2", *TWO[1:]), ONE)
    kept = [r for r in _state(old)[1] if r[0] in ("a", "a2")]
    _upgrade()
    assert _state(old) == (AFTER, kept)  # the lowest id of equal rows: always the same one


@pytest.mark.parametrize(
    "other",
    [
        ("stays_with_cover", "ann", "Agreed in May.", False, None),
        ("stays_with_cover", "ann", "Agreed in May.", None, None),
        ("stays_with_cover", "boss", "Agreed in May.", True, None),
        ("stays_with_cover", "ann", "Agreed in June.", True, None),
        ("returns", "ann", "Agreed in May.", True, None),
        ("stays_with_cover", "ann", "Agreed in May.", True, "2027-01-01"),
    ],
)
def test_two_different_decisions_stop_the_migration_and_both_stay(
    old: Engine, other: tuple[str, str | None, str, bool | None, str | None]
) -> None:
    _add(old, ONE, TWO, ("c", "d2", *other))
    before = _state(old)
    with pytest.raises(RuntimeError, match="d2") as stopped:
        _upgrade()
    assert "d1" not in str(stopped.value) and "Agreed" not in str(stopped.value)
    assert _state(old) == before
    with old.begin() as c:  # a person decides, then the same command goes through
        c.execute(text("delete from return_items where id = 'c'"))
    _upgrade()
    assert _state(old)[0] == AFTER
