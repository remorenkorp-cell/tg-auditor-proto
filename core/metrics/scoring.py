from __future__ import annotations

import re
from datetime import datetime
from statistics import median
from typing import Any, Dict, Iterable, List, Mapping, Optional

CTA_RE = re.compile(r"(подпис|пиши|переход|ссылка|куп|закаж|акция|скидк|промокод|регистр|запис)", re.IGNORECASE)
AD_RE = re.compile(r"(реклама|партнер|промокод|по\s+ссылке|забирай|скидка)", re.IGNORECASE)
LINK_RE = re.compile(r"(URL_\d+|TGLINK_\d+|https?://|t\.me/)", re.IGNORECASE)


def _get_value(post: Any, key: str, default: Any = None) -> Any:
    if isinstance(post, Mapping):
        return post.get(key, default)
    return getattr(post, key, default)


def _parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _safe_median(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return float(median(values))


def compute_metrics(posts: Iterable[Any]) -> Dict[str, Any]:
    posts_list = list(posts)
    posts_count = len(posts_list)

    dates: List[datetime] = []
    text_lengths: List[float] = []
    views_values: List[float] = []
    reactions_rates: List[float] = []
    forwards_rates: List[float] = []
    replies_rates: List[float] = []

    cta_hits = 0
    ad_hits = 0
    media_hits = 0

    for post in posts_list:
        text = _get_value(post, "text", "") or ""
        text_lengths.append(float(len(text)))

        if CTA_RE.search(text):
            cta_hits += 1

        if AD_RE.search(text) and LINK_RE.search(text):
            ad_hits += 1

        has_media = bool(_get_value(post, "has_media", False))
        if has_media:
            media_hits += 1

        dt_value = _parse_dt(_get_value(post, "dt", None))
        if dt_value:
            dates.append(dt_value)

        views = _get_value(post, "views", None)
        if isinstance(views, (int, float)):
            views_values.append(float(views))

        reactions = _get_value(post, "reactions", None)
        reactions_sum: Optional[float] = None
        if isinstance(reactions, Mapping):
            reactions_sum = float(sum(int(v) for v in reactions.values()))

        forwards = _get_value(post, "forwards", None)
        replies = _get_value(post, "replies", None)

        if isinstance(views, (int, float)) and views > 0:
            if reactions_sum is not None:
                reactions_rates.append(reactions_sum / float(views))
            if isinstance(forwards, (int, float)):
                forwards_rates.append(float(forwards) / float(views))
            if isinstance(replies, (int, float)):
                replies_rates.append(float(replies) / float(views))

    if dates:
        min_dt = min(dates)
        max_dt = max(dates)
        period_days = (max_dt - min_dt).total_seconds() / 86400.0
    else:
        period_days = None

    posts_per_day = None
    if period_days is not None and period_days > 0:
        posts_per_day = posts_count / period_days

    median_text_len = float(median(text_lengths)) if text_lengths else 0.0
    cta_rate = (cta_hits / posts_count) if posts_count else 0.0
    ad_like_rate = (ad_hits / posts_count) if posts_count else 0.0
    views_median = _safe_median(views_values)
    reactions_rate_median = _safe_median(reactions_rates)
    forwards_rate_median = _safe_median(forwards_rates)
    replies_rate_median = _safe_median(replies_rates)
    media_rate = (media_hits / posts_count) if posts_count else 0.0

    return {
        "posts_count": posts_count,
        "period_days": period_days,
        "posts_per_day": posts_per_day,
        "median_text_len": median_text_len,
        "cta_rate": cta_rate,
        "ad_like_rate": ad_like_rate,
        "views_median": views_median,
        "reactions_rate_median": reactions_rate_median,
        "forwards_rate_median": forwards_rate_median,
        "replies_rate_median": replies_rate_median,
        "media_rate": media_rate,
    }


def compute_score(metrics: Mapping[str, Any]) -> Dict[str, Any]:
    views_median = metrics.get("views_median")
    if views_median is None:
        return {
            "deal_score": 50,
            "verdict": "unknown",
            "reasons": ["Нет данных по просмотрам"],
        }

    score = 50
    reasons: List[str] = []

    reactions_rate_median = metrics.get("reactions_rate_median")
    forwards_rate_median = metrics.get("forwards_rate_median")
    replies_rate_median = metrics.get("replies_rate_median")
    posts_per_day = metrics.get("posts_per_day")
    ad_like_rate = metrics.get("ad_like_rate", 0.0)

    if isinstance(reactions_rate_median, (int, float)):
        if reactions_rate_median >= 0.01:
            score += 10
            reasons.append("Высокая реакция аудитории")
        if reactions_rate_median < 0.003:
            score -= 10
            reasons.append("Низкая реакция аудитории")

    if isinstance(forwards_rate_median, (int, float)) and forwards_rate_median >= 0.001:
        score += 10
        reasons.append("Высокая доля репостов")

    if isinstance(replies_rate_median, (int, float)) and replies_rate_median >= 0.0005:
        score += 5
        reasons.append("Есть ответы в комментариях")

    if isinstance(posts_per_day, (int, float)) and posts_per_day >= 0.3:
        score += 5
        reasons.append("Стабильная частота постинга")

    if isinstance(ad_like_rate, (int, float)) and ad_like_rate >= 0.5:
        score -= 15
        reasons.append("Много рекламных постов")

    score = max(0, min(100, int(round(score))))
    verdict = "ok" if score >= 65 else "risky"

    return {
        "deal_score": score,
        "verdict": verdict,
        "reasons": reasons,
    }


def analyze_posts(posts):
    """
    Высокоуровневая обёртка:
    1. Считает метрики
    2. Считает итоговый score
    3. Возвращает объединённый результат
    """
    metrics = compute_metrics(posts)
    score = compute_score(metrics)

    return {
        "metrics": metrics,
        "score": score,
    }
