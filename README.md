# tg_auditor_proto

MVP сервиса для базового аудита Telegram‑каналов. RU API получает посты, чистит ПДн, считает детерминированные метрики и при необходимости отправляет sanitized данные в LLM через Relay. Интерфейс — простая веб‑страница без фреймворков.

## Возможности

- QR-логин в Telegram (включая 2FA пароль)
- Fetch последних N постов публичного канала
- Анонимизация (email/телефон/@/url/числовые последовательности)
- Детерминированные метрики + deal_score 0..100
- LLM-анализ через Relay → OpenAI → JSON
- Web UI с красивым выводом + кнопка “Показать сырой JSON”

## Архитектура

- RU API (FastAPI): `tg_auth`, `tg_fetch_posts`, `analyze/channel`
- Relay (FastAPI): `/v1/analyze`, формирование промпта, вызов OpenAI Responses API, валидация JSON
- Redis: хранение временной сессии (TTL), без хранения аудитов
- Web UI: статика в `apps/api/web`

Поток данных (упрощённо):

```
Browser -> RU API -> Telegram / Redis -> Relay -> OpenAI
```

## Запуск локально

```bash
docker compose -f deploy/docker/docker-compose.local.yml up --build
```

Открыть UI: http://localhost:8000

## Настройка .env

Обязательные переменные:

- `TG_API_ID`, `TG_API_HASH`
- `SESSION_ENC_KEY`
- `RELAY_AUTH_TOKEN`
- `OPENAI_API_KEY` (только для relay)

Примечание: `.env` не коммитить, использовать `.env.example`.

## Демо-сценарий

1. Получить QR → сканировать → если 2FA, ввести пароль → статус “Авторизован”.
2. Ввести канал → “Analyze” → увидеть score / summary / recommendations.

## Безопасность и ПДн

- не храним посты и аудиты
- TTL для сессии
- scrub перед LLM
- пароль 2FA не логируется и не сохраняется

## Тестирование

```bash
python tools/env_check.py
python tools/smoke_test.py
./tools/smoke_e2e.sh
```

## Известные ограничения

- только публичные каналы
- метрики детерминированные, не Telegram Analytics
- для 2FA нужен пароль Telegram, если он включён
