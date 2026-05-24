# CarRestyleAI Backend

Прод-бэкенд платформы CarRestyleAI (ВКР МФТИ, 2026):
аккаунты, биллинг, очереди генераций и локальный inference-движок
на базе FLUX.2 Dev и YOLOv11n-seg.

## Архитектура

```
┌──────────────┐     ┌────────────────────────────────────────────┐
│  Frontend    │ ──► │  FastAPI (app.main)                        │
│  / Admin UI  │     │  ├── api/      (auth, billing, workflow,   │
└──────────────┘     │  │              segmentation, media, etc.) │
                     │  ├── services/                              │
                     │  │   ├── generation/                        │
                     │  │   │   ├── runtime  (FLUX.2 Dev singleton)│
                     │  │   │   ├── gateway  (in-process dispatch) │
                     │  │   │   └── providers/flux2_provider.py    │
                     │  │   ├── workflow.py / billing.py / mailer  │
                     │  │   └── segmentation_runtime.py            │
                     │  ├── repositories/  (Postgres)              │
                     │  └── core/  (config, security, rate-limit)  │
                     └────────────────────────────────────────────┘
                                 │                  │
                                 ▼                  ▼
                         ┌──────────────┐    ┌──────────────┐
                         │   Postgres   │    │  S3 / MinIO  │
                         └──────────────┘    └──────────────┘
```

- **FluxEngine** (`app/services/generation/providers/flux2_provider.py`) — локальный
  движок генерации на базе FLUX.2 Dev. Веса diffusion-модели и текстовых
  энкодеров читаются с диска один раз при первом запросе (`warmup()`),
  затем держатся в памяти процесса. Все маршруты `/api/*` обращаются к одному
  и тому же синглтон-провайдеру.
- **CarSegmenter** (`app/segmenter.py`) — локальный YOLOv11n-seg сегментер на
  22 класса деталей кузова и салона. Загружается один раз, потом
  отвечает синхронно.
- **GenerationGateway** (`app/services/generation/gateway.py`) — in-process
  диспатч генераций: воркер забирает задачу из БД и кидает её в провайдер.
- **Workflow worker** (`scripts/workflow_worker.py`) — фоновый процесс,
  обрабатывает очередь генераций, выкладывает результаты в S3/MinIO.

Никаких сторонних LLM-провайдеров и сетевых API для inference: вся обработка
изображения происходит в одном процессе.

## Возможности

| Группа              | Эндпоинт                                        | Действие                                       |
|---------------------|-------------------------------------------------|------------------------------------------------|
| Auth                | `POST /api/auth/register`, `/login`, `/refresh` | Регистрация, вход, JWT-токены                  |
| Billing             | `POST /api/billing/checkout`                    | Покупка пакета генераций                       |
| Workflow            | `POST /api/workflow/generations`                | Создание задачи генерации                      |
| Direct generation   | `POST /api/wrap`, `/blackout`, `/tint`, …       | Синхронные операции на загруженном фото        |
| Segmentation        | `POST /api/segmentation`                        | Маски и подписи деталей кузова                 |
| Media               | `POST /api/media/upload`                        | Загрузка фото, выдача presigned URL            |
| Admin               | `GET/POST /api/admin/*`                         | Управление аккаунтами, лимитами, генерациями   |
| Health              | `GET /health`                                   | Состояние процесса и моделей                   |

## Требования

- Python 3.11+
- PostgreSQL 14+
- S3-совместимое хранилище (MinIO для dev, прод-S3 для production)
- CUDA-совместимая GPU для FLUX.2 Dev (CPU допустим, но медленнее)
- Веса `yolo11n-seg-carparts.pt` (fine-tune на 22 классах) и каталог
  `flux2-dev` с весами FLUX.2 Dev в `models/` (см. `.env.example`)

## Установка (локальная разработка)

```bash
git clone https://github.com/Kvmusvri/Loginov_mipt_gia_dev.git
cd Loginov_mipt_gia_dev
git checkout backend-fastapi-prod

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Задайте RESTYLE_JWT_SECRET, RESTYLE_WORKER_TOKEN, RESTYLE_BILLING_TOKEN
# и параметры подключения к Postgres / MinIO в .env
```

Применить миграции:

```bash
psql "$POSTGRES_DSN" -f app/db/migrations/001_initial_schema.sql
# и далее по списку миграций 002..007
```

## Запуск

API:

```bash
python run.py
# или: python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Фоновый worker:

```bash
python -m scripts.workflow_worker --base-url http://127.0.0.1:8000
```

Проверка состояния:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

## Запуск через Docker Compose

```bash
docker compose --env-file .env up -d
docker compose ps
docker compose logs -f api
```

В compose поднимаются: `postgres`, `minio`, `api`, `worker`. Готово к
интеграционному тестированию из коробки.

## Конфигурация

Все настройки читаются из `.env` через `python-dotenv`. Ключевые:

| Переменная                    | Назначение                                  | По умолчанию                          |
|-------------------------------|---------------------------------------------|---------------------------------------|
| `POSTGRES_DSN`                | DSN Postgres (если задан, переопределяет)   | —                                     |
| `RESTYLE_JWT_SECRET`          | Секрет JWT (≥ 32 символа в проде)           | dev-секрет                            |
| `RESTYLE_WORKER_TOKEN`        | Токен авторизации воркера                   | dev-токен                             |
| `RESTYLE_BILLING_TOKEN`       | Токен авторизации биллинг-callback'ов       | dev-токен                             |
| `FLUX_WEIGHTS_PATH`           | Каталог с весами FLUX.2 Dev                 | `./models/flux2-dev`                  |
| `FLUX_DEVICE`                 | Устройство FLUX.2 Dev                        | `cuda:0`                              |
| `FLUX_DTYPE`                  | Точность весов                              | `fp16`                                |
| `FLUX_GUIDANCE`               | classifier-free guidance                    | `3.5`                                 |
| `FLUX_STEPS`                  | Шагов sampler-а                              | `28`                                  |
| `FLUX_IMAGE_SIZE`             | Размер генерируемой стороны                 | `1024`                                |
| `YOLO_WEIGHTS_PATH`           | Файл весов YOLOv11n-seg                     | `./models/yolo11n-seg-carparts.pt`    |
| `YOLO_DEVICE`                 | Устройство YOLO                              | `cuda:0`                              |
| `YOLO_CONF`                   | Минимальная уверенность сегментации         | `0.10`                                |
| `STORAGE_PROVIDER`            | `local_debug` / `minio` / `s3`              | `local_debug`                         |
| `S3_*`                        | Параметры объектного хранилища              | dev-MinIO                             |
| `SMTP_*`                      | Почта (сброс пароля, верификация)           | выключено                             |
| `PAYMENT_PROVIDER`            | `disabled` / `yookassa`                     | `disabled`                            |

Полный список — в `.env.example`.

## Структура

```
.
├── app/
│   ├── main.py                 # FastAPI-приложение и lifespan
│   ├── api/                    # HTTP-маршруты
│   ├── core/                   # config, security, rate-limit, database
│   ├── db/migrations/          # SQL миграции
│   ├── modules/restyle/        # точки входа фронта-редактора
│   ├── repositories/           # доступ к Postgres
│   ├── services/
│   │   ├── generation/         # gateway, runtime, providers, prompts
│   │   ├── workflow.py         # очередь задач генерации
│   │   ├── billing.py          # биллинг и пакеты генераций
│   │   ├── mailer.py           # SMTP
│   │   └── …
│   ├── segmenter.py            # YOLOv11n-seg сегментер
│   ├── processor.py            # LAB-операции над изображением
│   ├── generator.py            # обёртка inpaint-генерации
│   ├── static/                 # admin-страница
│   └── uploads/                # локальные результаты (dev)
├── scripts/                    # workflow_worker, dev-утилиты, smoke-скрипты
├── deploy/systemd/             # unit-файлы systemd для сервера
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── .env.example
└── run.py
```

## Health и метрики

`GET /health` возвращает `{"status":"ok"}`. Воркер ходит в API через
`RESTYLE_WORKER_TOKEN` и пишет статусы генераций в Postgres
(`generations.state`, `generations.completed_at`).
