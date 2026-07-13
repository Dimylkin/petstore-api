from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from src.entity.pet import PetCreate, PetUpdate
from src.logic.pet_service import PetService


def _row(pet_id: int = 1, **overrides: object) -> SimpleNamespace:
    data: dict[str, object] = {
        "id": pet_id,
        "name": "Murka",
        "species": "cat",
        "breed": "mixed",
        "age": 3,
        "price": 100.0,
        "description": None,
        "is_available": True,
        "rating": 4.0,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def _service() -> PetService:
    service = PetService(MagicMock())
    service.dao = MagicMock()
    return service


class TestPetService:
    async def test_create_pet_maps_input_and_result(self) -> None:
        service = _service()
        service.dao.create = AsyncMock(return_value=_row())
        payload = PetCreate(name="Murka", species="cat", age=3, price=100.0)

        result = await PetService.create_pet.__wrapped__(service, payload)

        assert result.id == 1
        assert result.name == "Murka"
        service.dao.create.assert_awaited_once_with(payload.model_dump())

    async def test_update_pet_uses_patch_fields_only(self) -> None:
        service = _service()
        service.dao.update = AsyncMock(return_value=_row(name="Updated", age=3))

        result = await PetService.update_pet.__wrapped__(service, 1, PetUpdate(name="Updated"))

        assert result.name == "Updated"
        service.dao.update.assert_awaited_once_with(1, {"name": "Updated"})

    async def test_update_pet_missing_raises_not_found(self) -> None:
        service = _service()
        service.dao.update = AsyncMock(return_value=None)

        with pytest.raises(HTTPException) as exc_info:
            await PetService.update_pet.__wrapped__(service, 404, PetUpdate(name="missing"))

        assert exc_info.value.status_code == 404

    async def test_get_pet_by_id_returns_domain_model(self) -> None:
        service = _service()
        service.dao.get_by_id = AsyncMock(return_value=_row(7))

        result = await PetService.get_pet_by_id.__wrapped__(service, 7)

        assert result.id == 7
        service.dao.get_by_id.assert_awaited_once_with(7)

    async def test_get_pet_by_id_missing_raises_not_found(self) -> None:
        service = _service()
        service.dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(HTTPException) as exc_info:
            await PetService.get_pet_by_id.__wrapped__(service, 404)

        assert exc_info.value.status_code == 404

    async def test_search_pets_maps_rows(self) -> None:
        service = _service()
        service.dao.get_filtered = AsyncMock(return_value=[_row(1), _row(2, name="Barsik")])

        result = await PetService.search_pets.__wrapped__(service, "cat", 1, 5, 200.0, True)

        assert [pet.id for pet in result] == [1, 2]
        service.dao.get_filtered.assert_awaited_once_with("cat", 1, 5, 200.0, True)

    async def test_recommendations_use_base_pet(self) -> None:
        service = _service()
        base = _row(1)
        service.dao.get_by_id = AsyncMock(return_value=base)
        service.dao.get_similar = AsyncMock(return_value=[_row(2)])

        result = await PetService.get_recommendations.__wrapped__(service, 1)

        assert [pet.id for pet in result] == [2]
        service.dao.get_similar.assert_awaited_once_with(base, 1)

    async def test_recommendations_missing_base_raises_not_found(self) -> None:
        service = _service()
        service.dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(HTTPException) as exc_info:
            await PetService.get_recommendations.__wrapped__(service, 404)

        assert exc_info.value.status_code == 404
