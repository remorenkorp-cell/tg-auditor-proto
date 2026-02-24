from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Dict, Tuple

TGLINK_RE = re.compile(r"\b(?:https?://)?t\.me/(?:s/)?[A-Za-z0-9_]+(?:/[^\s]*)?", re.IGNORECASE)
URL_RE = re.compile(r"\bhttps?://[^\s]+", re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
USER_RE = re.compile(r"(?<!\w)@([A-Za-z0-9_]{3,32})")
CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){15,18}\d(?!\d)")
IDNUM_RE = re.compile(r"(?<!\d)(?:\d{10}|\d{12}|\d{13}|\d{15})(?!\d)")
PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")


@dataclass
class ScrubStats:
    phones: int = 0
    emails: int = 0
    users: int = 0
    urls: int = 0
    tglinks: int = 0
    cards: int = 0
    idnums: int = 0

    def as_dict(self) -> Dict[str, int]:
        return asdict(self)


def scrub_text(text: str) -> Tuple[str, Dict[str, int]]:
    if not text:
        stats = ScrubStats()
        return text, stats.as_dict()

    stats = ScrubStats()

    def repl_tglink(match: re.Match[str]) -> str:
        stats.tglinks += 1
        return f"TGLINK_{stats.tglinks}"

    def repl_url(match: re.Match[str]) -> str:
        stats.urls += 1
        return f"URL_{stats.urls}"

    def repl_email(match: re.Match[str]) -> str:
        stats.emails += 1
        return f"EMAIL_{stats.emails}"

    def repl_user(match: re.Match[str]) -> str:
        stats.users += 1
        return f"USER_{stats.users}"

    def repl_card(match: re.Match[str]) -> str:
        value = match.group(0)
        if " " not in value and "-" not in value:
            return value
        digits = re.sub(r"\D", "", value)
        if len(digits) < 16 or len(digits) > 19:
            return value
        stats.cards += 1
        return f"CARD_{stats.cards}"

    def repl_idnum(match: re.Match[str]) -> str:
        stats.idnums += 1
        return f"IDNUM_{stats.idnums}"

    def repl_phone(match: re.Match[str]) -> str:
        value = match.group(0)
        digits = re.sub(r"\D", "", value)
        if len(digits) < 10 or len(digits) > 15:
            return value
        if len(digits) in (12, 13, 15):
            return value
        if len(digits) == 11 and digits[0] in ("7", "8"):
            stats.phones += 1
            return f"PHONE_{stats.phones}"
        if len(digits) == 10 and digits[0] == "9":
            stats.phones += 1
            return f"PHONE_{stats.phones}"
        if any(ch in value for ch in ("(", ")", "-", " ")):
            stats.phones += 1
            return f"PHONE_{stats.phones}"
        if value.startswith("+"):
            stats.phones += 1
            return f"PHONE_{stats.phones}"
        return value

    cleaned = text
    cleaned = TGLINK_RE.sub(repl_tglink, cleaned)
    cleaned = URL_RE.sub(repl_url, cleaned)
    cleaned = EMAIL_RE.sub(repl_email, cleaned)
    cleaned = USER_RE.sub(repl_user, cleaned)
    cleaned = CARD_RE.sub(repl_card, cleaned)
    cleaned = IDNUM_RE.sub(repl_idnum, cleaned)
    cleaned = PHONE_RE.sub(repl_phone, cleaned)

    return cleaned, stats.as_dict()
