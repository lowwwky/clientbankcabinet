from fastapi_users.authentication import (
    AuthenticationBackend,
    CookieTransport,
    JWTStrategy,
)

from core.config import settings

cookie_transport = CookieTransport(
    cookie_name=settings.auth.cookie_name,
    cookie_max_age=settings.auth.lifetime_seconds,
    cookie_secure=settings.auth.cookie_secure,
    cookie_httponly=True,
    cookie_samesite="lax",
)


def get_jwt_strategy() -> JWTStrategy:
    return JWTStrategy(
        secret=settings.auth.secret,
        lifetime_seconds=settings.auth.lifetime_seconds,
    )


authentication_backend = AuthenticationBackend(
    name="cookie-jwt",
    transport=cookie_transport,
    get_strategy=get_jwt_strategy,
)
