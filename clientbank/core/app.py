from contextlib import asynccontextmanager

from fastapi import FastAPI, APIRouter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from core.models import db_helper


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await db_helper.dispose()


def create_app(*routers: APIRouter) -> FastAPI:
    app = FastAPI(lifespan=lifespan)
    for router in routers:
        app.include_router(router)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        # Не возвращаем введённые значения, в том числе пароли.
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {
                        "loc": e["loc"],
                        "msg": {
                            "phone": "Введите от 10 до 15 цифр, допускается + в начале",
                            "email": "Проверьте адрес электронной почты",
                            "avatar_url": "Укажите ссылку HTTP(S) до 500 символов без данных входа или null",
                        }.get(e["loc"][-1], e["msg"]),
                        "type": e["type"],
                    }
                    for e in exc.errors()
                ]
            },
        )

    return app
