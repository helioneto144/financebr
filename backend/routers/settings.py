"""GET/PUT /api/settings"""
from fastapi import APIRouter

from backend import config as cfg
from backend.schemas import SettingsOut, SettingsUpdate

router = APIRouter(tags=["settings"])


@router.get("/settings", response_model=SettingsOut)
async def get_settings():
    conf = cfg.load_config()
    return SettingsOut(
        email=conf.get("email", ""),
        groq_api_key=conf.get("groq_api_key", ""),
        sync_interval_minutes=conf.get("sync_interval_minutes", 60),
        port=conf.get("port", 5666),
    )


@router.put("/settings", response_model=SettingsOut)
async def update_settings(body: SettingsUpdate):
    if body.groq_api_key is not None:
        cfg.set_value("groq_api_key", body.groq_api_key)
    if body.sync_interval_minutes is not None:
        cfg.set_value("sync_interval_minutes", body.sync_interval_minutes)

    # Reschedule sync job if interval changed
    if body.sync_interval_minutes is not None:
        try:
            from backend.scheduler import reschedule_sync
            reschedule_sync(body.sync_interval_minutes)
        except Exception:
            pass

    return await get_settings()
