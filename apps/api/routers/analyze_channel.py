import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from apps.api.config import settings
from apps.api.routers.tg_fetch import fetch_posts_internal
from core.llm.relay_client import RelayClient

router = APIRouter()
logger = logging.getLogger("analyze_channel")


class AnalyzeChannelRequest(BaseModel):
    session_id: str = Field(min_length=8)
    channel: str = Field(min_length=1)
    limit: int = Field(ge=1, le=200)


class ChannelInfo(BaseModel):
    input: str
    resolved: Optional[str] = None
    title: Optional[str] = None


class AnalyzeChannelResponse(BaseModel):
    channel: ChannelInfo
    metrics: Dict[str, Any]
    scrub_stats: Dict[str, int]
    llm_analysis: Dict[str, Any]
    meta: Dict[str, Any]


try:
    _relay_client = RelayClient(
        base_url=settings.relay_base_url,
        auth_token=settings.relay_auth_token,
        timeout=60,
    )
except ValueError:
    _relay_client = None


def _get_relay_client() -> RelayClient:
    if _relay_client is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Relay client not configured")
    return _relay_client


@router.post("/analyze/channel", response_model=AnalyzeChannelResponse)
async def analyze_channel(request: AnalyzeChannelRequest) -> AnalyzeChannelResponse:
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    channel_info, posts, _sanitize_stats, normalized, scrub_stats, metrics = await fetch_posts_internal(
        session_id=request.session_id,
        channel=request.channel,
        limit=request.limit,
        sanitize=True,
    )

    # Собираем payload только из очищенного текста.
    payload_posts: List[Dict[str, Any]] = [
        {"id": post.id, "dt": post.dt, "text": post.text} for post in posts
    ]

    payload: Dict[str, Any] = {
        "channel": channel_info.model_dump(),
        "metrics": metrics,
        "posts": payload_posts,
    }

    relay_client = _get_relay_client()
    relay_response = await relay_client.analyze(
        request_id=request_id,
        schema_version="channel_v1",
        payload=payload,
    )

    if not isinstance(relay_response, dict) or "result" not in relay_response:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Relay response invalid")

    llm_analysis = relay_response.get("result")
    if not isinstance(llm_analysis, dict):
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Invalid LLM response")

    latency = time.perf_counter() - start
    logger.info(
        "analyze.channel request_id=%s channel=%s limit=%s latency=%.4fs",
        request_id,
        normalized,
        request.limit,
        latency,
    )

    return AnalyzeChannelResponse(
        channel=ChannelInfo(**channel_info.model_dump()),
        metrics=metrics,
        scrub_stats=scrub_stats,
        llm_analysis=llm_analysis,
        meta={"request_id": request_id},
    )
