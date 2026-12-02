"""
WSGI-вход для gunicorn.

Перед стартом приложения гарантируется, что схема БД и администратор существуют
(см. config/bootstrap.py). Это важно на Render: там SQLite лежит на эфемерном
диске, который очищается при рестарте контейнера.

Переменные окружения:
    ADMIN_USERNAME / ADMIN_PASSWORD — логин и пароль суперпользователя
    ADMIN_EMAIL                   — почта суперпользователя
"""

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from config.bootstrap import bootstrap  # noqa: E402

bootstrap()

from django.core.wsgi import get_wsgi_application  # noqa: E402

application = get_wsgi_application()
