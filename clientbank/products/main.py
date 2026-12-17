from core.app import create_app
from products.router import router

app = create_app(router)
