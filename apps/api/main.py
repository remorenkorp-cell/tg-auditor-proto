from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from apps.api.routers import analyze_channel, analyze_metrics, health, tg_auth, tg_fetch

app = FastAPI(title="tg_auditor_proto API", debug=True)

app.include_router(health.router)
app.include_router(tg_auth.router)
app.include_router(tg_fetch.router)
app.include_router(analyze_metrics.router)
app.include_router(analyze_channel.router)

# Статика UI (ловит все не совпавшие маршруты)
app.mount("/", StaticFiles(directory="apps/api/web", html=True), name="web")
