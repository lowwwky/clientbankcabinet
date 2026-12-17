from core.app import create_app
from support.router import router

app = create_app(router)
