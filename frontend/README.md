# CarRestyleAI Frontend

Web-клиент платформы CarRestyleAI: SPA на React + Vite, обращается к
прод-бэкенду (`backend-fastapi-prod`) и предоставляет студии-детейлеру
рабочее пространство для авторизации, ведения клиентов, истории
генераций и запуска визуализаций.

## Возможности

- Sign in / Sign up / Forgot password (3 шага: email → код → новый пароль).
- Главная рабочая зона **Visual Prompt Studio** с холстом и сайдбаром.
- Промпт-композер с быстрыми сценариями и выбором детали авто.
- Управление клиентами в sidebar: создание, редактирование, удаление.
- История генераций внутри карточки клиента.
- Настройки аккаунта, тарифного плана и остатка генераций.
- Биллинг-страница с каталогом тарифов.
- Адаптивная вёрстка для desktop / tablet / mobile.
- Обработка ошибок API (`401 / 402 / 404 / 500`) с понятными уведомлениями.

## Стек

- **React 19** + **React Router DOM 6**
- **Vite 5** (dev-server и сборка)
- Чистый CSS без дополнительных UI-фреймворков
- `lucide-react` для иконок
- `localStorage` — кеш истории и предпочтений на стороне браузера

## Маршруты

| Путь                  | Назначение                                |
|-----------------------|-------------------------------------------|
| `/sign-in`            | Вход                                      |
| `/sign-up`            | Регистрация                               |
| `/forgot-password`    | Восстановление пароля                     |
| `/app`                | Главная рабочая зона                      |
| `/app/billing`        | Тарифные планы и покупка пакетов          |
| `/app/history`        | История генераций                         |
| `/app/dashboard`      | Сводка по аккаунту                        |
| `/login`              | Технический редирект на `/sign-in`        |

## Backend

API-клиент собран в `src/services/apiClient.js` и читает базовый URL
из переменной окружения `VITE_API_BASE_URL`. По умолчанию — `http://localhost:8000`.

Подключаются эндпоинты бэкенда: `/api/auth/*`, `/api/clients/*`,
`/api/billing/*`, `/api/workflow/*`, `/api/media/*`, `/api/wrap`,
`/api/blackout`, `/api/tint`, `/api/parts`, `/api/interior`,
`/api/wheels`, `/api/reangle` и health-check `/health`.

## Установка и запуск

```bash
git clone https://github.com/Kvmusvri/Loginov_mipt_gia_dev.git
cd Loginov_mipt_gia_dev
git checkout frontend-app-mvp

npm ci
echo "VITE_API_BASE_URL=http://localhost:8000" > .env

npm run dev          # http://localhost:5173
npm run build        # сборка в dist/
npm run preview      # локальный preview-сервер для собранной версии
```

## Запуск через Docker

```bash
docker compose --build-arg VITE_API_BASE_URL=https://api.example.com up -d
# Frontend на http://localhost:5173
```

В `docker-compose.yml` фронтенд собирается в Vite и отдаётся через
`nginx:1.27-alpine` со статикой и SPA-rewrite на `index.html`.

## Структура

```
.
├── src/
│   ├── App.jsx                       # корневой роутинг и общая бизнес-логика
│   ├── main.jsx                      # bootstrap React
│   ├── pages/
│   │   ├── AuthPage.jsx
│   │   ├── BillingPage.jsx
│   │   ├── DashboardPage.jsx
│   │   ├── ForgotPasswordPage.jsx
│   │   └── HistoryPage.jsx
│   ├── components/
│   │   ├── AccountSettingsModal.jsx
│   │   ├── AuthCarShowcase.jsx
│   │   ├── AuthForm.jsx
│   │   ├── BeforeAfterCanvas.jsx
│   │   ├── EmailVerificationModal.jsx
│   │   ├── FloatingNotice.jsx
│   │   ├── ManagerList.jsx
│   │   ├── ManagerModal.jsx
│   │   ├── Modal.jsx
│   │   ├── PromptComposer.jsx
│   │   ├── Sidebar.jsx
│   │   ├── VisualWorkbench.jsx
│   │   ├── WorkspaceHero.jsx
│   │   └── WorkspaceOnboardingModal.jsx
│   ├── services/                     # обёртки HTTP-запросов к backend
│   │   ├── apiClient.js
│   │   ├── authService.js
│   │   ├── accountService.js
│   │   ├── billingService.js
│   │   ├── clientService.js
│   │   ├── directGenerationService.js
│   │   ├── mediaService.js
│   │   └── normalizers.js
│   ├── constants/
│   │   └── plans.js
│   ├── styles/
│   │   └── global.css
│   └── assets/                       # PNG/JPG ресурсы UI
├── index.html
├── vite.config.js
├── nginx.conf                        # конфиг для прод-контейнера
├── Dockerfile
├── docker-compose.yml
├── cors.json                         # CORS правила объектного хранилища
├── package.json
└── package-lock.json
```

## Конфигурация

Все настройки задаются через переменные окружения Vite. Они должны быть
с префиксом `VITE_*` — иначе не попадут в bundle.

| Переменная             | Назначение                                  | По умолчанию              |
|------------------------|---------------------------------------------|---------------------------|
| `VITE_API_BASE_URL`    | URL бэкенда (`backend-fastapi-prod`)        | `http://localhost:8000`   |
| `FRONTEND_PORT`        | Порт хост-машины для docker compose         | `5173`                    |

В проде эту переменную нужно проставить ещё на этапе `npm run build` —
Vite встраивает значения в bundle.

## CORS

Файл `cors.json` содержит правила CORS для S3/MinIO bucket-а с фото
загрузок — применять к bucket'у с `aws s3api put-bucket-cors` или
аналогичной командой в MinIO.
