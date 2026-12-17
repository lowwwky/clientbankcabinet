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
| clients | Владелец | DELETE /clients/me/photo/ |
| clients | Владелец | GET /clients/documents/types/, GET /clients/documents/main/, GET /clients/documents/{document_id} |
| faq | Клиент | GET /faq/categories |
| support | Оператор или администратор | PATCH /support/requests/{request_id}/status (совместимость) |
| support | Оператор или администратор | GET /support/employees/requests/, GET /support/employees/requests/new/, GET /support/employees/requests/my/, GET /support/employees/requests/{request_id} |
| support | Оператор или администратор | PATCH /support/employees/requests/{request_id}/assign, PATCH /support/employees/requests/{request_id}/status, PATCH /support/employees/requests/{request_id}/dispute |
| support | Владелец | GET и POST /support/chats/, GET и POST /support/chats/{chat_id}/messages |
| support | Оператор или администратор | GET /support/employees/chats/, GET и POST /support/employees/chats/{chat_id}/messages |

Регистрация принимает JSON с last_name, first_name, birth_date, phone, email и password.
Вход принимает форму username (email) и password. Ответ 204 устанавливает две HttpOnly-cookie.
bank_session содержит access JWT (по умолчанию 1 час), bank_refresh действует
на /auth (по умолчанию 7 дней, APP_CONFIG__AUTH__REFRESH_SECONDS).
После истечения JWT отправьте POST /auth/refresh без тела с cookie.
Ответ 204 заменяет обе cookie и продлевает сессию. Старый refresh больше не работает.
При 401 на обновлении войдите снова. POST /auth/logout отзывает текущую
refresh-сессию и удаляет обе cookie. Скопированный JWT действует до истечения срока. Для HTTPS
задайте APP_CONFIG__AUTH__COOKIE_SECURE=true. Контактный email профиля меняется
отдельно от логина. Правило можно изменить при добавлении подтверждения нового адреса.
Роль задаётся в client_credentials.role. При регистрации назначается client.
Роль support_operator открывает очередь и чаты, bank_employee пока не имеет специальных маршрутов.
Роль admin и флаг is_superuser дают права администратора, включая управление FAQ и работу оператора.
Клиентские маршруты во всех ролях показывают только собственные данные.

Для изменения и удаления документа передайте document_id в строке запроса.
При наличии зависимых записей удаление профиля возвращает 409.
Оценка {"helpful":true} заменяет предыдущую оценку клиента.
Обращение принимает reason, description и необязательные faq_id и operation_id.
Клиент редактирует только новое обращение. Оператор фильтрует очередь по параметру status.
PATCH assign без тела закрепляет обращение и переводит его в работу.
Только ответственный или администратор может принять решение и закрыть обращение
через PATCH status с телом `{"status":"Закрыто"}`. Ответственный при этом сохраняется.
Для спора сначала нужен PATCH dispute с полями dispute_result («Удовлетворён» или «Отклонён»)
и decision_text. Решение однократное. Оно не изменяет саму операцию.
Для нового чата передайте {} или request_id своего обращения в JSON.
Для сообщения передайте `{"text":"Вопрос"}`. sender содержит UUID клиента или учётной записи оператора,
sender_role показывает сторону. Историю запрашивают через GET.
Допустимая последовательность — Создано → В работе → Закрыто.

## Тесты

После установки зависимостей выполните `poetry run python -m pytest -q`.
Для каждого теста создаётся отдельная SQLite в памяти с внешними ключами.
Docker и .env не нужны. PostgreSQL-специфичные запросы и миграции проверяйте отдельно.

## Профиль и документы

Аватар хранится как ссылка HTTP(S) до 500 символов. PATCH с avatar_url равным null
или DELETE /clients/me/photo/ очищает ссылку. Тип связи обозначает роль второго клиента.
Родитель должен быть совершеннолетним, ребёнок младше 18 лет.

Поле document_type принимает название из GET /clients/documents/types/.
Дата issue_date обязательна для всех типов. Для удостоверений личности нужны series и issued_by.
Применяются учебные форматы без проверки контрольных сумм.

| Тип | Категория | Серия | Цифр в номере |
|---|---|---|---|
| Паспорт РФ | Удостоверения личности | 4 цифры | 6 |
| Загранпаспорт | Удостоверения личности | 2 цифры | 7 |
| Свидетельство о рождении | Удостоверения личности | Например IV-АБ, только для несовершеннолетних | 6 |
| СНИЛС | Госуслуги | Нет | 11 |
| ИНН | Госуслуги | Нет | 12 |

В основных документах возвращаются паспорт РФ и СНИЛС.
Миграция сохраняет исходное название в legacy_type. Неизвестные названия останавливают
миграцию со списком для ручного сопоставления. Старые реквизиты проверяются при редактировании.

## Развитие

- Управление справочником администратором и дополнительные документы. Для удостоверений личности — иностранный документ, для госуслуг — ОМС.
  Для категории «Транспорт» — водительское удостоверение, СТС, ПТС, ОСАГО и каско. Для «Другое» — военный билет и страховка ВЗР.
- Подтверждение связи второй стороной, автоматическая обратная связь и законный представитель.
- Подбор ответа FAQ по сообщению и автоматическая передача оператору.
- Системные сообщения и уведомления банка, обновления в реальном времени через WebSocket.
- Отдельные функции роли bank_employee.
