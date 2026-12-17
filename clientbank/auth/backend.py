from fastapi_users.authentication import(
    AuthenticationBackend,
    CookieTransport,
    RedisStrategy,
)

from core.config import settings
from core.redis import redis_client

cookie_transport = CookieTransport(
    cookie_name=settings.auth.cookie_name,
    cookie_max_age=settings.auth.lifetime_seconds,
    cookie_secure=settings.auth.cookie_secure,
    cookie_httponly=True,
    cookie_samesite="lax",
)


def get_redis_strategy() -> RedisStrategy:
    return RedisStrategy(
        redis_client,
        lifetime_seconds=settings.auth.lifetime_seconds,
        key_prefix="bank_session:",
    )


authentication_backend = AuthenticationBackend(
    name="cookie-redis",
    transport=cookie_transport,
    get_strategy=get_redis_strategy,
)