"""
Virtual model management routes — CRUD with provider linking.
"""

import uuid
import re
from fastapi import APIRouter, HTTPException

from database import fetch_all, fetch_one, execute, execute_many, get_db
from models import VirtualModelCreate, VirtualModelUpdate

router = APIRouter(prefix="/api/models", tags=["virtual_models"])


def _slugify(name: str) -> str:
    """Generate a model ID slug from a display name."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    short_id = str(uuid.uuid4())[:4]
    return f"ug-{slug}-{short_id}" if slug else f"ug-model-{short_id}"


@router.get("")
async def list_virtual_models():
    """List all virtual models with their linked providers."""
    models = await fetch_all("SELECT * FROM virtual_models ORDER BY created_at DESC")

    result = []
    for model in models:
        links = await fetch_all(
            """
            SELECT mpl.*, p.name as provider_name, p.base_url as provider_url
            FROM model_provider_links mpl
            JOIN providers p ON p.id = mpl.provider_id
            WHERE mpl.virtual_model_id = ?
            ORDER BY mpl.priority ASC
            """,
            (model["id"],),
        )
        result.append({
            **model,
            "providers": links,
        })

    return {"models": result}


@router.post("")
async def create_virtual_model(data: VirtualModelCreate):
    """Create a virtual model with optional provider links."""
    model_id = data.id if data.id else _slugify(data.display_name)

    # Check for duplicate ID
    existing = await fetch_one("SELECT id FROM virtual_models WHERE id = ?", (model_id,))
    if existing:
        raise HTTPException(status_code=409, detail=f"Model ID '{model_id}' already exists")

    # Validate strategy
    if data.strategy not in ("single", "round_robin", "fallback"):
        raise HTTPException(status_code=400, detail="Strategy must be: single, round_robin, or fallback")

    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO virtual_models (id, display_name, strategy) VALUES (?, ?, ?)",
            (model_id, data.display_name, data.strategy),
        )

        # Insert provider links
        for link in data.providers:
            link_id = str(uuid.uuid4())[:8]
            await db.execute(
                "INSERT INTO model_provider_links (id, virtual_model_id, provider_id, provider_model_name, priority) VALUES (?, ?, ?, ?, ?)",
                (link_id, model_id, link.provider_id, link.provider_model_name, link.priority),
            )

        await db.commit()
    finally:
        await db.close()

    return {"id": model_id, "message": "Virtual model created"}


@router.put("/{model_id}")
async def update_virtual_model(model_id: str, data: VirtualModelUpdate):
    """Update a virtual model and optionally replace its provider links."""
    existing = await fetch_one("SELECT * FROM virtual_models WHERE id = ?", (model_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Virtual model not found")

    db = await get_db()
    try:
        if data.display_name is not None:
            await db.execute(
                "UPDATE virtual_models SET display_name = ? WHERE id = ?",
                (data.display_name, model_id),
            )
        if data.strategy is not None:
            if data.strategy not in ("single", "round_robin", "fallback"):
                raise HTTPException(status_code=400, detail="Invalid strategy")
            await db.execute(
                "UPDATE virtual_models SET strategy = ? WHERE id = ?",
                (data.strategy, model_id),
            )

        if data.providers is not None:
            # Replace all links
            await db.execute(
                "DELETE FROM model_provider_links WHERE virtual_model_id = ?",
                (model_id,),
            )
            for link in data.providers:
                link_id = str(uuid.uuid4())[:8]
                await db.execute(
                    "INSERT INTO model_provider_links (id, virtual_model_id, provider_id, provider_model_name, priority) VALUES (?, ?, ?, ?, ?)",
                    (link_id, model_id, link.provider_id, link.provider_model_name, link.priority),
                )

        await db.commit()
    finally:
        await db.close()

    return {"message": "Virtual model updated"}


@router.delete("/{model_id}")
async def delete_virtual_model(model_id: str):
    """Delete a virtual model and all its provider links."""
    existing = await fetch_one("SELECT * FROM virtual_models WHERE id = ?", (model_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Virtual model not found")

    await execute("DELETE FROM model_provider_links WHERE virtual_model_id = ?", (model_id,))
    await execute("DELETE FROM virtual_models WHERE id = ?", (model_id,))
    return {"message": "Virtual model deleted"}
