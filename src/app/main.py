from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from src.database.redis.redis_client import RedisClient
from src.entity.pet import HealthResponse
from src.interfaces.pet_router import router as pet_router
from src.settings.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализация ресурсов приложения."""

    redis_client = RedisClient()
    redis_client.create()
    try:
        await redis_client.check_connection()
    except Exception as exc:
        print(f"Redis unavailable, application will work without cache: {exc}")

    yield

    await redis_client.close()
    print("Приложение остановлено.")


app = FastAPI(
    title=settings.app_title,
    description=settings.app_description,
    version=settings.app_version,
    lifespan=lifespan,
)

Instrumentator().instrument(app).expose(app)

app.include_router(pet_router)


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
    summary="Проверка работоспособности",
    description="Возвращает статус приложения. Всегда отвечает мгновенно.",
)
async def health_check() -> HealthResponse:
    """Быстрый endpoint для проверки, что приложение запущено и отвечает."""
    return HealthResponse(status="ok")
