import time
import functools
from typing import Callable, Any


def measure_time(func: Callable) -> Callable:
    """Декоратор для измерения времени выполнения async-функции. Возвращает (result, execution_time_ms)."""

    @functools.wraps(func)
    async def wrapper(*args, **kwargs) -> tuple[Any, float]:
        start = time.perf_counter()
        result = await func(*args, **kwargs)
        return result, round((time.perf_counter() - start) * 1000, 2)

    return wrapper


def get_execution_time_ms(start_time: float) -> float:
    """Возвращает время в миллисекундах, прошедшее с момента start_time."""
    return round((time.perf_counter() - start_time) * 1000, 2)
