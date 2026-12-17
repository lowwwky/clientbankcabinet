# Интернет-кабинет клиента банка

Четыре процесса FastAPI используют общую PostgreSQL bankclient и код core.
Support проверяет ссылку на FAQ через faq.service.get_faq в той же транзакции.
Так при создании обращения не нужен дополнительный HTTP-запрос.
Для запуска каждого процесса нужен весь пакет clientbank.

## Запуск в PowerShell

Из корня проекта с Docker Desktop и Python 3.13+. Один раз создайте локальный
файл настроек. Существующий .env останется без изменений. Сохраните .env.local
для последующих запусков и не добавляйте его в Git.

```powershell
if (!(Test-Path .env.local)) {
    $db = python -c "import secrets; print(secrets.token_hex(24))"
    $key = python -c "import secrets; print(secrets.token_hex(32))"
    Get-Content .env.template | ForEach-Object {
        $_ -replace '^POSTGRES_PASSWORD=$', "POSTGRES_PASSWORD=$db" -replace '^APP_CONFIG__AUTH__SECRET=$', "APP_CONFIG__AUTH__SECRET=$key"
    } | Set-Content -Encoding utf8 .env.local
}
docker compose --env-file .env.local up --build auth clients faq support
```

Compose запускает PostgreSQL 17 в отдельном томе bankdata и применяет Alembic.
Старый том pgdata не переносится. Для запуска одного сервиса укажите только его имя.
Открывайте /docs на 127.0.0.1 с соответствующим портом. Во всех запросах
используйте одно имя хоста, чтобы отправлялась общая cookie.

## Локальный запуск без контейнеров приложений

```powershell
python -m pip install poetry
poetry install --no-root
docker compose --env-file .env.local up -d --wait pg
$env:PYTHONPATH = "clientbank"
poetry run alembic -c clientbank/alembic.ini upgrade head
poetry run python main.py
```

В PyCharm можно запустить корневой main.py напрямую. Настройки из .env.local имеют приоритет над .env, а переменные окружения имеют приоритет над обоими файлами. Swagger доступен по адресу http://127.0.0.1:8000/docs.

Вместо общего запуска можно выбрать отдельный процесс в настроенном окружении.

```powershell
poetry run uvicorn auth.main:app --port 8001 --no-access-log
poetry run uvicorn clients.main:app --port 8002 --no-access-log
poetry run uvicorn faq.main:app --port 8003 --no-access-log
poetry run uvicorn support.main:app --port 8004 --no-access-log
```

## API

| Сервис | Доступ | Метод и путь |
|---|---|---|
| auth 8001 | Все | POST /auth/register, POST /auth/login |
| auth | Действующая refresh-cookie | POST /auth/refresh, POST /auth/logout |
| clients 8002 | Владелец | GET /clients/me/info/, PATCH /clients/me/update/, PATCH /clients/me/photo/update/, DELETE /clients/me/delete |
| clients | Владелец | GET /clients/documents/all/, POST /clients/documents/add/, PATCH /clients/documents/update/, DELETE /clients/documents/delete/ |
| clients | Владелец | GET /clients/relations/all/, POST /clients/relations/add/, DELETE /clients/relations/delete/ |
| faq 8003 | Клиент | GET /faq?category=Карты&q=оплата, GET /faq/{faq_id}, PUT /faq/{faq_id}/vote |
| faq | Администратор | POST /faq, PUT /faq/{faq_id}, DELETE /faq/{faq_id} |
| support 8004 | Владелец | POST /support/requests/open/, GET /support/requests/all/, GET /support/requests/{request_id}, PATCH /support/requests/{request_id}/update/ |
| support | Администратор | PATCH /support/requests/{request_id}/status |

Регистрация принимает JSON с last_name, first_name, birth_date, phone, email и password.
Вход принимает форму username (email) и password. Ответ 204 устанавливает две HttpOnly-cookie.
bank_session содержит access JWT (по умолчанию 1 час), bank_refresh действует
на /auth (по умолчанию 7 дней, APP_CONFIG__AUTH__REFRESH_SECONDS).
После истечения JWT отправьте POST /auth/refresh без тела с cookie.
Ответ 204 заменяет обе cookie и продлевает сессию. Старый refresh больше не работает.
При 401 на обновлении войдите снова. POST /auth/logout отзывает текущую
refresh-сессию и удаляет обе cookie. Скопированный JWT действует до истечения срока. Для HTTPS
задайте APP_CONFIG__AUTH__COOKIE_SECURE=true. Контактный email профиля меняется
отдельно от логина. Права сотрудника назначает администратор базы через
client_credentials.is_superuser. Регистрация их не выдаёт.

Для изменения и удаления документа передайте document_id в строке запроса.
При наличии зависимых записей удаление профиля возвращает 409.
Оценка {"helpful":true} заменяет предыдущую оценку клиента.
Обращение принимает reason, description и необязательные faq_id и operation_id.
Клиент редактирует только новое обращение. Администратор передаёт поле status.
Допустимая последовательность — Создано → В работе → Закрыто.

## Тесты

После установки зависимостей выполните `poetry run python -m pytest -q`.
Для каждого теста создаётся отдельная SQLite в памяти с внешними ключами.
Docker и .env не нужны. PostgreSQL-специфичные запросы и миграции проверяйте отдельно.
