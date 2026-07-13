from __future__ import annotations

import time

from src.app.performance import get_execution_time_ms, measure_time


async def test_measure_time_returns_result_and_nonnegative_duration() -> None:
    @measure_time
    async def operation(value: int) -> int:
        return value * 2

    result, duration = await operation(3)

    assert result == 6
    assert duration >= 0


def test_get_execution_time_ms_returns_elapsed_milliseconds() -> None:
    assert get_execution_time_ms(time.perf_counter()) >= 0
