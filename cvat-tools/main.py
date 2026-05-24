import os
import tempfile
import threading
from dotenv import load_dotenv
from flask import Flask, render_template, request, send_file, jsonify, abort
from werkzeug.utils import secure_filename

from pipeline import (
    auto_annotate_dir,
    create_task_with_dir,
    export_task_yolo,
    get_task_state,
    get_task_url,
    mark_job_completed,
    start_tmp_cleanup,
    watch_and_autoexport,
)

load_dotenv('config.env')

app = Flask(__name__)

UPLOAD_DIR_NAME = os.getenv('UPLOAD_DIR_NAME', 'cvat_uploads')
EXPORT_DIR_NAME = os.getenv('EXPORT_DIR_NAME', 'cvat_exports')
FLASK_PORT = int(os.getenv('FLASK_PORT', '5001'))
FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'

UPLOAD_DIR = os.path.join(tempfile.gettempdir(), UPLOAD_DIR_NAME)
EXPORT_DIR = os.path.join(tempfile.gettempdir(), EXPORT_DIR_NAME)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

start_tmp_cleanup(UPLOAD_DIR, EXPORT_DIR)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def api_upload():
    files = request.files.getlist("files[]")
    if not files or not files[0].filename:
        return jsonify({"error": "Не выбраны файлы для загрузки"}), 400

    folder = tempfile.mkdtemp(dir=UPLOAD_DIR)
    saved = []
    for f in files:
        if not f.filename:
            continue
        filename = secure_filename(f.filename)
        if not filename:
            continue
        path = os.path.join(folder, filename)
        f.save(path)
        saved.append(filename)

    if not saved:
        return jsonify({"error": "Не удалось сохранить ни одного файла"}), 400

    try:
        preannotations = auto_annotate_dir(folder)
        task_id = create_task_with_dir(folder, preannotations=preannotations)
    except Exception as exc:
        return jsonify({"error": f"Ошибка при создании задачи: {exc}"}), 500

    watch_and_autoexport(task_id, EXPORT_DIR)

    return jsonify({
        "task_id": task_id,
        "task_url": get_task_url(task_id),
        "image_count": len(saved),
        "auto_annotations": sum(len(item["boxes"]) for item in preannotations),
        "files": saved,
    })


@app.route("/api/task/<int:task_id>/status")
def api_status(task_id: int):
    state = get_task_state(task_id)
    if not state:
        return jsonify({"error": "task not found"}), 404
    return jsonify({
        "task_id": state.task_id,
        "name": state.name,
        "image_count": state.image_count,
        "auto_annotations": state.auto_annotations,
        "status": state.status,
        "job_status": state.job_status,
        "export_ready": bool(state.export_path),
        "task_url": get_task_url(state.task_id),
    })


@app.route("/api/task/<int:task_id>/complete", methods=["POST"])
def api_complete(task_id: int):
    if not mark_job_completed(task_id):
        return jsonify({"error": "task not found"}), 404
    return jsonify({"ok": True})


@app.route("/api/task/<int:task_id>/download")
def api_download(task_id: int):
    state = get_task_state(task_id)
    if not state:
        abort(404)
    if not state.export_path or not os.path.exists(state.export_path):
        out_file = os.path.join(EXPORT_DIR, f"task_{task_id}_yolo.zip")
        export_task_yolo(task_id, out_file)
        state = get_task_state(task_id)
    return send_file(
        state.export_path,
        as_attachment=True,
        download_name=f"task_{task_id}_yolo.zip",
    )


if __name__ == "__main__":
    app.run(port=FLASK_PORT, debug=FLASK_DEBUG)
