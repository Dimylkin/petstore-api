from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.postgres.dao.pets import PetDAO
from src.database.redis.cache_manager import cache_manager
from src.entity.pet import Pet, PetCreate, PetUpdate

_CACHE_TTL = 300


class PetService:
    """Сервис управления питомцами."""

    def __init__(self, db: AsyncSession) -> None:
        self.dao = PetDAO(db)

    @cache_manager.invalidate(
        entity="pet",
        id_param="pet_id",
    )
    async def create_pet(self, pet_data: PetCreate) -> Pet:
        """Создаёт нового питомца в базе данных."""
        row = await self.dao.create(pet_data.model_dump())
        return Pet.model_validate(row)

    @cache_manager.invalidate(
        entity="pet",
        id_param="pet_id",
    )
    async def update_pet(self, pet_id: int, pet_data: PetUpdate) -> Pet:
        """Частично обновляет питомца и инвалидирует его кеш.

        Принимает только переданные поля (PATCH-семантика).
        Декоратор @invalidate автоматически удаляет все кеш-ключи
        сущности pet:{pet_id} после успешного обновления.
        """
        update_data = pet_data.model_dump(exclude_unset=True)

        row = await self.dao.update(pet_id, update_data)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Питомец с ID={pet_id} не найден.",
            )
        return Pet.model_validate(row)

    @cache_manager.cache(
        ttl=_CACHE_TTL,
        entity="pet",
        id_param="pet_id",
    )
    async def get_pet_by_id(self, pet_id: int) -> Pet:
        """
        Возвращает питомца по ID.

        Результат кешируется в Redis на 5 минут.
        """
        row = await self.dao.get_by_id(pet_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Питомец с ID={pet_id} не найден.",
            )

        return Pet.model_validate(row)

    @cache_manager.cache(
        ttl=_CACHE_TTL,
        entity="pet",
        id_param="species",
    )
    async def search_pets(
        self,
        species: str | None,
        min_age: int | None,
        max_age: int | None,
        max_price: float | None,
        only_available: bool | None,
    ) -> list[Pet]:
        """
        Ищет питомцев по заданным фильтрам.

        Результат кешируется в Redis на 5 минут.
        """
        rows = await self.dao.get_filtered(species, min_age, max_age, max_price, only_available)
        return [Pet.model_validate(r) for r in rows]

    @cache_manager.cache(
        ttl=_CACHE_TTL,
        entity="pet",
        id_param="pet_id",
    )
    async def get_recommendations(self, pet_id: int) -> list[Pet]:
        """
        Возвращает список питомцев, похожих на заданного.

        Результат кешируется в Redis на 5 минут.
        """
        base = await self.dao.get_by_id(pet_id)
        if base is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Питомец с ID={pet_id} не найден.",
            )

        similar_rows = await self.dao.get_similar(base, pet_id)
        return [Pet.model_validate(r) for r in similar_rows]
