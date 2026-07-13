import time
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.postgres.connection import get_db
from src.entity.pet import (
    PetCreate,
    PetUpdate,
    Pet,
    PetDetailResponse,
    PetSearchResponse,
    PetRecommendationsResponse,
    PetUpdateResponse,
)
from src.logic.pet_service import PetService
from src.app.performance import get_execution_time_ms


router = APIRouter(prefix="/pets", tags=["Pets"])


def get_pet_service(db: AsyncSession = Depends(get_db)) -> PetService:
    """Dependency: создаёт экземпляр PetService с сессией БД."""
    return PetService(db)


@router.post(
    "",
    response_model=Pet,
    status_code=status.HTTP_201_CREATED,
    summary="Создать питомца",
    description="Создаёт нового питомца и сохраняет его в базу данных.",
)
async def create_pet(
    pet_data: PetCreate,
    service: PetService = Depends(get_pet_service),
) -> Pet:
    return await service.create_pet(pet_data)


@router.patch(
    "/{pet_id}",
    response_model=PetUpdateResponse,
    summary="Частично обновить питомца",
    description=(
        "Обновляет только переданные поля питомца (PATCH-семантика). "
        "После успешного обновления инвалидирует весь кеш этой сущности в Redis."
    ),
)
async def patch_pet(
    pet_id: int,
    pet_data: PetUpdate,
    service: PetService = Depends(get_pet_service),
) -> PetUpdateResponse:
    pet = await service.update_pet(pet_id=pet_id, pet_data=pet_data)
    return PetUpdateResponse(data=pet)


@router.get(
    "/search",
    response_model=PetSearchResponse,
    summary="Поиск питомцев по фильтрам",
    description=(
        "Возвращает список питомцев, соответствующих заданным фильтрам. "
        "Все параметры опциональны — без фильтров возвращаются все питомцы. "
        "Выполняется ~5 сек (имитация тяжёлой обработки)."
    ),
)
async def search_pets(
    species: Optional[str] = Query(None, description="Вид животного: cat, dog, rabbit, parrot"),
    min_age: Optional[int] = Query(None, ge=0, description="Минимальный возраст (лет)"),
    max_age: Optional[int] = Query(None, ge=0, description="Максимальный возраст (лет)"),
    max_price: Optional[float] = Query(None, gt=0, description="Максимальная цена (руб.)"),
    only_available: Optional[bool] = Query(None, description="Только доступные питомцы"),
    service: PetService = Depends(get_pet_service),
) -> PetSearchResponse:
    start = time.perf_counter()
    pets = await service.search_pets(
        species=species,
        min_age=min_age,
        max_age=max_age,
        max_price=max_price,
        only_available=only_available,
    )
    execution_time_ms = get_execution_time_ms(start)
    return PetSearchResponse(
        execution_time_ms=execution_time_ms,
        count=len(pets),
        data=pets,
    )


@router.get(
    "/{pet_id}",
    response_model=PetDetailResponse,
    summary="Получить питомца по ID",
    description=(
        "Возвращает полные данные питомца по его идентификатору. "
        "Выполняется ~5 сек (имитация тяжёлой обработки)."
    ),
)
async def get_pet(
    pet_id: int,
    service: PetService = Depends(get_pet_service),
) -> PetDetailResponse:
    start = time.perf_counter()
    pet = await service.get_pet_by_id(pet_id)
    execution_time_ms = get_execution_time_ms(start)
    return PetDetailResponse(execution_time_ms=execution_time_ms, data=pet)


@router.get(
    "/{pet_id}/recommendations",
    response_model=PetRecommendationsResponse,
    summary="Получить рекомендации похожих питомцев",
    description=(
        "Возвращает до 5 питомцев, похожих на заданного по виду, породе или цене (±30%). "
        "Выполняется ~5 сек (имитация тяжёлого расчёта рекомендаций)."
    ),
)
async def get_recommendations(
    pet_id: int,
    service: PetService = Depends(get_pet_service),
) -> PetRecommendationsResponse:
    start = time.perf_counter()
    recommendations = await service.get_recommendations(pet_id)
    execution_time_ms = get_execution_time_ms(start)
    return PetRecommendationsResponse(
        execution_time_ms=execution_time_ms,
        base_pet_id=pet_id,
        data=recommendations,
    )
