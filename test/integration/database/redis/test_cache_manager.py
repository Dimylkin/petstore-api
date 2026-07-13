from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

import redis.asyncio as redis

from src.database.redis.cache_manager import CacheManager
from src.database.redis.dao.cache_redis_dao import CacheRedisDAO


def _manager(redis_client: redis.Redis) -> CacheManager:
    manager = CacheManager()
    manager._get_cache_dao = MagicMock(  # type: ignore[method-assign]
        return_value=CacheRedisDAO(redis_client),
    )
    return manager


class TestCacheManagerWithRedis:
    async def test_cache_miss_then_hit_persists_serialized_value_and_index(
        self,
        redis_client: redis.Redis,
    ) -> None:
        manager = _manager(redis_client)
        original = AsyncMock(return_value={"id": 23, "name": "Murka"})

        async def load(entity_id: int) -> dict[str, object]:
            return await original(entity_id)

        cached_load = manager.cache(ttl=30, entity="pet", id_param="entity_id")(load)
        cache_key = manager.key_maker.make_key(load, (23,), {})

        miss_result = await cached_load(23)
        hit_result = await cached_load(23)

        assert miss_result == {"id": 23, "name": "Murka"}
        assert hit_result == miss_result
        original.assert_awaited_once_with(23)
        assert await redis_client.get(cache_key) == '{"id": 23, "name": "Murka"}'
        assert await redis_client.smembers("cache_index:pet:23") == {cache_key}
        assert 0 < await redis_client.ttl(cache_key) <= 30
        assert 0 < await redis_client.ttl("cache_index:pet:23") <= 30

    async def test_cache_key_and_index_expire_after_short_ttl(
        self,
        redis_client: redis.Redis,
    ) -> None:
        manager = _manager(redis_client)

        async def load(entity_id: int) -> dict[str, int]:
            return {"id": entity_id}

        cached_load = manager.cache(ttl=1, entity="pet", id_param="entity_id")(load)
        cache_key = manager.key_maker.make_key(load, (31,), {})
        await cached_load(31)

        assert await redis_client.exists(cache_key) == 1
        assert await redis_client.exists("cache_index:pet:31") == 1

        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if not await redis_client.exists(cache_key) and not await redis_client.exists(
                "cache_index:pet:31",
            ):
                break
            await asyncio.sleep(0.05)
        else:
            raise AssertionError("cache key and index did not expire before deadline")

        assert await redis_client.exists(cache_key) == 0
        assert await redis_client.exists("cache_index:pet:31") == 0

    async def test_invalidate_removes_entity_search_keys_and_index_sets(
        self,
        redis_client: redis.Redis,
    ) -> None:
        manager = _manager(redis_client)

        await redis_client.set("cache:detail:41", '{"id": 41}', ex=30)
        await redis_client.set("cache:search:cats", "[]", ex=30)
        await redis_client.set("cache:detail:42", '{"id": 42}', ex=30)
        await redis_client.sadd("cache_index:pet:41", "cache:detail:41")
        await redis_client.sadd("cache_index:pet:cat", "cache:search:cats")
        await redis_client.sadd("cache_index:pet:42", "cache:detail:42")

        async def update(entity_id: int) -> dict[str, int]:
            return {"id": entity_id}

        result = await manager.invalidate(entity="pet", id_param="entity_id")(update)(41)

        assert result == {"id": 41}
        assert await redis_client.exists("cache:detail:41") == 0
        assert await redis_client.exists("cache:search:cats") == 0
        assert await redis_client.exists("cache_index:pet:41") == 0
        assert await redis_client.exists("cache_index:pet:cat") == 0
        assert await redis_client.get("cache:detail:42") == '{"id": 42}'
        assert await redis_client.smembers("cache_index:pet:42") == {"cache:detail:42"}
