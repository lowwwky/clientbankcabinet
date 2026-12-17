from core.app import create_app
from payments.router import router

app = create_app(router)
