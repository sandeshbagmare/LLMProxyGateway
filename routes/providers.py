"""
Provider management routes — CRUD + connectivity test.
"""

import uuid
from fastapi import APIRouter, HTTPException
import httpx

from database import fetch_all, fetch_one, execute
from models import ProviderCreate, ProviderUpdate

router = APIRouter(prefix="/api/providers", tags=["providers"])


@router.get("")
async def list_providers():
    """List all configured providers."""
    rows = await fetch_all("SELECT * FROM providers ORDER BY created_at DESC")
    # Mask API keys
    for row in rows:
        row["api_key_set"] = bool(row.get("api_key"))
        row["api_key_preview"] = (
            row["api_key"][:8] + "..." if row.get("api_key") and len(row["api_key"]) > 8 else "***"
        )
        del row["api_key"]
    return {"providers": rows}


@router.post("")
async def create_provider(data: ProviderCreate):
    """Add a new provider."""
    provider_id = str(uuid.uuid4())[:8]
    # Normalize base_url: strip trailing slash
    base_url = data.base_url.rstrip("/")

    await execute(
        "INSERT INTO providers (id, name, type, base_url, api_key) VALUES (?, ?, ?, ?, ?)",
        (provider_id, data.name, data.type, base_url, data.api_key),
    )
    return {"id": provider_id, "message": "Provider created"}


@router.put("/{provider_id}")
async def update_provider(provider_id: str, data: ProviderUpdate):
    """Update an existing provider."""
    existing = await fetch_one("SELECT * FROM providers WHERE id = ?", (provider_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Provider not found")

    updates = {}
    if data.name is not None:
        updates["name"] = data.name
    if data.type is not None:
        updates["type"] = data.type
    if data.base_url is not None:
        updates["base_url"] = data.base_url.rstrip("/")
    if data.api_key is not None:
        updates["api_key"] = data.api_key

    if updates:
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [provider_id]
        await execute(f"UPDATE providers SET {set_clause} WHERE id = ?", tuple(values))

    return {"message": "Provider updated"}


@router.delete("/{provider_id}")
async def delete_provider(provider_id: str):
    """Delete a provider and all its model links."""
    existing = await fetch_one("SELECT * FROM providers WHERE id = ?", (provider_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Provider not found")

    await execute("DELETE FROM model_provider_links WHERE provider_id = ?", (provider_id,))
    await execute("DELETE FROM providers WHERE id = ?", (provider_id,))
    return {"message": "Provider deleted"}


@router.post("/{provider_id}/test")
async def test_provider(provider_id: str):
    """Test a provider's connectivity by fetching its model list."""
    provider = await fetch_one("SELECT * FROM providers WHERE id = ?", (provider_id,))
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")

    base_url = provider["base_url"].rstrip("/")
    headers = {}
    if provider["api_key"]:
        headers["Authorization"] = f"Bearer {provider['api_key']}"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            # Try to list models — standard OpenAI-compatible endpoint
            resp = await client.get(f"{base_url}/models", headers=headers)

            if resp.status_code == 200:
                data = resp.json()
                models = []
                if "data" in data:
                    models = [m.get("id", "unknown") for m in data["data"]]
                return {
                    "status": "ok",
                    "message": f"Connected successfully. Found {len(models)} model(s).",
                    "models": models[:50],  # Cap at 50
                }
            else:
                return {
                    "status": "error",
                    "message": f"Provider returned HTTP {resp.status_code}: {resp.text[:200]}",
                    "models": [],
                }
    except httpx.ConnectError:
        return {
            "status": "error",
            "message": f"Connection refused — is the provider running at {base_url}?",
            "models": [],
        }
    except httpx.TimeoutException:
        return {
            "status": "error",
            "message": "Connection timed out after 15 seconds.",
            "models": [],
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Unexpected error: {str(e)}",
            "models": [],
        }


@router.get("/{provider_id}/models")
async def get_provider_models(provider_id: str):
    """Fetch available models from a provider."""
    result = await test_provider(provider_id)
    return {"models": result.get("models", [])}
