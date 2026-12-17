import uvicorn

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import ORJSONResponse

from api import router as api_router
from clients.router import router as clients_router
from support.router import router as support_router
from auth.router import router as auth_router
from products.router import router as products_router
from payments.router import router as payments_router

from core.config import settings
from core.redis import redis_client
from core.models import db_helper


@asynccontextmanager
async def lifespan(app:FastAPI):
    yield
    await db_helper.dispose()
    await redis_client.aclose()

main_app = FastAPI(
    lifespan=lifespan,
    default_response_class=ORJSONResponse,
)
main_app.include_router(api_router, prefix=settings.api.prefix)
main_app.include_router(clients_router)
main_app.include_router(support_router)
main_app.include_router(auth_router)
main_app.include_router(products_router)
main_app.include_router(payments_router)

if __name__ == "__main__":
    uvicorn.run(
        "main:main_app",
        host=settings.run.host,
        port=settings.run.port,
        reload=True)