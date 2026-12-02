"""
ASGI-вход (например, для uvicorn).

При старте гарантируется наличие схемы БД и суперпользователя
из переменных ADMIN_USERNAME / ADMIN_PASSWORD (см. config/bootstrap.py).
"""

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from config.bootstrap import bootstrap  # noqa: E402

bootstrap()

from django.core.asgi import get_asgi_application  # noqa: E402

application = get_asgi_application()
