RU API service built on FastAPI.
Hosts the main HTTP interface and Telegram auth endpoints.

## Telegram Credentials

Get `TG_API_ID` and `TG_API_HASH` in the Telegram developer panel.
Generate `SESSION_ENC_KEY` (Fernet) with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Run

```bash
poetry install
uvicorn apps.api.main:app --reload --port 8000
```

## Examples

Send code:

```bash
curl -X POST http://localhost:8000/tg/send_code \
  -H 'Content-Type: application/json' \
  -d '{"phone": "+15551234567"}'
```

Login (no 2FA):

```bash
curl -X POST http://localhost:8000/tg/login \
  -H 'Content-Type: application/json' \
  -d '{"flow_id": "FLOW_ID", "code": "12345"}'
```

Login (with 2FA password):

```bash
curl -X POST http://localhost:8000/tg/login \
  -H 'Content-Type: application/json' \
  -d '{"flow_id": "FLOW_ID", "code": "12345", "password": "your_password"}'
```

Logout:

```bash
curl -X POST http://localhost:8000/tg/logout \
  -H 'Content-Type: application/json' \
  -d '{"session_id": "SESSION_ID"}'
```

Fetch posts:

```bash
curl -X POST http://localhost:8000/tg/fetch_posts \
  -H 'Content-Type: application/json' \
  -d '{"session_id": "SESSION_ID", "channel": "t.me/username", "limit": 50}'
```

Fetch posts with sanitize:

```bash
curl -X POST http://localhost:8000/tg/fetch_posts \
  -H 'Content-Type: application/json' \
  -d '{"session_id": "SESSION_ID", "channel": "t.me/username", "limit": 50, "sanitize": true}'
```

Analyze metrics:

```bash
curl -X POST http://localhost:8000/analyze/metrics \
  -H 'Content-Type: application/json' \
  -d '{\"channel\": {\"input\": \"t.me/username\", \"resolved\": \"username\", \"title\": null}, \"posts\": []}'
```

Analyze channel (end-to-end):

```bash
curl -X POST http://localhost:8000/analyze/channel \
  -H 'Content-Type: application/json' \
  -d '{"session_id": "SESSION_ID", "channel": "t.me/username", "limit": 50}'
```

Notes: RU does not store content. Only sanitized text is sent to Relay for LLM analysis.
