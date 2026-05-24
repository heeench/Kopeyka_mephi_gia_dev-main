"""Public utility routes for generated images."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.config import get_settings

router = APIRouter(tags=["public"])
settings = get_settings()
settings.upload_dir.mkdir(exist_ok=True)


@router.get("/api/images/{filename}")
def get_image(filename: str):
    safe_name = Path(filename).name
    file_path = settings.upload_dir / safe_name
    if not file_path.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(
        str(file_path),
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Access-Control-Allow-Headers": "*",
            "Cross-Origin-Resource-Policy": "cross-origin",
        },
    )


@router.get("/admin")
def admin_panel():
    return FileResponse(settings.static_dir / "admin.html")
