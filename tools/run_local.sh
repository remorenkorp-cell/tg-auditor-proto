#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="deploy/docker/docker-compose.local.yml"

usage() {
  echo "Usage: $0 {up|down|restart|logs}"
  exit 1
}

up() {
  docker compose -f "$COMPOSE_FILE" up --build -d
  docker compose -f "$COMPOSE_FILE" wait
  python tools/env_check.py
  python tools/smoke_test.py
}

down() {
  docker compose -f "$COMPOSE_FILE" down
}

logs() {
  docker compose -f "$COMPOSE_FILE" logs -f ru_api relay
}

case "${1:-}" in
  up)
    up
    ;;
  down)
    down
    ;;
  restart)
    down
    up
    ;;
  logs)
    logs
    ;;
  *)
    usage
    ;;
 esac
