#!/usr/bin/env bash
# Build-скрипт для Render (и любого другого CI).
# Использование: uv sync --frozen && uv run python manage.py migrate && ...
set -euo pipefail

uv sync --frozen
uv run python manage.py migrate
uv run python manage.py collectstatic --noinput
uv run python manage.py load_scenario
uv run python manage.py create_admin
