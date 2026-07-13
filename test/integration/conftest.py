from __future__ import annotations

import os
from collections.abc import AsyncGenerator, Generator
from pathlib import Path

import pytest
import pytest_asyncio
import redis.asyncio as redis
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

from src.settings.config import settings


@pytest.fixture(scope="session")
def postgres_container() -> Generator[PostgresContainer, None, None]:
    container = PostgresContainer(
        image=os.getenv("POSTGRES_IMAGE", "postgres:16-alpine"),
        username="test",
        password="test",
        dbname="petstore_test",
    )
    container.start()
    try:
        yield container
    finally:
        container.stop()


@pytest.fixture(scope="session")
def postgres_urls(postgres_container: PostgresContainer) -> tuple[str, str]:
    raw_url = postgres_container.get_connection_url()
    sync_url = raw_url.replace("postgresql+psycopg2://", "postgresql+psycopg://")
    async_url = raw_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
    return sync_url, async_url


@pytest.fixture(scope="session")
def migrated_postgres(postgres_urls: tuple[str, str]) -> tuple[str, str]:
    sync_url, _ = postgres_urls
    config = Config(str(Path(__file__).parents[2] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", sync_url)
    command.upgrade(config, "head")
    return postgres_urls


@pytest_asyncio.fixture
async def session(
    migrated_postgres: tuple[str, str],
) -> AsyncGenerator[AsyncSession, None]:
    _, async_url = migrated_postgres
    engine = create_async_engine(async_url)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        db = AsyncSession(bind=connection, expire_on_commit=False)
        try:
            yield db
        finally:
            await db.close()
            if transaction.is_active:
                await transaction.rollback()
    await engine.dispose()


@pytest.fixture(autouse=True)
def disable_artificial_delay() -> Generator[None, None, None]:
    previous = settings.heavy_operation_delay
    settings.heavy_operation_delay = 0
    try:
        yield
    finally:
        settings.heavy_operation_delay = previous


@pytest.fixture(scope="session")
def redis_container() -> Generator[RedisContainer, None, None]:
    container = RedisContainer(image=os.getenv("REDIS_IMAGE", "redis:7-alpine"))
    container.start()
    try:
        yield container
    finally:
        container.stop()


@pytest_asyncio.fixture
async def redis_client(
    redis_container: RedisContainer,
) -> AsyncGenerator[redis.Redis, None]:
    client = redis.Redis(
        host=redis_container.get_container_host_ip(),
        port=int(redis_container.get_exposed_port(redis_container.port)),
        decode_responses=True,
    )
    await client.flushdb()
    try:
        yield client
    finally:
        await client.flushdb()
        await client.aclose()
