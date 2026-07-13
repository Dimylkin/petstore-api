import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Конфигурация приложения PetStore.

    Параметры читаются из переменных окружения (или .env файла).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "petstore"
    postgres_user: str = "petstore"
    postgres_password: str = "petstore"

    redis_host: str = "localhost"
    redis_port: int = 6379

    heavy_operation_delay: float = 5.0
    host: str = "127.0.0.1"
    port: int = 8000
    reload: bool = True

    app_title: str = "PetStore API"
    app_version: str = "1.0.0"
    app_description: str = (
        "Учебный backend-проект: каталог питомцев с демонстрацией "
        "медленных endpoint'ов и Redis-кеширования.\n\n"
        "**Тяжёлые endpoint'ы** (~5 сек без кеша): `GET /pets/{pet_id}`, "
        "`GET /pets/search`, `GET /pets/{pet_id}/recommendations`\n\n"
        "После попадания в кеш время ответа сокращается до миллисекунд."
    )

    @property
    def database_url(self) -> str:
        """Строка подключения к PostgreSQL через asyncpg."""
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def database_url_sync(self) -> str:
        """Строка подключения PostgreSQL для синхронного Alembic."""
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    """Возвращает кешированный экземпляр настроек."""
    return Settings()


settings = get_settings()
