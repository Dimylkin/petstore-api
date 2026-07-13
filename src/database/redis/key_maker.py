import hashlib
import inspect
import json
from collections.abc import Callable
from typing import Any

from src.database.redis.encoder import CustomEncoder


class KeyMaker:
    """Генератор детерминированных cache key для функции и её аргументов.

    Ключ строится на основе:
    - полного имени функции (module.qualname)
    - отфильтрованных аргументов вызова (позиционные + именованные)

    Алгоритм:
    1. Привязываем args/kwargs к сигнатуре функции
    2. Удаляем исключённые параметры (exclude)
    3. Сериализуем через CustomEncoder с sort_keys=True
    4. Хешируем SHA-256
    5. Возвращаем: cache:{prefix}:{hash}
    """

    def make_key(
        self,
        func: Callable[..., Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        exclude: tuple[str, ...] | None = None,
        key_prefix: str | None = None,
    ) -> str:
        """
        Формирует детерминированный ключ кеша.

        Args:
            func: Функция, для которой строится ключ.
            args: Позиционные аргументы функции.
            kwargs: Именованные аргументы функции.
            exclude: Имена параметров, исключаемых из ключа.
            key_prefix: Пользовательский префикс ключа.

        Returns:
            Строковый cache key вида `cache:{prefix}:{sha256}`.
        """
        exclude = exclude or ()

        signature = inspect.signature(func)
        bound = signature.bind_partial(*args, **kwargs)
        bound.apply_defaults()

        params = dict(bound.arguments)

        filtered_params: dict[str, Any] = {}
        for key, value in params.items():
            if key not in ("self", "cls") and key not in exclude and value is not None:
                filtered_params[key] = value

        payload = {
            "func": f"{func.__module__}.{func.__qualname__}",
            "params": filtered_params,
        }

        serialized = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            cls=CustomEncoder,
        )

        hash_value = hashlib.sha256(serialized.encode()).hexdigest()

        prefix = key_prefix or f"{func.__module__}.{func.__qualname__}"

        return f"cache:{prefix}:{hash_value}"
