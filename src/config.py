"""Application-wide configuration constants."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class RedisNode:
    """A single Redis cache node."""

    name: str
    host: str
    port: int


def _as_int(env_name: str, fallback: int) -> int:
    raw = os.getenv(env_name)
    return int(raw) if raw is not None else fallback


# Redis cluster nodes used by the consistent-hash cache layer.
REDIS_NODES: list[RedisNode] = [
    RedisNode(
        name="redis-1",
        host=os.getenv("REDIS_1_HOST", "localhost"),
        port=_as_int("REDIS_1_PORT", 6379),
    ),
    RedisNode(
        name="redis-2",
        host=os.getenv("REDIS_2_HOST", "localhost"),
        port=_as_int("REDIS_2_PORT", 6380),
    ),
    RedisNode(
        name="redis-3",
        host=os.getenv("REDIS_3_HOST", "localhost"),
        port=_as_int("REDIS_3_PORT", 6381),
    ),
    RedisNode(
        name="redis-4",
        host=os.getenv("REDIS_4_HOST", "localhost"),
        port=_as_int("REDIS_4_PORT", 6382),
    ),
]

# Background batch writer settings.
BATCH_SIZE: int = 100
BATCH_FLUSH_INTERVAL_SECONDS: float = 10.0

# Cache settings.
CACHE_TTL_SECONDS: int = 300
CACHE_KEY_PREFIX: str = "suggest:"

# Suggestion API behavior.
MIN_PREFIX_LENGTH: int = 1
SUGGESTION_LIMIT: int = 10

# Persistent storage.
DATABASE_PATH: str = os.getenv("DATABASE_PATH", "data/queries.db")

# Nightly decay scheduler.
DECAY_INTERVAL_SECONDS: float = 86400.0
DECAY_FACTOR: float = 0.9

# Trending API behavior.
TRENDING_LIMIT: int = 10

# Application server binding.
APP_HOST: str = "0.0.0.0"
APP_PORT: int = 8000
