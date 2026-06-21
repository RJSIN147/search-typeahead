"""Tests for in-process metrics collection."""

from __future__ import annotations

import pytest

from src.metrics import (
    get_metrics_snapshot,
    record_batch_flush,
    record_db_read,
    record_db_write,
    record_latency,
    record_search_event,
    reset_metrics,
)


@pytest.fixture(autouse=True)
def _clean_metrics() -> None:
    reset_metrics()
    yield
    reset_metrics()


def test_snapshot_reflects_recorded_values() -> None:
    for value in (10.0, 20.0, 30.0, 40.0, 100.0):
        record_latency(value / 1000.0)
    record_db_read(2)
    record_db_write(1)
    record_search_event(5)
    record_batch_flush(1)

    snapshot = get_metrics_snapshot(cache_hits=3, cache_misses=1)

    assert snapshot["latency_ms"]["samples"] == 5
    assert snapshot["latency_ms"]["p95"] == 100.0
    assert snapshot["cache"]["hits"] == 3
    assert snapshot["cache"]["misses"] == 1
    assert snapshot["cache"]["hit_rate"] == 0.75
    assert snapshot["database"]["reads"] == 2
    assert snapshot["database"]["writes"] == 1
    assert snapshot["batch"]["search_events"] == 5
    assert snapshot["batch"]["flushes"] == 1
    assert snapshot["batch"]["queries_written"] == 1
    assert snapshot["batch"]["write_reduction_ratio"] == 5.0


def test_rates_are_none_without_samples() -> None:
    snapshot = get_metrics_snapshot()

    assert snapshot["latency_ms"]["p95"] is None
    assert snapshot["cache"]["hit_rate"] is None
    assert snapshot["batch"]["write_reduction_ratio"] is None
