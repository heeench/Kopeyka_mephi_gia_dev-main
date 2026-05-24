# car-restyler

ML-часть платформы CarRestyleAI: сервис визуализации детейлинга и тюнинга
автомобиля по одному фото. Локальная генерация без обращений к внешним API.

## Архитектура

```
┌────────────┐     ┌──────────────────────────────────────────┐
│  Frontend  │ ──► │  FastAPI (backend.main)                  │
│ (static)   │     │  ├── YoloSegmenter  (yolo11n-seg)        │
└────────────┘     │  └── FluxEngine     (FLUX.2 Dev)         │
                   └──────────────────────────────────────────┘
```

- **YoloSegmenter** (`backend/yolo_segmenter.py`) — сегментация 22 деталей
  кузова и салона: бамперы, капот, стекла, зеркала, диски и т.д. Веса
  `yolo11n-seg` загружаются с диска один раз при старте процесса
  (`get_segmenter()` в `on_startup`) и держатся в памяти до остановки.
- **FluxEngine** (`backend/flux_engine.py`) — генеративный движок на базе
  FLUX.2 Dev. Веса diffusion-модели и текстовых энкодеров читаются с диска
  один раз в `bootstrap()`, далее каждый вызов `edit_inpaint` /
  `generate_wrap` / `apply_pattern` идёт по памяти.
- **prompts** (`backend/prompts.py`) — текстовые конструкторы условий
  для движка (wrap-палитра, ракурсы, освещение, замена дисков, салон).

Никаких сетевых LLM-провайдеров и ключей API: вся обработка изображения
происходит в одном процессе.

## Возможности

| Эндпоинт                  | Действие                                      |
|---------------------------|-----------------------------------------------|
| `POST /api/wrap`          | Перекраска кузова в цвет из палитры           |
| `POST /api/wrap/custom`   | Перекраска по HEX, плюс зеркала и пороги      |
| `POST /api/pattern`       | Оборачивание кузова паттерном по референсу    |
| `POST /api/blackout`      | Антихром: решётка, бампер, зеркала, крыша     |
| `POST /api/rims`          | Покраска дисков по названию цвета             |
| `POST /api/wheels`        | Полная замена дисков (с референсом или без)   |
| `POST /api/tint`          | Тонировка боковых и/или лобового              |
| `POST /api/reangle`       | Смена ракурса и освещения                     |
| `POST /api/parts`         | Замена детали кузова по референсу             |
| `POST /api/interior`      | Перешив салона: материал, прострочка, цвет    |
| `POST /api/enhance`       | Финальное улучшение качества кадра            |
| `POST /api/custom`        | Произвольная инструкция к генератору          |

## Требования

- Python 3.10+
- CUDA-совместимая GPU для FLUX.2 Dev (CPU тоже допустим, но медленнее)
- Веса `yolo11n-seg` (fine-tune на 22 классах деталей авто) и `flux2-dev`,
  размещённые в директории `models/` (см. `.env.example`)

## Установка

```bash
cd car-restyler
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Откройте `.env` и при необходимости поправьте пути к весам и device:

```env
FLUX_WEIGHTS_PATH=./models/flux2-dev
FLUX_DEVICE=cuda:0
FLUX_DTYPE=fp16
YOLO_WEIGHTS_PATH=./models/yolo11n-seg-carparts.pt
YOLO_DEVICE=cuda:0
```

## Запуск

```bash
python run.py
```

Сервер поднимается на `http://0.0.0.0:8000`. Веса загружаются на старте —
первый запрос выполняется без задержки на инициализацию модели.

Health-check:

```bash
curl http://localhost:8000/health
# {"status":"ok","flux_ready":true,"yolo_ready":true}
```

## Структура

```
car-restyler/
├── backend/
│   ├── __init__.py
│   ├── main.py             # FastAPI-приложение, маршруты, on_startup
│   ├── flux_engine.py      # Локальный FLUX.2 Dev: bootstrap + методы
│   ├── yolo_segmenter.py   # Локальный YOLOv11n-seg: load + segment
│   └── prompts.py          # Текстовые конструкторы условий
├── frontend/
│   ├── index.html
│   ├── app.js
│   └── style.css
├── design-screens/         # HTML-исходники экранов для дизайна
├── uploads/                # Временные результаты (не коммитить содержимое)
├── models/                 # Локальные веса (не коммитятся)
├── requirements.txt
├── .env.example
└── run.py
```

## Конфигурация

Все настройки читаются из `.env` через `python-dotenv`.

| Переменная           | Назначение                                | По умолчанию                           |
|----------------------|-------------------------------------------|----------------------------------------|
| `FLUX_WEIGHTS_PATH`  | Каталог с весами FLUX.2 Dev               | `./models/flux2-dev`                   |
| `FLUX_DEVICE`        | Устройство для FLUX.2 Dev                 | `cuda:0`                               |
| `FLUX_DTYPE`         | Точность весов                            | `fp16`                                 |
| `FLUX_GUIDANCE`      | classifier-free guidance scale            | `3.5`                                  |
| `FLUX_STEPS`         | Шагов sampler-а                           | `28`                                   |
| `FLUX_QUALITY`       | Пресет качества (`low/medium/high`)       | `high`                                 |
| `YOLO_WEIGHTS_PATH`  | Файл весов YOLOv11n-seg                   | `./models/yolo11n-seg-carparts.pt`     |
| `YOLO_DEVICE`        | Устройство для YOLO                       | `cuda:0`                               |
| `YOLO_CONF`          | Минимальная уверенность сегментации       | `0.10`                                 |
