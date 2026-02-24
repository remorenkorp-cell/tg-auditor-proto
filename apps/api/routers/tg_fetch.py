import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from redis.exceptions import RedisError
from telethon.errors import (
    ChannelInvalidError,
    ChannelPrivateError,
    ChatAdminRequiredError,
    FloodWaitError,
    UsernameInvalidError,
    UsernameNotOccupiedError,
)
from telethon.tl.types import ReactionCustomEmoji, ReactionEmoji

from apps.api.config import settings
from core.anonymize import scrub_posts
from core.metrics import analyze_posts
from core.telegram.client import build_client
from core.telegram.session_manager import SessionManager
from core.telegram.utils import normalize_channel_input

router = APIRouter()
logger = logging.getLogger("tg_fetch")


class FetchPostsRequest(BaseModel):
    session_id: str = Field(min_length=8)
    channel: str = Field(min_length=1)
    limit: int = Field(ge=1, le=200)
    sanitize: bool = False


class ChannelInfo(BaseModel):
    input: str
    resolved: str
    title: Optional[str]


class PostItem(BaseModel):
    id: int
    dt: Optional[str]
    text: str
    views: Optional[int]
    replies: Optional[int]
    forwards: Optional[int]
    reactions: Optional[Dict[str, int]]
    has_media: bool


class FetchPostsResponse(BaseModel):
    channel: ChannelInfo
    posts: List[PostItem]
    meta: Dict[str, Any]
    sanitize_stats: Optional[Dict[str, int]] = None
    scrub_stats: Dict[str, int]
    metrics: Dict[str, Any]


try:
    _session_manager = SessionManager(
        redis_url=settings.redis_url,
        fernet_key=settings.session_enc_key,
        ttl_seconds=settings.session_ttl_seconds,
    )
except ValueError:
    _session_manager = None


def _get_session_manager() -> SessionManager:
    if _session_manager is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Session manager not configured")
    return _session_manager


def _extract_reactions(message: Any) -> Optional[Dict[str, int]]:
    reactions = getattr(message, "reactions", None)
    if not reactions or not getattr(reactions, "results", None):
        return None
    result: Dict[str, int] = {}
    for item in reactions.results:
        reaction = item.reaction
        key: Optional[str] = None
        if isinstance(reaction, ReactionEmoji):
            key = reaction.emoticon
        elif isinstance(reaction, ReactionCustomEmoji):
            key = f"custom:{reaction.document_id}"
        else:
            key = str(reaction)
        if key:
            result[key] = int(getattr(item, "count", 0))
    return result or None


async def fetch_posts_internal(
    session_id: str,
    channel: str,
    limit: int,
    sanitize: bool,
) -> tuple[ChannelInfo, List[PostItem], Optional[Dict[str, int]], str, Dict[str, int], Dict[str, Any]]:
    session_manager = _get_session_manager()
    try:
        session_str = await session_manager.get(session_id)
    except RedisError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Redis unavailable") from exc

    if not session_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_EXPIRED_OR_INVALID"},
        )

    normalized = normalize_channel_input(channel)
    if not normalized:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")

    client = build_client(session_str)
    posts: List[PostItem] = []
    title: Optional[str] = None
    resolved: str = normalized
    total_stats: Optional[Dict[str, int]] = None

    try:
        await client.connect()
        entity = await client.get_entity(normalized)
        title = getattr(entity, "title", None)
        resolved = getattr(entity, "username", None) or title or str(getattr(entity, "id", normalized))

        async for message in client.iter_messages(entity, limit=limit):
            text = message.message or ""
            posts.append(
                PostItem(
                    id=int(message.id),
                    dt=message.date.isoformat() if message.date else None,
                    text=text,
                    views=getattr(message, "views", None),
                    replies=getattr(getattr(message, "replies", None), "replies", None),
                    forwards=getattr(message, "forwards", None),
                    reactions=_extract_reactions(message),
                    has_media=bool(getattr(message, "media", None)),
                )
            )
    except FloodWaitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"message": "Flood wait", "wait_seconds": int(exc.seconds)},
        ) from exc
    except (UsernameInvalidError, UsernameNotOccupiedError, ChannelInvalidError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found") from exc
    except (ChannelPrivateError, ChatAdminRequiredError) as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Channel access denied") from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Telegram request failed") from exc
    finally:
        await client.disconnect()

    # Прогоняем через минимальную анонимизацию и считаем статистику замен.
    cleaned_posts, scrub_stats = scrub_posts([post.model_dump() for post in posts])
    posts = [PostItem(**post) for post in cleaned_posts]
    metrics = analyze_posts(cleaned_posts)

    if sanitize:
        total_stats = scrub_stats

    channel_info = ChannelInfo(input=channel, resolved=str(resolved), title=title)
    return channel_info, posts, total_stats, normalized, scrub_stats, metrics


@router.post("/tg/fetch_posts", response_model=FetchPostsResponse, response_model_exclude_none=True)
async def tg_fetch_posts(request: FetchPostsRequest) -> FetchPostsResponse:
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    channel_info, posts, total_stats, normalized, scrub_stats, metrics = await fetch_posts_internal(
        session_id=request.session_id,
        channel=request.channel,
        limit=request.limit,
        sanitize=request.sanitize,
    )

    latency = time.perf_counter() - start
    fetched = len(posts)
    logger.info(
        "tg.fetch_posts request_id=%s channel=%s fetched=%s latency=%.4fs",
        request_id,
        normalized,
        fetched,
        latency,
    )
    if request.sanitize and total_stats is not None:
        logger.info(
            "tg.fetch_posts.sanitize request_id=%s stats=%s",
            request_id,
            total_stats,
        )

    return FetchPostsResponse(
        channel=channel_info,
        posts=posts,
        meta={"fetched": fetched},
        sanitize_stats=total_stats,
        scrub_stats=scrub_stats,
        metrics=metrics,
    )
