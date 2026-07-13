from __future__ import annotations

from typing import Any

import redis.asyncio as redis

from src.settings.config import get_settings

logger_print = print  # простой вывод для учебного проекта


class RedisClient:
    """Singleton-клиент Redis.

    Создаётся один раз при старте приложения в lifespan,
    переиспользуется во всех компонентах через RedisClient().create().
    """

    _instance: RedisClient | None = None

    def __new__(cls, *args: Any, **kwargs: Any) -> RedisClient:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if hasattr(self, "_client") and self._client is not None:
            return
        self._client: redis.Redis | None = None

    def create(self) -> redis.Redis:
        """Создаёт клиент Redis (или возвращает уже существующий)."""
        if self._client is None:
            settings = get_settings()
            self._client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                decode_responses=True,
            )
        return self._client

    def get(self) -> redis.Redis:
        """Возвращает текущий клиент Redis. Создаёт при необходимости."""
        if self._client is None:
            return self.create()
        return self._client

    async def check_connection(self) -> None:
        """Проверяет соединение с Redis через PING."""
        client = self.create()
        try:
            await client.ping()  # type: ignore[misc]
            print("Redis connected")
        except Exception:
            print("Redis connection failed")
            raise

    async def close(self) -> None:
        """Закрывает соединение с Redis."""
        if self._client is not None:
            await self._client.aclose()
            await self._client.connection_pool.disconnect()
            self._client = None
            print("Redis connection closed")
