from core.app import create_app
from faq.router import router

app = create_app(router)
