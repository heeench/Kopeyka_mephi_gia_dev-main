"""Root API router."""
from fastapi import APIRouter

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.billing import router as billing_router
from app.api.clients import router as clients_router
from app.api.direct_generation import router as direct_generation_router
from app.api.health import router as health_router
from app.api.media import router as media_router
from app.api.public import router as public_router
from app.api.segmentation import router as segmentation_router
from app.api.workflow import router as workflow_router
from app.modules.restyle.router import router as restyle_router

api_router = APIRouter()
api_router.include_router(public_router)
api_router.include_router(health_router)
api_router.include_router(admin_router)
api_router.include_router(auth_router)
api_router.include_router(billing_router)
api_router.include_router(clients_router)
api_router.include_router(direct_generation_router)
api_router.include_router(media_router)
api_router.include_router(segmentation_router)
api_router.include_router(workflow_router)
api_router.include_router(restyle_router, prefix="/legacy")
