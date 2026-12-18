"""Короткоживущая подпись внутренних запросов, отдельная от клиентского JWT."""

from uuid import UUID
from datetime import datetime, timezone, timedelta
from typing import Annotated
import hashlib, hmac
import httpx
import jwt
from fastapi import Depends, HTTPException, Request
from core.config import settings

PORTS = {
    "auth": 8001,
    "clients": 8002,
    "faq": 8003,
    "support": 8004,
    "products": 8005,
    "payments": 8006,
}
transport: httpx.AsyncBaseTransport | None = None


def key():
    return hmac.digest(settings.auth.secret.encode(), b"internal-http-v1", "sha256")


def audience(method: str, path: str, body: bytes) -> str:
    return f"{method} {path} {hashlib.sha256(body).hexdigest()}"


async def internal_id(request: Request) -> UUID:
    try:
        claims = jwt.decode(
            request.headers.get("x-bank-internal", ""),
            key(),
            algorithms=["HS256"],
            audience=audience(request.method, request.url.path, await request.body()),
            options={"require": ["exp", "sub"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(403, "Нужна подпись сервиса") from None


InternalId = Annotated[UUID, Depends(internal_id)]


async def call(
    service: str,
    path: str,
    *,
    method: str = "GET",
    owner: UUID | None = None,
    data: dict | None = None,
    params: dict | None = None,
    cookie: str | None = None,
):
    base = settings.service_urls.get(service, f"http://127.0.0.1:{PORTS[service]}")
    async with httpx.AsyncClient(
        base_url=base, transport=transport, timeout=8, trust_env=False
    ) as client:
        if cookie:
            client.cookies.set(settings.auth.cookie_name, cookie)
        req = client.build_request(method, path, json=data, params=params)
        if owner:
            req.headers["x-bank-internal"] = jwt.encode(
                {
                    "sub": str(owner),
                    "aud": audience(method, path, req.content),
                    "exp": datetime.now(timezone.utc) + timedelta(seconds=30),
                },
                key(),
                algorithm="HS256",
            )
        try:
            res = await client.send(req)
        except httpx.HTTPError:
            raise HTTPException(503, f"Сервис {service} недоступен") from None
        if res.status_code >= 500:
            raise HTTPException(503, f"Сбой сервиса {service}")
        if res.status_code == 204:
            return None
        try:
            result = res.json()
        except ValueError:
            raise HTTPException(502, f"Некорректный ответ {service}") from None
        if not res.is_success:
            raise HTTPException(res.status_code, result.get("detail", "Ошибка сервиса"))
        return result
