# CVAT Auto Annotation

Веб-приложение на Flask для пакетной загрузки изображений в CVAT, создания
задачи разметки и экспорта результата в формате YOLO 1.1.

Часть пайплайна разметки данных проекта **CarRestyleAI** (ВКР МФТИ).

## Возможности

- Загрузка изображений (`.jpg`, `.jpeg`, `.png`) через drag-and-drop или диалог выбора файлов.
- Предварительная авто-разметка моделью-инференсером (YOLO) перед отправкой в CVAT.
- Создание задачи в CVAT через `cvat-sdk` с предустановленным набором меток
  и предзагруженной разметкой.
- Авто-экспорт задачи в YOLO 1.1 при переходе job в статус `completed`
  и скачивание архива в браузере.
- Периодическая очистка временных директорий загрузок и экспортов.

## Требования

- Python 3.9+
- Запущенный сервер CVAT с доступом по HTTP и валидной учётной записью
- `cvat-cli` доступен в `PATH` (устанавливается из `requirements.txt`)

## Установка

```bash
git clone https://github.com/Kvmusvri/Loginov_mipt_gia_dev.git
cd Loginov_mipt_gia_dev
git checkout cvat-auto-annotation
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp env.example config.env
```

Откройте `config.env` и задайте параметры CVAT и Flask:

```env
CVAT_HOST=http://localhost
CVAT_PORT=8080
CVAT_USER=admin
CVAT_PASSWORD=your_password
FLASK_PORT=5001
FLASK_DEBUG=True
UPLOAD_DIR_NAME=cvat_uploads
EXPORT_DIR_NAME=cvat_exports
```

## Запуск

```bash
python main.py
```

По умолчанию приложение слушает `http://localhost:5001`.

## Использование

1. Откройте `http://localhost:<FLASK_PORT>` в браузере.
2. Перетащите изображения в зону загрузки или выберите их через диалог.
3. Нажмите **«Разметить ручками»** — на сервере CVAT будет создана задача,
   её URL вернётся клиенту.
4. После завершения ручной разметки в CVAT приложение экспортирует задачу
   в архив YOLO 1.1 и инициирует его скачивание.

## Конфигурация

Все настройки читаются из `config.env` через `python-dotenv`.

| Переменная         | Назначение                                          | По умолчанию          |
|--------------------|-----------------------------------------------------|-----------------------|
| `CVAT_HOST`        | Хост CVAT (схема + домен)                           | `http://localhost`    |
| `CVAT_PORT`        | Порт CVAT                                           | `8080`                |
| `CVAT_USER`        | Логин CVAT                                          | —                     |
| `CVAT_PASSWORD`    | Пароль CVAT                                         | —                     |
| `FLASK_PORT`       | Порт веб-приложения                                 | `5001`                |
| `FLASK_DEBUG`      | Режим отладки Flask                                 | `True`                |
| `UPLOAD_DIR_NAME`  | Подпапка во временной директории для загрузок       | `cvat_uploads`        |
| `EXPORT_DIR_NAME`  | Подпапка во временной директории для экспортов      | `cvat_exports`        |

Список меток задаётся в `pipeline/pipeline.py` (`LABELS`):

```python
LABELS = [
    {"name": "car"},
    {"name": "person"},
]
```

Чтобы добавить классы под свою предметную область, отредактируйте список
и перезапустите приложение.

## Структура проекта

```
.
├── main.py                # Flask-приложение, маршруты загрузки и экспорта
├── pipeline/
│   ├── __init__.py
│   └── pipeline.py        # Обёртки над cvat-sdk и cvat-cli
├── templates/
│   └── index.html         # Веб-интерфейс
├── static/
│   ├── script.js          # Логика загрузки на клиенте
│   └── style.css
├── env.example            # Шаблон переменных окружения
├── requirements.txt
└── README.md
```

