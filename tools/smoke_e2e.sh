#!/usr/bin/env bash
set -euo pipefail

RU_BASE_URL="${RU_BASE_URL:-http://localhost:8000}"
RELAY_BASE_URL="${RELAY_BASE_URL:-http://localhost:9000}"
SESSION_ID="${SESSION_ID:-}"
CHANNEL="telegram"
LIMIT=3

print_error() {
  echo "ERROR: $1" >&2
}

pretty_print() {
  if command -v jq >/dev/null 2>&1; then
    jq '.'
  else
    cat
  fi
}

require_field() {
  local body="$1"
  local field="$2"

  if command -v jq >/dev/null 2>&1; then
    echo "$body" | jq -e "has(\"$field\")" >/dev/null 2>&1
  else
    echo "$body" | grep -q "\"$field\""
  fi
}

# Проверяем, что сервисы живы
if ! curl -sf "$RU_BASE_URL/health" >/dev/null; then
  print_error "RU API не отвечает на /health ($RU_BASE_URL)"
  exit 1
fi

if ! curl -sf "$RELAY_BASE_URL/health" >/dev/null; then
  print_error "Relay не отвечает на /health ($RELAY_BASE_URL)"
  exit 1
fi

# Проверяем SESSION_ID
if [ -z "$SESSION_ID" ]; then
  print_error "SESSION_ID не задан. Сначала сделай QR login и экспортируй SESSION_ID."
  exit 1
fi

# Вызов /tg/fetch_posts
FETCH_BODY=$(cat <<JSON
{"session_id":"$SESSION_ID","channel":"$CHANNEL","limit":$LIMIT,"sanitize":true}
JSON
)

FETCH_RESP=$(curl -s -w "\n%{http_code}" -H "Content-Type: application/json" \
  -d "$FETCH_BODY" "$RU_BASE_URL/tg/fetch_posts")
FETCH_CODE=$(echo "$FETCH_RESP" | tail -n1)
FETCH_JSON=$(echo "$FETCH_RESP" | sed '$d')

if [ "$FETCH_CODE" != "200" ]; then
  print_error "/tg/fetch_posts HTTP $FETCH_CODE"
  echo "$FETCH_JSON" | pretty_print
  exit 1
fi

if ! require_field "$FETCH_JSON" "posts"; then
  print_error "Ответ /tg/fetch_posts не содержит поле posts"
  echo "$FETCH_JSON" | pretty_print
  exit 1
fi

echo "fetch_posts OK"

# Вызов /analyze/channel
ANALYZE_BODY=$(cat <<JSON
{"session_id":"$SESSION_ID","channel":"$CHANNEL","limit":$LIMIT}
JSON
)

ANALYZE_RESP=$(curl -s -w "\n%{http_code}" -H "Content-Type: application/json" \
  -d "$ANALYZE_BODY" "$RU_BASE_URL/analyze/channel")
ANALYZE_CODE=$(echo "$ANALYZE_RESP" | tail -n1)
ANALYZE_JSON=$(echo "$ANALYZE_RESP" | sed '$d')

if [ "$ANALYZE_CODE" != "200" ]; then
  print_error "/analyze/channel HTTP $ANALYZE_CODE"
  echo "$ANALYZE_JSON" | pretty_print
  exit 1
fi

if ! require_field "$ANALYZE_JSON" "llm_analysis"; then
  print_error "Ответ /analyze/channel не содержит поле llm_analysis"
  echo "$ANALYZE_JSON" | pretty_print
  exit 1
fi

echo "analyze/channel OK"

echo "SMOKE OK"
