# AGENTS.md

## Назначение

Это главный входной файл для coding agents в этом репозитории. Он не заменяет
`CODESTYLE.md` и `TESTING.md`, а направляет агента: какие правила читать, как выбирать
уровень изменений, какие проверки запускать и как завершать задачу.

## Карта документации

- `CODESTYLE.md` — правила production-кода: слои `interface -> logic -> entity/DAO`,
  использование `orem_core` и `api-client`, DTO/DC/DB-модели, ошибки, настройки,
  миграции и границы ответственности.
- `TESTING.md` — правила тестов: unit/integration уровни, фикстуры, testcontainers,
  запрет endpoint/E2E-тестов для микросервисной бизнес-логики, стиль assert'ов.
- `README.md` — необязательный справочный источник, если файл есть и нужен
  продуктовый контекст. Не считай его обязательным или всегда актуальным.
- `Makefile` — основные команды разработки, проверок, тестов и миграций.
- `pyproject.toml`, `mypy.ini`/`ty.toml`, `pytest.ini`, `.pre-commit-config.yaml` — настройки
  инструментов.
- `src/database/postgres/migration/` и `alembic*.ini` — миграции PostgreSQL.
- `k8s/` и `.gitlab-ci.yml` — deployment/CI-конфигурация.

## Приоритет правил

1. Явные инструкции пользователя.
2. `AGENTS.md`.
3. `CODESTYLE.md` для production-кода.
4. `TESTING.md` для тестов.
5. Существующие паттерны репозитория.
6. Общие best practices.

Если есть конфликт, следуй более конкретному документу. Не выдумывай новый стиль и не
переноси практики из других проектов без причины.

## Review output mode

Default review output is compact.

Use detailed/full report only when explicitly requested by the user:

- `full report`
- `detailed report`
- `подробный отчёт`

## Перед началом задачи

Агент обязан:

- определить тип задачи: feature, bugfix, refactor, test, config, migration, docs;
- прочитать релевантные документы из карты выше;
- найти похожие реализации через `src/` и `test/`;
- начинать с локальных паттернов проекта, а не с абстрактных best practices;
- не менять архитектуру, публичные контракты и workflow без необходимости.

## Роутинг по типам задач

### Новая production-фича

Прочитай `CODESTYLE.md`. Реализуй через существующие слои `interface`, `logic`,
`entity`, `database/postgres/dao`, `setting`, `integration`. Сначала проверь, есть ли
подходящий механизм в `orem_core` или `api-client`.

### Изменение существующего production-кода

Прочитай `CODESTYLE.md`. Сначала найди аналогичный код. Меняй минимально и сохраняй
границы слоёв.

### Unit tests

Прочитай `TESTING.md`. Клади тесты в `test/unit/...` по структуре production-кода.
Проверяй чистую логику, mappers, validators и service orchestration без реальной
инфраструктуры.

### Integration tests

Прочитай `TESTING.md`. Клади тесты в `test/integration/...`. Проверяй service/DAO с
реальными ресурсами. Если проект использует testcontainers для зависимости, не заменяй
её моками.

### Рефакторинг

Прочитай `CODESTYLE.md`. Не меняй публичные контракты без причины. Не смешивай
рефакторинг с изменением поведения.

### Исправление бага

Найди причину, а не только симптом. Добавь или обнови тест, если это уместно.
Исправляй минимально.

### Конфигурация / инфраструктура

Следуй существующим паттернам `setting/`, `.env.example`, `k8s/`, `Makefile`,
`alembic*.ini` и CI. Не хардкодь значения.

### Документация

Обновляй только релевантные документы. Не дублируй большие разделы из `CODESTYLE.md`,
`TESTING.md` или `README.md`.

## Нельзя

- Не игнорировать `CODESTYLE.md`.
- Не игнорировать `TESTING.md`.
- Не вводить новый архитектурный стиль без причины.
- Не смешивать business logic с API/DB слоями.
- Не мокать реальные зависимости в integration tests, если проект использует
  testcontainers.
- Не удалять тесты ради зелёного CI.
- Не ослаблять assert'ы.
- Не добавлять хардкод.
- Не логировать секреты, токены, cookie и credentials.
- Не делать большой косметический рефакторинг вместе с фичей.
- Не менять production-код ради плохого теста без объяснения.

## Команды проекта

- Установка зависимостей: `make sync`
- Запуск приложения: `make start`
- Линтер: `make lint`
- Форматтер: `make format`
- Typecheck: `make check-types`
- Unit tests: `make test-unit`
- Integration tests: `make test-integration` (нужен Docker; использует testcontainers)
- All tests: отдельной команды без coverage в `Makefile` не найдено; смотри
  `Makefile`, `pyproject.toml`, `.gitlab-ci.yml`
- Coverage: `make test-all-cov`
- Установка pre-commit hooks: `make setup-precommit`
- Запуск pre-commit: `make check-precommit`
- Миграции: `make migrate`
- Откат миграции: `make rollback`
- Сброс миграций: `make reset-database`
- Генерация миграции: `make generate-migration`
- Проверка миграций: `make test-migrations` (нужен Docker; использует
  `migration-tester` из dependency group `test`)

Если нужной команды нет, не выдумывай её. Проверь `Makefile`, `pyproject.toml`,
`.pre-commit-config.yaml`, `.gitlab-ci.yml`, `Dockerfile`,
`docker-compose.yml`/`docker-compose.yaml` при их наличии. `README.md` можно
использовать как дополнительный источник, но не как обязательный и не как источник
истины без сверки с конфигурацией проекта.

## Правила изменения документации

Обновляй:

- `CODESTYLE.md`, если появился новый production-паттерн;
- `TESTING.md`, если появился новый тестовый паттерн;
- `AGENTS.md`, если изменился роутинг, команды или workflow.

Не обновляй документацию ради мелких локальных изменений.

## Workflow выполнения задачи

1. Определить тип задачи.
2. Прочитать релевантные документы.
3. Найти похожие реализации.
4. Составить минимальный план.
5. Внести изменения.
6. Добавить или обновить тесты, если нужно.
7. Запустить релевантные проверки.
8. Обновить документацию, если появился новый паттерн.
9. В финальном ответе описать изменения и проверки.

## Финальный ответ агента

Агент должен сообщить:

- что изменено;
- какие правила и документы использовались;
- какие проверки запускались;
- что не удалось проверить;
- есть ли риски.
