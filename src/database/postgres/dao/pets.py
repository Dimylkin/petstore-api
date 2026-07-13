from __future__ import annotations

import asyncio

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.postgres.tables.pets import PetTable
from src.settings.config import settings


class PetDAO:
    """Доступ к данным таблицы ``pets``."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, pet_id: int) -> PetTable | None:
        result = await self.db.execute(select(PetTable).where(PetTable.id == pet_id))
        await asyncio.sleep(settings.heavy_operation_delay)
        return result.scalar_one_or_none()

    async def get_filtered(
        self,
        species: str | None,
        min_age: int | None,
        max_age: int | None,
        max_price: float | None,
        only_available: bool | None,
    ) -> list[PetTable]:
        conditions = []
        if species:
            conditions.append(PetTable.species == species)
        if min_age is not None:
            conditions.append(PetTable.age >= min_age)
        if max_age is not None:
            conditions.append(PetTable.age <= max_age)
        if max_price is not None:
            conditions.append(PetTable.price <= max_price)
        if only_available:
            conditions.append(PetTable.is_available.is_(True))

        query = select(PetTable)
        if conditions:
            query = query.where(and_(*conditions))
        result = await self.db.execute(query.order_by(PetTable.id))
        await asyncio.sleep(settings.heavy_operation_delay)
        return list(result.scalars().all())

    async def get_similar(self, base: PetTable, exclude_id: int) -> list[PetTable]:
        price_lower = base.price * 0.7
        price_upper = base.price * 1.3
        query = (
            select(PetTable)
            .where(
                PetTable.id != exclude_id,
                or_(
                    PetTable.species == base.species,
                    PetTable.breed == base.breed,
                    PetTable.price.between(price_lower, price_upper),
                ),
            )
            .order_by(PetTable.id)
            .limit(5)
        )
        result = await self.db.execute(query)
        await asyncio.sleep(settings.heavy_operation_delay)
        return list(result.scalars().all())

    async def create(self, data: dict[str, object]) -> PetTable:
        row = PetTable(**data)
        self.db.add(row)
        await self.db.flush()
        await self.db.refresh(row)
        return row

    async def update(self, pet_id: int, data: dict[str, object]) -> PetTable | None:
        result = await self.db.execute(select(PetTable).where(PetTable.id == pet_id))
        row = result.scalar_one_or_none()
        if row is None:
            return None
        for field, value in data.items():
            setattr(row, field, value)
        await self.db.flush()
        await self.db.refresh(row)
        return row
