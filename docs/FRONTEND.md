# GG AR Game • интеграция с API

Версия MVP от 18 декабря 2026. [Установка](../README.md) · [OpenAPI для импорта в Postman](openapi.json) · [Пошаговые ответы](AR_API_FRONTEND.md).

Базовый адрес для локального клиента — `http://127.0.0.1:8000/api/v1`. Все пути ниже относительные. Исключения — `/health`, `/docs`, `/openapi.json` в корне сервера. Для камеры и push на телефоне нужен HTTPS. Согласуйте origin клиента с CORS_ORIGINS на сервере.

Передавайте JSON с Content-Type application/json. Для защищённых операций нужен заголовок `Authorization: Bearer <access_token>`. Для экрана общего QR используется отдельный ключ устройства. Даты передаются в ISO 8601. Клиент отображает время в часовом поясе офиса и не рассчитывает баланс или награды самостоятельно.

## 1. Первый запуск

1. Запустите сервер и seed по README. Войдите созданным администратором через POST /auth/login с полями email и password.
2. Получите офис через GET /admin/offices. Создайте сотрудника через POST /admin/users. Для разработки без почты передайте password длиной от 8 до 128 символов. Для проверки первого входа с настроенным SMTP исключите поле password.

```json
{"email":"demo@example.com","first_name":"Аня","last_name":"Иванова","role":"employee","office_id":1}
```

3. Авторизуйте сотрудника через POST /auth/login. Ответ содержит access_token, token_type, expires_in в секундах, must_change_password и needs_avatar. Если must_change_password=true, с этим токеном доступен только POST /auth/change-password. Передайте current_password и new_password. Замените токен ответом сервера. Временный пароль одноразовый, действует 24 часа. При потере сессии после первого входа используйте восстановление.
4. GET /me возвращает id, full_name, role, office_id, department, wallet.balance, ar_avatar, avatar_url и equipped_items. Роли employee, manager, admin. Профиль и текущие данные пользователя можно перечитать после изменения. При needs_avatar=true откройте первичную настройку.
5. До окончания срока действия JWT можно вызвать POST /auth/refresh с текущим Bearer. Отдельного refresh-токена нет. После 401 попросите войти повторно. При выходе удалите локальные данные и отпишите устройство от push.

**Восстановление.** POST /auth/forgot-password с email возвращает 202. Код из письма действует 30 минут. POST /auth/reset-password с token и new_password возвращает 204, затем нужен новый вход. Смена пароля отзывает старые JWT. Если SMTP не настроен, операции отправки почты возвращают 503 MAIL_UNAVAILABLE.

## 2. Персонаж

GET /ar-avatar/options возвращает допустимые варианты. GET /me/ar-avatar возвращает null или сохранённую конфигурацию. При первом подтверждении типа отправьте POST /me/ar-avatar.

```json
{"character":"female","face":1,"outfit":2}
```

Допустимы male и female, лицо и одежда принимают 1 или 2. При выборе типа можно опустить оба числа, тогда сервер установит 1. Затем отправляйте PATCH /me/ar-avatar только с изменёнными face и/или outfit. Сервер вернёт полную конфигурацию. Повторное создание даёт 409 CHARACTER_LOCKED. Отправка character в PATCH даёт 422. Эти варианты бесплатны и независимы от инвентаря фотографии профиля. Изображения и отображение AR предоставляет клиент.

## 3. Общий экран и посещения

| Кто | Вызов | Действие |
|---|---|---|
| Администратор | POST /admin/offices/{office_id}/devices | Создаёт устройство. Сохраните id и одноразово показанный device_key только на выделенном экране |
| Экран | GET /devices/qr | В заголовке X-Device-Key передайте ключ устройства. Покажите строку qr_code как QR без изменения |
| Сотрудник | POST /visits/scan | Передайте объект с полем qr_code. Сервер определит вход или выход |
| Сотрудник | GET /me/office-visits?limit=20&offset=0 | История, последняя запись первой. Для статуса визита смотрите items[0].status |
| Администратор | GET /admin/qr-devices и DELETE /admin/qr-devices/{id} | Проверка состояния и отзыв доступа |

Ответ экрана содержит server_time, refresh_at и expires_at. Запрашивайте новый код через разницу refresh_at и server_time. Код меняется раз в 20 секунд, предыдущий принимается ещё 10 секунд. При потере сети уберите просроченный QR. Не включайте device_key в QR или сборку сайта сотрудника.

Сканирование возвращает event (entry или exit), occurred_at, replayed и visit. При повторе в течение пяти минут покажите время уже зарегистрированного события. Вчерашний незакрытый визит при следующем входе получает missing_exit и duration_seconds=null. Статусы open, closed, corrected, missing_exit показывайте раздельно. При QR_EXPIRED запросите повторное сканирование. Для старых клиентов остаются /office-visits/check-in и /office-visits/check-out. При отключении совместимости они возвращают 410 DYNAMIC_QR_REQUIRED.

## 4. Игровой цикл

- GET /game-points?office_id=1 возвращает массив точек с id, name, office_id, zone_name, floor, location, available, status, assignment_id. Без параметра берётся основной офис, при его отсутствии — все активные офисы. Возможные состояния включают available, unavailable, assigned, in_progress, next_step, completed, expired.
- GET /game/today возвращает assignments, balance, daily_limit_remaining и resets_at. Используйте при открытии и восстановлении страницы.
- Игровые коды для демо выводит seed. В админке доступен GET /admin/game-points/{point_id}/qr. Отправьте POST /game-points/scan с телом `{"qr_code":"GGAR-POINT-MSK-001"}`. Ответ содержит status, assignment и route_step. При assigned откройте новое задание, при existing — прежнее, при route_step обновите прогресс, при no_task_available покажите отсутствие доступного задания.
- GET /game/assignments/{id} восстанавливает состояние. В URL используется assignment.id, не task.id. Для вопросов и блица вызывайте POST /game/assignments/{id}/answers по одному ответу. [Примеры и обработка повторов](AR_API_FRONTEND.md). Не смешивайте этот режим с пакетным /complete.
- Для активного маршрута отправляйте POST /game-routes/{id}/scan с qr_code. Следующая точка находится в route.next_point. Подсказка и инструкция соответствуют task.presentation.stages[route.completed_steps], пока маршрут не завершён. Стартовый QR засчитывается первым этапом. Не начисляйте награду второй раз при already_completed.
- task.presentation может быть null у старого контента. Используйте стандартную карточку. Поддерживаются object_id из coin, marker, card, effect из sparkles, confetti, none, флаг show_avatar, theme и stages. Это идентификаторы для согласованных клиентских ресурсов.
- GET /me/game-activity возвращает историю. Сервер ограничивает игровые начисления, поэтому отображайте фактические значения ответа.

## 5. Кошелёк, предметы и колесо

GET /me/wallet и GET /me/coin-transactions возвращают баланс и операции. GET /shop/items возвращает каталог с can_purchase и is_owned. POST /shop/purchases принимает shop_item_id. GET /me/inventory возвращает принадлежащие пользователю предметы. PATCH /me/inventory/{inventory_item_id} принимает is_equipped.

Для каждой покупки и прокрутки генерируйте уникальный Idempotency-Key до отправки. При сетевом повторе используйте тот же ключ. Успешный повтор содержит replayed=true. После операции обновите баланс и инвентарь.

GET /fortune-wheel/state возвращает can_spin, in_office, spins_left_today, next_spin_price, resets_at для попыток и price_resets_at для недельной цены. POST /fortune-wheel/spins принимает Idempotency-Key либо request_id в JSON. Анимацию завершайте на подтверждённом prize.section. У старых пользовательских призов section может быть null, тогда используйте prize.id. Секция 7 объединяет цифровой предмет и мелкий мерч. Недоступные позиции исключаются, вероятность равна weight, делённому на сумму доступных весов. Для физического приза ожидайте delivery_status=pending.

Дневной лимит — 5. Базовые цены — 10, 20, 40, 70, 110. Далее сохраняется последняя цена. В понедельник и после крупного выигрыша стоимость начинается с 10. Фактические настройки читайте с сервера.

## 6. Уведомления, отсутствие и отчёты

GET и PUT /me/reminders читают и заменяют настройки. Пример тела — `{"enabled":true,"start":"09:00","end":"18:00"}`. Время локальное, окончание позже начала. GET /me/notifications возвращает непрочитанные сообщения. Проверяйте при открытии страницы и периодически, пока вкладка активна. Для kind=entry напомните о входе, для exit — о выходе. POST /me/notifications/{id}/read возвращает 204. Напоминание само не меняет посещение.

GET /me/push-key возвращает public_key или null. При наличии ключа и разрешения браузера передайте результат PushSubscription.toJSON() в POST /me/push-subscriptions, сохраните возвращённый id. Сообщение для service worker содержит id и kind. Удаление — DELETE /me/push-subscriptions/{id}. Используйте id для устранения дублей между push и сайтом. При отсутствии push остаётся лента сайта.

GET /me/statistics возвращает missed_weeks, penalty_coins и refunded_coins наряду с основной статистикой. GET /me/attendance возвращает weeks и absences. В строке недели есть week_start, status (present, excused, missed, refunded), streak, assessed, charged, refunded_at. Возврат равен charged, когда refunded_at заполнен. Уважительные причины — vacation, sick_leave, remote на все семь дней. Штраф растёт с 10 на 10 за каждую пропущенную неделю, ограничен балансом. При внесении причины в течение 14 дней после воскресенья фактически списанное возвращается. Последующие начисленные недели не пересчитываются.

Руководителю доступны GET /manager/employees, /manager/employees/{id}/statistics и /manager/employees/{id}/attendance в своей структуре подчинения. GET /manager/reports/visits и /manager/reports/users-summary принимают date_from, date_to в YYYY-MM-DD и format=json или csv. У администратора есть аналогичные отчёты в /admin/reports, GET /admin/users/{id}/attendance, POST /admin/users/{id}/absences с date_from, date_to, attendance_status и absence_reason. POST /attendance/check требует Bearer и поля user_id, date.

## 7. Публикация заданий

Создайте POST /admin/tasks с lifecycle=draft, title, task_type. Для обычного вопроса нужен один элемент questions, для блица три, у каждого минимум два варианта и один is_correct=true. Привяжите через POST /admin/tasks/{id}/game-points с game_point_ids. Для маршрута используйте PUT /admin/tasks/{id}/route-points с тремя разными game_point_ids по порядку. Пример обновления через PATCH /admin/tasks/{id} после привязки маршрута:

```json
{
  "lifecycle": "published",
  "presentation": {
    "theme": "Знакомство с офисом",
    "object_id": "marker",
    "effect": "confetti",
    "show_avatar": true,
    "stages": [
      {"hint":"Холл","instruction":"Начните у ресепшна"},
      {"hint":"Второй этаж","instruction":"Найдите код у кофе-поинта"},
      {"hint":"Третий этаж","instruction":"Завершите маршрут у библиотеки"}
    ]
  }
}
```

`PATCH /admin/tasks/{id}` меняет игру с прежним ID. Доступные для редактирования поля включают название, вопросы, правильные ответы, награду и AR-сцену. Пропущенные поля и привязки сохраняются. `questions` заменяет весь набор вопросов. `repeat_rule: null` сбрасывает индивидуальное правило. Для изменения порядка маршрута используйте `PUT /admin/tasks/{id}/route-points`.

Используйте `is_active: false` для обратимого отключения. `DELETE /admin/tasks/{id}` возвращает 204 и скрывает игру из каталога и новых выдач. Повторное удаление и редактирование удалённой игры возвращают 404. Уже выданные задания сохраняют исходный текст, варианты, награды и порядок маршрута до обычного истечения. История и начисления сохраняются. `POST /admin/tasks/{id}/versions` по-прежнему создаёт отдельный черновик.

## 8. Ошибки

Формат — `{"error":{"code":"...","message":"...","details":{}}}`. 400 означает ошибку данных или правил, 401 требует входа, 403 означает ограничение доступа, 404 — недоступный ресурс, 409 — конфликт текущего состояния, 422 — проверку полей, 429 — превышение частоты запросов. Для 429 учитывайте Retry-After. При ошибке сети повторяйте денежную операцию только с прежним ключом.

## Дополнения из BACKEND_TZ

Флаги интеграции: `photo,goal,statistics,merch,inventory,analytics`. Флаг `ranking` остаётся выключен до согласования поля видимости и состава участников.

- **Профиль.** `office_name` берётся из основного офиса пользователя. `PUT /me/photo` принимает PNG, JPEG и WebP в data URL, до 1 МиБ после декодирования. `DELETE /me/photo` удаляет фото. Разрешите в прокси JSON до 1,5 МиБ. Путь `avatar_url` разрешайте относительно origin API. Он содержит случайный ключ доступа, сбрасывается после замены и поддерживает обычный img. Рамка передаётся через `equipped_items`.
- **Цель.** `GET|PUT|DELETE /me/goal`. Тело PUT содержит `kind` и `id`. Сохраняется одна цель, включая доступный в офисе мерч с ещё не выполненным условием.
- **Посещаемость.** `GET /me/statistics?period=week|month|all` и `attendance_percent` в `GET /game/today`. Для знаменателя учитываются прошедшие дни с момента создания записи. Если есть рабочий график, запись дня определяет рабочий статус. Иначе действуют понедельник–пятница. Исключаются отпуск, больничный и удалённая работа. Сегодня не входит в процент, но входит в остальные счётчики. Вход засчитывается даже при пропущенном выходе. Часовой пояс основного офиса имеет приоритет. Нулевой знаменатель даёт null.
- **Мерч.** `GET /shop/achievements` и `POST /shop/purchases` с обязательным Idempotency-Key для мерча. Физический заказ содержит `delivery_status` и `inventory_item: null`. Повтор с тем же ключом возвращает сохранённый результат. Один действующий заказ на артикул. Для изменения `stock` через `PATCH /admin/achievements/{id}` передавайте `revision` из карточки. Отмена pending возвращает остаток и уплаченную сумму один раз. Delivered и cancelled конечные. Для общего склада настройте `shop_item_id` физического приза колеса равным ID артикула мерча.
- **Инвентарь.** `GET|POST /admin/users/{id}/inventory` и `DELETE /admin/users/{id}/inventory/{inventory_item_id}`. DELETE принимает JSON с reason. При отзыве сохраняется покупка и история кошелька.
- **Аналитика.** `/admin/reports/metrics` и `/manager/reports/metrics` с обязательными `date_from,date_to`. DAU включает уникальных сотрудников с визитом, завершённой задачей, покупкой или вращением в этот день. В формуле посещаемости используются те же рабочие дни, что и в профиле.
- **Права.** Активная роль `admin` даёт полный доступ к админ-панели. Офис и отдел используются в профиле и фильтрах отчётов. Для игровых действий по умолчанию нужен открытый визит.
- **Аудит.** Ответы содержат `X-Request-Id`. Этот идентификатор сохраняется для проверяемых операций. Для ручной корректировки баланса поддерживается Idempotency-Key.

## Офисный администратор и рейтинг

У всех активных администраторов одинаковые права, включая управление ролями и саморегистрацией. Права проверяются по текущей записи пользователя при каждом запросе. Для изменения статуса выдачи приза передавайте `reason`.

`GET /api/v1/leaderboard?period=week|month|three_years` принимает Bearer. По умолчанию период — week, ответ содержит `items`. Например:

```json
{"items":[{"rank":1,"name":"А. Смирнова","attendance_percent":80,"coins_earned":70,"tasks_completed":4,"is_me":true}]}
```

Пустой ответ — `{"items":[]}`. День начала периода включается. Посещаемость использует завершённые рабочие дни и ту же формулу, что профиль. При равном проценте места одинаковые, например 1, 2, 2, 4. Участники с нулём рабочих дней исключаются. Без входа API возвращает 401, при выключенной публикации — 403, без закреплённого офиса — 409, при неверном period — 422.

После согласования публикации задайте серверу `LEADERBOARD_ENABLED=true`, а в `LEADERBOARD_PARTICIPANT_IDS` передайте JSON-массив ID согласованных сотрудников и руководителей. Служебные и тестовые записи в боевой список не добавляйте. После перезапуска сервера добавьте `ranking` к существующим `VITE_FEATURES` и пересоберите фронтенд. Для тестовой приёмки используйте отдельный список тестовых ID.

## Удаление записей

Методы принимают Bearer администратора и возвращают 204 без тела:

| Метод | Флаг клиента |
| --- | --- |
| DELETE /api/v1/admin/users/{user_id} | `deleteUsers` |
| DELETE /api/v1/admin/game-points/{point_id} | `deletePoints` |
| DELETE /api/v1/admin/achievements/{item_id} | `deleteMerch` |

Обновите соответствующий список после удаления. Глубокие ссылки на удалённые записи возвращают 404. Отключение через PATCH по-прежнему обратимо. Удаление пользователя отзывает его токены и сохраняет историю. При конфликте зависимостей используйте `error.message`. Для маршрута ответ также содержит `details.route_title`, для мерча — `details.prizes`. Существующие оплаченные заказы доступны для выдачи.

`GET /api/v1/admin/settings` и `PATCH /api/v1/admin/settings` поддерживают `self_registration_enabled` для любого действующего администратора. Передавайте `reason` для аудита. При включении `POST /api/v1/auth/register` создаёт сотрудника в единственном офисе, если он настроен. При отключении возвращается 403 `REGISTRATION_DISABLED`.
