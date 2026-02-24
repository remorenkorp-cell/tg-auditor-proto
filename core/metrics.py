from __future__ import annotations

from datetime import datetime
from statistics import median
from typing import Dict, List, Optional

CTA_WORDS = ["подписывайтесь", "жми", "ссылка", "купить", "заказать", "перейти", "регистрация"]
AD_WORDS = ["реклама", "#ad", "партнёр", "скидка", "промокод"]


def _parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def analyze_posts(posts: List[Dict]) -> Dict:
    """
    Принимает список уже очищенных (scrubbed) постов.
    Возвращает словарь с метриками:
    {
        "posts_count": int,
        "posts_per_day": float,
        "median_length": int,
        "cta_ratio": float,
        "ad_ratio": float,
        "deal_score": int
    }
    """

    posts_count = len(posts)
    lengths: List[int] = []
    dates: List[datetime] = []
    cta_hits = 0
    ad_hits = 0

    for post in posts:
        text = (post.get("text") or "").lower()
        lengths.append(len(text))

        if any(word in text for word in CTA_WORDS):
            cta_hits += 1

        if any(word in text for word in AD_WORDS):
            ad_hits += 1

        dt_value = _parse_dt(post.get("dt"))
        if dt_value:
            dates.append(dt_value)

    if dates:
        min_dt = min(dates)
        max_dt = max(dates)
        days = (max_dt - min_dt).total_seconds() / 86400.0
    else:
        days = 1.0

    if days < 1:
        days = 1.0

    posts_per_day = (posts_count / days) if posts_count else 0.0
    median_length = int(median(lengths)) if lengths else 0
    cta_ratio = (cta_hits / posts_count) if posts_count else 0.0
    ad_ratio = (ad_hits / posts_count) if posts_count else 0.0

    score = 50
    if posts_per_day >= 1:
        score += 20
    if median_length > 300:
        score += 10
    if cta_ratio > 0.2:
        score += 10
    if ad_ratio > 0.4:
        score -= 20

    score = max(0, min(100, int(score)))

    return {
        "posts_count": posts_count,
        "posts_per_day": posts_per_day,
        "median_length": median_length,
        "cta_ratio": cta_ratio,
        "ad_ratio": ad_ratio,
        "deal_score": score,
    }
