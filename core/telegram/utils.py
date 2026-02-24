from __future__ import annotations


def normalize_channel_input(value: str) -> str:
    s = value.strip()
    if not s:
        return ""

    if s.startswith("@"):
        s = s[1:]

    if s.startswith("http://"):
        s = s[len("http://"):]
    elif s.startswith("https://"):
        s = s[len("https://"):]

    if s.startswith("t.me/"):
        s = s[len("t.me/"):]

    if s.startswith("s/"):
        s = s[len("s/"):]

    if s.startswith("@"):
        s = s[1:]

    for sep in ("?", "/"):
        if sep in s:
            s = s.split(sep, 1)[0]

    return s.strip()
