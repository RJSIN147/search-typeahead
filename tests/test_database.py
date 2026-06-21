"""Tests for the SQLite persistence layer."""

from pathlib import Path

import pytest

from src.database import (
    apply_decay,
    bulk_insert_queries,
    get_journal_mode,
    get_row_count,
    get_suggestions_by_prefix,
    get_trending_queries,
    init_db,
)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "queries.db"
    init_db(path)
    return path


def test_schema_initialization_creates_empty_table(db_path: Path) -> None:
    init_db(db_path)
    assert get_row_count(db_path) == 0
    assert get_journal_mode(db_path) == "wal"


def test_wal_journal_mode_is_enabled(db_path: Path) -> None:
    assert get_journal_mode(db_path) == "wal"


def test_bulk_insert_adds_rows(db_path: Path) -> None:
    inserted = bulk_insert_queries(
        [("iphone", 100_000), ("iphone 15", 85_000), ("java tutorial", 40_000)],
        db_path,
    )
    assert inserted == 3
    assert get_row_count(db_path) == 3


def test_bulk_insert_skips_existing_queries(db_path: Path) -> None:
    bulk_insert_queries([("iphone", 100)], db_path)
    inserted = bulk_insert_queries([("iphone", 200)], db_path)
    assert inserted == 0
    assert get_row_count(db_path) == 1


def test_bulk_insert_empty_list_is_noop(db_path: Path) -> None:
    assert bulk_insert_queries([], db_path) == 0
    assert get_row_count(db_path) == 0


def test_nocase_constraint_rejects_duplicate_casing(db_path: Path) -> None:
    assert bulk_insert_queries([("iPhone", 100)], db_path) == 1
    assert bulk_insert_queries([("iphone", 200)], db_path) == 0
    assert get_row_count(db_path) == 1


def test_suggestions_are_case_insensitive(db_path: Path) -> None:
    bulk_insert_queries([("iPhone 15", 500), ("android phone", 100)], db_path)
    results = get_suggestions_by_prefix("iph", db_path=db_path)
    assert results == [("iPhone 15", 500)]


def test_suggestions_escape_percent_literal(db_path: Path) -> None:
    bulk_insert_queries([("100% cotton", 50), ("100x zoom", 10)], db_path)
    results = get_suggestions_by_prefix("100%", db_path=db_path)
    assert results == [("100% cotton", 50)]


def test_suggestions_escape_underscore_literal(db_path: Path) -> None:
    bulk_insert_queries([("a_b test", 40), ("aab test", 5)], db_path)
    results = get_suggestions_by_prefix("a_b", db_path=db_path)
    assert results == [("a_b test", 40)]


def test_decay_multiplies_positive_counts(db_path: Path) -> None:
    bulk_insert_queries([("alpha", 1000), ("beta", 100), ("zero", 0)], db_path)

    updated = apply_decay(factor=0.9, db_path=db_path)

    assert updated == 2
    assert get_trending_queries(db_path=db_path) == [
        ("alpha", 900),
        ("beta", 90),
    ]


def test_trending_is_ordered_by_count_descending(db_path: Path) -> None:
    bulk_insert_queries(
        [("low", 10), ("high", 500), ("mid", 100)],
        db_path,
    )

    assert get_trending_queries(limit=2, db_path=db_path) == [
        ("high", 500),
        ("mid", 100),
    ]
