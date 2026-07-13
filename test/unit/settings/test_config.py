from src.settings.config import Settings


def test_settings_build_postgres_urls() -> None:
    settings = Settings(
        postgres_host="db",
        postgres_port=5433,
        postgres_db="pets",
        postgres_user="user",
        postgres_password="secret",
    )

    assert settings.database_url == "postgresql+asyncpg://user:secret@db:5433/pets"
    assert settings.database_url_sync == "postgresql+psycopg://user:secret@db:5433/pets"
