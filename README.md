# tg_auditor_proto

Prototype layout for RU API and Relay services.

## Local Run

```bash
poetry install
uvicorn apps.api.main:app --reload --port 8000
uvicorn apps.relay.main:app --reload --port 9000
cd deploy/docker && docker-compose up -d
```

## Web UI

Open the local UI at http://localhost:8000/

Required env for login + analyze:
- REDIS_URL
- SESSION_TTL_SECONDS
- SESSION_ENC_KEY
- TG_API_ID
- TG_API_HASH
- RELAY_BASE_URL
- RELAY_AUTH_TOKEN

## Локальная проверка

Самый простой способ:

```bash
./tools/run_local.sh up
./tools/run_local.sh down
```

Перед запуском заполните .env (секреты) вручную.

В один шаг:

```bash
docker compose -f deploy/docker/docker-compose.local.yml up --build
python tools/env_check.py
python tools/smoke_test.py
```

Запуск сервисов:

```bash
uvicorn apps.api.main:app --reload --port 8000
uvicorn apps.relay.main:app --reload --port 9000
```
