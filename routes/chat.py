"""
Test chat route — used by the management UI to verify providers work.
"""

import json
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
import httpx

from database import fetch_one
from models import TestChatRequest

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/test")
async def test_chat(data: TestChatRequest):
    """
    Send a test chat message through a specific provider or virtual model.
    Streams the response back as SSE for the UI.
    """
    provider = None

    if data.provider_id:
        provider = await fetch_one("SELECT * FROM providers WHERE id = ?", (data.provider_id,))
        if not provider:
            raise HTTPException(status_code=404, detail="Provider not found")
        model_name = data.model_name or "gpt-3.5-turbo"

    elif data.virtual_model_id:
        # Look up the virtual model and pick the first linked provider
        link = await fetch_one(
            """
            SELECT mpl.provider_model_name, p.*
            FROM model_provider_links mpl
            JOIN providers p ON p.id = mpl.provider_id
            WHERE mpl.virtual_model_id = ?
            ORDER BY mpl.priority ASC
            LIMIT 1
            """,
            (data.virtual_model_id,),
        )
        if not link:
            raise HTTPException(status_code=404, detail="No provider linked to this virtual model")
        provider = link
        model_name = link["provider_model_name"]
    else:
        raise HTTPException(status_code=400, detail="Provide either provider_id or virtual_model_id")

    base_url = provider["base_url"].rstrip("/")
    headers = {"Content-Type": "application/json"}
    if provider["api_key"]:
        headers["Authorization"] = f"Bearer {provider['api_key']}"

    messages = [{"role": m.role, "content": m.content} for m in data.messages]

    body = {
        "model": model_name,
        "messages": messages,
        "stream": True,
    }

    async def stream_response():
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
                async with client.stream(
                    "POST",
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=body,
                ) as resp:
                    if resp.status_code != 200:
                        error_body = await resp.aread()
                        yield f"data: {json.dumps({'error': error_body.decode('utf-8', errors='replace')[:500]})}\n\n"
                        return

                    async for line in resp.aiter_lines():
                        if line:
                            yield f"{line}\n"
                        else:
                            yield "\n"
        except httpx.ConnectError:
            yield f"data: {json.dumps({'error': f'Connection refused: {base_url}'})}\n\n"
        except httpx.TimeoutException:
            yield f"data: {json.dumps({'error': 'Request timed out'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        stream_response(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
