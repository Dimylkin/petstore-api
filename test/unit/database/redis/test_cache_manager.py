from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

from fastapi import Response, status

from src.database.redis.cache_manager import CacheManager


def _cache_dao(*, cached: bytes | str | None = None) -> MagicMock:
    dao = MagicMock()
    dao.get = AsyncMock(return_value=cached)
    dao.set_value = AsyncMock(return_value=True)
    dao.sadd = AsyncMock()
    dao.ttl = AsyncMock(return_value=-2)
    dao.expire = AsyncMock()
    dao.keys = AsyncMock(return_value=[])
    dao.smembers = AsyncMock(return_value=set())
    dao.delete_many = AsyncMock()
    dao.delete = AsyncMock()
    return dao


class TestCacheManagerCache:
    async def test_cache_miss_calls_method_and_stores_value_with_index(self) -> None:
        manager = CacheManager()
        dao = _cache_dao()
        manager._get_cache_dao = MagicMock(return_value=dao)  # type: ignore[method-assign]
        original = AsyncMock(return_value={"id": 17, "name": "Barsik"})

        async def load(entity_id: int) -> dict[str, object]:
            return await original(entity_id)

        cached_load = manager.cache(ttl=300, entity="pet", id_param="entity_id")(load)

        result = await cached_load(17)

        assert result == {"id": 17, "name": "Barsik"}
        original.assert_awaited_once_with(17)
        cache_key = manager.key_maker.make_key(load, (17,), {})
        dao.set_value.assert_awaited_once_with(
            cache_key,
            json.dumps(result).encode("utf-8"),
            300,
        )
        dao.sadd.assert_awaited_once_with("cache_index:pet:17", cache_key)
        dao.expire.assert_awaited_once_with("cache_index:pet:17", 300)

    async def test_cache_hit_deserializes_value_without_calling_method(self) -> None:
        manager = CacheManager()
        dao = _cache_dao(cached=b'{"id": 17, "tags": ["friendly"]}')
        manager._get_cache_dao = MagicMock(return_value=dao)  # type: ignore[method-assign]
        original = AsyncMock()

        async def load(entity_id: int) -> dict[str, object]:
            return await original(entity_id)

        result = await manager.cache(ttl=300, entity="pet", id_param="entity_id")(load)(17)

        assert result == {"id": 17, "tags": ["friendly"]}
        original.assert_not_awaited()
        dao.set_value.assert_not_awaited()
        dao.sadd.assert_not_awaited()

    async def test_cache_does_not_store_error_http_response(self) -> None:
        manager = CacheManager()
        dao = _cache_dao()
        manager._get_cache_dao = MagicMock(return_value=dao)  # type: ignore[method-assign]
        response = Response(status_code=status.HTTP_404_NOT_FOUND)

        async def load(entity_id: int) -> Response:
            return response

        result = await manager.cache(ttl=300, entity="pet", id_param="entity_id")(load)(17)

        assert result is response
        dao.set_value.assert_not_awaited()
        dao.sadd.assert_not_awaited()

    async def test_cache_unavailable_redis_falls_back_to_original_method(self) -> None:
        manager = CacheManager()
        dao = _cache_dao()
        dao.get.side_effect = ConnectionError("redis unavailable")
        dao.set_value.side_effect = ConnectionError("redis unavailable")
        manager._get_cache_dao = MagicMock(return_value=dao)  # type: ignore[method-assign]
        original = AsyncMock(return_value={"id": 17})

        async def load(entity_id: int) -> dict[str, int]:
            return await original(entity_id)

        result = await manager.cache(ttl=300, entity="pet", id_param="entity_id")(load)(17)

        assert result == {"id": 17}
        original.assert_awaited_once_with(17)
        dao.set_value.assert_awaited_once()


class TestCacheManagerInvalidate:
    async def test_invalidate_removes_entity_and_search_cache_indexes(self) -> None:
        manager = CacheManager()
        dao = _cache_dao()
        dao.keys.return_value = [
            "cache_index:pet:17",
            "cache_index:pet:18",
            "cache_index:pet:cat",
            "cache_index:pet:all",
        ]
        dao.smembers.side_effect = [
            {"cache:detail:17", "cache:recommendations:17"},
            {"cache:search:cat"},
            {"cache:search:all"},
        ]
        manager._get_cache_dao = MagicMock(return_value=dao)  # type: ignore[method-assign]

        async def update(entity_id: int) -> dict[str, int]:
            return {"id": entity_id}

        result = await manager.invalidate(entity="pet", id_param="entity_id")(update)(17)

        assert result == {"id": 17}
        dao.keys.assert_awaited_once_with("cache_index:pet:*")
        assert dao.smembers.await_args_list[0].args == ("cache_index:pet:17",)
        assert dao.smembers.await_args_list[1].args == ("cache_index:pet:cat",)
        assert dao.smembers.await_args_list[2].args == ("cache_index:pet:all",)
        assert {call.args[0] for call in dao.delete.await_args_list} == {
            "cache_index:pet:17",
            "cache_index:pet:cat",
            "cache_index:pet:all",
        }
        assert all("cache_index:pet:18" not in call.args for call in dao.delete.await_args_list)

    async def test_invalidate_unavailable_redis_keeps_successful_result(self) -> None:
        manager = CacheManager()
        dao = _cache_dao()
        dao.keys.side_effect = ConnectionError("redis unavailable")
        manager._get_cache_dao = MagicMock(return_value=dao)  # type: ignore[method-assign]

        async def update(entity_id: int) -> dict[str, int]:
            return {"id": entity_id}

        result = await manager.invalidate(entity="pet", id_param="entity_id")(update)(17)

        assert result == {"id": 17}

    async def test_invalidate_does_not_touch_cache_after_error_http_response(self) -> None:
        manager = CacheManager()
        manager._get_cache_dao = MagicMock()  # type: ignore[method-assign]
        response = Response(status_code=status.HTTP_409_CONFLICT)

        async def update(entity_id: int) -> Response:
            return response

        result = await manager.invalidate(entity="pet", id_param="entity_id")(update)(17)

        assert result is response
        manager._get_cache_dao.assert_not_called()
