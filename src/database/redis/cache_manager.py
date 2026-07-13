import inspect
import json
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar, cast

from fastapi import Response, status

from src.database.redis.dao.cache_redis_dao import CacheRedisDAO
from src.database.redis.encoder import CustomEncoder
from src.database.redis.key_maker import KeyMaker
from src.database.redis.redis_client import RedisClient

P = ParamSpec("P")
R = TypeVar("R")


class CacheManager:
    """Менеджер кеширования на основе Redis.

    Предоставляет два декоратора:
    - `cache` — кеширует результат функции в Redis
    - `invalidate` — инвалидирует кеш после изменения данных

    Использует cache_index для связи entity_id ↔ cache keys,
    что позволяет быстро инвалидировать все записи одной сущности.
    """

    def __init__(self) -> None:
        self.key_maker: KeyMaker = KeyMaker()

    def _get_entity_id(
        self,
        func: Callable[P, Awaitable[R]],
        id_param: str,
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> int | str | None:
        """
        Извлекает значение параметра id_param из аргументов функции.

        Нужно для:
        - построения cache_index
        - последующей инвалидации кеша

        Работает независимо от того, передан параметр
        позиционно или именованно.
        """
        signature = inspect.signature(func)
        bound = signature.bind_partial(*args, **kwargs)
        bound.apply_defaults()

        params: dict[str, Any] = dict(bound.arguments)
        value = params.get(id_param)

        return value if isinstance(value, (int, str)) else None

    def _get_cache_dao(self) -> CacheRedisDAO:
        """
        Создаёт DAO для работы с Redis.

        Клиент Redis берётся из RedisClient singleton,
        который должен быть инициализирован в lifespan.
        """
        redis_client = RedisClient().create()
        return CacheRedisDAO(redis_client)

    def cache(
        self,
        ttl: int,
        entity: str,
        id_param: str,
        exclude: tuple[str, ...] | None = None,
        key_prefix: str | None = None,
    ) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[Any]]]:
        """
        Декоратор для кеширования результатов функции.

        Алгоритм работы:

        1. Строится детерминированный cache key
        2. Проверяется наличие значения в Redis
        3. Если значение есть → возвращается кеш
        4. Если нет → вызывается функция
        5. Результат сохраняется в Redis

        Дополнительно создаётся cache_index:

            cache_index:{entity}:{entity_id}

        В нём хранится список cache keys,
        связанных с конкретной сущностью.

        Это позволяет быстро инвалидировать кеш.

        Args:
            ttl: Время жизни кеша в секундах.
            entity: Имя сущности для индексирования (например "pet").
            id_param: Имя параметра функции с ID сущности.
            exclude: Параметры, исключаемые из cache key.
            key_prefix: Пользовательский префикс ключа.
        """
        exclude = exclude or ()

        def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[Any]]:
            @wraps(func)
            async def wrapper(*args: P.args, **kwargs: P.kwargs) -> Any:
                cache_dao = self._get_cache_dao()

                key = self.key_maker.make_key(
                    func=func,
                    args=args,
                    kwargs=kwargs,
                    exclude=exclude,
                    key_prefix=key_prefix,
                )

                try:
                    cached = await cache_dao.get(key)
                except Exception as e:
                    print(f"[cache] read failed key={key} err={e}")
                    cached = None

                if cached is not None:
                    print(f"[cache] HIT key={key}")
                    if isinstance(cached, bytes):
                        cached = cached.decode("utf-8")
                    return json.loads(cached)

                print(f"[cache] MISS key={key}")

                entity_id = self._get_entity_id(func, id_param, *args, **kwargs)

                result = await func(*args, **kwargs)

                if isinstance(result, Response) and result.status_code != status.HTTP_200_OK:
                    return result

                try:
                    serialized = json.dumps(
                        result,
                        cls=CustomEncoder,
                    ).encode("utf-8")

                    await cache_dao.set_value(key, serialized, ttl)

                    idx_val = entity_id if entity_id is not None else "all"
                    index_key = f"cache_index:{entity}:{idx_val}"
                    await cache_dao.sadd(index_key, key)
                    
                    # Индексный ключ должен жить не дольше, чем сам кэш.
                    # expire устанавливается только если текущий TTL индекса
                    # меньше TTL нового кэш-ключа (чтобы не обнулять индекс раньше времени).
                    current_ttl = await cache_dao.ttl(index_key)
                    if current_ttl < ttl:
                        await cache_dao.expire(index_key, ttl)

                    print(f"[cache] STORED key={key} entity_id={idx_val}")

                except Exception as e:
                    print(f"[cache] store failed key={key} err={e}")

                return result

            return wrapper

        return decorator

    def invalidate(
        self,
        entity: str,
        id_param: str,
    ) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
        """
        Декоратор для инвалидации кеша после изменения данных.

        Алгоритм:

        1. Выполняется оригинальная функция
        2. Определяется entity_id
        3. Находится cache_index:{entity}:{entity_id}
        4. Получаются все cache keys
        5. Удаляются:
            - сами cache keys
            - index key

        Это гарантирует консистентность кеша.

        Args:
            entity: Имя сущности (например "pet").
            id_param: Имя параметра функции с ID сущности.
        """

        def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
            @wraps(func)
            async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                result = await func(*args, **kwargs)

                if isinstance(result, Response) and result.status_code != status.HTTP_200_OK:
                    return cast(R, result)

                try:
                    cache_dao = self._get_cache_dao()
                    entity_id = self._get_entity_id(func, id_param, *args, **kwargs)

                    # Получаем все индексные ключи для данной сущности
                    index_pattern = f"cache_index:{entity}:*"
                    all_index_keys = await cache_dao.keys(index_pattern)

                    keys_to_invalidate = []
                    for idx_key in all_index_keys:
                        parts = idx_key.split(":")
                        if len(parts) >= 3:
                            suffix = parts[-1]
                            # Инвалидируем поисковые индексы (суффикс не число)
                            # или конкретный индекс изменяемого объекта (суффикс совпадает с entity_id)
                            if not suffix.isdigit() or (entity_id is not None and suffix == str(entity_id)):
                                keys_to_invalidate.append(idx_key)

                    total_keys_cleared = 0
                    for idx_key in keys_to_invalidate:
                        members: set[str] = await cache_dao.smembers(idx_key)
                        if members:
                            await cache_dao.delete_many(list(members))
                            total_keys_cleared += len(members)
                        await cache_dao.delete(idx_key)

                    print(f"[cache] INVALIDATED entity={entity} entity_id={entity_id} indexes={len(keys_to_invalidate)} keys={total_keys_cleared}")

                except Exception as e:
                    print(f"[cache] invalidate failed err={e}")

                return result

            return wrapper

        return decorator


cache_manager = CacheManager()
