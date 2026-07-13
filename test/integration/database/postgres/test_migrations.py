from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def test_alembic_head_creates_pets_table(
    migrated_postgres: tuple[str, str],
) -> None:
    _, async_url = migrated_postgres
    engine = create_async_engine(async_url)
    try:
        async with engine.connect() as connection:
            table_name = await connection.scalar(text("SELECT to_regclass('public.pets')"))
            revision = await connection.scalar(text("SELECT version_num FROM alembic_version"))
    finally:
        await engine.dispose()

    assert table_name == "pets"
    assert revision == "20260704_0001"
