from __future__ import annotations

from src.database.redis.key_maker import KeyMaker


class TestKeyMaker:
    def test_make_key_is_deterministic_for_equivalent_calls(self) -> None:
        async def load(entity_id: int, limit: int = 10) -> None:
            return None

        maker = KeyMaker()

        positional_key = maker.make_key(load, (42,), {"limit": 5})
        keyword_key = maker.make_key(load, (), {"limit": 5, "entity_id": 42})

        assert positional_key == keyword_key
        assert positional_key.startswith(f"cache:{load.__module__}.{load.__qualname__}:")

    def test_make_key_differs_for_different_arguments(self) -> None:
        async def load(entity_id: int) -> None:
            return None

        maker = KeyMaker()

        first_key = maker.make_key(load, (1,), {})
        second_key = maker.make_key(load, (2,), {})

        assert first_key != second_key

    def test_make_key_excludes_self_cls_and_configured_parameters(self) -> None:
        async def load(self: object, entity_id: int, trace_id: str) -> None:
            return None

        maker = KeyMaker()
        first_instance = object()
        second_instance = object()

        first_key = maker.make_key(
            load,
            (first_instance, 7, "trace-a"),
            {},
            exclude=("trace_id",),
            key_prefix="entity",
        )
        second_key = maker.make_key(
            load,
            (second_instance, 7, "trace-b"),
            {},
            exclude=("trace_id",),
            key_prefix="entity",
        )

        assert first_key == second_key
        assert first_key.startswith("cache:entity:")

    def test_make_key_excludes_cls_parameter(self) -> None:
        async def load(cls: type[object], entity_id: int) -> None:
            return None

        maker = KeyMaker()

        assert maker.make_key(load, (dict, 7), {}) == maker.make_key(load, (list, 7), {})
