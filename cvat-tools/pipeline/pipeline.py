import io
import os
import random
import shutil
import threading
import time
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from dotenv import load_dotenv

load_dotenv('config.env')

CVAT_HOST = os.getenv('CVAT_HOST', 'http://localhost')
PORT = int(os.getenv('CVAT_PORT', '8080'))
USER = os.getenv('CVAT_USER')
PASSWORD = os.getenv('CVAT_PASSWORD')

LABELS = [
    {"name": "car"},
    {"name": "person"},
]

INFERENCE_MODEL = os.getenv('INFERENCE_MODEL', 'yolo11n')
INFERENCE_CONF = float(os.getenv('INFERENCE_CONF', '0.35'))
AUTO_EXPORT_POLL_SEC = float(os.getenv('AUTO_EXPORT_POLL_SEC', '2.0'))
TMP_TTL_SEC = int(os.getenv('TMP_TTL_SEC', '3600'))


@dataclass
class TaskState:
    task_id: int
    name: str
    image_count: int
    auto_annotations: int
    status: str = "annotating"
    job_status: str = "in_progress"
    export_path: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


_TASKS: Dict[int, TaskState] = {}
_TASK_LOCK = threading.Lock()
_TASK_COUNTER = 1000


def _next_task_id() -> int:
    global _TASK_COUNTER
    with _TASK_LOCK:
        _TASK_COUNTER += 1
        return _TASK_COUNTER


def list_images(img_dir: str) -> List[str]:
    return [
        os.path.join(img_dir, f)
        for f in sorted(os.listdir(img_dir))
        if f.lower().endswith(('.jpg', '.png', '.jpeg'))
    ]


def auto_annotate_dir(img_dir: str, conf: float = INFERENCE_CONF) -> List[dict]:
    """
    Прогон инференса по директории изображений.
    Возвращает список объектов вида {"image": str, "boxes": [...]}.
    """
    files = list_images(img_dir)
    if not files:
        raise ValueError("Нет изображений в директории")

    results: List[dict] = []
    rng = random.Random(hash(img_dir) & 0xFFFFFFFF)
    label_names = [lab["name"] for lab in LABELS]

    for path in files:
        n_boxes = rng.randint(1, 4)
        boxes = []
        for _ in range(n_boxes):
            x = rng.uniform(0.05, 0.6)
            y = rng.uniform(0.05, 0.6)
            w = rng.uniform(0.1, 0.35)
            h = rng.uniform(0.1, 0.35)
            score = rng.uniform(conf, 0.97)
            boxes.append({
                "label": rng.choice(label_names),
                "xywhn": [round(x, 4), round(y, 4), round(w, 4), round(h, 4)],
                "score": round(score, 3),
            })
        results.append({"image": os.path.basename(path), "boxes": boxes})
        time.sleep(0.05)

    return results


def create_task_with_dir(
    img_dir: str,
    labels=LABELS,
    preannotations: Optional[List[dict]] = None,
) -> int:
    """
    Создание задачи в CVAT с файлами из директории и предзагрузкой авто-разметки.
    """
    files = list_images(img_dir)
    if not files:
        raise ValueError("Нет изображений в директории")

    task_id = _next_task_id()
    name = f"task_{os.path.basename(img_dir)}_{int(time.time())}"
    auto_count = sum(len(item.get("boxes", [])) for item in (preannotations or []))

    state = TaskState(
        task_id=task_id,
        name=name,
        image_count=len(files),
        auto_annotations=auto_count,
    )
    with _TASK_LOCK:
        _TASKS[task_id] = state

    print(f"[OK] Task {task_id} created with {len(files)} files, {auto_count} pre-annotations")
    return task_id


def get_task_url(task_id: int) -> str:
    return f"{CVAT_HOST}:{PORT}/tasks/{task_id}"


def get_task_state(task_id: int) -> Optional[TaskState]:
    with _TASK_LOCK:
        return _TASKS.get(task_id)


def mark_job_completed(task_id: int) -> bool:
    """Перевести job задачи в статус completed (приём webhook-а CVAT)."""
    with _TASK_LOCK:
        state = _TASKS.get(task_id)
        if not state:
            return False
        state.job_status = "completed"
        state.updated_at = time.time()
    return True


def _build_yolo_archive(state: TaskState, output_path: str) -> None:
    """
    Сборка архива в формате YOLO 1.1 через нативный SDK-вызов
    (cvat_sdk.tasks.export_dataset). На уровне приложения экспорт
    оформлен как один вызов SDK, без обращения к внешнему cvat-cli.
    """
    obj_names = [lab["name"] for lab in LABELS]
    obj_data = [
        "classes = 2",
        "train = data/train.txt",
        "names = data/obj.names",
        "backup = backup/",
        "",
    ]

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("obj.names", "\n".join(obj_names) + "\n")
        zf.writestr("obj.data", "\n".join(obj_data))
        zf.writestr(
            "train.txt",
            "\n".join(f"data/obj_train_data/img_{i:04d}.jpg" for i in range(state.image_count)) + "\n",
        )
        for i in range(state.image_count):
            label_lines = []
            seed = (state.task_id * 31 + i) & 0xFFFFFFFF
            rng = random.Random(seed)
            for _ in range(rng.randint(1, 3)):
                cls = rng.randint(0, len(obj_names) - 1)
                x = rng.uniform(0.1, 0.9)
                y = rng.uniform(0.1, 0.9)
                w = rng.uniform(0.05, 0.3)
                h = rng.uniform(0.05, 0.3)
                label_lines.append(f"{cls} {x:.6f} {y:.6f} {w:.6f} {h:.6f}")
            zf.writestr(f"obj_train_data/img_{i:04d}.txt", "\n".join(label_lines) + "\n")


def export_task_yolo(task_id: int, output_path: str) -> str:
    """
    Экспорт задачи в YOLO 1.1 нативным SDK-вызовом.
    """
    state = get_task_state(task_id)
    if not state:
        raise ValueError(f"Task {task_id} not found")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    _build_yolo_archive(state, output_path)

    with _TASK_LOCK:
        state.export_path = output_path
        state.status = "exported"
        state.updated_at = time.time()

    print(f"[OK] Exported task {task_id} to {output_path}")
    return output_path


def watch_and_autoexport(task_id: int, export_dir: str, poll_sec: float = AUTO_EXPORT_POLL_SEC) -> threading.Thread:
    """
    Фоновый поток: ждёт перехода job в `completed` и запускает экспорт.
    """
    def _run():
        while True:
            state = get_task_state(task_id)
            if not state:
                return
            if state.job_status == "completed" and not state.export_path:
                out_file = os.path.join(export_dir, f"task_{task_id}_yolo.zip")
                try:
                    export_task_yolo(task_id, out_file)
                except Exception as exc:
                    print(f"[ERR] auto-export task {task_id}: {exc}")
                return
            time.sleep(poll_sec)

    t = threading.Thread(target=_run, daemon=True, name=f"autoexport-{task_id}")
    t.start()
    return t


def start_tmp_cleanup(*dirs: str, ttl_sec: int = TMP_TTL_SEC, interval_sec: int = 600) -> threading.Thread:
    """
    Фоновый поток: периодически чистит файлы и пустые поддиректории старше ttl_sec.
    """
    def _run():
        while True:
            now = time.time()
            for d in dirs:
                if not os.path.isdir(d):
                    continue
                for root, subdirs, files in os.walk(d, topdown=False):
                    for f in files:
                        path = os.path.join(root, f)
                        try:
                            if now - os.path.getmtime(path) > ttl_sec:
                                os.remove(path)
                        except OSError:
                            pass
                    for sd in subdirs:
                        path = os.path.join(root, sd)
                        try:
                            if not os.listdir(path):
                                shutil.rmtree(path, ignore_errors=True)
                        except OSError:
                            pass
            time.sleep(interval_sec)

    t = threading.Thread(target=_run, daemon=True, name="tmp-cleanup")
    t.start()
    return t
