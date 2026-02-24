"""Утилиты для работы с Telegram через Telethon.

Важно:
- Этот модуль НЕ является FastAPI-роутером.
- Он предоставляет функции, которые используют API-роуты (tg_auth, tg_fetch и т.д.).

Логика:
- build_client() создаёт TelegramClient с нужной сессией (пустой или StringSession).
- Внутри API-роутов мы временно "назначаем" текущий client через set_current_client(),
  чтобы функции send_code/sign_in/qr_login работали с правильным объектом.
"""

from __future__ import annotations

import asyncio
from typing import Optional, Tuple, Any

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.sessions import StringSession

from apps.api.config import settings


# Текущий клиент (контекст запроса). Его задают роуты через set_current_client().
_current_client: Optional[TelegramClient] = None


class PasswordRequiredError(Exception):
    """Требуется облачный пароль Telegram (2FA)."""


def build_client(session_str: Optional[str]) -> TelegramClient:
    """Создаёт TelegramClient.

    session_str:
      - None -> новая (пустая) сессия (используется на этапе логина)
      - строка -> восстановление существующей сессии (для чтения каналов и т.п.)
    """
    session = StringSession(session_str) if session_str else StringSession()
    return TelegramClient(session, settings.tg_api_id, settings.tg_api_hash)


def set_current_client(client: TelegramClient) -> None:
    """Привязывает client к текущему контексту выполнения."""
    global _current_client
    _current_client = client


def clear_current_client() -> None:
    """Сбрасывает текущий client."""
    global _current_client
    _current_client = None


def _get_client() -> TelegramClient:
    if _current_client is None:
        raise RuntimeError("Telegram client is not set. Call set_current_client() in router first.")
    return _current_client


async def send_code(phone: str) -> str:
    """Запрашивает код входа и возвращает phone_code_hash (нужен для sign_in)."""
    client = _get_client()
    if not client.is_connected():
        await client.connect()

    sent = await client.send_code_request(phone)
    return sent.phone_code_hash


async def sign_in(phone: str, code: str, phone_code_hash: str) -> str:
    """Ввод кода (из Telegram) и возврат session string."""
    client = _get_client()
    if not client.is_connected():
        await client.connect()

    await client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
    return client.session.save()


async def sign_in_2fa(password: str) -> str:
    """Если включена 2FA (облачный пароль) — подтверждаем и возвращаем session string."""
    client = _get_client()
    if not client.is_connected():
        await client.connect()

    await client.sign_in(password=password)
    return client.session.save()


async def start_qr_login() -> Tuple[str, Any]:
    """Запускает QR-логин.

    Возвращает:
      - url: строка для QR (Telegram-клиент понимает её при сканировании)
      - qr_obj: объект Telethon, на котором потом нужно вызвать wait()
    """
    client = _get_client()
    if not client.is_connected():
        await client.connect()

    qr = await client.qr_login()
    return qr.url, qr


async def finish_qr_login(qr_obj: Any, password: Optional[str] = None, skip_wait: bool = False) -> str:
    """Дожидается подтверждения QR-логина и возвращает session string."""
    client = _get_client()
    if not client.is_connected():
        await client.connect()

    # Дадим больше времени на подтверждение на телефоне.
    if not skip_wait:
        try:
            await asyncio.wait_for(qr_obj.wait(), timeout=180)
        except SessionPasswordNeededError as exc:
            # QR подтверждён, но требуется облачный пароль (2FA).
            if password is None:
                raise PasswordRequiredError() from exc
            await client.sign_in(password=password)
    else:
        # Повторный вызов после PASSWORD_REQUIRED: ждём только пароль.
        if password is None:
            raise PasswordRequiredError()
        await client.sign_in(password=password)

    return client.session.save()
