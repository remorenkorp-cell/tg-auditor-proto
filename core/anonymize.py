from __future__ import annotations

import re
from typing import Dict, List, Tuple

# Простые регулярки для маскировки ПДН/идентификаторов.
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?7|8|9)[\d\s()\-]{7,}\d(?!\w)")
USERNAME_RE = re.compile(r"(?<!\w)@[A-Za-z0-9_]{3,32}")
URL_RE = re.compile(r"(?:https?://|t\.me/)[^\s]+", re.IGNORECASE)
NUMSEQ_RE = re.compile(r"\b\d{8,}\b")


def scrub(text: str) -> Tuple[str, Dict[str, int]]:
    """
    Возвращает (clean_text, stats)
    stats содержит количество замен:
    {
        "emails": int,
        "phones": int,
        "usernames": int,
        "urls": int,
        "numseq": int
    }
    """

    stats = {
        "emails": 0,
        "phones": 0,
        "usernames": 0,
        "urls": 0,
        "numseq": 0,
    }

    if not text:
        return text, stats

    def repl_email(_: re.Match[str]) -> str:
        stats["emails"] += 1
        return "<EMAIL>"

    def repl_phone(_: re.Match[str]) -> str:
        stats["phones"] += 1
        return "<PHONE>"

    def repl_username(_: re.Match[str]) -> str:
        stats["usernames"] += 1
        return "<USERNAME>"

    def repl_url(_: re.Match[str]) -> str:
        stats["urls"] += 1
        return "<URL>"

    def repl_numseq(_: re.Match[str]) -> str:
        stats["numseq"] += 1
        return "<NUMSEQ>"

    # Важно: сначала ссылки, затем email/username, затем телефоны и длинные числовые последовательности.
    cleaned = URL_RE.sub(repl_url, text)
    cleaned = EMAIL_RE.sub(repl_email, cleaned)
    cleaned = USERNAME_RE.sub(repl_username, cleaned)
    cleaned = PHONE_RE.sub(repl_phone, cleaned)
    cleaned = NUMSEQ_RE.sub(repl_numseq, cleaned)

    return cleaned, stats


def scrub_posts(posts: List[Dict]) -> Tuple[List[Dict], Dict[str, int]]:
    """
    Принимает список постов из /tg/fetch_posts.
    Возвращает:
    - новый список постов (text заменён на clean_text)
    - агрегированный stats по всем постам
    """

    total = {
        "emails": 0,
        "phones": 0,
        "usernames": 0,
        "urls": 0,
        "numseq": 0,
    }

    cleaned_posts: List[Dict] = []
    for post in posts:
        post_copy = dict(post)
        text = post_copy.get("text", "") or ""
        clean_text, stats = scrub(text)
        post_copy["text"] = clean_text
        for key, value in stats.items():
            total[key] += int(value)
        cleaned_posts.append(post_copy)

    return cleaned_posts, total
