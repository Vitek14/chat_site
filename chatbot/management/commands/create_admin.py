"""Создаёт (или обновляет) суперпользователя Django admin.

Команда идемпотентна: её можно безопасно запускать на каждой сборке и при
каждом старте приложения (SQLite на Render может быть пересоздан при рестарте).

Использование:
    uv run python manage.py create_admin
    ADMIN_USERNAME=root ADMIN_PASSWORD=secret uv run python manage.py create_admin
    uv run python manage.py create_admin --username root --password secret
"""

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Создаёт (или обновляет) суперпользователя для Django admin."

    def add_arguments(self, parser):
        parser.add_argument("--username", default=None)
        parser.add_argument("--password", default=None)
        parser.add_argument("--email", default=None)

    def handle(self, *args, **options):
        username = options["username"] or os.environ.get("ADMIN_USERNAME") or "admin"
        password = options["password"] or os.environ.get("ADMIN_PASSWORD") or "admin"
        email = options["email"] or os.environ.get("ADMIN_EMAIL") or "admin@example.com"

        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username=username, defaults={"email": email}
        )
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        if email:
            user.email = email
        user.set_password(password)
        user.save()

        action = "создан" if created else "обновлён"
        self.stdout.write(
            self.style.SUCCESS(
                f"Администратор {action}: логин «{username}», пароль из ADMIN_PASSWORD."
            )
        )
