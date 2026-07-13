# PetStore API

Учебный backend-проект на FastAPI: каталог питомцев с PostgreSQL как основным хранилищем, Redis-кешем для ускорения чтения, метриками Prometheus и CI-проверкой тестов с coverage.

Три endpoint'а чтения специально замедлены через `HEAVY_OPERATION_DELAY`, чтобы показать разницу между холодным запросом в PostgreSQL и горячим ответом из Redis.

## Стек

| Компонент | Технология |
|---|---|
| Web-фреймворк | FastAPI |
| ASGI-сервер | Uvicorn |
| ORM и миграции | SQLAlchemy async, Alembic |
| База данных | PostgreSQL 16 |
| Кеш | Redis 7 |
| Метрики | prometheus-fastapi-instrumentator, Prometheus, Grafana |
| Тесты | pytest, pytest-asyncio, pytest-cov, testcontainers |
| CI | GitHub Actions |
| Python | 3.11+ |

## Архитектура

```text
src/
  app/                    # FastAPI app, lifespan, /health, /metrics
  interfaces/             # HTTP-роуты
  logic/                  # Бизнес-логика PetService
  entity/                 # Pydantic-схемы
  database/
    postgres/             # SQLAlchemy connection, tables, DAO, Alembic migrations
    redis/                # Redis client, cache DAO, decorators, key maker, encoder
  settings/               # Pydantic Settings
monitoring/
  prometheus.yml          # scrape /metrics
test/
  unit/
  integration/
```

## Redis и отказоустойчивость

Redis используется только как кеш. Источник истины для бизнес-данных - PostgreSQL.

Приложение поддерживает graceful degradation:

- при старте Redis проверяется через `PING`, но недоступность Redis не валит FastAPI;
- если чтение из Redis падает, сервис выполняет исходный запрос к PostgreSQL;
- если запись результата в Redis падает, клиент все равно получает результат;
- если инвалидация Redis падает, операция с PostgreSQL не откатывается.

В `docker-compose.yml` для Redis подключен volume `redis_data:/data` и включен AOF:

```yaml
command: ["redis-server", "--appendonly", "yes"]
```

Это ускоряет восстановление кеша после рестарта Redis. Потеря Redis-кеша не приводит к потере бизнес-данных: кеш можно прогреть заново из PostgreSQL.

## Кеширование

Кеширование реализовано в `src/database/redis/cache_manager.py` через декораторы `cache_manager`.

`@cache_manager.cache` применяется к медленным методам чтения:

1. строит детерминированный ключ через `KeyMaker`;
2. пытается прочитать значение из Redis;
3. при cache hit возвращает десериализованный результат;
4. при cache miss выполняет исходный метод;
5. сохраняет результат в Redis с TTL;
6. добавляет ключ в индекс `cache_index:{entity}:{entity_id}`.

`@cache_manager.invalidate` применяется к методам изменения данных:

1. сначала выполняет операцию в PostgreSQL;
2. ищет индексные ключи Redis для сущности;
3. удаляет связанные cache keys и index keys;
4. при ошибке Redis возвращает успешный результат основной операции.

## Локальный запуск

Скопируйте пример окружения:

```bash
cp .env.example .env
```

Поднимите инфраструктуру:

```bash
docker compose up -d
```

По умолчанию наружу публикуются:

- PostgreSQL: `localhost:5433`;
- Redis: `localhost:6380`;
- Prometheus: `http://localhost:9090`;
- Grafana: `http://localhost:3000`.

Установите зависимости:

```bash
make sync
```

Примените миграции:

```bash
uv run alembic upgrade head
```

При необходимости заполните базу тестовыми питомцами:

```bash
uv run python scripts/seed.py
```

Запустите приложение:

```bash
make start
```

Приложение будет доступно на `http://127.0.0.1:8000`.

## Endpoint'ы

| Метод | Путь | Назначение |
|---|---|---|
| `GET` | `/health` | Проверка, что приложение отвечает |
| `GET` | `/metrics` | Prometheus-метрики приложения |
| `POST` | `/pets` | Создать питомца и инвалидировать кеш |
| `PATCH` | `/pets/{pet_id}` | Обновить питомца и инвалидировать кеш |
| `GET` | `/pets/{pet_id}` | Получить питомца по ID |
| `GET` | `/pets/search` | Найти питомцев по фильтрам |
| `GET` | `/pets/{pet_id}/recommendations` | Получить похожих питомцев |

## Проверка кеша

Холодный запрос идет в PostgreSQL и занимает около `HEAVY_OPERATION_DELAY` секунд:

```bash
curl -s http://127.0.0.1:8000/pets/1
```

Повторный запрос с теми же параметрами возвращается из Redis значительно быстрее:

```bash
curl -s http://127.0.0.1:8000/pets/1
```

Проверка graceful degradation:

```bash
docker compose stop redis
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/pets/1
```

Приложение должно продолжить отвечать и читать данные из PostgreSQL. После проверки Redis можно вернуть:

```bash
docker compose start redis
```

## Мониторинг

FastAPI публикует метрики на `/metrics`. Prometheus из `monitoring/prometheus.yml` собирает их с `host.docker.internal:8000`.

Порядок локальной проверки:

1. Запустить приложение командой `make start`.
2. Запустить инфраструктуру `docker compose up -d`.
3. Открыть Prometheus: `http://localhost:9090`.
4. Открыть Grafana: `http://localhost:3000`.

## Тесты и CI

Команды проекта:

```bash
make test-unit
make test-integration
make test-migrations
make test-coverage
make test-all
```

Integration tests используют testcontainers для PostgreSQL и Redis, поэтому для них нужен Docker.

GitHub Actions workflow находится в `.github/workflows/ci.yml`. CI устанавливает зависимости через `uv sync --group test --frozen` и запускает:

```bash
uv run --group test -- python -m pytest test --cov=src --cov-report=term --cov-report=term-missing:skip-covered --cov-fail-under=80
```
