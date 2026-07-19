"""
Unified Gateway — main entry point.
A self-hosted OpenAI-compatible API gateway for multiple LLM providers.
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routes import providers, virtual_models, proxy, chat, settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    await init_db()
    print()
    print("+----------------------------------------------------------+")
    print("|              UNIFIED GATEWAY -- RUNNING                   |")
    print("|                                                           |")
    print("|   Gateway API:   http://localhost:1188/v1                 |")
    print("|   Management UI: http://localhost:1188/ui                 |")
    print("|                                                           |")
    print("|   Use in VS Code / Cursor / any OpenAI-compatible app:   |")
    print("|     base_url = http://localhost:1188/v1                   |")
    print("|     api_key  = ug-key-default                            |")
    print("+----------------------------------------------------------+")
    print()
    yield


app = FastAPI(
    title="Unified Gateway",
    description="OpenAI-compatible API gateway for multiple LLM providers",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow everything since it's localhost
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API routes
app.include_router(proxy.router)
app.include_router(providers.router)
app.include_router(virtual_models.router)
app.include_router(chat.router)
app.include_router(settings.router)

# Mount static files for the web UI
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app.mount("/ui", StaticFiles(directory=static_dir, html=True), name="static")


@app.get("/", include_in_schema=False)
async def root():
    """Redirect root to the management UI."""
    return RedirectResponse(url="/ui")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=1188)
