#!/usr/bin/env python3
import os
import sys
from typing import List, Tuple


def check_vars(title: str, names: List[str]) -> Tuple[bool, List[Tuple[str, str]]]:
    rows = []
    ok = True
    for name in names:
        present = bool(os.environ.get(name))
        status = "OK" if present else "MISSING"
        if not present:
            ok = False
        rows.append((name, status))
    return ok, rows


def print_table(title: str, rows: List[Tuple[str, str]]) -> None:
    print(title)
    width = max(len(name) for name, _ in rows) if rows else 10
    for name, status in rows:
        print(f"  {name.ljust(width)}  {status}")


def main() -> int:
    ru_vars = [
        "TG_API_ID",
        "TG_API_HASH",
        "SESSION_ENC_KEY",
        "REDIS_URL",
        "RELAY_BASE_URL",
        "RELAY_AUTH_TOKEN",
    ]
    relay_vars = [
        "OPENAI_API_KEY",
        "RELAY_AUTH_TOKEN",
    ]

    ru_ok, ru_rows = check_vars("RU env:", ru_vars)
    relay_ok, relay_rows = check_vars("Relay env:", relay_vars)

    print_table("RU env:", ru_rows)
    print_table("Relay env:", relay_rows)

    return 0 if (ru_ok and relay_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
