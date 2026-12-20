# AR Game · Запуск на виртуальной машине

Нужны Linux и Docker Engine с плагином Compose. Контейнер собирает фронтенд и запускает Caddy. Бэкенд и база данных работают отдельно.

Из корня проекта при первом запуске выполните

```sh
cp -n .env.docker.example .env
nano .env
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 frontend
```

- Замените BACKEND_ORIGIN на действующий адрес API со схемой без завершающего слеша, /docs и /api/v1. Если адрес туннеля изменится, обновите его в .env. Адрес должен быть доступен из контейнера. localhost внутри контейнера указывает на сам контейнер.
- Для проверки по IP оставьте SITE_ADDRESS=:80 и откройте http://IP_ВМ/ в браузере. Если порт 80 занят, задайте HTTP_PORT=8080 и добавьте :8080 к адресу. Порт 443 также должен быть свободен или изменён через HTTPS_PORT.
- Для работы камеры с телефона используйте HTTPS. Направьте DNS-запись домена на ВМ, откройте входящие TCP-порты 80 и 443, оставьте стандартные порты в .env и задайте SITE_ADDRESS=game.example.org со своим доменом. Выполните `docker compose up -d`. Caddy автоматически получит и продлит сертификат. Для внутренней сети можно использовать корпоративный HTTPS-прокси перед HTTP-портом контейнера.
- Браузер обращается к /api/v1 на том же домене. После смены BACKEND_ORIGIN выполните `docker compose up -d`. После обновления кода или VITE_FEATURES выполните `docker compose up -d --build`.
- Для остановки выполните `docker compose down`. Сохраните именованные тома с сертификатами.

# React + TypeScript + Vite

This template provides a minimal setup to get React working in Vite with HMR and some Oxlint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the Oxlint configuration

If you are developing a production application, we recommend enabling type-aware lint rules by installing `oxlint-tsgolint` and editing `.oxlintrc.json`:

```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["react", "typescript", "oxc"],
  "options": {
    "typeAware": true
  },
  "rules": {
    "react/rules-of-hooks": "error",
    "react/only-export-components": ["warn", { "allowConstantExport": true }]
  }
}
```

See the [Oxlint rules documentation](https://oxc.rs/docs/guide/usage/linter/rules) for the full list of rules and categories.
