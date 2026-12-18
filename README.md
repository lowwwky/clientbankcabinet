# Интернет-кабинет клиента банка

## Разделение данных

В Docker каждый сервис собирается из своего каталога, core и utils. В PostgreSQL
bankclient у каждого своя схема и роль cabinet_<имя сервиса>. В public остаётся
alembic_version. Все миграции запускает отдельный контейнер migrate.
Связи между схемами передаются как UUID. Внешние ключи действуют внутри схем.

| Сервис и схема | Таблицы |
|---|---|
| auth | client_credentials, refresh_sessions |
| clients | clients, client_relations, documents, document_types |
| faq | faqs, faq_votes |
| support | support_requests, chats, messages |
| products | accounts, cards, movement_receipts |
| payments | operations, transfers, favorites, recent_recipients |

Внутренние запросы идут через httpx по имени контейнера и порту 8000.
Например, support проверяет вопрос через GET http://faq:8000/faq/{id}.
С компьютера этот же сервис доступен на 127.0.0.1:8003.
Владелец и права определяются через GET /auth/identity. Запросы от имени клиента
подписываются на 30 секунд. Ключ подписи общий для доверенных сервисов учебного проекта.
Регистрация создаёт профиль через clients и удаляет его при конфликте учётной записи.
До удаления профиля проверяются зависимые счета, обращения, чаты, избранное и недавние получатели.
Асинхронной очистки ссылок на удалённые вопросы и голосов удалённых клиентов пока нет.

Запуск через main.py предназначен для локальной разработки с одним процессом,
транспортом httpx ASGI и общей учётной записью БД. Для проверки изоляции запускайте Compose.
Пароли сервисов генерирует init_services.py, имеющиеся значения сохраняются.
Храните .env.local вместе с настройками тома. Смена пароля существующей роли
потребует отдельного ALTER ROLE в PostgreSQL.

## Запуск в PowerShell

Из корня проекта с Docker Desktop и Python 3.13+. Один раз создайте локальный
файл настроек. Существующий .env останется без изменений. Сохраните .env.local
для последующих запусков и не добавляйте его в Git.

```powershell
if (!(Test-Path .env.local)) {
    $db = python -c "import secrets; print(secrets.token_hex(24))"
    $key = python -c "import secrets; print(secrets.token_hex(32))"
    Get-Content .env.template | ForEach-Object {
        $_ -replace '^POSTGRES_PASSWORD=$', "POSTGRES_PASSWORD=$db" -replace '^APP_CONFIG__AUTH__SECRET=$', "APP_CONFIG__AUTH__SECRET=$key" -replace 'user:password@', "user:${db}@"
    } | Set-Content -Encoding utf8 .env.local
}
python init_services.py
docker compose --env-file .env.local up --build auth clients faq support products payments
```

Compose запускает PostgreSQL 17 в отдельном томе bankdata и применяет Alembic.
Старый том pgdata не переносится. Для запуска одного сервиса укажите только его имя.
Открывайте /docs на 127.0.0.1 с соответствующим портом. Во всех запросах
используйте одно имя хоста, чтобы отправлялась общая cookie.

## Запуск на macOS / Linux (терминал)

Установите Python 3.13, Poetry и Docker Desktop (на macOS).
Из корневой папки один раз сгенерируйте настройки, не перезаписывая существующие:

```bash
python3.13 - <<'PYENV'
from pathlib import Path
from secrets import token_hex

path = Path(".env.local")
if not path.exists():
    db = token_hex(24)
    key = token_hex(32)
    template = Path(".env.template").read_text()
    path.write_text(template.replace("POSTGRES_PASSWORD=", f"POSTGRES_PASSWORD={db}")
                    .replace("APP_CONFIG__AUTH__SECRET=", f"APP_CONFIG__AUTH__SECRET={key}")
                    .replace("user:password@", f"user:{db}@"))
PYENV
python3.13 init_services.py
docker compose --env-file .env.local up --build auth clients faq support products payments
```

Если приложения нужно запускать из PyCharm/терминала, а в Docker только БД:

```bash
poetry env use python3.13
poetry install --no-root
poetry run python init_services.py
docker compose --env-file .env.local up -d --wait pg
PYTHONPATH=clientbank poetry run alembic -c clientbank/alembic.ini upgrade head
poetry run python main.py
```

Для отдельного сервиса: `PYTHONPATH=clientbank poetry run uvicorn products.main:app --port 8005 --no-access-log` или
`PYTHONPATH=clientbank poetry run uvicorn payments.main:app --port 8006 --no-access-log`.

## Локальный запуск без контейнеров приложений

```powershell
python -m pip install poetry
poetry install --no-root
poetry run python init_services.py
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
poetry run uvicorn products.main:app --port 8005 --no-access-log
poetry run uvicorn payments.main:app --port 8006 --no-access-log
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

### Банковские продукты (8005) и платежи (8006):

Все маршруты ниже требуют действующей cookie `bank_session`. Идентификатор клиента
извлекается из JWT; передавать его в запросе не нужно. Чужие и отсутствующие счета,
карты, операции и избранные платежи возвращают 404.

| Сервис | Метод и путь | Назначение |
|---|---|---|
| products | GET /products/accounts | Свои счета |
| products | POST /products/accounts | Открыть учебный счёт с нулевым балансом |
| products | GET /products/accounts/{account_id} | Счёт и привязанные карты |
| products | GET /products/accounts/{account_id}/balance | Баланс |
| products | GET /products/accounts/{account_id}/requisites | Реквизиты счёта |
| products | GET /products/accounts/{account_id}/tariff | Тариф |
| products | GET /products/accounts/{account_id}/cards | Карты счёта |
| products | POST /products/accounts/{account_id}/cards | Выпустить учебную карту к своему активному счёту |
| products | GET /products/accounts/{account_id}/statement | Выписка (JSON, limit/offset) |
| products | GET /products/cards/{card_id} | Карта с маскированным номером |
| products | GET /products/cards/{card_id}/requisites | Реквизиты своей карты |
| products | POST /products/cards/{card_id}/block | Блокировка |
| products | POST /products/cards/{card_id}/freeze | Заморозка |
| products | POST /products/cards/{card_id}/unfreeze | Разморозка |
| products | POST /products/cards/{card_id}/reissue | Учебный перевыпуск |
| products | PATCH /products/cards/{card_id}/settings | Настройки интернет-платежей, наличных и лимита |
| products | PATCH /products/cards/{card_id}/limit | Лимит на одну операцию (0 — не задан) |
| products | PATCH /products/cards/{card_id}/pin | Учебная смена ПИН-кода |
| payments | POST /transfers | Перевод |
| payments | POST /payments | Платёж |
| payments | POST /topups | Пополнение |
| payments | GET /operations | История (account_id, limit, offset — необязательные) |
| payments | GET /operations/{operation_id} | Детали своей операции |
| payments | GET /operations/{operation_id}/status | Статус |
| payments | GET /operations/summary | Доходы и расходы (year, month, currency; по умолчанию текущий месяц UTC, RUB) |
| payments | GET /favorites | Избранное |
| payments | POST /favorites | Добавить избранное |
| payments | DELETE /favorites/{favorite_id} | Удалить избранное |
| payments | GET /recipients/recently | Недавние получатели по телефону |

При регистрации счета автоматически не создаются. Для демонстрации после входа
откройте счёт запросом POST /products/accounts:

```json
{"name":"Основной","currency":"RUB","tariff":"standard"}
```

Баланс нового счёта равен нулю; идентификатор клиента, номер и статус назначает
сервер. Для пополнения используйте POST /topups. Для выпуска карты передайте
account_id из ответа создания счёта в POST /products/accounts/{account_id}/cards:

```json
{"card_type":"Дебетовая"}
```

Номер карты, срок действия и начальное состояние задаёт сервер; номер учебный,
не принадлежит реальной платёжной системе. Тип «Кредитная» является только
учебной категорией карты и не создаёт кредитную линию. Запрещено создавать карты
для чужого или неактивного счёта. Номера карт уникальны в БД.

Примеры тел запросов (UUID заменить на полученные в GET /products/accounts):

```json
{"transfer_type":"между своими счетами","source_account_id":"<UUID>","recipient":"<UUID второго собственного счёта>","amount":"100.00"}
```

```json
{"transfer_type":"по номеру телефона","source_account_id":"<UUID>","recipient":"+79990000000","recipient_bank":"Учебный банк","amount":"50.00"}
```

```json
{"account_id":"<UUID>","amount":"1000.00"}
```

Переводы между своими счетами выполняются атомарно только в одной валюте.
Для внешних переводов используются типы по номеру телефона, карты, договора
и реквизитам. Внешние платежи, пополнение и перевыпуск — **учебная имитация**;
подключения к реальной платёжной системе нет. При отказе заглушки баланс
не изменяется, а в истории сохраняется неуспешная операция.
Для списания по карте передайте `card_id`; проверяются её принадлежность,
статус, срок действия, разрешение интернет-платежей и лимит.
Нехватка средств, неактивный счёт или карта возвращают 409.
Смена ПИН принимает `{"pin":"1234","old_pin":"4321"}`; при первом задании
старый ПИН не требуется. Хранится только хеш. Это учебный механизм, не реальный
карточный процессинг. В месячной статистике внутренние переводы не учитываются
как доходы/расходы. Неуспешные операции также исключаются.

### Как проходит перевод

1. Payments проверяет принадлежность счёта через products и фиксирует операцию «В обработке».
2. Products принимает подписанный POST /products/internal/movements/{operation_id}.
   Он блокирует счета, меняет остатки и сохраняет квитанцию одной локальной транзакцией.
3. Payments фиксирует результат. При отказе учебного шлюза или потере ответа он
   отправляет POST на тот же путь с суффиксом /cancel. Повторы с тем же ID и телом
   не меняют баланс повторно. Отмена, пришедшая раньше списания, блокирует его.
4. Если компенсацию подтвердить невозможно, статус остаётся «В обработке».
   Нужна ручная сверка payments.operations и products.movement_receipts по operation_id.
   Автоматического восстановления после остановки процесса пока нет.
   Повтор внешнего POST /transfers создаёт новый ID, поэтому при таймауте сначала проверьте историю.

Products получает выписку через GET /operations, support проверяет спор через
GET /operations/{operation_id}. Оба маршрута принадлежат payments.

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
