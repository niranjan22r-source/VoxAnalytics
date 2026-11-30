from fastapi import APIRouter

from app.config import settings
from app.services import llm_service

router = APIRouter(tags=["system"])


@router.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/settings")
def get_settings():
    return {
        "app_name": settings.app_name,
        "version": settings.app_version,
        "ai_provider": settings.ai_provider,
        "ai_configured": llm_service.is_configured(),
        "ai_model": settings.ai_model if llm_service.is_configured() else None,
        "ai_base_url_configured": bool(settings.ai_base_url),
        "max_upload_mb": settings.max_upload_mb,
        "supported_formats": ["csv", "xlsx", "xls"],
        "voice_language_default": "en-IN",
    }
