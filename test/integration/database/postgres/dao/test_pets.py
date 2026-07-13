from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from src.database.postgres.dao.pets import PetDAO


def _pet_data(name: str, species: str = "cat", **overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "name": name,
        "species": species,
        "breed": "mixed",
        "age": 3,
        "price": 100.0,
        "description": None,
        "is_available": True,
        "rating": 4.0,
    }
    data.update(overrides)
    return data


class TestPetDAO:
    async def test_create_and_get_by_id_persist_all_fields(self, session: AsyncSession) -> None:
        dao = PetDAO(session)

        created = await dao.create(_pet_data("Murka"))
        result = await dao.get_by_id(created.id)

        assert result is not None
        assert result.id == created.id
        assert result.name == "Murka"
        assert result.species == "cat"
        assert result.is_available is True

    async def test_get_filtered_applies_all_filters(self, session: AsyncSession) -> None:
        dao = PetDAO(session)
        await dao.create(_pet_data("match", age=4, price=80.0))
        await dao.create(_pet_data("old", age=10, price=80.0))
        await dao.create(_pet_data("expensive", age=4, price=500.0))
        await dao.create(_pet_data("unavailable", age=4, price=80.0, is_available=False))
        await dao.create(_pet_data("dog", species="dog", age=4, price=80.0))

        result = await dao.get_filtered("cat", 2, 6, 100.0, True)

        assert [pet.name for pet in result] == ["match"]

    async def test_update_changes_only_requested_fields(self, session: AsyncSession) -> None:
        dao = PetDAO(session)
        created = await dao.create(_pet_data("Before", age=2))

        updated = await dao.update(created.id, {"name": "After"})

        assert updated is not None
        assert updated.name == "After"
        assert updated.age == 2

    async def test_update_missing_pet_returns_none(self, session: AsyncSession) -> None:
        assert await PetDAO(session).update(999_999, {"name": "missing"}) is None

    async def test_get_similar_excludes_base_and_limits_results(self, session: AsyncSession) -> None:
        dao = PetDAO(session)
        base = await dao.create(_pet_data("base", species="cat", breed="british", price=100.0))
        for index in range(7):
            await dao.create(_pet_data(f"similar-{index}", species="cat", price=100.0))
        await dao.create(_pet_data("different", species="dog", breed="other", price=1000.0))

        result = await dao.get_similar(base, base.id)

        assert len(result) == 5
        assert base.id not in {pet.id for pet in result}
        assert "different" not in {pet.name for pet in result}
