#!/usr/bin/env python3
"""Windows-friendly local launcher for Restyle AI.

Usage:
    py scripts/dev_windows.py up
    py scripts/dev_windows.py status
    py scripts/dev_windows.py down

The script intentionally avoids bash-specific behavior. It starts MinIO, the
FastAPI backend, and the workflow worker, then configures MinIO buckets.
PostgreSQL is checked but not force-started unless PGDATA is provided.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request


ROOT_DIR = Path(__file__).resolve().parents[1]
LOCAL_DIR = ROOT_DIR / ".local"
LOG_DIR = LOCAL_DIR

DEFAULTS = {
    "MINIO_HOST": "127.0.0.1",
    "MINIO_PORT": "9000",
    "MINIO_CONSOLE_PORT": "9001",
    "MINIO_ROOT_USER": "minioadmin",
    "MINIO_ROOT_PASSWORD": "minioadmin",
    "MINIO_CORS_ORIGIN": "http://localhost:5173,http://127.0.0.1:5173",
    "MINIO_ALIAS": "local",
    "SOURCE_BUCKET": "carrestyle-source",
    "RESULTS_BUCKET": "carrestyle-results",
    "API_HOST": "127.0.0.1",
    "API_PORT": "8000",
    "API_WORKERS": "2",
    "WORKER_ENABLED": "true",
    "WORKER_POLL_INTERVAL": "2.0",
    "WORKER_PROCESSING_SECONDS": "4",
    "WORKER_MAX_BATCH": "20",
}


def env_value(name: str) -> str:
    return os.environ.get(name, DEFAULTS[name])


def is_windows() -> bool:
    return os.name == "nt"


def executable(name: str) -> str:
    return f"{name}.exe" if is_windows() else name


def venv_python() -> Path:
    if is_windows():
        return ROOT_DIR / ".venv" / "Scripts" / "python.exe"
    return ROOT_DIR / ".venv" / "bin" / "python"


def find_binary(name: str) -> Path | str | None:
    local = ROOT_DIR / ".local" / "bin" / executable(name)
    if local.exists():
        return local
    found = shutil.which(executable(name)) or shutil.which(name)
    return found


def pid_file(name: str) -> Path:
    return LOCAL_DIR / f"{name}.pid"


def log_file(name: str) -> Path:
    return LOG_DIR / f"{name}.log"


def read_pid(name: str) -> int | None:
    path = pid_file(name)
    if not path.exists():
        return None
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def is_pid_running(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def service_running(name: str) -> bool:
    return is_pid_running(read_pid(name))


def start_process(name: str, args: list[str], env: dict[str, str] | None = None) -> None:
    if service_running(name):
        print(f"{name}: already running (pid {read_pid(name)})")
        return

    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stdout = log_file(name).open("ab")
    stderr = subprocess.STDOUT
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if is_windows() else 0
    process = subprocess.Popen(
        args,
        cwd=ROOT_DIR,
        env=env or os.environ.copy(),
        stdout=stdout,
        stderr=stderr,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    pid_file(name).write_text(str(process.pid), encoding="utf-8")
    print(f"{name}: started pid {process.pid}, log {log_file(name)}")


def stop_process(name: str) -> None:
    pid = read_pid(name)
    if not is_pid_running(pid):
        print(f"{name}: not running")
        pid_file(name).unlink(missing_ok=True)
        return

    assert pid is not None
    print(f"{name}: stopping pid {pid}")
    if is_windows():
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], check=False)
    else:
        os.kill(pid, signal.SIGTERM)
    pid_file(name).unlink(missing_ok=True)


def run_checked(args: list[str], *, env: dict[str, str] | None = None, timeout: int = 20) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        cwd=ROOT_DIR,
        env=env or os.environ.copy(),
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def wait_for_http(url: str, attempts: int = 30) -> bool:
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status < 500:
                    return True
        except (OSError, urllib.error.URLError):
            time.sleep(1)
    return False


def check_postgres() -> bool:
    pg_isready = shutil.which("pg_isready")
    if pg_isready:
        result = run_checked([pg_isready, "-h", "localhost", "-p", "5432"], timeout=5)
        if result.returncode == 0:
            print("PostgreSQL: accepting connections")
            return True

    pgdata = os.environ.get("PGDATA")
    pg_ctl = shutil.which("pg_ctl")
    if pgdata and pg_ctl:
        print(f"PostgreSQL: trying pg_ctl start with PGDATA={pgdata}")
        run_checked([pg_ctl, "start", "-D", pgdata], timeout=20)
        time.sleep(2)
        result = run_checked([pg_isready or "pg_isready", "-h", "localhost", "-p", "5432"], timeout=5)
        if result.returncode == 0:
            print("PostgreSQL: started")
            return True

    print("PostgreSQL: not ready.")
    print("Start it manually, or install PostgreSQL tools and set PGDATA before running this script.")
    return False


def start_minio() -> None:
    minio = find_binary("minio")
    if not minio:
        raise SystemExit(
            "MinIO binary not found. Put minio.exe into .local/bin or add it to PATH.\n"
            "Download: https://min.io/download"
        )

    data_dir = Path(os.environ.get("MINIO_DATA_DIR", str(LOCAL_DIR / "minio-data-v2")))
    config_dir = Path(os.environ.get("MINIO_CONFIG_DIR", str(LOCAL_DIR / "minio-config-v2")))
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["MINIO_ROOT_USER"] = env_value("MINIO_ROOT_USER")
    env["MINIO_ROOT_PASSWORD"] = env_value("MINIO_ROOT_PASSWORD")
    env["MINIO_API_CORS_ALLOW_ORIGIN"] = env_value("MINIO_CORS_ORIGIN")

    start_process(
        "minio",
        [
            str(minio),
            "server",
            str(data_dir),
            "--config-dir",
            str(config_dir),
            "--address",
            f":{env_value('MINIO_PORT')}",
            "--console-address",
            f":{env_value('MINIO_CONSOLE_PORT')}",
        ],
        env=env,
    )


def configure_minio() -> None:
    mc = find_binary("mc")
    if not mc:
        raise SystemExit("mc binary not found. Put mc.exe into .local/bin or add it to PATH.")

    mc_config = Path(os.environ.get("MC_CONFIG_DIR", str(LOCAL_DIR / "mc-v2")))
    mc_config.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["MC_CONFIG_DIR"] = str(mc_config)

    alias = env_value("MINIO_ALIAS")
    endpoint = f"http://{env_value('MINIO_HOST')}:{env_value('MINIO_PORT')}"
    for attempt in range(1, 31):
        result = run_checked(
            [
                str(mc),
                "alias",
                "set",
                alias,
                endpoint,
                env_value("MINIO_ROOT_USER"),
                env_value("MINIO_ROOT_PASSWORD"),
            ],
            env=env,
            timeout=10,
        )
        if result.returncode == 0:
            break
        time.sleep(1)
    else:
        raise SystemExit("MinIO did not become ready in time. Check .local/minio.log")

    for bucket in (env_value("SOURCE_BUCKET"), env_value("RESULTS_BUCKET")):
        run_checked([str(mc), "mb", "--ignore-existing", f"{alias}/{bucket}"], env=env, timeout=10)
        result = run_checked([str(mc), "anonymous", "set", "download", f"{alias}/{bucket}"], env=env, timeout=10)
        if result.returncode != 0:
            raise SystemExit(f"Failed to set anonymous download on {bucket}: {result.stderr or result.stdout}")
    print("MinIO: buckets configured")


def start_api() -> None:
    python = venv_python()
    if not python.exists():
        raise SystemExit(f"Python venv not found: {python}. Run: py -3.11 -m venv .venv && .venv\\Scripts\\pip install -r requirements.txt")

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT_DIR)
    env["API_HOST"] = env_value("API_HOST")
    env["API_PORT"] = env_value("API_PORT")
    start_process(
        "backend",
        [
            str(python),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            env["API_HOST"],
            "--port",
            env["API_PORT"],
            "--workers",
            env_value("API_WORKERS"),
            "--proxy-headers",
            "--forwarded-allow-ips",
            "*",
        ],
        env=env,
    )


def start_worker() -> None:
    if env_value("WORKER_ENABLED").lower() not in {"1", "true", "yes", "on"}:
        print("worker: disabled")
        return
    python = venv_python()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT_DIR)
    start_process(
        "worker",
        [
            str(python),
            "-u",
            str(ROOT_DIR / "scripts" / "workflow_worker.py"),
            "--base-url",
            f"http://{env_value('API_HOST')}:{env_value('API_PORT')}",
            "--poll-interval",
            env_value("WORKER_POLL_INTERVAL"),
            "--processing-seconds",
            env_value("WORKER_PROCESSING_SECONDS"),
            "--max-batch",
            env_value("WORKER_MAX_BATCH"),
        ],
        env=env,
    )


def up() -> int:
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    if not check_postgres():
        return 1
    start_minio()
    configure_minio()
    start_api()
    health_url = f"http://{env_value('API_HOST')}:{env_value('API_PORT')}/health"
    if not wait_for_http(health_url):
        print(f"Backend did not become healthy. Check {log_file('backend')}")
        return 1
    start_worker()
    print("Done.")
    print(f"Backend API:   http://{env_value('API_HOST')}:{env_value('API_PORT')}")
    print(f"MinIO API:     http://{env_value('MINIO_HOST')}:{env_value('MINIO_PORT')}")
    print(f"MinIO Console: http://{env_value('MINIO_HOST')}:{env_value('MINIO_CONSOLE_PORT')}")
    print(f"Logs:          {LOG_DIR}")
    return 0


def down() -> int:
    stop_process("worker")
    stop_process("backend")
    stop_process("minio")
    return 0


def status() -> int:
    for name in ("minio", "backend", "worker"):
        pid = read_pid(name)
        state = "running" if is_pid_running(pid) else "stopped"
        print(f"{name}: {state}" + (f" (pid {pid})" if pid else ""))
    health_url = f"http://{env_value('API_HOST')}:{env_value('API_PORT')}/health"
    try:
        with urllib.request.urlopen(health_url, timeout=2) as response:
            print(f"health: HTTP {response.status} {response.read().decode('utf-8')}")
    except Exception as exc:
        print(f"health: unavailable ({exc})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Restyle AI local Windows launcher.")
    parser.add_argument("command", choices=["up", "down", "status"])
    args = parser.parse_args()
    if args.command == "up":
        return up()
    if args.command == "down":
        return down()
    return status()


if __name__ == "__main__":
    raise SystemExit(main())
