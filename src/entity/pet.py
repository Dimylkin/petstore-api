from pydantic import BaseModel, Field, ConfigDict
from typing import Optional


class PetCreate(BaseModel):
    """Данные для создания нового питомца."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Имя питомца",
        examples=["Barsik"],
    )
    species: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Вид животного (cat, dog, rabbit, parrot)",
        examples=["cat"],
    )
    breed: Optional[str] = Field(
        None,
        max_length=100,
        description="Порода питомца",
        examples=["British Shorthair"],
    )
    age: int = Field(
        ...,
        ge=0,
        le=50,
        description="Возраст питомца в годах",
        examples=[2],
    )
    price: float = Field(
        ...,
        gt=0,
        description="Цена питомца в рублях",
        examples=[25000.0],
    )
    description: Optional[str] = Field(
        None,
        description="Текстовое описание питомца",
        examples=["Ласковый и спокойный котик"],
    )
    is_available: bool = Field(
        True,
        description="Доступен ли питомец для покупки",
        examples=[True],
    )
    rating: float = Field(
        0.0,
        ge=0.0,
        le=5.0,
        description="Рейтинг питомца от 0.0 до 5.0",
        examples=[4.8],
    )


class PetUpdate(BaseModel):
    """Данные для частичного обновления питомца (PATCH).

    Все поля опциональны — передаются только изменяемые.
    """

    name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="Имя питомца",
        examples=["Barsik"],
    )
    species: Optional[str] = Field(
        None,
        min_length=1,
        max_length=50,
        description="Вид животного (cat, dog, rabbit, parrot)",
        examples=["cat"],
    )
    breed: Optional[str] = Field(
        None,
        max_length=100,
        description="Порода питомца",
        examples=["British Shorthair"],
    )
    age: Optional[int] = Field(
        None,
        ge=0,
        le=50,
        description="Возраст питомца в годах",
        examples=[2],
    )
    price: Optional[float] = Field(
        None,
        gt=0,
        description="Цена питомца в рублях",
        examples=[25000.0],
    )
    description: Optional[str] = Field(
        None,
        description="Текстовое описание питомца",
        examples=["Ласковый и спокойный котик"],
    )
    is_available: Optional[bool] = Field(
        None,
        description="Доступен ли питомец для покупки",
        examples=[True],
    )
    rating: Optional[float] = Field(
        None,
        ge=0.0,
        le=5.0,
        description="Рейтинг питомца от 0.0 до 5.0",
        examples=[4.8],
    )


class Pet(BaseModel):
    """Бизнес-сущность питомца."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Уникальный идентификатор питомца")
    name: str = Field(..., description="Имя питомца")
    species: str = Field(..., description="Вид животного")
    breed: Optional[str] = Field(None, description="Порода питомца")
    age: int = Field(..., description="Возраст питомца в годах")
    price: float = Field(..., description="Цена питомца в рублях")
    description: Optional[str] = Field(None, description="Текстовое описание питомца")
    is_available: bool = Field(..., description="Доступен ли питомец для покупки")
    rating: float = Field(..., description="Рейтинг питомца от 0.0 до 5.0")


class PetDetailResponse(BaseModel):
    """Ответ GET /pets/{pet_id}."""

    execution_time_ms: float = Field(..., description="Время выполнения запроса в миллисекундах")
    data: Pet = Field(..., description="Данные питомца")


class PetSearchResponse(BaseModel):
    """Ответ GET /pets/search."""

    execution_time_ms: float = Field(..., description="Время выполнения запроса в миллисекундах")
    count: int = Field(..., description="Количество найденных питомцев")
    data: list[Pet] = Field(..., description="Список найденных питомцев")


class PetRecommendationsResponse(BaseModel):
    """Ответ GET /pets/{pet_id}/recommendations."""

    execution_time_ms: float = Field(..., description="Время выполнения запроса в миллисекундах")
    base_pet_id: int = Field(..., description="ID питомца, для которого рассчитаны рекомендации")
    data: list[Pet] = Field(..., description="Список рекомендованных питомцев")


class PetUpdateResponse(BaseModel):
    """Ответ PATCH /pets/{pet_id}."""

    data: Pet = Field(..., description="Обновлённые данные питомца")


class HealthResponse(BaseModel):
    """Ответ GET /health."""

    status: str = Field(..., description="Статус приложения")
