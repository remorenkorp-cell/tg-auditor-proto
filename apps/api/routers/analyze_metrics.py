import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from core.metrics.scoring import compute_metrics, compute_score

router = APIRouter()
logger = logging.getLogger("analyze_metrics")


class ChannelInfo(BaseModel):
    input: str
    resolved: Optional[str] = None
    title: Optional[str] = None


class PostItem(BaseModel):
    id: int
    dt: Optional[str] = None
    text: str
    views: Optional[int] = None
    replies: Optional[int] = None
    forwards: Optional[int] = None
    reactions: Optional[Dict[str, int]] = None
    has_media: bool


class AnalyzeMetricsRequest(BaseModel):
    channel: ChannelInfo
    posts: List[PostItem] = Field(default_factory=list)


class MetricsPayload(BaseModel):
    posts_count: int
    period_days: Optional[float]
    posts_per_day: Optional[float]
    median_text_len: float
    cta_rate: float
    ad_like_rate: float
    views_median: Optional[float]
    reactions_rate_median: Optional[float]
    forwards_rate_median: Optional[float]
    replies_rate_median: Optional[float]
    media_rate: float


class ScorePayload(BaseModel):
    deal_score: int
    verdict: str
    reasons: List[str]


class AnalyzeMetricsResponse(BaseModel):
    metrics: MetricsPayload
    score: ScorePayload


@router.post("/analyze/metrics", response_model=AnalyzeMetricsResponse)
async def analyze_metrics(request: AnalyzeMetricsRequest) -> AnalyzeMetricsResponse:
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    metrics = compute_metrics([post.model_dump() for post in request.posts])
    score = compute_score(metrics)

    latency = time.perf_counter() - start
    logger.info(
        "analyze.metrics request_id=%s posts_count=%s latency=%.4fs",
        request_id,
        metrics.get("posts_count"),
        latency,
    )

    return AnalyzeMetricsResponse(metrics=MetricsPayload(**metrics), score=ScorePayload(**score))
