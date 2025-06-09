# AI Content Engine

Generate platform-optimized content from a single topic. One input, content for every platform — Twitter threads, LinkedIn posts, Instagram captions, TikTok scripts, and blog outlines.

![Python](https://img.shields.io/badge/Python-3.9+-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green)

## Features

- **Multi-Platform Generation** — One topic, content for 5+ platforms
- **Template System** — Customizable prompts per platform with tone/format control
- **Batch Generation** — Generate for all platforms with one click
- **Content History** — Track all generated content with search
- **LLM Agnostic** — Works with OpenAI, Anthropic, or any compatible API
- **Visual Dashboard** — Generate and preview content in-browser

## Quick Start

```bash
pip install fastapi uvicorn requests
export OPENAI_API_KEY=your-key-here  # optional, works in demo mode without
python engine.py
```

Open `http://localhost:8802`

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/generate` | Generate content from a template |
| POST | `/api/generate/batch` | Generate for multiple platforms |
| GET | `/api/templates` | List content templates |
| POST | `/api/templates` | Create a custom template |
| GET | `/api/history` | View generation history |

## Generate Content

```bash
curl -X POST http://localhost:8802/api/generate \
  -H "Content-Type: application/json" \
  -d '{"topic": "5 tips for remote work productivity", "template": "twitter_thread"}'
```

## Batch Generate (All Platforms)

```bash
curl -X POST http://localhost:8802/api/generate/batch \
  -H "Content-Type: application/json" \
  -d '{"topic": "AI in 2025", "templates": ["twitter_thread", "linkedin_post", "tiktok_script"]}'
```
