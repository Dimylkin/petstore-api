from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.app import main


async def test_lifespan_keeps_application_running_when_redis_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    redis_client = MagicMock()
    redis_client.create = MagicMock()
    redis_client.check_connection = AsyncMock(side_effect=ConnectionError("redis down"))
    redis_client.close = AsyncMock()

    monkeypatch.setattr(main, "RedisClient", MagicMock(return_value=redis_client))

    async with main.lifespan(MagicMock()):
        pass

    redis_client.create.assert_called_once_with()
    redis_client.check_connection.assert_awaited_once_with()
    redis_client.close.assert_awaited_once_with()
