# TESTING.md

## Назначение

Этот файл — главный гайд по тестам для backend-микросервисов с архитектурой:

```text
interface -> logic/service -> DAO/repository -> database/resources
```

Цель: новый тест должен выглядеть как лучшие тесты проекта и при этом оставаться
универсальным для любого микросервиса. Не копируй предметные имена из текущего
сервиса. Повторяй уровень проверки, структуру каталогов, фикстуры, работу с
testcontainers и стиль assert'ов.

Главное правило: **мы не тестируем HTTP endpoints и не пишем E2E-тесты для
микросервисов**. Бизнес-поведение проверяется через service/usecase/DAO с реальными
ресурсами.

## Быстрый выбор уровня

Пиши тест на самом низком уровне, который доказывает поведение.

| Что нужно проверить | Уровень | Куда класть |
|---|---|---|
| Чистое правило, mapper, validator, helper | unit | `test/unit/<same_path_as_src>/...` |
| Service/usecase без инфраструктуры | unit | `test/unit/<same_path_as_src>/...` |
| DAO/repository, SQL, фильтры, связи, ограничения БД | integration | `test/integration/<same_path_as_src>/...` |
| Service/usecase вместе с DAO/repository и ресурсами | integration | `test/integration/<same_path_as_src>/...` |
| Settings для unit-тестов | unit settings | `test/unit/settings/...` |
| Settings для integration-тестов | integration settings | `test/integration/settings/...` |

Рекомендуемый уровень для новой бизнес-функциональности:

```text
service / usecase
-> DAO / repository
-> real database / Redis / broker
```

Антипример:

```python
response = await client.post("/api/entities", json=payload)
assert response.status_code == 200
```

Почему плохо: это endpoint-тест. Он проверяет HTTP-обвязку, а не бизнес-инварианты.

Правильно:

```python
result = await service.approve(entity_id, actor_id=actor_id)

assert result.id == entity_id
assert result.status == Status.APPROVED
assert result.approved_by == actor_id

stored = await repository.get_by_id(entity_id)
assert stored.status == Status.APPROVED
```

Почему так: проверяется бизнес-действие и сохранённое состояние.

## Философия тестирования

### Unit tests

Unit test проверяет один небольшой кусок кода без реальной инфраструктуры.

Что тестируем:

- service/usecase methods без реальной БД;
- доменную логику;
- validators;
- mappers;
- helpers;
- policy/dependency функции без запуска FastAPI-приложения;
- внешние HTTP client wrappers через mock transport.

Что не тестируем unit-тестом:

- endpoint;
- FastAPI app целиком;
- PostgreSQL;
- Redis;
- broker;
- Keycloak или другой внешний identity provider;
- Alembic migrations;
- реальные network calls.

Пример паттерна из репозитория: unit-тест service создаёт service напрямую,
подменяет DAO через `AsyncMock`, вызывает метод и проверяет точные аргументы вызова
DAO плюс возвращаемый доменный объект.

```python
service = SubjectService(session=MagicMock())
service._repository = MagicMock()
service._repository.update_fields = AsyncMock(return_value=updated)

result = await service.update_fields(entity_id, {"name": "new"})

service._repository.update_fields.assert_awaited_once_with(
    entity_id,
    values={"name": "new", "normalized_name": "new"},
    updated_by=None,
)
assert result is updated
```

Антипример:

```python
service = SubjectService(real_async_session)
result = await service.update_fields(entity_id, {"name": "new"})
assert result is not None
```

Почему плохо: реальная session превращает тест в integration, а assert ничего не
фиксирует.

### Integration tests

Integration test проверяет бизнес-функциональность через несколько слоёв и
использует реальные ресурсы через testcontainers.

Предпочтительная цепочка:

```text
service
-> usecase / orchestration
-> DAO / repository
-> PostgreSQL / Redis / broker
```

Не используем как основной уровень:

```text
HTTP
-> endpoint
```

Пример паттерна из репозитория: integration-тест создаёт данные через DAO,
вызывает service method, затем читает состояние обратно через DAO/repository и
проверяет точные поля, связи, статусы, права или агрегаты.

```python
entity = await repository.add(make_entity(code="case_a"))
related = await related_repository.add(make_related(code="rel_a"))

await service.attach_related(entity.id, related.id)

result = await service.get_by_id(entity.id)

assert result.id == entity.id
assert {item.id for item in result.related_items} == {related.id}
```

Антипример:

```python
service._repository = MagicMock()
service._repository.get_by_id = AsyncMock(return_value=entity_with_related)

result = await service.get_by_id(entity_id)

assert result.related_items
```

Почему плохо: это unit-тест. Он не доказывает, что SQL, связи и persistence работают.

### API tests

API tests для микросервисов не пишем.

Endpoint не является рекомендуемым уровнем проверки новой функциональности.
Контракт HTTP должен оставаться тонкой обвязкой над бизнес-слоем. Проверяй
бизнес-поведение через service/usecase/DAO.

Антипример:

```python
response = await app_client.get("/api/entities/1")
assert response.status_code == 200
```

Правильно:

```python
result = await service.get_by_id(entity_id)

assert result.id == entity_id
assert result.status == expected_status
```

### E2E tests

E2E-тесты для микросервисов не пишем.

Не поднимай приложение, gateway, reverse proxy или внешнюю сеть ради проверки CRUD,
permissions, фильтров, state transitions или ошибок. Эти сценарии должны быть
integration-тестами бизнес-слоя с testcontainers.

Антипример:

```python
resp = httpx.get(f"http://{gateway_host}/service/api/entities/{entity_id}")
assert resp.status_code == 200
```

Правильно:

```python
result = await service.get_by_id(entity_id)

assert result.id == entity_id
```

## Пирамида тестирования

Фактическая целевая пирамида для микросервисов:

1. Много unit tests для чистой логики, mappers, validators и service orchestration.
2. Основной уровень уверенности для бизнес-функций — integration tests на
   service/usecase/DAO с реальными ресурсами.
3. DAO/repository integration tests нужны для SQL, фильтров, связей и ограничений.
4. API и E2E tests не используются как уровень проверки микросервисной бизнес-логики.

Правило выбора:

- чистое вычисление — unit;
- бизнес-сценарий с сохранением — integration service/usecase;
- SQL/filter/relationship behavior — integration DAO/repository;
- endpoint/gateway flow — не писать для новой бизнес-функциональности.

## Структура тестов

Структура тестов должна повторять структуру `src`.

Если production-код лежит здесь:

```text
src/
  logic/
    subject.py
  database/
    postgres/
      dao/
        subject.py
  integration/
    external_client/
      client.py
  interface/
    dependency/
      auth.py
  setting/
    base.py
```

то тесты должны лежать здесь:

```text
test/
  unit/
    logic/
      test_subject.py
    integration/
      external_client/
        test_client.py
    interface/
      dependency/
        test_auth.py
    settings/
      test_base.py

  integration/
    logic/
      test_subject.py
    database/
      postgres/
        dao/
          test_subject.py
    settings/
      test_base.py
    conftest.py
```

Правило: повторяй названия и расположение папок из `src`. Не складывай все DAO tests
в плоскую папку, если в `src` DAO лежит глубже.

Текущий репозиторий уже содержит рабочие паттерны:

- `test/unit/...` — unit tests;
- `test/integration/conftest.py` — общие integration fixtures;
- `test/integration/...` — integration tests с реальными ресурсами;
- `pytest.ini` — async и pytest settings;
- `Makefile` — команды запуска.

Если существующая структура сервиса ещё не полностью зеркалит `src`, новые тесты
пиши по целевой структуре выше.

## Settings В Тестах

Для тестов нужна отдельная папка `settings` на каждом уровне:

```text
test/unit/settings/
test/integration/settings/
```

Логика test settings должна повторять production settings из `src/setting` или
`src/settings`:

- те же env prefixes;
- те же типы settings-классов;
- те же computed properties для DSN/URL;
- тот же cache/reset-подход для `get_settings`, если он есть в сервисе;
- только тестовые значения и testcontainer DSN отличаются.

Пример production-подхода из репозитория: settings строят PostgreSQL DSN двумя
вариантами — sync driver для migrations и async driver для SQLAlchemy tests.

```python
class TestDBSettings(BaseSettings):
    HOST: str
    PORT: int
    NAME: str
    LOGIN: str
    PASSWORD: str

    model_config = model_config_with_prefix("DB_")

    @property
    def database_url_sync(self) -> str:
        return build_postgres_dsn("postgresql+psycopg", self)

    @property
    def database_url(self) -> str:
        return build_postgres_dsn("postgresql+asyncpg", self)
```

Антипример:

```python
DATABASE_URL = "postgresql://test:test@localhost:5432/test"
```

Почему плохо: тестовые настройки расходятся с production-логикой и могут пропустить
ошибку сборки DSN.

## Unit Tests

### Что мокать

Разрешено мокать границы:

- внешние API;
- HTTP clients;
- brokers;
- repositories/DAO;
- storage;
- Redis client;
- external SDK;
- identity provider client;
- clock/random, если нужна детерминированность.

Пример:

```python
transport = httpx.MockTransport(handler)
client = ExternalApiClient(settings=settings, transport=transport)

result = await client.refresh("token")

assert result.access_token == "new-token"
```

Почему так: проверяется client wrapper без реального внешнего сервиса.

### Что не мокать

Не мокай:

- тестируемую бизнес-логику;
- доменные объекты;
- mapper, если mapper является предметом теста;
- код внутри самого тестируемого сервиса.

Антипример:

```python
service._rebuild_fields = MagicMock(return_value={"normalized": "x"})
result = await service.update_fields(entity_id, {"name": "x"})
assert result is not None
```

Почему плохо: тест выключил поведение, которое должен проверять.

## Integration Tests

### Главное правило

Integration tests проверяют бизнес-функциональность.

Предпочтительный уровень:

```text
service
-> usecase
-> repository / DAO
-> database / Redis / broker
```

Не пиши integration test, который фактически является endpoint-тестом.

### Что проверять для новой сущности

Для основной entity проверь минимум:

- create;
- get by id;
- list/filter/search;
- update / partial update;
- delete или soft delete;
- duplicate/idempotency;
- not found;
- validation / bad filter;
- state transitions;
- permissions / actor context;
- DB constraints and relations.

Пример:

```python
created = await service.create(CreateCommand(code="a", name="A"))

result = await service.get_by_id(created.id)

assert result.id == created.id
assert result.code == "a"
assert result.name == "A"
```

Антипример:

```python
created = await service.create(command)
assert created is not None
```

Почему плохо: тест не фиксирует бизнес-смысл результата.

## Production-Like Testing

Integration tests обязаны использовать реальные ресурсы через testcontainers.

Запрещено мокать в integration tests, если ресурс можно поднять контейнером:

- PostgreSQL;
- Redis;
- broker сообщений;
- другой инфраструктурный ресурс, доступный через testcontainers.

В текущем репозитории реально используются:

- `testcontainers.postgres.PostgresContainer`;
- `testcontainers.redis.RedisContainer`;
- `testcontainers.keycloak.KeycloakContainer`;
- `testcontainers.core.container.DockerContainer`.

Для новых микросервисов правило жёстче: если integration test зависит от ресурса,
этот ресурс поднимается через testcontainer и передаёт DSN/settings в тестовый код.

Пример:

```python
await redis_repository.save(session_data, ttl=300)

result = await service.refresh(session_id)
stored = await redis_repository.get(session_id)

assert stored is not None
assert stored.access_token == result.access_token
```

Антипример:

```python
service._redis_repository.get = AsyncMock(return_value=session_data)
service._redis_repository.save = AsyncMock()
```

Почему плохо: integration test не проверяет сериализацию, TTL и реальные Redis
commands.

Внешний сервис можно заменить test double только если тест не про этот внешний
сервис, а сам ресурс недоступен как стабильный testcontainer. Postgres, Redis и
broker к этому исключению не относятся.

## Testcontainers

### Запуск контейнеров

Паттерн из репозитория:

- container fixture имеет `scope="session"`;
- image берётся из env (`POSTGRES_IMAGE`, `REDIS_IMAGE`, `KEYCLOAK_IMAGE`) с default;
- Docker host определяется до старта контейнера;
- контейнер стартует через общий helper;
- cleanup выполняется через fixture finalizer и резервный `atexit`.

```python
@pytest.fixture(scope="session")
def postgres_container() -> Generator[PostgresContainer, Any]:
    resolve_docker_host()
    container = PostgresContainer(username="test", password="test", image=_POSTGRES_IMAGE)
    _start_container(container)
    try:
        yield container
    finally:
        _stop_container(container)
```

Антипример: стартовать новый PostgreSQL container на каждый test function.

### DSN

Testcontainers возвращает sync URL. Для проекта нужны разные drivers:

- `postgresql+psycopg` — для Alembic migrations;
- `postgresql+asyncpg` — для async SQLAlchemy.

```python
raw_url = postgres_container.get_connection_url()
sync_url = raw_url.replace("postgresql+psycopg2://", "postgresql+psycopg://")
async_url = raw_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
```

Антипример: захардкодить `localhost:5432`.

### Миграции

Миграции применяются через Alembic:

```python
cfg = Config(str(project_root / "alembic.dev.ini"))
cfg.set_main_option("sqlalchemy.url", sync_url)
command.upgrade(cfg, "head")
```

Антипример:

```python
await conn.run_sync(Base.metadata.create_all)
```

Почему плохо: schema в тестах может разойтись с production migrations.

### Cleanup

PostgreSQL:

- контейнер session-scoped;
- migrations применяются один раз на session;
- каждый test function получает transaction;
- после test function transaction откатывается.

Redis:

- контейнер session-scoped;
- client function-scoped;
- перед каждым тестом выполняется `flushdb()`;
- после теста client закрывается.

## Работа С БД

### Как создаётся тестовая БД

PostgreSQL testcontainer создаёт отдельную БД внутри контейнера. URL берётся из
container API, не из локальных env.

### Как применяются миграции

`alembic upgrade head` выполняется один раз на test session. Используется sync DSN.

### Как создаются sessions

Паттерн:

1. `AsyncEngine` создаётся поверх async DSN.
2. `AsyncConnection` открывается на test function.
3. Начинается transaction.
4. `AsyncSession(bind=connection, expire_on_commit=False)` отдаётся тесту.
5. После теста session закрывается.
6. Transaction откатывается.
7. Engine dispose.

```python
async with engine.connect() as conn:
    transaction = await conn.begin()
    try:
        yield conn
    finally:
        if transaction.is_active:
            await transaction.rollback()
```

### Cleanup-подходы

Rollback approach: каждый тест работает внутри transaction, после теста transaction
откатывается. **Используется в репозитории для PostgreSQL.**

Truncate approach: после теста выполняется `TRUNCATE ... CASCADE`. В репозитории для
PostgreSQL не используется. Допустим только если внешний transaction невозможен.

Recreate schema approach: перед каждым тестом drop/create schema и migrations. В
репозитории не используется. Слишком медленно для обычных tests.

Антипример:

```python
await session.execute(text("TRUNCATE subject CASCADE"))
```

Почему плохо: смешивает truncate с текущим rollback-подходом.

## Fixtures

### Scope

`session` scope используй для дорогой инфраструктуры и immutable setup:

- containers;
- migration pass;
- realm/client setup внешнего identity provider, если он нужен контейнером.

`function` scope используй для изменяемого состояния:

- `AsyncSession`;
- DAO/repository;
- Redis client;
- auth/business context;
- test data.

`module` scope сейчас не является основным паттерном. Не вводи его без причины.

Пример:

```python
@pytest.fixture(scope="session")
def redis_container() -> Generator[RedisContainer, Any]: ...

@pytest_asyncio.fixture(scope="function")
async def redis_client(redis_container: RedisContainer) -> AsyncGenerator:
    await client.flushdb()
    try:
        yield client
    finally:
        await client.aclose()
```

Антипример: session-scoped fixture, которая создаёт mutable entity и шарит её между
тестами.

### Хорошие практики

Фикстура должна делать одну вещь.

Хорошо:

- `session`;
- `repository`;
- `redis_client`;
- `auth_context`;
- `make_entity`.

Плохо:

```python
@pytest.fixture
async def everything_ready():
    ...
```

Почему плохо: тест скрывает зависимости и cleanup.

## Factories

Отдельный factory framework в репозитории не используется. Рекомендуемый стиль:

- простые helper-функции;
- дефолты заданы явно;
- override через параметры и `**kwargs`;
- persistence не скрывается внутри factory;
- связанные сущности создаются явно через DAO/service в тесте.

```python
def make_entity(code: str, name: str = "Name", **kwargs: Any) -> EntityDC:
    defaults = {
        "code": code,
        "name": name,
        "is_deleted": False,
    }
    defaults.update(kwargs)
    return EntityDC(**defaults)
```

Антипример:

```python
entity = await make_entity_with_all_relations()
```

Почему плохо: helper скрывает данные, связи и порядок persistence.

Допустимо, если helper нужен многим тестам и имя полностью описывает создание:

```python
entity = await create_approved_entity_with_actor(repository, actor_id)
```

## Async Testing

Настройки `pytest.ini`:

```ini
asyncio_mode = auto
asyncio_default_test_loop_scope = function
asyncio_default_fixture_loop_scope = function
pythonpath = . src
```

Правила:

- async tests пишутся как `async def test_...`;
- каждый async call должен иметь `await`;
- async fixtures объявляй через `pytest_asyncio.fixture`;
- `AsyncSession` бери из fixture `session`;
- не вызывай `asyncio.run()` внутри теста;
- не используй blocking `time.sleep()` в async tests;
- ожидание делай через polling с deadline или async primitives.

Антипример:

```python
result = service.refresh(session_id)
assert result is not None
```

Почему плохо: нет `await`; тест проверяет coroutine object.

## Assert Style

Assert должен фиксировать бизнес-смысл.

Хорошо:

```python
assert result.id == expected.id
assert result.status == Status.APPROVED
assert result.updated_by == actor_id
```

Хорошо для persistence:

```python
stored = await repository.get_by_id(result.id)

assert stored.status == Status.APPROVED
assert stored.updated_by == actor_id
```

Хорошо для коллекций:

```python
assert {item.code for item in result.items} == {"A", "B"}
assert len(result.items) == 2
```

Плохо:

```python
assert result is not None
```

Плохо:

```python
assert response.status_code == 200
```

Error path проверяй через точное исключение:

```python
with pytest.raises(NotFoundObjectException):
    await service.get_by_id(missing_id)
```

## Naming Conventions

Фактический стиль:

- test files: `test_<subject>.py`;
- test classes: `Test<Subject><Scenario>`;
- test functions: `test_<action>_<expected_behavior>`;
- async tests тоже `async def test_...`;
- fixtures: lower_snake_case с именем ресурса;
- local helpers: `_make_*`, `_stub_*`, `_install_*`;
- общие helpers без underscore, если импортируются из `conftest.py`.

Пример:

```python
class TestSubjectServiceStatusMutations:
    async def test_approve_sets_status_approved(self): ...
```

Антипример:

```python
async def test_1(session): ...
async def test_ok(session): ...
async def test_subject(session): ...
```

Почему плохо: имя не говорит, какое поведение сломалось.

## Обязательные Сценарии

Для каждой новой entity/service проверь минимум.

Happy path:

- create;
- get;
- list/filter/search;
- update;
- delete/soft delete.

Error path:

- not found;
- duplicate/idempotency;
- validation error;
- permission/authorization error.

Business path:

- state transitions;
- domain invariants;
- relation changes;
- permissions/actor fields;
- DB constraints.

Пример:

```python
await service.approve(entity_id, actor_id=actor_id)

result = await service.get_by_id(entity_id)

assert result.status == Status.APPROVED
assert result.approved_by == actor_id
```

Антипример:

```python
await service.approve(entity_id, actor_id=actor_id)
assert True
```

## Анти-Паттерны

### Тест Без Assert

Плохо:

```python
await service.delete(entity_id)
```

Хорошо:

```python
await service.delete(entity_id)

with pytest.raises(NotFoundObjectException):
    await service.get_by_id(entity_id)
```

### Assert Только На Status Code

Плохо:

```python
assert response.status_code == 200
```

Правило проекта: не писать endpoint tests. Проверяй service result.

### Мок Всего Подряд

Плохо для integration:

```python
service._repository = MagicMock()
service._redis_repository = MagicMock()
service._broker = MagicMock()
```

Хорошо: реальные repository, Redis и broker через testcontainers.

### Integration Test, Который Фактически Unit Test

Плохо:

```python
repository.get_by_id = AsyncMock(return_value=entity)
result = await service.get_by_id(entity_id)
```

Хорошо: сохрани entity в реальную БД и прочитай через service.

### Unit Test, Который Поднимает Инфраструктуру

Плохо:

```python
async def test_mapper(container, session):
    ...
```

Хорошо: mapper тестируется без контейнеров.

### Sleep Вместо Ожидания

Плохо:

```python
time.sleep(10)
```

Хорошо:

```python
deadline = time.monotonic() + 10
while time.monotonic() < deadline:
    if await is_ready():
        break
else:
    raise TimeoutError("resource is not ready")
```

### Зависимость Тестов Друг От Друга

Плохо: один тест создаёт данные, другой ожидает, что они уже есть.

Хорошо: каждый тест создаёт все нужные данные сам.

### Зависимость От Порядка Запуска

Плохо:

```python
def test_01_create(): ...
def test_02_update_created(): ...
```

Хорошо: независимые сценарии с собственным setup.

### Хрупкие Тесты

Плохо: assert на полный объект, если важны только конкретные поля.

Хорошо:

```python
assert result.id == entity_id
assert result.status == expected_status
```

### Дублирование Production-Кода В Тесте

Плохо: скопировать SQL/filter logic из repository и сравнить результат с тем же
алгоритмом.

Хорошо: создать входные данные и проверить наблюдаемое поведение.

### Огромные Тесты И Фикстуры

Плохо: один тест проверяет create, update, delete, permissions и broker events.

Хорошо: отдельные классы/тесты по сценариям.

### Неявные Данные

Плохо: fixture создаёт entity со связями, но имя fixture этого не говорит.

Хорошо: данные и связи видны в тесте.

### Skip/Xfail Без Причины

Не добавляй `pytest.mark.skip` или `pytest.mark.xfail` без конкретной причины и
ссылки на issue/task.

### Ослабление Проверок Ради Зелёного CI

Плохо:

```python
assert result is not None
```

вместо:

```python
assert result.status == expected_status
assert result.updated_by == actor_id
```

Если тест падает, исправляй причину или осознанно меняй expected behavior.

## Coverage

Конфигурация coverage сейчас лежит в `pyproject.toml`:

```toml
[tool.coverage.run]
source = ["src"]
omit = ["src/database/postgres/migration/*"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
]
show_missing = true
```

После написания или изменения тестов запускай:

```bash
make test-coverage
```

Цель из `Makefile`:

```bash
POSTGRES_IMAGE=$(POSTGRES_IMAGE) uv run --group test pytest test \
  --cov=src \
  --cov-report=term \
  --cov-report=term-missing:skip-covered
```

Суммарное покрытие должно быть **не ниже 80%**.

Правила:

- покрытие нельзя уменьшать;
- нельзя удалять тест без замены;
- нельзя ослаблять assert'ы ради покрытия;
- нельзя заменять содержательные проверки формальными;
- новый business path должен иметь tests на happy/error/business cases.

Если в coverage по ошибке попадают файлы, которые не должны учитываться, создай
или обнови `.coveragerc` и исключи их через `omit`.

Пример:

```ini
[run]
source = src
omit =
    src/database/postgres/migration/*
    src/main.py
```

Антипример:

```python
def test_service_smoke():
    assert service is not None
```

Почему плохо: даёт покрытие строк, но не покрывает поведение.

## Команды Запуска

Локально:

```bash
make test-unit
make test-integration
make test-coverage
make test-migrations
```

Из `Makefile`:

- `make test-unit` -> `uv run --group test pytest test/unit -v`;
- `make test-integration` -> `POSTGRES_IMAGE=$(POSTGRES_IMAGE) uv run --group test pytest test/integration -v`;
- `make test-coverage` -> все тесты с `pytest-cov`;
- `make test-migrations` -> `migration-test` с `alembic.dev.ini`.

Для завершения задачи с тестами обязательна команда `make test-coverage`.
Проверяй, что итоговый `TOTAL` в coverage report не ниже 80%.

## Чеклист Перед Завершением

Перед сдачей проверь:

- тест лежит на правильном уровне;
- путь теста повторяет путь production-кода в `src`;
- settings для тестов лежат в `test/unit/settings` или `test/integration/settings`;
- unit не поднимает инфраструктуру;
- integration использует реальные Postgres/Redis/broker через testcontainers;
- endpoint tests не добавлены;
- E2E tests не добавлены;
- внешний сервис замокан только если тест не про этот сервис и нет стабильного container;
- test data создаётся явно и читаемо;
- используются существующие fixtures/helpers;
- async calls имеют `await`;
- нет `sleep` без проверки условия;
- asserts проверяют бизнес-поведение;
- error paths проверяются через `pytest.raises`;
- тест не зависит от порядка запуска;
- тест не оставляет состояние после выполнения;
- имена `test_<action>_<expected_behavior>` понятны;
- новые helpers маленькие и не скрывают persistence;
- `make test-coverage` запущен;
- суммарное покрытие не ниже 80%;
- если лишние файлы попали в coverage, добавлен `.coveragerc` с `omit`.
