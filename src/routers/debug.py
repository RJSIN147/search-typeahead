"""GET /cache/debug endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from src.cache.cache_manager import CacheManager
from src.config import CACHE_KEY_PREFIX, MIN_PREFIX_LENGTH

router = APIRouter(prefix="/cache", tags=["debug"])


def _cache_manager(request: Request) -> CacheManager:
    return request.app.state.cache_manager


@router.get("/debug")
async def debug_cache(
    request: Request, prefix: str = ""
) -> dict[str, str | bool | int | None]:
    """Inspect which Redis node owns a prefix and whether the cache key is set."""
    prefix = prefix.lstrip()
    manager = _cache_manager(request)
    if len(prefix) < MIN_PREFIX_LENGTH:
        return {
            "prefix": prefix,
            "node": manager.get_node_for_prefix(prefix),
            "cache_key": f"{CACHE_KEY_PREFIX}{prefix}",
            "hit": False,
            "ttl_remaining": None,
        }
    return await manager.inspect_cache(prefix)
