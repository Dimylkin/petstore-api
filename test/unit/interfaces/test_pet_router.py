from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from src.app.main import app
from src.entity.pet import Pet
from src.interfaces.pet_router import get_pet_service


def _pet(pet_id: int = 1, name: str = "Murka") -> Pet:
    return Pet(
        id=pet_id,
        name=name,
        species="cat",
        breed="mixed",
        age=3,
        price=100.0,
        description=None,
        is_available=True,
        rating=4.0,
    )


@pytest.fixture
def service() -> MagicMock:
    service = MagicMock()
    service.create_pet = AsyncMock(return_value=_pet())
    service.update_pet = AsyncMock(return_value=_pet(name="Updated"))
    service.get_pet_by_id = AsyncMock(return_value=_pet())
    service.search_pets = AsyncMock(return_value=[_pet(), _pet(2, "Barsik")])
    service.get_recommendations = AsyncMock(return_value=[_pet(2, "Barsik")])
    return service


@pytest.fixture
async def client(service: MagicMock):
    app.dependency_overrides[get_pet_service] = lambda: service
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as api_client:
        yield api_client
    app.dependency_overrides.clear()


class TestPetAPI:
    async def test_health_returns_ok(self, client: AsyncClient) -> None:
        response = await client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    async def test_metrics_endpoint_is_exposed(self, client: AsyncClient) -> None:
        response = await client.get("/metrics")

        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]
        assert "http_requests_total" in response.text

    async def test_create_pet_returns_created_entity(
        self,
        client: AsyncClient,
        service: MagicMock,
    ) -> None:
        payload = {"name": "Murka", "species": "cat", "age": 3, "price": 100.0}

        response = await client.post("/pets", json=payload)

        assert response.status_code == 201
        assert response.json()["name"] == "Murka"
        service.create_pet.assert_awaited_once()

    async def test_create_pet_rejects_invalid_payload(self, client: AsyncClient) -> None:
        response = await client.post(
            "/pets",
            json={"name": "", "species": "cat", "age": -1, "price": 0},
        )

        assert response.status_code == 422
        assert len(response.json()["detail"]) == 3

    async def test_patch_pet_returns_response_wrapper(
        self,
        client: AsyncClient,
        service: MagicMock,
    ) -> None:
        response = await client.patch("/pets/1", json={"name": "Updated"})

        assert response.status_code == 200
        assert response.json()["data"]["name"] == "Updated"
        service.update_pet.assert_awaited_once()

    async def test_get_pet_returns_timed_response(self, client: AsyncClient) -> None:
        response = await client.get("/pets/1")

        assert response.status_code == 200
        assert response.json()["data"]["id"] == 1
        assert response.json()["execution_time_ms"] >= 0

    async def test_search_returns_count_and_data(
        self,
        client: AsyncClient,
        service: MagicMock,
    ) -> None:
        response = await client.get(
            "/pets/search",
            params={"species": "cat", "min_age": 1, "only_available": True},
        )

        assert response.status_code == 200
        assert response.json()["count"] == 2
        assert [item["id"] for item in response.json()["data"]] == [1, 2]
        service.search_pets.assert_awaited_once_with(
            species="cat",
            min_age=1,
            max_age=None,
            max_price=None,
            only_available=True,
        )

    async def test_recommendations_return_base_id_and_items(self, client: AsyncClient) -> None:
        response = await client.get("/pets/1/recommendations")

        assert response.status_code == 200
        assert response.json()["base_pet_id"] == 1
        assert [item["id"] for item in response.json()["data"]] == [2]
