# Unified Gateway

A self-hosted, OpenAI-compatible API gateway that unifies multiple LLM providers behind a single `localhost:1188` endpoint.

## Features

- **Unified API** — One endpoint for all your LLM providers (OpenAI, Anthropic, Ollama, any OpenAI-compatible)
- **Virtual Models** — Create model aliases that map to real provider models
- **Round Robin** — Distribute requests across multiple providers for the same model
- **Fallback** — Automatically try the next provider if one fails
- **Chat Test UI** — Verify your setup with a built-in chat interface
- **Gateway Key** — Protect your gateway with a single API key; real provider keys stay secure

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the gateway
python main.py
```

Open http://localhost:1188/ui to manage providers and models.

## Usage in VS Code / Cursor

Set these in your editor's settings:

```json
{
  "openai.apiKey": "ug-key-default",
  "openai.baseUrl": "http://localhost:1188/v1"
}
```

## Usage with OpenAI Python SDK

```python
from openai import OpenAI

client = OpenAI(
    api_key="ug-key-default",
    base_url="http://localhost:1188/v1"
)

response = client.chat.completions.create(
    model="ug-gpt4o-xxxx",  # Your virtual model ID
    messages=[{"role": "user", "content": "Hello!"}]
)
```

## Architecture

```
Your App (VS Code, Cursor, Python, etc.)
    ↓  OpenAI API format
Unified Gateway (localhost:1188)
    ↓  Routes based on virtual model
Provider A / Provider B / Provider C
```

The gateway:
1. Receives OpenAI-format requests
2. Looks up the virtual model
3. Selects a provider (single / round-robin / fallback)
4. Rewrites the model name and forwards the request
5. Streams the response back transparently
