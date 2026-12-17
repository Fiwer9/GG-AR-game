# GG AR Game • backend MVP

FastAPI, PostgreSQL 16, SQLAlchemy 2, Alembic и JWT. Клиентское приложение в поставку не входит.

**Для фронтенда** — [сценарии интеграции](docs/FRONTEND.md), [блиц и восстановление ответов](docs/AR_API_FRONTEND.md), [OpenAPI JSON](docs/openapi.json). После запуска откройте [Swagger](http://127.0.0.1:8000/docs) и [проверку сервера](http://127.0.0.1:8000/health).

## Быстрый запуск через Docker Compose

Из корня распакованного проекта в macOS или Linux. Сгенерируйте локальный секрет один раз, при дальнейших запусках сохраните тот же файл. При наличии локального PostgreSQL задайте DB_PORT=55432 в корневом .env.

```sh
test -f .env || (umask 077; echo "JWT_SECRET_KEY=$(openssl rand -hex 32)" > .env)
docker compose up -d --build
docker compose logs -f api
```

После сообщения Application startup complete выйдите из просмотра логов сочетанием Ctrl+C. Создайте демо-данные и первого администратора, подставив свой email. При повторном запуске seed пароль существующей записи не меняется.

```sh
export SEED_ADMIN_EMAIL=admin@example.com
read -rs SEED_ADMIN_PASSWORD
export SEED_ADMIN_PASSWORD
docker compose exec -e SEED_ADMIN_EMAIL -e SEED_ADMIN_PASSWORD api python -m scripts.seed
unset SEED_ADMIN_PASSWORD
```

Введите пароль после команды read и нажмите Enter. Вывод seed содержит служебные QR для демонстрации. Не публикуйте его. В демо есть один офис, четыре точки, 30 одиночных вопросов, 30 блицев и 7 маршрутов. Задания на счёт и планирование предназначены для проверки интеграции. Пилотный контент согласуйте с владельцем проекта.

## Локальный Python

Python 3.12+, отдельная БД PostgreSQL. В каталоге backend создайте виртуальное окружение и заполните .env по примеру. В Windows используйте .venv\\Scripts\\activate и copy вместо cp.

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
# Задайте DATABASE_URL и случайный JWT_SECRET_KEY, например через openssl rand -hex 32.
python -m alembic upgrade head
# Для первого запуска экспортируйте SEED_ADMIN_EMAIL и SEED_ADMIN_PASSWORD, как выше.
python -m scripts.seed
python -m uvicorn app.main:app --reload
```

**Обновление существующей установки.** Остановите старый API, сделайте резервную копию БД. Из backend в активном окружении выполните `python -m pip install -r requirements.txt`, `python -m alembic upgrade head`, `python -m alembic current`. Ожидаемая версия — 20261218_push. Перезапустите API. Повторно загружать демо-данные в рабочую БД не требуется. Docker запускает миграции при старте API.

## Конфигурация пилота

Локальная установка читает backend/.env, Compose — .env в корне. Список переменных в [примере](backend/.env.example). Docker использует отдельную внутреннюю БД. Не отдавайте клиенту .env, приватные ключи или резервные копии. Для телефона требуется HTTPS и доступный адрес API. Docker по умолчанию слушает только localhost.

- Укажите точные адреса фронтенда через запятую в CORS_ORIGINS. Настройте BUSINESS_TIMEZONE и основной офис пользователя.
- После перевода клиента на общий QR задайте LEGACY_VISIT_API=false. Старые методы входа и выхода по умолчанию доступны для совместимости и позволяют обойти требование динамического кода.
- JOBS_ENABLED=true включает минутный цикл напоминаний и проверок. PENALTIES_START оставлен пустым, чтобы не списать средства за старые недели. Укажите согласованную дату начала пилота YYYY-MM-DD. Учитываются полные недели с первого понедельника после начала пилота и создания учётной записи включительно. Проверка по средам с 00:00 в часовом поясе основного офиса с обработкой пропущенных запусков. Для первого запуска проверьте даты и отсутствия.
- Настройте SMTP_HOST, SMTP_PORT, SMTP_SENDER и при необходимости SMTP_USER, SMTP_PASSWORD. По умолчанию используется STARTTLS. Без SMTP администратор может явно назначить пароль демо-пользователю. Приглашение и восстановление требуют SMTP.
- Для Web Push запустите `python -m scripts.vapid_keys` из backend, сохраните обе переменные только на сервере, добавьте VAPID_SUBJECT=mailto:адрес_администратора. Перезапустите API. Без ключей работает лента уведомлений сайта.
- Реальные призы отключены до согласования запасов. Проверьте GET /api/v1/admin/settings перед пилотом. Сохранённые в существующей БД пользовательские наборы призов сохраняются. Включение и остатки задаются через PATCH /api/v1/admin/settings. Списки заменяются полностью.

## Тесты

Только на отдельной одноразовой БД. Фикстуры очищают все таблицы public перед каждым тестом. Не указывайте базу разработки или пилота.

```sh
cd backend
export TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/ar_game_test
python -m pytest -q
DATABASE_URL="$TEST_DATABASE_URL" python -m alembic check
```

Почта и push в тестах подменены. Для проверки доставки нужны настроенный SMTP и браузерная подписка. Действующие API описаны в docs. CHANGES.txt содержит исторический журнал старой версии.
