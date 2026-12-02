#!/usr/bin/env python3
"""Рассылает на почту новые ответы из Google Формы (через связанный Google Sheet).

Схема работы:
  1. В форме: «Ответы» → «Связать с таблицей» (Link to Sheets) — появляется таблица.
  2. Таблицу нужно открыть «все, у кого есть ссылка» (Файл → Опубликовать в веб →
     «Опубликовать в веб» / «Доступ по ссылке: Читатель»), тогда CSV выгружается без OAuth.
  3. Ссылка на CSV: https://docs.google.com/spreadsheets/d/<ID>/export?format=csv&gid=0
  4. Запустить скрипт по расписанию (Render Cron Job или cron в любом контейнере).

Переменные окружения:
  SHEET_CSV_URL     — ссылка на выгрузку CSV (обязательно)
  MAIL_TO           — куда слать (обязательно)
  MAIL_FROM         — отправитель (по умолчанию MAIL_TO)
  SMTP_HOST         — smtp.gmail.com / smtp.yandex.ru / ...
  SMTP_PORT         — 587 (по умолчанию)
  SMTP_USER         — логин (обычно совпадает с MAIL_FROM)
  SMTP_PASSWORD     — пароль приложения (для Gmail — 16-значный app password)
  SMTP_USE_TLS      — 1 (по умолчанию)
  STATE_FILE        — файл с отметкой последнего обработанного времени (по умолчанию .notify_state)
  SUBJECT_PREFIX    — префикс темы письма (по умолчанию «Новые ответы»)

Запуск:
  python scripts/notify_responses.py
"""

import csv
import io
import os
import smtplib
import ssl
import sys
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage

STATE_FILE = os.environ.get("STATE_FILE", ".notify_state")
DATE_FORMAT = "%m/%d/%Y %H:%M:%S"


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def fetch_rows(url: str) -> list[dict]:
    log(f"Загружаю CSV: {url}")
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = response.read().decode("utf-8-sig")
    reader = csv.reader(io.StringIO(payload))
    rows = list(reader)
    if not rows:
        return []
    header = rows[0]
    result = []
    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        record = dict(zip(header, row))
        result.append(record)
    return result


def parse_timestamp(value: str) -> datetime | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in (DATE_FORMAT, "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def load_state() -> datetime | None:
    if not os.path.exists(STATE_FILE):
        return None
    try:
        return datetime.fromisoformat(open(STATE_FILE, encoding="utf-8").read().strip())
    except ValueError:
        return None


def save_state(moment: datetime) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as handle:
        handle.write(moment.isoformat())


def format_email(records: list[dict]) -> str:
    header = list(records[0].keys())
    lines = ["Новые ответы из формы:", ""]
    for index, record in enumerate(records, start=1):
        lines.append(f"--- Ответ {index} ---")
        for column in header:
            lines.append(f"{column}: {record.get(column, '')}")
        lines.append("")
    return "\n".join(lines)


def send_email(subject: str, body: str) -> None:
    host = os.environ.get("SMTP_HOST", "")
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER", "")
    password = os.environ.get("SMTP_PASSWORD", "")
    sender = os.environ.get("MAIL_FROM", user)
    recipient = os.environ["MAIL_TO"]

    if not host or not user or not password:
        raise RuntimeError("Укажите SMTP_HOST, SMTP_USER и SMTP_PASSWORD")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(body)

    use_tls = os.environ.get("SMTP_USE_TLS", "1") not in {"0", "false", "no"}
    with smtplib.SMTP(host, port, timeout=30) as smtp:
        if use_tls:
            smtp.starttls(context=ssl.create_default_context())
        smtp.login(user, password)
        smtp.send_message(message)
    log(f"Письмо отправлено на {recipient}")


def main() -> int:
    url = os.environ.get("SHEET_CSV_URL", "")
    if not url:
        log("Не задана переменная SHEET_CSV_URL")
        return 1
    if not os.environ.get("MAIL_TO"):
        log("Не задана переменная MAIL_TO")
        return 1

    rows = fetch_rows(url)
    if not rows:
        log("В таблице пока нет ответов")
        return 0

    timestamp_column = os.environ.get("DATE_COLUMN", "Timestamp")
    last_seen = load_state()
    fresh = []
    newest = last_seen

    for record in rows:
        moment = parse_timestamp(record.get(timestamp_column, ""))
        if moment is None:
            fresh.append(record)
            continue
        if last_seen is None or moment > last_seen:
            fresh.append(record)
        if newest is None or moment > newest:
            newest = moment

    if not fresh:
        log("Новых ответов нет")
        return 0

    prefix = os.environ.get("SUBJECT_PREFIX", "Новые ответы")
    subject = f"{prefix}: {len(fresh)} шт."
    send_email(subject, format_email(fresh))
    if newest is not None:
        save_state(newest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
