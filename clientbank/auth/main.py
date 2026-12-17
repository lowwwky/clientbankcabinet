from core.app import create_app
from auth.router import router

app = create_app(router)
