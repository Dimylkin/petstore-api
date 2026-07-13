import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.postgres.connection import AsyncSessionLocal
from src.database.postgres.tables.pets import PetTable


SAMPLE_PETS = [
    {
        "name": "Barsik",
        "species": "cat",
        "breed": "British Shorthair",
        "age": 2,
        "price": 25000.0,
        "description": "Ласковый и спокойный котик с плюшевой шёрсткой. Любит сидеть на руках и мурлыкать.",
        "is_available": True,
        "rating": 4.8,
    },
    {
        "name": "Sharik",
        "species": "dog",
        "breed": "Labrador Retriever",
        "age": 3,
        "price": 45000.0,
        "description": "Дружелюбный и энергичный лабрадор. Идеален для семей с детьми.",
        "is_available": True,
        "rating": 4.9,
    },
    {
        "name": "Snezhka",
        "species": "rabbit",
        "breed": "Holland Lop",
        "age": 1,
        "price": 5000.0,
        "description": "Маленький белый кролик с висячими ушками. Очень нежный и аккуратный.",
        "is_available": True,
        "rating": 4.5,
    },
    {
        "name": "Murzik",
        "species": "cat",
        "breed": "Maine Coon",
        "age": 4,
        "price": 60000.0,
        "description": "Крупный котик породы мейн-кун. Общительный и игривый, несмотря на внушительные размеры.",
        "is_available": False,
        "rating": 4.7,
    },
    {
        "name": "Bars",
        "species": "dog",
        "breed": "German Shepherd",
        "age": 2,
        "price": 35000.0,
        "description": "Умный и послушный немецкий овчар. Легко поддаётся дрессировке.",
        "is_available": True,
        "rating": 4.6,
    },
    {
        "name": "Ryzhik",
        "species": "cat",
        "breed": "Scottish Fold",
        "age": 1,
        "price": 30000.0,
        "description": "Рыжий шотландский вислоухий котёнок. Очень фотогеничный и любопытный.",
        "is_available": True,
        "rating": 4.9,
    },
    {
        "name": "Bobik",
        "species": "dog",
        "breed": "Poodle",
        "age": 5,
        "price": 20000.0,
        "description": "Кудрявый пудель средних размеров. Гипоаллергенный, отлично подходит для людей с аллергией.",
        "is_available": True,
        "rating": 4.3,
    },
    {
        "name": "Gosha",
        "species": "parrot",
        "breed": "African Grey",
        "age": 3,
        "price": 80000.0,
        "description": "Говорящий серый жако. Умеет имитировать голоса и произносить слова.",
        "is_available": False,
        "rating": 4.8,
    },
    {
        "name": "Luntik",
        "species": "rabbit",
        "breed": "Rex",
        "age": 2,
        "price": 7000.0,
        "description": "Серый кролик породы рекс с бархатистой шёрсткой. Очень ухоженный и спокойный.",
        "is_available": True,
        "rating": 4.4,
    },
    {
        "name": "Kesha",
        "species": "parrot",
        "breed": "Budgerigar",
        "age": 1,
        "price": 3000.0,
        "description": "Зелёный волнистый попугай. Активный и весёлый, легко учится говорить.",
        "is_available": True,
        "rating": 4.2,
    },
    {
        "name": "Dasha",
        "species": "cat",
        "breed": "British Shorthair",
        "age": 3,
        "price": 22000.0,
        "description": "Спокойная британская кошечка серебристого окраса. Идеальна для квартиры.",
        "is_available": True,
        "rating": 4.6,
    },
    {
        "name": "Rex",
        "species": "dog",
        "breed": "Labrador Retriever",
        "age": 1,
        "price": 50000.0,
        "description": "Чёрный лабрадор-щенок. Игривый, ласковый и очень смышлёный.",
        "is_available": True,
        "rating": 5.0,
    },
]


async def seed_database(db: AsyncSession) -> None:
    """Заполняет базу данных тестовыми питомцами, если она пуста.

    Идемпотентна: повторный вызов не создаёт дубликатов.
    """
    result = await db.execute(select(PetTable).limit(1))
    existing = result.scalars().first()

    if existing:
        print("📦 База данных уже содержит питомцев. Seed пропущен.")
        return

    pets = [PetTable(**pet_data) for pet_data in SAMPLE_PETS]
    db.add_all(pets)
    await db.commit()
    print(f"🌱 Seed выполнен: добавлено {len(pets)} питомцев в базу данных.")


async def run_seed() -> None:
    """Вручную заполняет базу после применения Alembic-миграций."""
    async with AsyncSessionLocal() as db:
        await seed_database(db)


if __name__ == "__main__":
    asyncio.run(run_seed())
