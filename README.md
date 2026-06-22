# Search Typeahead Service

A small, self-contained typeahead backend. It takes search prefixes and returns popular matching queries, records searches in batches, and slowly fades old counts overnight.

Built with **FastAPI**, **Redis** sharded by a consistent hash ring, and **SQLite** in WAL mode.

## What it does

- **Suggestions** — `GET /suggest?q=iph` returns the top 10 queries starting with that prefix.
- **Search recording** — `POST /search` queues a search event; a background worker batches writes to SQLite and invalidates affected cache keys.
- **Trending** — `GET /trending` surfaces the most popular queries right now.
- **Decay** — Once a day all counts are multiplied by 0.9 so old trends fade.
- **Metrics** — `GET /metrics` exposes latency p95, cache hit rate, DB counters, and batch write efficiency.

## Run it

### With Docker (recommended)

```bash
docker-compose up --build
```

Then open [http://localhost:8000](http://localhost:8000). The first start seeds 200,000 synthetic queries into `data/queries.db` inside a Docker volume; later restarts reuse it.

Smoke test:

```bash
curl http://localhost:8000/health
curl "http://localhost:8000/suggest?q=iph"
```

### Without Docker

Start Redis yourself, then run the app directly:

```bash
docker-compose up -d redis-1 redis-2 redis-3 redis-4

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python scripts/load_data.py          # creates data/queries.db
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

### Environment variables

| Variable | Default | What it controls |
|---|---|---|
| `SEED_MIN_ROWS` | `200000` | Rows to synthesize when seeding an empty DB |
| `DATABASE_PATH` | `/app/data/queries.db` | SQLite file path |
| `REDIS_1_HOST` … `REDIS_4_HOST` | `redis-1` … `redis-4` | Redis service hostnames |

## API

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Search UI |
| `/health` | GET | Liveness |
| `/suggest` | GET | Top-10 prefix suggestions (`?q=prefix`) |
| `/search` | POST | Record a search (`{"query": "..."}`) |
| `/trending` | GET | Trending queries (`?limit=N`) |
| `/cache/debug` | GET | Cache routing for a prefix |
| `/metrics` | GET | Latency, cache, DB, and batch metrics |

## How it fits together

The browser talks to FastAPI. Suggestions first hit a Redis node chosen by a consistent hash ring; on a miss the prefix is loaded from SQLite and cached. Searches are queued, aggregated by a background worker, and flushed in one SQLite upsert. A second background task decays counts nightly and flushes the cache.

For the full design rationale see [architecture.md](architecture.md).

## Why this shape

- **SQLite + WAL** keeps the system zero-config and readable while writes happen in batches.
- **Redis with consistent hashing** splits the prefix cache across four independent nodes without a cluster manager.
- **Per-prefix `asyncio.Lock`** prevents a thundering herd when a popular prefix is cold.
- **Lazy invalidation** means stale cache entries are simply deleted; the next request repopulates them.
- **Nightly decay** matches a cron-style "night script" rather than complicating every write with an EMA.

## Project layout

```
src/
├── main.py                 # app lifespan, middleware, router wiring
├── config.py               # Redis nodes, batch/cache/decay constants
├── database.py             # SQLite schema and queries
├── metrics.py              # in-process counters and latency window
├── middleware/latency.py   # request timing
├── cache/
│   ├── consistent_hash.py  # MD5 ring with virtual nodes
│   └── cache_manager.py    # Redis client routing and fill logic
├── services/
│   ├── batch_worker.py     # queued search writer
│   └── decay_scheduler.py  # nightly count decay
├── routers/                # /suggest, /search, /trending, /cache/debug, /metrics
└── static/                 # UI assets
scripts/load_data.py        # synthetic query generator
tests/                      # pytest suite
```

## Data

`scripts/load_data.py` builds 200,000 synthetic queries by default. You can point it at a CSV:

```bash
python scripts/load_data.py --csv data/queries.csv --min-rows 200000
```

`data/queries.db` is generated locally and ignored by git.

## Tests

```bash
pytest tests/ -v
```

## Further reading

- [architecture.md](architecture.md) — request flows, why a trie was rejected, and how the cache ring works.
