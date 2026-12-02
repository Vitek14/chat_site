"""Подготовка окружения перед стартом приложения.

На Render (free) диск с SQLite эфемерный: при рестарте контейнера файл базы
исчезает. Поэтому при старте приложения мы гарантируем, что:

1. схема БД актуальна (применяются миграции);
2. существует суперпользователь из переменных ADMIN_USERNAME / ADMIN_PASSWORD.

Используется из config/wsgi.py и config/asgi.py.
"""

import os


def bootstrap() -> None:
    """Создаёт таблицы (если их нет) и суперпользователя из окружения."""
    try:
        import django
        from django.core.management import call_command

        django.setup()

        call_command("migrate", run_syncdb=True, verbosity=0, interactive=False)

        # Если база пуста (например, диск на Render очистили) — заливаем сценарий.
        try:
            from chatbot.models import DialogStep

            if not DialogStep.objects.exists():
                call_command("load_scenario", verbosity=0)
                print("[bootstrap] Сценарий лекции загружен.", flush=True)
        except Exception as error:
            print(f"[bootstrap] Не удалось загрузить сценарий: {error}", flush=True)

        username = os.environ.get("ADMIN_USERNAME")
        password = os.environ.get("ADMIN_PASSWORD")
        if not username or not password:
            print("[bootstrap] ADMIN_USERNAME/ADMIN_PASSWORD не заданы — админ не создаётся.", flush=True)
            return

        from django.contrib.auth import get_user_model

        user_model = get_user_model()
        user, _ = user_model.objects.get_or_create(
            username=username,
            defaults={"email": os.environ.get("ADMIN_EMAIL", "admin@example.com")},
        )
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.set_password(password)
        user.save()
        print(f"[bootstrap] Суперпользователь «{username}» готов к входу в /admin/", flush=True)
    except Exception as error:  # pragma: no cover - сервис должен подняться в любом случае
        print(f"[bootstrap] Не удалось подготовить администратора: {error}", flush=True)
