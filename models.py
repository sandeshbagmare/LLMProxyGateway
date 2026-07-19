"""
Pydantic models for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Optional


# ── Provider ──────────────────────────────────────────────────────────

class ProviderCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    type: str = Field(default="openai_compatible")  # openai_compatible | anthropic | ollama | custom
    base_url: str = Field(..., min_length=1)
    api_key: str = Field(default="")


class ProviderUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None


class ProviderOut(BaseModel):
    id: str
    name: str
    type: str
    base_url: str
    api_key_set: bool  # Never expose the actual key
    created_at: str


# ── Virtual Model ────────────────────────────────────────────────────

class ProviderLink(BaseModel):
    provider_id: str
    provider_model_name: str
    priority: int = 0


class VirtualModelCreate(BaseModel):
    id: Optional[str] = None  # Auto-generated if not provided
    display_name: str = Field(..., min_length=1, max_length=100)
    strategy: str = Field(default="single")  # single | round_robin | fallback
    providers: list[ProviderLink] = Field(default_factory=list)


class VirtualModelUpdate(BaseModel):
    display_name: Optional[str] = None
    strategy: Optional[str] = None
    providers: Optional[list[ProviderLink]] = None


class VirtualModelOut(BaseModel):
    id: str
    display_name: str
    strategy: str
    providers: list[dict]
    created_at: str


# ── Chat / Proxy ─────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str
    content: str


class TestChatRequest(BaseModel):
    provider_id: Optional[str] = None
    virtual_model_id: Optional[str] = None
    model_name: Optional[str] = None
    messages: list[ChatMessage]
    stream: bool = True


# ── Settings ─────────────────────────────────────────────────────────

class SettingsUpdate(BaseModel):
    gateway_key: Optional[str] = None
