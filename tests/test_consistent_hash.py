"""Tests for the consistent hash ring used to route cache keys."""

from collections import Counter

import pytest

from src.cache.consistent_hash import ConsistentHashRing
from src.config import REDIS_NODES

NODES = [node.name for node in REDIS_NODES]


@pytest.fixture
def ring() -> ConsistentHashRing:
    return ConsistentHashRing(NODES)


def test_node_assignment_is_stable(ring: ConsistentHashRing) -> None:
    first = ring.get_node("iph")
    for _ in range(100):
        assert ring.get_node("iph") == first


def test_node_is_one_of_the_configured_names(ring: ConsistentHashRing) -> None:
    assert ring.get_node("iph") in NODES


def test_distribution_is_balanced_across_nodes(ring: ConsistentHashRing) -> None:
    keys = [f"prefix-{index}" for index in range(10_000)]
    counts = Counter(ring.get_node(key) for key in keys)

    assert set(counts) == set(NODES)

    values = list(counts.values())
    average = sum(values) / len(NODES)
    spread = max(values) - min(values)
    assert spread < 0.2 * average


def test_empty_node_list_is_rejected() -> None:
    with pytest.raises(ValueError, match="At least one node"):
        ConsistentHashRing([])
