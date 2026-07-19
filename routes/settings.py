"""
Settings routes — gateway configuration.
"""

from fastapi import APIRouter

from database import fetch_all, execute
from models import SettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_settings():
    """Get all gateway settings."""
    rows = await fetch_all("SELECT * FROM settings")
    settings = {row["key"]: row["value"] for row in rows}
    return {"settings": settings}


@router.put("")
async def update_settings(data: SettingsUpdate):
    """Update gateway settings."""
    if data.gateway_key is not None:
        await execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('gateway_key', ?)",
            (data.gateway_key,),
        )

    return {"message": "Settings updated"}
