import sys
from pathlib import Path

# Прямой запуск из терминала без настройки Sources Root в PyCharm.
sys.path.insert(0, str(Path(__file__).resolve().parent / "clientbank"))

from core.app import create_app
from auth.router import router as auth_router
from clients.router import router as clients_router
from faq.router import router as faq_router
from support.router import router as support_router
from products.router import router as products_router
from payments.router import router as payments_router

main_app = create_app(
    auth_router,
    clients_router,
    faq_router,
    support_router,
    products_router,
    payments_router,
)

if __name__ == "__main__":
    # В локальном режиме все маршруты обслуживает один порт.
    from core import http
    import httpx

    http.transport = httpx.ASGITransport(app=main_app)
    import uvicorn
    from core.config import settings

    uvicorn.run(
        main_app, host=settings.run.host, port=settings.run.port, access_log=False
    )
