"""
OpenAI-compatible proxy routes — the core of the gateway.
Handles /v1/chat/completions (streaming + non-streaming) and /v1/models.
"""

import json
import time
import uuid
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
import httpx

from database import fetch_all, fetch_one
from balancer import balancer

router = APIRouter(tags=["proxy"])


async def _verify_gateway_key(request: Request):
    """Check the incoming API key against the gateway key."""
    settings_row = await fetch_one("SELECT value FROM settings WHERE key = 'gateway_key'")
    gateway_key = settings_row["value"] if settings_row else None

    if not gateway_key:
        return  # No key configured = open access

    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    else:
        token = auth_header

    if token != gateway_key:
        raise HTTPException(status_code=401, detail="Invalid API key for this gateway")


@router.get("/v1/models")
async def list_models(request: Request):
    """List all virtual models in OpenAI-compatible format."""
    await _verify_gateway_key(request)

    models = await fetch_all("SELECT * FROM virtual_models ORDER BY display_name")
    data = []
    for m in models:
        data.append({
            "id": m["id"],
            "object": "model",
            "created": int(time.time()),
            "owned_by": "unified-gateway",
        })
    return {"object": "list", "data": data}


@router.post("/v1/chat/completions")
async def proxy_chat_completions(request: Request):
    """
    Proxy chat completions to the appropriate provider.
    Supports both streaming and non-streaming responses.
    """
    await _verify_gateway_key(request)

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    model_id = body.get("model")
    if not model_id:
        raise HTTPException(status_code=400, detail="Missing 'model' field")

    is_streaming = body.get("stream", False)

    # Look up the virtual model
    virtual_model = await fetch_one(
        "SELECT * FROM virtual_models WHERE id = ?", (model_id,)
    )
    if not virtual_model:
        raise HTTPException(
            status_code=404,
            detail=f"Model '{model_id}' not found. Use GET /v1/models to see available models.",
        )

    # Get providers in order based on strategy
    providers = await balancer.get_providers_ordered(
        virtual_model["id"], virtual_model["strategy"]
    )
    if not providers:
        raise HTTPException(
            status_code=503,
            detail=f"No providers configured for model '{model_id}'.",
        )

    # Try providers in order (for fallback/round_robin, the list is pre-ordered)
    last_error = None
    for provider in providers:
        try:
            # Rewrite the model field to the provider's actual model name
            forwarded_body = {**body, "model": provider["provider_model_name"]}

            base_url = provider["base_url"].rstrip("/")
            headers = {
                "Content-Type": "application/json",
            }
            if provider["api_key"]:
                headers["Authorization"] = f"Bearer {provider['api_key']}"

            if is_streaming:
                return await _proxy_streaming(base_url, headers, forwarded_body)
            else:
                return await _proxy_non_streaming(base_url, headers, forwarded_body)

        except Exception as e:
            last_error = str(e)
            # If strategy is not fallback, don't try the next provider
            if virtual_model["strategy"] != "fallback":
                break
            continue

    raise HTTPException(
        status_code=502,
        detail=f"All providers failed for model '{model_id}'. Last error: {last_error}",
    )


async def _proxy_streaming(base_url: str, headers: dict, body: dict):
    """Forward a streaming request and pipe SSE chunks back."""

    async def event_generator():
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
            async with client.stream(
                "POST",
                f"{base_url}/chat/completions",
                headers=headers,
                json=body,
            ) as resp:
                if resp.status_code != 200:
                    error_body = await resp.aread()
                    error_text = error_body.decode("utf-8", errors="replace")
                    yield f"data: {json.dumps({'error': {'message': error_text, 'code': resp.status_code}})}\n\n"
                    yield "data: [DONE]\n\n"
                    return

                async for line in resp.aiter_lines():
                    if line:
                        yield f"{line}\n"
                    else:
                        yield "\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _proxy_non_streaming(base_url: str, headers: dict, body: dict):
    """Forward a non-streaming request and return the response."""
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
        resp = await client.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=body,
        )

        if resp.status_code != 200:
            raise HTTPException(
                status_code=resp.status_code,
                detail=resp.text[:500],
            )

        return JSONResponse(content=resp.json(), status_code=200)
