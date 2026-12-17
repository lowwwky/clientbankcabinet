from core.app import create_app
from clients.router import router

app = create_app(router)
