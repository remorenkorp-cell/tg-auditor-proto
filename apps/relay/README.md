Frankfurt Relay service for OpenAI calls.
Accepts anonymized payloads and returns strict JSON results.

## Run

```bash
poetry install
uvicorn apps.relay.main:app --reload --port 9000
```

## Environment

- OPENAI_API_KEY
- OPENAI_BASE_URL (optional)
- OPENAI_MODEL (default: gpt-4.1-mini)
- RELAY_AUTH_TOKEN
