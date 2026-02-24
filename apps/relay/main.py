import json
import logging
import time
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import ValidationError

from apps.relay.config import settings
from apps.relay.openai_client import OpenAIClient
from apps.relay.schemas import AnalyzeMeta, AnalyzeRequest, AnalyzeResponse, ChannelAnalysisResult

# Ensure application logs are visible in Docker (stdout/stderr)
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="tg_auditor_proto Relay")
# Use uvicorn's error logger so logs appear with the container output
logger = logging.getLogger("uvicorn.error")

openai_client = OpenAIClient()


@app.get("/health")
def health() -> dict:
    return {"ok": True}


def require_auth(authorization: Optional[str]) -> None:
    expected = settings.relay_auth_token
    if not expected:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Relay auth not configured")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    token = authorization.removeprefix("Bearer ").strip()
    if token != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


@app.post("/v1/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest, authorization: Optional[str] = Header(default=None)) -> AnalyzeResponse:
    require_auth(authorization)

    start = time.perf_counter()
    input_tokens = None
    output_tokens = None

    system_prompt = (
        "Ты аналитик Telegram-каналов. Верни строго JSON по схеме: "
        "{\"content_strategy\": str, \"audience_quality\": str, "
        "\"risk_flags\": [str], \"growth_potential\": str, \"recommendations\": [str]}. "
        "Никаких лишних символов."
    )

    try:
        result, model_name, input_tokens, output_tokens = openai_client.analyze(
            request.payload, system_prompt=system_prompt
        )
        ChannelAnalysisResult.model_validate(result)
    except (json.JSONDecodeError, ValueError) as exc:
        latency = time.perf_counter() - start
        logger.info(
            "relay.analyze.invalid_json request_id=%s latency=%.4fs input_tokens=%s output_tokens=%s",
            request.request_id,
            latency,
            input_tokens,
            output_tokens,
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Model returned invalid JSON") from exc
    except ValidationError as exc:
        latency = time.perf_counter() - start
        logger.info(
            "relay.analyze.invalid_schema request_id=%s latency=%.4fs input_tokens=%s output_tokens=%s",
            request.request_id,
            latency,
            input_tokens,
            output_tokens,
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Model returned invalid JSON") from exc
    except Exception as exc:
        latency = time.perf_counter() - start
        logger.error(
            "relay.analyze.openai_error request_id=%s latency=%.4fs input_tokens=%s output_tokens=%s err_type=%s err=%s",
            request.request_id,
            latency,
            input_tokens,
            output_tokens,
            type(exc).__name__,
            str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenAI request failed: {type(exc).__name__}: {str(exc)}",
        ) from exc

    latency = time.perf_counter() - start
    logger.info(
        "relay.analyze.ok request_id=%s latency=%.4fs input_tokens=%s output_tokens=%s",
        request.request_id,
        latency,
        input_tokens,
        output_tokens,
    )

    return AnalyzeResponse(
        request_id=request.request_id,
        schema_version=request.schema_version,
        result=result,
        meta=AnalyzeMeta(model=model_name, input_tokens=input_tokens, output_tokens=output_tokens),
    )
