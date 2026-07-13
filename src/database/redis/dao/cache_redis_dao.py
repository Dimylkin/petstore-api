from __future__ import annotations

import redis.asyncio as redis


class CacheRedisDAO:
    """DAO для работы с Redis-кешем.

    Инкапсулирует все операции с Redis: get, set, delete, set-операции.
    Используется в CacheManager для хранения и инвалидации кеша.
    """

    def __init__(self, redis_client: redis.Redis) -> None:
        """
        Инициализирует DAO для работы с Redis.

        Args:
            redis_client: Экземпляр Redis-клиента.
        """
        self._client: redis.Redis = redis_client

    async def get(self, key: str) -> bytes | str | None:
        """
        Получает значение из Redis по ключу.

        Args:
            key: Ключ Redis.

        Returns:
            Значение из Redis или None.
        """
        return await self._client.get(key)

    async def set_value(self, key: str, value: bytes | str, ttl: int) -> bool | None:
        """
        Сохраняет значение в Redis с TTL.

        Args:
            key: Ключ Redis.
            value: Сериализованное значение.
            ttl: Время жизни в секундах.

        Returns:
            Результат Redis set или None.
        """
        return await self._client.set(key, value, ex=ttl)

    async def delete(self, key: str) -> None:
        """
        Удаляет ключ из Redis.

        Args:
            key: Ключ Redis.
        """
        await self._client.delete(key)

    async def delete_many(self, keys: list[str]) -> None:
        """
        Удаляет несколько ключей из Redis.

        Args:
            keys: Список ключей Redis.
        """
        await self._client.delete(*keys)

    async def sadd(self, index_key: str, cache_key: str) -> None:
        """
        Добавляет cache_key в индексный set.

        Args:
            index_key: Ключ индексного множества.
            cache_key: Ключ кеша.
        """
        await self._client.sadd(index_key, cache_key)  # type: ignore[misc]

    async def smembers(self, index_key: str) -> set[str]:
        """
        Получает множество значений из Redis set.

        Args:
            index_key: Ключ множества.

        Returns:
            Множество строковых ключей.
        """
        return await self._client.smembers(index_key)  # type: ignore[misc]

    async def ttl(self, key: str) -> int:
        """
        Получает TTL ключа в Redis.

        Args:
            key: Ключ Redis.

        Returns:
            TTL ключа в секундах (-1 если без TTL, -2 если не существует).
        """
        return await self._client.ttl(key)

    async def expire(self, key: str, ttl: int) -> None:
        """
        Устанавливает TTL на существующий ключ Redis.

        Args:
            key: Ключ Redis.
            ttl: Время жизни в секундах.
        """
        await self._client.expire(key, ttl)

    async def keys(self, pattern: str) -> list[str]:
        """
        Находит все ключи, соответствующие шаблону pattern.

        Args:
            pattern: Шаблон поиска.

        Returns:
            Список найденных ключей.
        """
        return await self._client.keys(pattern)  # type: ignore[misc]

