# CODESTYLE.md

## Назначение

Этот файл — основной гайд по стилю разработки микросервисов backend-платформы.
Его цель: дать coding agents и разработчикам прикладные правила, как писать новый код
в едином стиле сервисов, максимально используя `orem_core` и `api-client`.

Документ не должен быть привязан к одному сервису. Если правило зависит от конкретной
предметной области, смотри существующий аналог в текущем сервисе и сохраняй локальный стиль.

## Архитектура проекта

Типовой сервис разделяется на слои:

- `interfaces/` или `interface/` — HTTP-слой: routers, OpenAPI, dependencies,
  request/response validation, mappers.
- `logic/` — application/service layer: use cases, orchestration, бизнес-правила,
  вызовы DAO и внешних сервисов через clients.
- `entities/` или `entity/` — доменные dataclass-модели `*DC`, enum, чистые доменные
  вычисления и helpers.
- `database/postgres/table/` — SQLAlchemy ORM-модели `*DB`.
- `database/postgres/dao/` — DAO/repository слой поверх `orem_core.database.postgres.dao.abs.BaseDAO`.
- `database/postgres/migration/` — Alembic migrations и env.
- `settings/` или `setting/` — Pydantic Settings и сборка общего `Settings`.
- `exceptions/` или `exception/` — доменные/application ошибки `*Error`.
- `app/` — сборка FastAPI, lifespan, resources, middleware, factories.
- `integration/` — только если интеграция не покрыта `api-client`. Для HTTP между
  микросервисами использовать `api-client`, а не самописный `httpx`-adapter.

Главное правило: сначала ищи готовый механизм в `orem_core` и `api-client`.
Новый локальный код допустим только если общего механизма нет или он не покрывает задачу.

## Границы слоёв

API-слой тонкий. Endpoint:

- описывает route decorator;
- принимает request/query/path параметры;
- подключает зависимости через `Depends`;
- вызывает service/use case;
- возвращает Pydantic response model, список Pydantic models или `PaginationResponse`.

В endpoint не должно быть SQLAlchemy-запросов, ручных транзакций, бизнес-пересчётов,
сырого `httpx`, разборов чужих auth headers и больших преобразований данных.

Правильно:

```python
@router.post(
    path="/orders/filter",
    response_model=PaginationResponse[OrderResponse],
)
async def get_orders(
    request: OrderFilterRequest,
    service: OrderService = Depends(OrderService.new_classic()),
) -> PaginationResponse[OrderDC]:
    return await service.get_by_filters(
        filter_request=request.to_filter_request(model=OrderDB),
        skip=request.skip,
        limit=request.limit,
    )
```

Неправильно:

```python
@router.post("/orders/filter")
async def get_orders(request: dict, session: AsyncSession) -> dict:
    result = await session.execute(select(OrderDB))
    return {"data": result.scalars().all()}
```

Сервисный слой держит бизнес-логику и orchestration. DAO держит доступ к БД.
Доменные модели держат чистые вычисления, которые зависят только от атрибутов сущности.

## Основные паттерны

### Максимальное использование `orem_core`

Перед написанием локального механизма проверь `orem_core`:

- `ILogicBase` — базовый service layer с `get_by_id`, `get_all`, `get_by_filters`,
  `add`, `add_many`, `update`, `update_fields`, `delete`, `create_or_update`,
  `create_or_update_many`, `get_columns_unique_values`.
- `ServiceFactoryMixin` — `new_classic()` и `new_tx()` для DI и transaction boundary.
- `BaseDAO` — общий DAO с CRUD, filtering, pagination support, bulk upsert,
  relationship-aware conversion `ORM -> DC`.
- `FilterRequest`, `FilterChainRequest`, `FilterParam`, `QueryOperator` — единый
  язык фильтров.
- `PaginationResponse`, pagination/sort dependencies — единый API формат списков.
- `AppError`, common/auth exceptions, `ErrorMiddleware`, `api_response` — единый
  формат ошибок.
- `UserSessionContext`, `get_current_user`, `require_permissions`,
  `require_system_admin`, `require_any_admin`, `forward_current_user_headers` —
  единая авторизация и проброс пользователя.
- `LoggerMiddleware`, `setup_logger` — единое логирование.

Антипример: копировать в сервис собственную реализацию pagination, auth context,
transaction dependency, error middleware или DAO CRUD, если это уже есть в `orem_core`.

### Service Layer

Сервис наследуется от `ILogicBase[*DC]`, если работает с одной основной сущностью.
Если сервис оркестрирует несколько DAO или внешние clients, он всё равно должен сохранять
тонкий публичный API и принимать зависимости через constructor/factory.

Правильно:

```python
class OrderService(ILogicBase[OrderDC]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session=session)

    def _init_dao(self) -> OrderDAO:
        return OrderDAO(session=self._session)

    async def lock_order(
        self,
        *,
        order_id: int,
        user_id: int,
    ) -> OrderDC:
        return await self._dao.update_fields(
            entity_id=order_id,
            values={"is_lock": True, "lock_by": [user_id]},
            updated_by=user_id,
        )
```

Почему так правильно: service method выражает бизнес-действие, а БД-операция остаётся
в DAO/BaseDAO.

Антипример:

```python
async def lock_order(session: AsyncSession, order_id: int, user_id: int) -> dict:
    order = await session.get(OrderDB, order_id)
    order.is_lock = True
    await session.commit()
    return {"id": order.id}
```

### Repository / DAO Pattern

DAO наследуется от `BaseDAO[*DC]`, принимает `AsyncSession`, передаёт ORM-модель
в `super().__init__`.

Правильно:

```python
class OrderDAO(BaseDAO[OrderDC]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session=session, model=OrderDB)

    async def get_by_number(
        self,
        *,
        number: str,
    ) -> OrderDC:
        return cast(
            OrderDC,
            await self.get_by_filters(
                filter_request=FilterRequest(
                    filters=[
                        FilterParam(
                            field="number",
                            value=number,
                            operator=QueryOperator.EQUALS,
                        ),
                    ],
                    type=FilterType.AND,
                ),
                unique=True,
            ),
        )
```

Используй методы `BaseDAO`:

- `get_all()`;
- `get_by_id(entity_id=...)`;
- `get_by_filters(...)`;
- `count_by_filters(...)`;
- `add(domain_entity=...)`;
- `add_many(...)`;
- `update(domain_entity=...)`;
- `update_fields(entity_id=..., values=...)`;
- `create_or_update(...)`;
- `create_or_update_many(...)`;
- `delete_by_id(entity_id=...)`;
- `get_columns_unique_values(...)`.

Антипример: писать запросы на чистом SQLAlchemy, когда подходит `BaseDAO`.

```python
async def get_by_number(self, number: str) -> OrderDC:
    stmt = select(OrderDB).where(OrderDB.number == number)
    result = await self._session.scalar(stmt)
    if result is None:
        raise NotFoundObjectException("Order")
    return OrderDC.from_orm(result)
```

Так делать не надо. Сначала используй `get_by_filters`. Чистый SQLAlchemy expression
допустим только для действительно нестандартного запроса, который невозможно выразить
через `BaseDAO`/filter API. Даже тогда DAO должен вернуть `*DC`, а не ORM.

### DTO / Schema Separation

Разделяй модели по слоям:

- `*DB` — ORM-модель таблицы.
- `*DC` — доменная dataclass-модель.
- `*Request` — Pydantic входного API.
- `*Response` — Pydantic выходного API.
- `*Payload` — Pydantic payload для вложенных структур или межсервисных вызовов.

Поток данных по умолчанию:

```text
ORM (*DB) -> domain (*DC) -> Pydantic (*Response)
Pydantic (*Request) -> domain (*DC) -> DAO/BaseDAO -> ORM (*DB)
```

Поля на слоях должны совпадать по смыслу и вложенности. Если ORM имеет relationship,
то соответствующая вложенная сущность должна быть проброшена в `*DC` и в Pydantic response,
если API не обязан её скрыть или специально обогатить.

Правильно:

```python
@dataclass(kw_only=True)
class OrderDC(DomainBaseDC):
    name: str
    order_days: list[OrderDayDC] = field(default_factory=list)


class OrderResponse(BaseModel):
    id: int
    name: str
    order_days: list[OrderDayResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
```

Антипример: отдавать ORM, сырой `dict` или `str`.

```python
@router.get(path="/orders/{order_id}")
async def get_order(order_id: int) -> dict[str, Any]:
    return {"id": order_id, "status": "ok"}
```

Endpoint должен возвращать Pydantic model, `list[*Response]` или
`PaginationResponse[*Response]`. Сырой `dict` допустим только для технически
оговорённых простых ответов, где в сервисах уже принят такой контракт.

### Domain Dataclasses

Доменные dataclass всегда объявляются с `kw_only=True`.

Правильно:

```python
@dataclass(kw_only=True)
class OrderDC(DomainBaseDC):
    name: str
    period_start: date
    period_end: date
```

Неправильно:

```python
@dataclass
class OrderDC:
    name: str
    period_start: date
```

Если доменная модель связана с ORM, регистрируй её через `Registrator.register_orm`.

```python
@Registrator.register_orm(orm_cls=OrderDB)
@dataclass(kw_only=True)
class OrderDC(DomainBaseDC):
    name: str
```

### Вычисляемые поля домена

Не собирай вычисляемые поля руками в endpoint, mapper или случайном helper.
Вычисления должны жить рядом с доменной моделью:

- `@property`, если поле полностью вычисляется из текущих атрибутов и не хранится отдельно;
- class/static method доменной сущности, если нужно переиспользовать расчёт при сохранении;
- `__post_init__` или validator, если сохранённое поле должно синхронизироваться при создании модели.

Правильно:

```python
@dataclass(kw_only=True)
class OrderDC(DomainBaseDC):
    period_start: date
    period_end: date
    order_type: OrderType

    @property
    def duration_type(self) -> OrderDuration:
        return OrderDuration.from_period(
            period_start=self.period_start,
            period_end=self.period_end,
            order_type=self.order_type,
        )
```

Правильно для persisted computed fields:

```python
@dataclass(kw_only=True)
class UserNameDC:
    first_name: str
    last_name: str
    full_name: str = ""

    @classmethod
    def build_name_fields(
        cls,
        *,
        first_name: str,
        last_name: str,
    ) -> dict[str, str]:
        return {"full_name": f"{last_name} {first_name}".strip()}
```

Антипример:

```python
payload["duration_type"] = calc_duration(order.period_start, order.period_end)
payload["full_name"] = f"{last_name} {first_name}"
```

Так вычисления расползаются по слоям и начинают расходиться.

### Dependency Injection и transaction boundary

Для сервисов с БД используй factory:

- `Service.new_classic()` — чтение;
- `Service.new_tx()` — операции изменения.

Если сервису нужны внешние clients, расширяй factory по локальному паттерну, как
`FactoryMixin` в сервисах с `ServiceClients`: session берётся из `orem_core`,
clients — из `app.resources`.

Правильно:

```python
service: OrderService = Depends(OrderService.new_tx())
```

Неправильно:

```python
session = AsyncSession(...)
service = OrderService(session=session)
```

Внутри DAO/service не вызывай `commit()`. Граница транзакции задаётся dependency.
Для записи используй методы `BaseDAO`, которые делают нужный `flush()`.

### Авторизация и Session Context

Для обычных бизнес-сервисов авторизация берётся из `orem_core.auth`, а не копируется
из конкретного auth-сервиса.

Используй:

- `orem_core.auth.UserSessionContext`;
- `orem_core.auth.get_current_user`;
- `orem_core.auth.require_permissions`;
- `orem_core.auth.require_system_admin`;
- `orem_core.auth.require_company_admin`;
- `orem_core.auth.require_any_admin`;
- `orem_core.auth.forward_current_user_headers`.

Правильно:

```python
router.include_router(order_router, dependencies=[Depends(get_current_user)])
```

Правильно в service:

```python
session = UserSessionContext().require()
user_id = session.id
```

Правильно для downstream-вызовов:

```python
headers_provider = compose_request_headers_provider(
    {
        X_INTERNAL_REQUEST_HEADER: "true",
        X_SERVICE_NAME_HEADER: service_name,
    },
    lambda: forward_current_user_headers(service_name=service_name),
)
```

Антипример:

```python
user_id = int(request.headers["X-UserId"])
```

Парсинг auth headers вручную в routers/services запрещён. Это ответственность
middleware/core auth layer.

### Интеграции между микросервисами через `api-client`

HTTP-вызовы между внутренними сервисами делать через `/backend/lib/api-client`.
Не создавай локальный `httpx.AsyncClient` в бизнес-коде.

Правильно:

```python
def build_service_clients(settings: Settings) -> ServiceClients:
    headers_provider = compose_request_headers_provider(
        {
            X_INTERNAL_REQUEST_HEADER: "true",
            X_SERVICE_NAME_HEADER: settings.PROJECT_INFO.get_name(),
        },
        lambda: forward_current_user_headers(
            service_name=settings.PROJECT_INFO.get_name(),
        ),
    )
    return ServiceClients(
        [
            AdminServiceClient(
                ServiceClientConfig(
                    base_url=settings.ADMIN_SERVICE.BASE_URL,
                    request_headers_provider=headers_provider,
                ),
            ),
        ],
    )
```

Правильно в service:

```python
client = service_clients.resolve(AdminServiceClient)
department = await client.departments.get(department_id=department_id)
```

Если для сервиса ещё нет клиента:

1. Добавь typed client в `api-client`.
2. Опиши Pydantic schemas клиента.
3. Подключи client через `ServiceClients` в lifespan/resources вызывающего сервиса.
4. Пробрасывай auth/request headers через `compose_request_headers_provider`.
5. Ошибки `api_client.errors` оборачивай в доменные `*Error`, если они выходят наружу.

Антипример:

```python
async with httpx.AsyncClient() as client:
    response = await client.post(url, json=payload)
```

Исключение: внешний провайдер вне внутренней mesh-платформы, для которого нет и не должно
быть общего service client. Даже тогда adapter должен быть изолирован и typed.

### Bulk upsert и association updates

Если `create_or_update_many(...)` или `update_fields(...)` уже возвращают актуальные
доменные сущности, возвращай их результат. Не делай лишний `get_by_id()` после записи
без необходимости.

Правильно:

```python
links = await self._link_dao.create_or_update_many(
    domain_entities=[
        OrderLinkDC(order_id=order_id, target_id=target_id)
        for target_id in target_ids
    ],
    user_id=user_id,
)
return links
```

Правильно:

```python
return await self._dao.update_fields(
    entity_id=order_id,
    values={"status": OrderStatus.APPROVED},
    updated_by=user_id,
)
```

Антипример:

```python
await self._dao.update_fields(entity_id=order_id, values={"status": status})
return await self._dao.get_by_id(order_id)
```

Так появляется лишний запрос. Делай так только если после записи нужно специально
перезагрузить другую агрегированную структуру, которую метод записи не возвращает.

## Naming conventions

Файлы и модули:

- Python modules — `snake_case.py`.
- Роутер — по ресурсу: `orders.py`, `app.py`, `common.py`.
- Request/response schemas — в `interfaces/validation/...`.
- Mappers API/domain — в `interfaces/mappers/...`, если преобразование не помещается
  в одну строку endpoint.
- ORM — в `database/postgres/table/...`.
- DAO — в `database/postgres/dao/...`.
- Service/use case — в `logic/...`.
- Settings — в `settings/base.py` или `setting/base.py`.

Классы:

- Domain dataclass: `*DC`.
- ORM model: `*DB`.
- DAO/repository: `*DAO`.
- Service/use case: `*Service`, `*Order`, `*Orchestrator` по локальному стилю сервиса.
- Request schema: `*Request`.
- Response schema: `*Response`.
- Payload schema: `*Payload`.
- Settings: `*Settings`.
- Domain/application errors: суффикс `Error`.
- Enum: осмысленное имя в `PascalCase`, значения как в домене/API.

Функции:

- dependency providers: `get_*`, `require_*`;
- converters/mappers: `to_*`, `*_to_*`;
- builders: `build_*`;
- private helpers: `_get_*`, `_build_*`, `_require_*`.

Константы:

- `UPPER_SNAKE_CASE`;
- permission codes, header names, stable field groups — constants, не inline strings.

Вызовы функций:

- Если у метода/функции больше одного параметра, передавай аргументы именованно.
- Исключение: очевидные single-value constructors и библиотечные API, где позиционный
  вызов является устойчивым локальным стилем.

Правильно:

```python
await service.import_generate(
    input_order_type=input_order_type,
    period_start=period_start,
    period_end=period_end,
    file_url=file_url,
    department_name=department_name,
)
```

Неправильно:

```python
await service.import_generate(input_order_type, period_start, period_end, file_url, department_name)
```

## Error handling

Доменные/application ошибки:

- лежат в `exceptions/` или `exception/`;
- наследуются от `AppError` или принятой базовой ошибки сервиса;
- имеют суффикс `Error`;
- имеют стабильный `code`;
- имеют `http_status`;
- имеют русское `default_message`.

Правильно:

```python
class DepartmentIdNotProvidedError(AppError):
    code = "DEPARTMENT_ID_NOT_PROVIDED"
    http_status = status.HTTP_400_BAD_REQUEST
    default_message = "Не передан идентификатор подразделения"
```

В routers добавляй ошибки в OpenAPI:

```python
responses=api_response(
    "Операция успешно выполнена",
    errors=[DepartmentIdNotProvidedError],
)
```

Где бросать:

- dependencies — auth/access ошибки;
- service layer — бизнес-ошибки и ошибки orchestration;
- DAO — data access semantics, `NotFoundObjectException`, невозможность модели/поля.

Не бросай generic `Exception`. Не используй `HTTPException` в бизнес-слое.
Если external/client ошибка должна выйти в API, оберни её в доменный `*Error`.

Все тексты ошибок — на русском.

## Logging

Логирование настраивается через `orem_core.logger.config.setup_logger()` и
`LoggerMiddleware`. Новый сервисный код не должен настраивать logging заново.

Если нужен ручной лог:

```python
logger = structlog.stdlib.get_logger(__name__)
logger.info("Заявка отправлена во внешний сервис", order_id=order_id)
```

Правила:

- сообщения логов — на русском;
- добавляй структурные поля: `order_id`, `user_id`, `request_id`, `service_name`;
- логируй границы внешних интеграций, важные бизнес-события и восстановимые ошибки;
- не логируй токены, cookies, secrets, пароли, полные персональные payload.

Не делай `logging.basicConfig()` и собственные formatters в feature-коде.

## Configuration

Настройки лежат в `settings/` или `setting/` и читаются через `get_settings()`.
Каждая группа настроек — отдельный `BaseSettings` с `model_config_with_prefix(...)`.

Правильно:

```python
class AdminServiceSettings(BaseSettings):
    BASE_URL: str = Field(...)

    model_config = model_config_with_prefix("ADMIN_SERVICE_")
```

Недопустимо добавлять дефолты для env-настроек по умолчанию. Все переменные, которые
зависят от окружения, должны быть обязательными через `Field(...)` и описаны в
`.env.example`.

Дефолт допустим только как осознанное исключение для безопасного доменного поведения,
не зависящего от окружения. Такое исключение должно быть очевидно из имени поля и
описано в `.env.example`, если поле всё равно может задаваться через env.

Неправильно:

```python
class AdminServiceSettings(BaseSettings):
    BASE_URL: str = Field("http://admin-service/api")
```

Неправильно:

```python
base_url = os.getenv("ADMIN_SERVICE_BASE_URL")
```

Добавляя настройку:

1. Добавь поле в нужный `*Settings`.
2. Используй `UPPER_SNAKE_CASE`.
3. Сделай `Field(...)`, если нет доказанной причины для дефолта.
4. Добавь переменную в `.env.example`.
5. Используй настройку через `get_settings()` или передай settings в resource factory.

## Database layer

ORM-модели:

- наследуются от `TableEntities`;
- используют SQLAlchemy 2 style: `Mapped[...] = mapped_column(...)`;
- таблицы называются plural `snake_case`;
- поля называются `snake_case`;
- FK поля — `<resource>_id`;
- relationship описываются явно через `relationship(...)`;
- для relationship по умолчанию используй `lazy="selectin"`, если нет причины иначе;
- при циклических imports используй `TYPE_CHECKING`.

Relationship предпочтительнее ручных join. Если сущности связаны в домене, связь должна
быть видна на всех слоях:

```text
relationship в *DB -> вложенное поле в *DC -> вложенное поле в *Response
```

Исключения: API специально скрывает поле, агрегирует его иначе или обогащает данными
из другого сервиса.

Правильно:

```python
class OrderDB(TableEntities):
    __tablename__ = "orders"

    order_days: Mapped[list["OrderDayDB"]] = relationship(
        back_populates="order",
        lazy="selectin",
    )
```

Неправильно:

```python
stmt = select(OrderDB, OrderDayDB).join(OrderDayDB)
rows = await session.execute(stmt)
```

Если это обычная связь, оформи relationship и дай `BaseDAO`/registrator нормально
собрать `ORM -> DC`.

DAO:

- не возвращает ORM наружу;
- не делает `commit()`;
- использует `BaseDAO` для CRUD/update/delete/upsert/filter;
- raw SQLAlchemy expression — крайний случай, не default.

Миграции:

- добавляй Alembic migration на изменение таблиц;
- импортируй новые table modules в `database/postgres/table/__init__.py`, чтобы metadata
  видела модель;
- имена constraints делай стабильными, особенно для явно создаваемых FK/index.

## API layer

Router:

- один ресурс или поддомен — один router module;
- `APIRouter(prefix=..., tags=[...])`;
- все endpoint decorators пишутся с `path=...`;
- routers подключаются централизованно в `interfaces/routes/__init__.py` или
  `interface/router/__init__.py`.

Правильно:

```python
@router.post(
    path="/export",
    summary="Экспорт заявки",
    response_model=FileResponse,
)
async def export_order(
    request: ExportOrderRequest,
    service: ExportOrderServiceDep,
) -> FileResponse:
    return await service.export(request=request)
```

Неправильно:

```python
@router.post("/export")
async def export_order(request: dict) -> str:
    return "ok"
```

Request/response:

- request body — `*Request`;
- response — `*Response`, `list[*Response]`, `PaginationResponse[*Response]` или
  специальная Pydantic model;
- query/path параметры типизируются через `Annotated[..., Query/Path(...)]` или
  переиспользуемые aliases;
- `responses=api_response(...)` должен перечислять доменные ошибки endpoint;
- `summary`, `description`, docstring — на русском.

Фильтрация/пагинация/сортировка:

- используй `orem_core` pagination/sort dependencies и `PaginationResponse`;
- фильтры конвертируй в `FilterRequest`/`FilterChainRequest`;
- не изобретай новый формат фильтров внутри одного endpoint.

Если меняется API contract:

1. Создай markdown-файл с описанием изменения.
2. Укажи endpoint, метод и path.
3. Опиши “было” и “стало”.
4. Перечисли изменённые request/response fields, status codes, error codes.
5. Объясни причину изменения.
6. Отметь совместимость: breaking/non-breaking.

Имя файла выбирай по локальному стилю документации. Если отдельного места нет,
используй `API_CONTRACT_CHANGE.md` или `docs/api-contracts/<short-feature-name>.md`.

## Async code

Сервисный код асинхронный:

- endpoints — `async def`;
- PostgreSQL — `AsyncSession`;
- межсервисные HTTP-вызовы — `api-client`, внутри он использует `httpx.AsyncClient`;
- долгоживущие clients/resources создаются в lifespan и закрываются там же.

Правила:

- любой I/O вызывай через `await`;
- не создавай HTTP client на каждый request;
- не используй sync network/file/database calls в request path;
- не смешивай sync и async SQLAlchemy;
- resource, который нужен многим request, клади в `AppResources`;
- зависимости resource отдавай через typed aliases `Annotated[..., Depends(...)]`.

## Документирование кода

Докстринги, комментарии, ошибки и логи пишутся на русском.

Docstring нужен:

- публичному service/use-case классу;
- публичному service method, если название не раскрывает всё поведение;
- endpoint, если OpenAPI description недостаточно;
- сложному domain helper.

Комментарии нужны только для нетривиальной логики: transaction edge case,
сложное доменное правило, интеграционная причина, compatibility workaround.

Не комментируй очевидное:

```python
# Получаем заявку по id
order = await self.get_by_id(order_id)
```

## Как добавлять новую функциональность

1. Найди ближайший аналог в текущем сервисе или соседнем микросервисе.
2. Проверь, есть ли готовый механизм в `orem_core` или `api-client`.
3. Добавь/обнови `*DC` в `entities/` с `@dataclass(kw_only=True)`.
4. Если нужна БД, добавь `*DB`, relationship, export таблицы и migration.
5. Добавь DAO только для data access, наследуйся от `BaseDAO`.
6. Добавь service/use case в `logic/`; бизнес-правила держи там или в доменной модели.
7. Добавь request/response Pydantic schemas.
8. Добавь mapper, если преобразование между API и domain не помещается в простую строку.
9. Добавь router endpoint с `path=...`, `response_model`, `api_response`, dependencies.
10. Для чтения используй `new_classic()`, для записи — `new_tx()`.
11. Для межсервисной интеграции добавь/используй `api-client`, подключи его через resources.
12. Добавь settings через обязательные `Field(...)` и опиши env в `.env.example`.
13. Добавь доменные `*Error` и OpenAPI responses.
14. Если изменён API contract, создай markdown с “было/стало/почему”.
15. Если появился новый повторяемый паттерн, обнови этот файл.

## Как менять существующий код

- Сначала найди аналогичный пример.
- Не вводи новый стиль без причины.
- Не смешивай уровни абстракции.
- Не меняй публичные контракты без необходимости.
- Если контракт меняется, документируй изменение отдельным markdown-файлом.
- Сохраняй совместимость, если endpoint или client уже используется другими сервисами.
- При изменении поля обнови все слои: `*DB`, migration, `*DC`, `*Request`,
  `*Response`, DAO/service, mapper, api-client schemas при межсервисном контракте.
- Не дублируй функционал `orem_core`.
- Не обходи `api-client` для внутренних HTTP-вызовов.
- Не добавляй дефолты в settings без явного основания.
- Не возвращай из API сырой `dict`, `str` или ORM вместо Pydantic contract.

## Чеклист перед завершением задачи

- Код следует существующим паттернам сервиса.
- Проверено, что нужного механизма нет в `orem_core`/`api-client`, или он использован.
- Business logic не попала в router.
- SQL/ORM access не попал в service/router при наличии подходящего `BaseDAO`.
- DAO возвращает `*DC`, не ORM.
- `@dataclass(kw_only=True)` используется для доменных dataclasses.
- Endpoint decorators используют `path=...`.
- API возвращает Pydantic model, `list[*Response]` или `PaginationResponse`.
- Вызовы с несколькими параметрами используют именованные аргументы.
- Ошибки имеют суффикс `Error` и русский текст.
- Комментарии, docstrings и logs написаны на русском.
- Settings обязательные через `Field(...)`; env добавлены в `.env.example`.
- Внутренние HTTP-интеграции идут через `api-client`.
- Relationship отражён в `*DB -> *DC -> *Response`, если связь нужна API.
- Нет лишнего `get_by_id()` после `update_fields()`/`create_or_update_many()`.
- При изменении API contract создан markdown с “было/стало/почему”.
