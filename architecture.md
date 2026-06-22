# Architecture

## Overview

This is a read-heavy typeahead service. The source of truth is SQLite; Redis is the expected cache layer, but the service keeps working if Redis is unavailable by serving suggestions directly from SQLite.

Three things run continuously inside the FastAPI lifespan:

1. **HTTP API** — handles `/suggest`, `/search`, `/trending`, `/cache/debug`, `/metrics`, and the static UI.
2. **Batch worker** — drains an `asyncio.Queue` of search events, aggregates them, and flushes to SQLite.
3. **Decay scheduler** — once per day multiplies every query count by 0.9 and flushes the suggestion cache.

## System diagram

```mermaid
flowchart TB
    subgraph Browser
        Input[Search input + debounce]
        Dropdown[Suggestions dropdown]
        TrendingPanel[Trending panel]
    end

    subgraph FastAPI
        MW[Latency middleware]
        Suggest[GET /suggest]
        Search[POST /search]
        TrendingAPI[GET /trending]
        Debug[GET /cache/debug]
        Metrics[GET /metrics]

        Queue[asyncio.Queue]
        Worker[Batch worker]
        Decay[Decay scheduler]

        Ring[Consistent hash ring]
        SQLite[(SQLite + WAL)]
    end

    subgraph RedisNodes[Redis cache layer]
        R1[redis-1 :6379]
        R2[redis-2 :6380]
        R3[redis-3 :6381]
        R4[redis-4 :6382]
    end

    Input --> MW --> Suggest
    MW --> Search --> Queue --> Worker --> SQLite
    Worker --> Ring --> RedisNodes
    Suggest --> Ring --> RedisNodes
    Suggest -.miss.-> SQLite
    Decay --> SQLite
    Decay --> Ring --> RedisNodes
    Metrics --> SQLite
```

## Request flows

### Suggest: `GET /suggest?q=iph`

1. Reject empty or whitespace-only prefixes (`MIN_PREFIX_LENGTH = 1`).
2. Hash the prefix to pick a Redis node.
3. If the key exists in Redis, return it.
4. On a miss, lock the prefix to prevent a thundering herd.
5. Re-check Redis under the lock, then load from SQLite with `LIKE 'iph%'` using the prefix index.
6. Write the result back to Redis with a TTL, then return it.

If Redis is down, the Redis steps log warnings and the request falls through to SQLite.

### Search: `POST /search`

1. Validate and strip the query; reject empty strings.
2. Push `(query, 1)` onto the global queue and return `{"message": "Searched"}` immediately.
3. The batch worker aggregates events into a `dict[query, count]`.
4. When the buffer reaches 100 entries or 10 seconds pass, flush:
   - one SQLite `UPSERT` for all buffered queries
   - delete the prefix keys for those queries from Redis
5. On shutdown, any remaining buffered events are flushed before exit.

This turns many identical searches into a single DB write.

### Trending: `GET /trending?limit=10`

Reads `queries` ordered by `count DESC`. No cache layer here; the dataset is small enough that SQLite serves it directly.

### Decay

Every 24 hours:

```sql
UPDATE queries
SET count = CAST(count * 0.9 AS INTEGER)
WHERE count > 0;
```

Then all suggestion cache keys are deleted so the next requests rebuild rankings from the decayed counts.

## Design decisions

### Why not a trie?

A prefix trie is the textbook autocomplete structure, but we deliberately avoided it:

- **Persistence** — The database already holds 200K+ rows. Maintaining a separate in-memory trie duplicates state and complicates restarts.
- **Sharding** — Consistent hashing maps short prefix keys to independent Redis nodes. A trie would need either a single hot instance or a complex partitioning scheme.
- **Writes** — Each search would walk and update many trie nodes. Batched SQLite upserts plus lazy invalidation are simpler and match the intended offline/night-script pattern.
- **Scale** — At this demo size an indexed `LIKE 'prefix%'` query is fast enough; the non-empty prefix gate prevents unbounded scans.

The trade-off is that a cold cache miss is slower than a hot trie, but repeated prefixes are cached and protected by locks.

### Consistent hashing

Four standalone Redis instances are treated as a distributed cache, not as a managed Redis Cluster. A ring with 150 virtual nodes per physical node maps each prefix to exactly one instance.

Benefits:

- Same prefix always routes to the same node, giving predictable hit rates.
- Adding or removing a node only remaps about 1/N of the keys.
- Virtual nodes spread load evenly.
- The client chooses the node directly, so no proxy or coordinator is required.

Example: `get_node("iph")` may return `redis-2`, so the key `suggest:iph` lives there. Invalidation deletes `suggest:i`, `suggest:ip`, `suggest:iph`, etc., on their assigned nodes.

### SQLite schema

```sql
PRAGMA journal_mode = WAL;

CREATE TABLE queries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT UNIQUE NOT NULL COLLATE NOCASE,
    count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_queries_prefix ON queries(query COLLATE NOCASE);
```

`COLLATE NOCASE` makes `query` case-insensitive for both uniqueness and prefix matching. The `LIKE` escape logic treats `%` and `_` as literals.

### Metrics

`GET /metrics` returns a snapshot of:

| Metric | Source |
|---|---|
| `latency_ms.p95` | Rolling 1000-sample window from the latency middleware |
| `cache.hit_rate` | `hits / (hits + misses)` from `CacheManager` |
| `database.reads` / `database.writes` | Counters around SQLite queries |
| `batch.search_events` | Incremented on every `POST /search` |
| `batch.write_reduction_ratio` | `search_events / db_writes` |

### Background task lifecycle

Both background tasks are created during app startup and cancelled on shutdown. The batch worker drains its queue and flushes any remaining buffer before exiting; uncaught exceptions are logged.

## Dataset

See the README for how to generate or import query data. The default development path uses 200,000 synthetic rows; a larger real-world corpus can be imported via `scripts/load_data.py`.
