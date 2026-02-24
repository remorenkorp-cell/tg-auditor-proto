from __future__ import annotations

from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from redis.asyncio import Redis
from redis.asyncio import from_url as redis_from_url


class SessionManager:
    def __init__(self, redis_url: str, fernet_key: str, ttl_seconds: int) -> None:
        if not redis_url:
            raise ValueError("REDIS_URL is not configured")
        if not fernet_key:
            raise ValueError("SESSION_ENC_KEY is not configured")
        self._redis: Redis = redis_from_url(redis_url, decode_responses=False)
        self._fernet = Fernet(fernet_key)
        self._ttl_seconds = ttl_seconds

    async def set(self, session_id: str, session_str: str) -> None:
        token = self._fernet.encrypt(session_str.encode("utf-8"))
        await self._redis.setex(self._key(session_id), self._ttl_seconds, token)

    async def get(self, session_id: str) -> Optional[str]:
        data = await self._redis.get(self._key(session_id))
        if data is None:
            return None
        try:
            decrypted = self._fernet.decrypt(data)
        except InvalidToken:
            return None
        return decrypted.decode("utf-8")

    async def delete(self, session_id: str) -> None:
        await self._redis.delete(self._key(session_id))

    async def ping(self) -> bool:
        return bool(await self._redis.ping())

    @staticmethod
    def _key(session_id: str) -> str:
        return f"tg_session:{session_id}"
