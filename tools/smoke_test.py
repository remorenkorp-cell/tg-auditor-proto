#!/usr/bin/env python3
import asyncio
import getpass
import sys
import time
from typing import Any, Dict, Optional, Tuple

import httpx


def prompt(text: str) -> str:
    return input(text).strip()


def prompt_int(text: str, default: int) -> int:
    value = input(text).strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def print_error(err: Exception, status: Optional[int] = None) -> None:
    status_part = f" status={status}" if status else ""
    print(f"error{status_part}: {err}")


def extract_wait_seconds(payload: Optional[Dict[str, Any]]) -> Optional[int]:
    if not isinstance(payload, dict):
        return None
    detail = payload.get("detail")
    if isinstance(detail, dict):
        for key in ("seconds", "wait_seconds"):
            value = detail.get(key)
            if isinstance(value, (int, float)):
                return int(value)
    for key in ("seconds", "wait_seconds"):
        value = payload.get(key)
        if isinstance(value, (int, float)):
            return int(value)
    return None


async def request_json(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    response = await client.request(method, url, json=payload)
    try:
        data = response.json()
    except ValueError:
        data = None

    if response.status_code >= 400:
        message = "Unknown error"
        if isinstance(data, dict):
            detail = data.get("detail")
            message = detail if isinstance(detail, str) else str(detail)
        raise httpx.HTTPStatusError(message, request=response.request, response=response)

    if not isinstance(data, dict):
        raise ValueError("Invalid JSON response")

    return data


async def request_with_status(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    payload: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Optional[Dict[str, Any]], float]:
    start = time.perf_counter()
    response = await client.request(method, url, json=payload)
    latency_ms = (time.perf_counter() - start) * 1000.0
    try:
        data = response.json()
    except ValueError:
        data = None
    return response.status_code, data, latency_ms


async def single_run(client: httpx.AsyncClient) -> int:
    try:
        await client.get("/health")
    except Exception as err:
        print_error(err)
        return 1

    phone = prompt("Phone: ")
    if not phone:
        print_error(ValueError("phone is required"))
        return 1

    try:
        send_code_resp = await request_json(client, "POST", "/tg/send_code", {"phone": phone})
    except httpx.HTTPStatusError as err:
        print_error(err, status=err.response.status_code)
        return 1
    except Exception as err:
        print_error(err)
        return 1

    flow_id = send_code_resp.get("flow_id")
    if not flow_id:
        print_error(ValueError("missing flow_id"))
        return 1

    code = prompt("Code: ")
    if not code:
        print_error(ValueError("code is required"))
        return 1

    session_id = None
    try:
        login_resp = await request_json(client, "POST", "/tg/login", {"flow_id": flow_id, "code": code})
        session_id = login_resp.get("session_id")
    except httpx.HTTPStatusError as err:
        if err.response is not None:
            try:
                payload = err.response.json()
            except ValueError:
                payload = {}
            if isinstance(payload, dict) and payload.get("detail", {}).get("code") == "PASSWORD_REQUIRED":
                password = getpass.getpass("2FA password: ")
                try:
                    login_resp = await request_json(
                        client,
                        "POST",
                        "/tg/login",
                        {"flow_id": flow_id, "code": code, "password": password},
                    )
                    session_id = login_resp.get("session_id")
                except httpx.HTTPStatusError as err2:
                    print_error(err2, status=err2.response.status_code)
                    return 1
                except Exception as err2:
                    print_error(err2)
                    return 1
            else:
                print_error(err, status=err.response.status_code)
                return 1
        else:
            print_error(err)
            return 1
    except Exception as err:
        print_error(err)
        return 1

    if not session_id:
        print_error(ValueError("missing session_id"))
        return 1

    channel = prompt("Channel: ")
    if not channel:
        print_error(ValueError("channel is required"))
        return 1

    limit = prompt_int("Limit [50]: ", 50)

    try:
        fetch_resp = await request_json(
            client,
            "POST",
            "/tg/fetch_posts",
            {"session_id": session_id, "channel": channel, "limit": limit, "sanitize": True},
        )
    except httpx.HTTPStatusError as err:
        print_error(err, status=err.response.status_code)
        return 1
    except Exception as err:
        print_error(err)
        return 1

    posts = fetch_resp.get("posts", []) if isinstance(fetch_resp, dict) else []
    sanitize_stats = fetch_resp.get("sanitize_stats", {}) if isinstance(fetch_resp, dict) else {}
    print(f"fetched={len(posts)} stats={sanitize_stats}")

    try:
        analyze_resp = await request_json(
            client,
            "POST",
            "/analyze/channel",
            {"session_id": session_id, "channel": channel, "limit": limit},
        )
    except httpx.HTTPStatusError as err:
        print_error(err, status=err.response.status_code)
        return 1
    except Exception as err:
        print_error(err)
        return 1

    meta = analyze_resp.get("meta", {}) if isinstance(analyze_resp, dict) else {}
    llm_analysis = analyze_resp.get("llm_analysis", {}) if isinstance(analyze_resp, dict) else {}
    metrics = analyze_resp.get("metrics", {}) if isinstance(analyze_resp, dict) else {}

    request_id = meta.get("request_id")
    deal_score = metrics.get("deal_score")
    risk_flags = llm_analysis.get("risk_flags", []) if isinstance(llm_analysis, dict) else []

    print(f"request_id={request_id}")
    print(f"deal_score={deal_score} risk_flags={len(risk_flags)}")
    print(
        "metrics="
        + ", ".join(
            f"{key}={metrics.get(key)}"
            for key in ("posts_count", "period_days", "posts_per_day", "views_median", "ad_like_rate")
        )
    )

    logout = prompt("Logout? [y/N]: ").lower()
    if logout == "y":
        try:
            await request_json(client, "POST", "/tg/logout", {"session_id": session_id})
        except httpx.HTTPStatusError as err:
            print_error(err, status=err.response.status_code)
            return 1
        except Exception as err:
            print_error(err)
            return 1

    return 0


async def stress_run(client: httpx.AsyncClient) -> int:
    try:
        await client.get("/health")
    except Exception as err:
        print_error(err)
        return 1

    phone = prompt("Phone: ")
    if not phone:
        print_error(ValueError("phone is required"))
        return 1

    try:
        send_code_resp = await request_json(client, "POST", "/tg/send_code", {"phone": phone})
    except httpx.HTTPStatusError as err:
        print_error(err, status=err.response.status_code)
        return 1
    except Exception as err:
        print_error(err)
        return 1

    flow_id = send_code_resp.get("flow_id")
    if not flow_id:
        print_error(ValueError("missing flow_id"))
        return 1

    code = prompt("Code: ")
    if not code:
        print_error(ValueError("code is required"))
        return 1

    session_id = None
    try:
        login_resp = await request_json(client, "POST", "/tg/login", {"flow_id": flow_id, "code": code})
        session_id = login_resp.get("session_id")
    except httpx.HTTPStatusError as err:
        if err.response is not None:
            try:
                payload = err.response.json()
            except ValueError:
                payload = {}
            if isinstance(payload, dict) and payload.get("detail", {}).get("code") == "PASSWORD_REQUIRED":
                password = getpass.getpass("2FA password: ")
                try:
                    login_resp = await request_json(
                        client,
                        "POST",
                        "/tg/login",
                        {"flow_id": flow_id, "code": code, "password": password},
                    )
                    session_id = login_resp.get("session_id")
                except httpx.HTTPStatusError as err2:
                    print_error(err2, status=err2.response.status_code)
                    return 1
                except Exception as err2:
                    print_error(err2)
                    return 1
            else:
                print_error(err, status=err.response.status_code)
                return 1
        else:
            print_error(err)
            return 1
    except Exception as err:
        print_error(err)
        return 1

    if not session_id:
        print_error(ValueError("missing session_id"))
        return 1

    channel = prompt("Channel: ")
    if not channel:
        print_error(ValueError("channel is required"))
        return 1

    limit = prompt_int("Limit [50]: ", 50)

    successes = 0
    failures = 0
    latencies: list[float] = []

    for run in range(1, 11):
        attempts = 0
        while True:
            attempts += 1
            status, data, latency_ms = await request_with_status(
                client,
                "POST",
                "/analyze/channel",
                {"session_id": session_id, "channel": channel, "limit": limit},
            )

            if status == 200 and isinstance(data, dict):
                metrics = data.get("metrics", {}) if isinstance(data, dict) else {}
                llm_analysis = data.get("llm_analysis", {}) if isinstance(data, dict) else {}
                deal_score = metrics.get("deal_score")
                verdict = "ok" if isinstance(deal_score, (int, float)) and deal_score >= 60 else "risky"
                risk_flags = llm_analysis.get("risk_flags", []) if isinstance(llm_analysis, dict) else []
                print(
                    f"run#{run} status={status} latency_ms={latency_ms:.0f} "
                    f"verdict={verdict} score={deal_score} risk_flags={len(risk_flags)}"
                )
                successes += 1
                latencies.append(latency_ms)
                break

            if status == 429 and attempts == 1:
                wait_seconds = extract_wait_seconds(data)
                if wait_seconds is not None:
                    print(f"run#{run} rate_limited wait_seconds={wait_seconds} retrying...")
                    await asyncio.sleep(wait_seconds + 1)
                    continue

            failures += 1
            body = data if isinstance(data, dict) else "<non-json>"
            print(f"run#{run} status={status} latency_ms={latency_ms:.0f} error={body}")
            break

        if run < 10:
            await asyncio.sleep(5)

    avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
    max_latency = max(latencies) if latencies else 0.0
    print(f"summary successes={successes} failures={failures} avg_latency_ms={avg_latency:.0f} max_latency_ms={max_latency:.0f}")

    return 0


async def main() -> int:
    base_url = prompt("RU base URL [http://localhost:8000]: ") or "http://localhost:8000"
    mode = prompt("Mode [1=single, 2=stress]: ") or "1"

    async with httpx.AsyncClient(base_url=base_url, timeout=60.0) as client:
        if mode == "2":
            return await stress_run(client)
        return await single_run(client)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
