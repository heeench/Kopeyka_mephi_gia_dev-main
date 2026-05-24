# CarRestyleAI

Код платформы CarRestyleAI: фронтенд, бэкенд, ML-сервис и утилиты для
разметки данных.

> Автор: Копейка Давид Андреевич

---

## Компоненты

| Папка | Стек | Назначение |
|---|---|---|
| [`frontend/`](./frontend) | React 19, Vite 5, React Router 6 | SPA: авторизация, клиенты, история генераций, биллинг |
| [`backend/`](./backend) | FastAPI, Postgres, S3/MinIO | API: аккаунты, биллинг, очередь генераций, инференс |
| [`ml-pipeline/`](./ml-pipeline) | FastAPI, FLUX.2 Dev, YOLOv11n-seg | Отдельный inference-сервис: сегментация и генерация |
| [`cvat-tools/`](./cvat-tools) | Flask, cvat-sdk | Загрузка изображений в CVAT, экспорт разметки в YOLO 1.1 |

В каждой папке — отдельный README с инструкциями по запуску.

---

## Архитектура

```
┌──────────────┐               ┌────────────────────────────┐
│  frontend/   │  HTTP/JSON ──►│  backend/                  │
│  React SPA   │ ◄── presigned │  FastAPI + Postgres + S3   │
└──────────────┘               │  ┌──────────────────────┐  │
                               │  │ Inference            │  │
                               │  │ FLUX.2 Dev + YOLO    │  │
                               │  └──────────────────────┘  │
                               └────────────────────────────┘
                                            ▲
                                            │
                               ┌────────────────────────────┐
                               │  ml-pipeline/              │
                               │  отдельный inference + UI  │
                               └────────────────────────────┘

┌──────────────┐
│ cvat-tools/  │   подготовка обучающих данных
└──────────────┘
```

---

## Качество моделей

| Задача       | Модель                     | Метрика     | Значение | Baseline / abllation     |
|--------------|----------------------------|-------------|----------|--------------------------|
| Сегментация  | YOLOv11n-seg (fine-tune)   | mAP@50      | **0.92** | SAM2 zero-shot: 0.58     |
| Сегментация  | YOLOv11n-seg (fine-tune)   | mAP@50–95   | **0.80** | —                        |
| Генерация    | FLUX.2 Dev + LoRA r=16     | ΔE00 ↓      | **0.8**  | без LoRA: 28             |
| Генерация    | FLUX.2 Dev + LoRA r=16     | LPIPS ↓     | **0.07** | без ROI-кропа: 0.63      |

**Сегментация:** датасет 13 500 изображений, 27 классов (18 кузов + 9 салон).
**Генерация:** LoRA-адаптер, доменный датасет из 16 цветов в LAB-пространстве, инференс на A100 80 GB (FP8 + TeaCache).

---

## Запуск

```bash
# Backend + worker + Postgres + MinIO
cd backend && docker compose --env-file .env up -d

# Frontend
cd frontend && npm ci && npm run dev

# ML-сервис
cd ml-pipeline && pip install -r requirements.txt && python run.py

# Утилита разметки
cd cvat-tools && pip install -r requirements.txt && python main.py
```

---

## Требования

- Python 3.11+
- Node.js 18.20+
- PostgreSQL 14+
- S3-совместимое хранилище (для dev — MinIO)
- GPU с CUDA для инференса (CPU тоже работает)

---

## Структура

```
.
├── backend/         # FastAPI
├── cvat-tools/      # Flask + CVAT
├── frontend/        # React + Vite
├── ml-pipeline/     # FLUX.2 Dev + YOLO11n-seg
├── CONTRIBUTING.md  # workflow и правила коммитов
├── .gitignore
└── README.md
```
