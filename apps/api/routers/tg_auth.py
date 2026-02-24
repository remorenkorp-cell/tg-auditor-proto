import time
import uuid
from dataclasses import dataclass
from typing import Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from redis.exceptions import RedisError
from telethon import TelegramClient
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeEmptyError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)

from core.telegram.client import (
    build_client,
    clear_current_client,
    PasswordRequiredError,
    finish_qr_login,
    send_code,
    set_current_client,
    sign_in,
    sign_in_2fa,
    start_qr_login,
)
from core.telegram.session_manager import SessionManager
from apps.api.config import settings

router = APIRouter()

FLOW_TTL_SECONDS = 300
# Для QR-логина даём больше времени на ввод 2FA (до 10 минут).
QR_FLOW_TTL_SECONDS = 600


@dataclass
class LoginFlow:
    client: TelegramClient
    phone: str
    phone_code_hash: str
    created_at: float


@dataclass
class QrFlow:
    client: TelegramClient
    qr_obj: object
    created_at: float
    # Флаг: после QR требуется облачный пароль.
    password_required: bool = False


_flows: dict[str, LoginFlow] = {}
_qr_flows: dict[str, QrFlow] = {}


class SendCodeRequest(BaseModel):
    phone: str = Field(min_length=5, max_length=32)


class SendCodeResponse(BaseModel):
    flow_id: str


class LoginRequest(BaseModel):
    flow_id: str = Field(min_length=8)
    code: str = Field(min_length=2, max_length=16)
    password: Optional[str] = Field(default=None, min_length=1, max_length=128)


class LoginResponse(BaseModel):
    session_id: str


class LogoutRequest(BaseModel):
    session_id: str = Field(min_length=8)


class HealthResponse(BaseModel):
    ok: bool


class QrStartResponse(BaseModel):
    flow_id: str
    url: str


class QrFinishRequest(BaseModel):
    flow_id: str = Field(min_length=8)
    password: Optional[str] = Field(default=None, min_length=1, max_length=128)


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


async def _purge_expired() -> None:
    now = time.monotonic()

    expired_ids = [flow_id for flow_id, flow in _flows.items() if now - flow.created_at > FLOW_TTL_SECONDS]
    for flow_id in expired_ids:
        flow = _flows.pop(flow_id, None)
        if flow:
            try:
                await flow.client.disconnect()
            except Exception:
                pass

    expired_qr_ids = [flow_id for flow_id, flow in _qr_flows.items() if now - flow.created_at > QR_FLOW_TTL_SECONDS]
    for flow_id in expired_qr_ids:
        flow = _qr_flows.pop(flow_id, None)
        if flow:
            try:
                await flow.client.disconnect()
            except Exception:
                pass


async def _get_flow(flow_id: str) -> LoginFlow:
    flow = _flows.get(flow_id)
    if not flow:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Flow not found")
    if time.monotonic() - flow.created_at > FLOW_TTL_SECONDS:
        _flows.pop(flow_id, None)
        try:
            await flow.client.disconnect()
        except Exception:
            pass
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Flow expired")
    return flow


async def _get_qr_flow(flow_id: str) -> QrFlow:
    flow = _qr_flows.get(flow_id)
    if not flow:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Flow not found")
    if time.monotonic() - flow.created_at > QR_FLOW_TTL_SECONDS:
        _qr_flows.pop(flow_id, None)
        try:
            await flow.client.disconnect()
        except Exception:
            pass
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Flow expired")
    return flow


@router.post("/tg/send_code", response_model=SendCodeResponse)
async def tg_send_code(request: SendCodeRequest) -> SendCodeResponse:
    await _purge_expired()

    client = build_client(None)
    set_current_client(client)
    try:
        phone_code_hash = await send_code(request.phone)
    except PhoneNumberInvalidError as exc:
        await client.disconnect()
        clear_current_client()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid phone") from exc
    except Exception as exc:
        await client.disconnect()
        clear_current_client()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Telegram request failed") from exc
    finally:
        clear_current_client()

    flow_id = str(uuid.uuid4())
    _flows[flow_id] = LoginFlow(
        client=client,
        phone=request.phone,
        phone_code_hash=phone_code_hash,
        created_at=time.monotonic(),
    )
    return SendCodeResponse(flow_id=flow_id)


@router.post("/tg/login", response_model=LoginResponse)
async def tg_login(request: LoginRequest) -> LoginResponse:
    await _purge_expired()
    flow = await _get_flow(request.flow_id)

    set_current_client(flow.client)
    session_str = None
    try:
        session_str = await sign_in(flow.phone, request.code, flow.phone_code_hash)
    except SessionPasswordNeededError:
        if not request.password:
            clear_current_client()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"code": "PASSWORD_REQUIRED"})
        try:
            session_str = await sign_in_2fa(request.password)
        except PasswordHashInvalidError as exc:
            clear_current_client()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid 2FA password") from exc
    except (PhoneCodeInvalidError, PhoneCodeExpiredError, PhoneCodeEmptyError) as exc:
        clear_current_client()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid code") from exc
    except Exception as exc:
        clear_current_client()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Telegram request failed") from exc
    finally:
        clear_current_client()

    session_id = str(uuid.uuid4())
    session_manager = _get_session_manager()
    try:
        await session_manager.set(session_id, session_str)
    except RedisError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Redis unavailable") from exc

    _flows.pop(request.flow_id, None)
    try:
        await flow.client.disconnect()
    except Exception:
        pass

    return LoginResponse(session_id=session_id)


@router.post("/tg/qr/start", response_model=QrStartResponse)
async def tg_qr_start() -> QrStartResponse:
    await _purge_expired()

    client = build_client(None)
    set_current_client(client)
    try:
        url, qr_obj = await start_qr_login()
    except Exception as exc:
        try:
            await client.disconnect()
        except Exception:
            pass
        clear_current_client()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Telegram request failed") from exc
    finally:
        clear_current_client()

    flow_id = str(uuid.uuid4())
    _qr_flows[flow_id] = QrFlow(client=client, qr_obj=qr_obj, created_at=time.monotonic())
    return QrStartResponse(flow_id=flow_id, url=url)


@router.post("/tg/qr/finish", response_model=LoginResponse)
async def tg_qr_finish(request: QrFinishRequest) -> LoginResponse:
    await _purge_expired()
    flow = await _get_qr_flow(request.flow_id)

    set_current_client(flow.client)
    try:
        # Внутри finish_qr_login учитывается 2FA и таймаут ожидания QR.
        # Если ранее уже было PASSWORD_REQUIRED, повторный wait не нужен.
        session_str = await finish_qr_login(
            flow.qr_obj,
            password=request.password,
            skip_wait=flow.password_required,
        )
    except PasswordRequiredError as exc:
        # Пользователь подтвердил QR, но требуется облачный пароль.
        flow.password_required = True
        clear_current_client()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="PASSWORD_REQUIRED") from exc
    except PasswordHashInvalidError as exc:
        # Неверный пароль 2FA.
        clear_current_client()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="INVALID_PASSWORD") from exc
    except TimeoutError as exc:
        # Пользователь не успел подтвердить QR.
        clear_current_client()
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Не успели подтвердить вход. Нажмите «Получить QR» и сразу сканируйте.",
        ) from exc
    except Exception as exc:
        clear_current_client()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Не удалось завершить вход. Попробуйте получить QR заново.",
        ) from exc
    finally:
        clear_current_client()

    session_id = str(uuid.uuid4())
    session_manager = _get_session_manager()
    try:
        await session_manager.set(session_id, session_str)
    except RedisError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Redis unavailable") from exc

    _qr_flows.pop(request.flow_id, None)
    try:
        await flow.client.disconnect()
    except Exception:
        pass

    return LoginResponse(session_id=session_id)


@router.post("/tg/logout", response_model=HealthResponse)
async def tg_logout(request: LogoutRequest) -> HealthResponse:
    session_manager = _get_session_manager()
    try:
        await session_manager.delete(request.session_id)
    except RedisError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Redis unavailable") from exc
    return HealthResponse(ok=True)


@router.get("/tg/session/health", response_model=HealthResponse)
async def tg_session_health() -> HealthResponse:
    session_manager = _get_session_manager()
    try:
        ok = await session_manager.ping()
    except RedisError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Redis unavailable") from exc
    return HealthResponse(ok=bool(ok))
