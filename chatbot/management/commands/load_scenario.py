"""Загружает демонстрационный сценарий лекции в базу.

Команда идемпотентна: повторный запуск обновляет существующие записи,
не создавая дубликатов.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from chatbot.models import DialogOption, DialogStep, Greeting

IMAGE_HERO = "/static/chatbot/img/hero.svg"
IMAGE_COMPONENTS = "/static/chatbot/img/components.svg"
IMAGE_POOL = "/static/chatbot/img/connection-pool.svg"
IMAGE_TRANSACTIONS = "/static/chatbot/img/transactions.svg"
IMAGE_WORKBENCH = "/static/chatbot/img/workbench.png"
IMAGE_PHPMYADMIN = "/static/chatbot/img/phpmyadmin.png"
IMAGE_DATAGRIP = "/static/chatbot/img/datagrip.png"
IMAGE_MYSQL_CLI = "/static/chatbot/img/mysql-cli.png"

GOOGLE_FORM_URL = (
    "https://docs.google.com/forms/d/e/1FAIpQLScKNr7JJg2ZO96yIqRCoIGQikfIyZIDD_2bjwQHUpiRyyB4-A"
    "/viewform?usp=publish-editor"
)

MYSQL_DOCS = "https://dev.mysql.com/doc/refman/8.4/en/connecting.html"
MARIADB_DOCS = "https://mariadb.com/kb/en/connecting-to-mariadb/"
WORKBENCH_DOCS = "https://dev.mysql.com/doc/workbench/en/"
PHPMYADMIN_DOCS = "https://docs.phpmyadmin.net/en/latest/"
DATAGRIP_DOCS = "https://www.jetbrains.com/help/datagrip/"

GREETINGS = [
    {
        "text": (
            "🏦 <b>Добрый день!</b> Я ваш персональный консультант «дата-банка». "
            "Сегодня поговорим о том, как наши клиенты подключаются к базе данных "
            "и как смотрят на свои счета. 💳"
        ),
        "image_url": "",
        "is_active": True,
    },
    {
        "text": (
            "👋 <b>Рады видеть вас в отделении «Дата-банк»!</b> "
            "Вы на верном пути: сегодня разберём подключение к MySQL/MariaDB "
            "и инструменты визуализации. 🏧"
        ),
        "image_url": "",
        "is_active": True,
    },
    {
        "text": (
            "🏛️ <b>Уважаемый клиент!</b> Наш консультант по базам данных к вашим услугам. "
            "Присядьте, возьмите выписку — и начнём нашу лекцию. 📊"
        ),
        "image_url": IMAGE_HERO,
        "is_active": True,
    },
]

STEPS = [
    {
        "code": "intro",
        "is_start": True,
        "bot_text": (
            "🧾 <b>Открываем наш счёт подключения.</b><br><br>"
            "В «дата-банке» есть четыре ключевые «банковские карты» для работы с базой: "
            "<b>драйвер</b> 🛠, <b>строка подключения</b> 🔗, <b>пул соединений</b> 🏊 "
            "и <b>транзакции</b> 💳.<br><br>"
            "Драйвер — это наш курьер, который несёт запросы к серверу. "
            "Строка подключения — адрес отделения банка. "
            "Пул соединений — очередь на обслуживание. "
            "А транзакция — это одна атомарная «операция по списанию». 💸<br><br>"
            "Куда движемся? 👇"
        ),
        "image_url": IMAGE_COMPONENTS,
        "delay_ms": 400,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "➡️ Далее: как подключиться", "action": "goto", "target": "mysql_specifics"},
            {"label": "🔍 Показать пример кода", "action": "goto", "target": "example"},
            {"label": "🧠 Подробнее, как это работает", "action": "goto", "target": "details_connections"},
        ],
    },
    {
        "code": "mysql_specifics",
        "bot_text": (
            "🐬 <b>MySQL и MariaDB: наши основные хранилища.</b><br><br>"
            "Стандартный порт — <b>3306</b>. Для Python чаще всего используют драйверы "
            "<code>mysqlclient</code> (C-расширение, быстрый) или <code>PyMySQL</code> "
            "(чистый Python, ставится без компилятора).<br><br>"
            "Строка подключения для SQLAlchemy выглядит так:<br>"
            "<code>mysql+pymysql://user:password@127.0.0.1:3306/bank</code><br><br>"
            "А для Django в <code>settings.py</code>:<br>"
            "<code>DATABASES = {&#39;default&#39;: {&#39;ENGINE&#39;: "
            "&#39;django.db.backends.mysql&#39;, &#39;NAME&#39;: &#39;bank&#39;, ...}}</code><br><br>"
            "📚 Документация: "
            f"<a href='{MYSQL_DOCS}' target='_blank' rel='noopener'>MySQL: Connecting to MySQL</a> · "
            f"<a href='{MARIADB_DOCS}' target='_blank' rel='noopener'>MariaDB: Connecting</a>"
        ),
        "image_url": IMAGE_MYSQL_CLI,
        "delay_ms": 700,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "➡️ Далее: инструменты визуализации", "action": "goto", "target": "visualization"},
            {"label": "🧠 Подробнее про транзакции", "action": "goto", "target": "details_transactions"},
            {"label": "⬅️ Назад", "action": "back"},
        ],
    },
    {
        "code": "example",
        "bot_text": (
            "💻 <b>Пример: как выглядит «операция по списанию» в коде.</b><br><br>"
            "<pre>from sqlalchemy import create_engine, text\n\n"
            "engine = create_engine(\n"
            "    &quot;mysql+pymysql://app:secret@127.0.0.1:3306/bank&quot;,\n"
            "    pool_size=5, max_overflow=10,\n)\n\n"
            "with engine.begin() as conn:  # транзакция\n"
            "    rows = conn.execute(\n"
            "        text(&quot;SELECT * FROM accounts WHERE balance &gt; :limit&quot;),\n"
            "        {&quot;limit&quot;: 1000},\n"
            "    ).all()</pre>"
            "<br>Обратите внимание: <code>engine.begin()</code> сам открывает и закрывает "
            "транзакцию — кредит проходит либо целиком, либо никак. ⚖️"
        ),
        "image_url": IMAGE_DATAGRIP,
        "delay_ms": 900,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "➡️ Далее: инструменты визуализации", "action": "goto", "target": "visualization"},
            {"label": "⬅️ Назад", "action": "back"},
            {"label": "🔄 Начать лекцию заново", "action": "restart"},
        ],
    },
    {
        "code": "details_connections",
        "bot_text": (
            "🧠 <b>Подробно: как устроено подключение к базе.</b><br><br>"
            "<b>1. Драйвер.</b> Он знает протокол MySQL и умеет говорить с сервером на его языке. "
            "Без драйвера приложение — это клиент без банковской карты. 💳<br>"
            "<b>2. Строка подключения.</b> Хост, порт, имя базы, логин и пароль. "
            "Пароль лучше держать в переменных окружения, а не в коде. 🔐<br>"
            "<b>3. Пул соединений.</b> Держать соединение открытым дорого, "
            "создавать новое на каждый запрос — тоже. Пул держит N «открытых окон» и выдаёт их по мере надобности. 🏊<br>"
            "<b>4. Транзакции.</b> <code>BEGIN → работа → COMMIT</code> (или <code>ROLLBACK</code>). "
            "Деньги либо приходят, либо нет — «на полпути» быть не может. 💸"
        ),
        "image_url": IMAGE_POOL,
        "delay_ms": 800,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "➡️ Далее: инструменты визуализации", "action": "goto", "target": "visualization"},
            {"label": "⬅️ Назад", "action": "back"},
        ],
    },
    {
        "code": "visualization",
        "bot_text": (
            "📊 <b>Визуализация и управление: наш торговый зал.</b><br><br>"
            "Чтобы посмотреть «выписку по счетам», нужен клиент с графическим интерфейсом:<br>"
            "• <b>MySQL Workbench</b> — официальный инструмент MySQL: схема, ER-диаграммы, slow query log. 🛠<br>"
            "• <b>phpMyAdmin</b> — веб-панель на PHP, работает с MySQL и MariaDB. 🌐<br>"
            "• <b>DataGrip</b> — IDE от JetBrains: автодополнение, рефакторинг, отчёты. 🧠<br>"
            "• <b>Админ-панели приложений</b> — Django Admin, Rails Admin: CRUD «из коробки». ⚙️<br><br>"
            "📚 <a href='{WORKBENCH_DOCS}' target='_blank' rel='noopener'>Документация Workbench</a> · "
            "<a href='{PHPMYADMIN_DOCS}' target='_blank' rel='noopener'>Документация phpMyAdmin</a> · "
            "<a href='{DATAGRIP_DOCS}' target='_blank' rel='noopener'>Документация DataGrip</a>"
        ),
        "image_url": IMAGE_WORKBENCH,
        "delay_ms": 1000,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "⚖️ Сравнить инструменты", "action": "goto", "target": "tools_compare"},
            {"label": "➡️ Далее: транзакции и права", "action": "goto", "target": "transactions"},
            {"label": "⬅️ Назад", "action": "back"},
        ],
    },
    {
        "code": "tools_compare",
        "bot_text": (
            "⚖️ <b>Сравнение клиентов: кому какой «банковский терминал» подходит.</b><br><br>"
            "<table class='table table-sm table-bordered bg-white'>"
            "<thead><tr><th>Инструмент</th><th>Тип</th><th>Сильная сторона</th></tr></thead><tbody>"
            "<tr><td>Workbench</td><td>десктоп</td><td>схема и ER-диаграммы</td></tr>"
            "<tr><td>phpMyAdmin</td><td>веб</td><td>быстрый доступ без установки</td></tr>"
            "<tr><td>DataGrip</td><td>IDE</td><td>умный SQL и рефакторинг</td></tr>"
            "<tr><td>Django Admin</td><td>веб</td><td>управление данными модели</td></tr>"
            "</tbody></table>"
            "<br>Общий знаменатель: все они используют тот же драйвер и ту же строку подключения. 🧩"
        ),
        "image_url": IMAGE_PHPMYADMIN,
        "delay_ms": 700,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "➡️ Далее: транзакции и права", "action": "goto", "target": "transactions"},
            {"label": "⬅️ Назад", "action": "back"},
            {"label": "🔄 Начать лекцию заново", "action": "restart"},
        ],
    },
    {
        "code": "details_transactions",
        "bot_text": (
            "🧠 <b>Подробно: транзакции и «кредитный лимит».</b><br><br>"
            "<b>Транзакция</b> — это группа операций, которая выполняется целиком. "
            "В MySQL есть уровни изоляции: READ UNCOMMITTED, READ COMMITTED, "
            "REPEATABLE READ (по умолчанию) и SERIALIZABLE. 🧾<br><br>"
            "<b>Кредитный лимит</b> — это права доступа: <code>GRANT</code> и <code>REVOKE</code> "
            "выдают пользователю доступ только к нужным таблицам и операциям. "
            "Чем меньше лимитов, тем меньше риска. 🔐<br><br>"
            "<b>Автоинкремент и индексы</b> — это внутренние «индексы банка»: "
            "поиск по primary key работает в разы быстрее, чем по колонке без индекса. ⚡"
        ),
        "image_url": "",
        "delay_ms": 800,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "➡️ Далее: анкета", "action": "goto", "target": "age_question"},
            {"label": "⬅️ Назад", "action": "back"},
        ],
    },
    {
        "code": "transactions",
        "bot_text": (
            "💳 <b>Транзакции и права доступа — операционный день банка.</b><br><br>"
            "• Каждая операция с деньгами должна быть атомарной: <code>BEGIN</code> → "
            "<code>UPDATE accounts ...</code> → <code>COMMIT</code>. ⚖️<br>"
            "• При ошибке — <code>ROLLBACK</code>, и клиент даже не заметит сбоя. 🔄<br>"
            "• Права: <code>GRANT SELECT, INSERT ON bank.accounts TO 'app'@'localhost';</code> "
            "— кредитный лимит клиента. 🔐<br>"
            "• <code>SELECT ... FOR UPDATE</code> — блокировка строки, чтобы два "
            "менеджера не провели одну и ту же операцию дважды. 🔒"
        ),
        "image_url": IMAGE_TRANSACTIONS,
        "delay_ms": 700,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "🧠 Ещё подробнее", "action": "goto", "target": "details_transactions"},
            {"label": "➡️ Далее: анкета", "action": "goto", "target": "age_question"},
            {"label": "⬅️ Назад", "action": "back"},
        ],
    },
    {
        "code": "age_question",
        "bot_text": (
            "🪪 <b>Прежде чем выдать анкету, уточним данные клиента.</b><br><br>"
            "Как в любом отделении банка, мы обязаны уточнить возраст: "
            "анкета обратной связи доступна только совершеннолетним клиентам. "
            "Введите возраст в поле ниже — и мы продолжим. 🧾"
        ),
        "image_url": "",
        "delay_ms": 600,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "timeout_ms": 120000,
        "input_kind": "number",
        "input_label": "Сколько вам лет?",
        "input_var": "age",
        "input_min": 1,
        "input_max": 120,
        "input_error": "Проверьте возраст: нужно целое число от 1 до 120.",
        "input_next_step": "age_blocked",
        "condition_variable": "age",
        "condition_operator": "gte",
        "condition_value": "18",
        "condition_target": "final",
        "options": [
            {"label": "⬅️ Назад", "action": "back"},
        ],
    },
    {
        "code": "age_blocked",
        "bot_text": (
            "🚫 <b>Анкета недоступна.</b><br><br>"
            "Наша анкета обратной связи доступна только клиентам <b>18 лет и старше</b> — "
            "так требует политика обработки персональных данных. "
            "Сам материал лекции вы при этом прошли полностью — баллы за знания начисляются в любом случае. 🎓<br><br>"
            "Если вам уже исполнилось 18, но возраст был введён неверно — "
            "вернитесь назад и укажите его ещё раз."
        ),
        "image_url": "",
        "delay_ms": 700,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": "clarify",
        "options": [
            {"label": "🧮 Изменить возраст", "action": "goto", "target": "age_question"},
            {"label": "🏠 В начало лекции", "action": "goto", "target": "intro"},
            {"label": "🔄 Начать заново", "action": "restart"},
        ],
    },
    {
        "code": "clarify",
        "bot_text": (
            "🧭 <b>Такой операции в моём реестре нет.</b><br><br>"
            "Давайте вернёмся к началу лекции — там мы разбирали драйверы, "
            "строку подключения, пул и транзакции. 🏦"
        ),
        "image_url": "",
        "delay_ms": 400,
        "is_final": False,
        "google_form_url": "",
        "fallback_step": None,
        "options": [
            {"label": "➡️ В начало", "action": "goto", "target": "intro"},
            {"label": "🛠 К подключению", "action": "goto", "target": "mysql_specifics"},
            {"label": "🔄 Начать лекцию заново", "action": "restart"},
        ],
    },
    {
        "code": "final",
        "bot_text": (
            "🏁 <b>Лекция завершена — спасибо за визит!</b><br><br>"
            "Итог: <b>драйвер</b> 🛠 + <b>строка подключения</b> 🔗 + <b>пул</b> 🏊 = "
            "надёжный доступ к данным; <b>транзакции</b> 💳 гарантируют целостность; "
            "<b>Workbench, phpMyAdmin, DataGrip и админ-панели</b> 📊 дают визуализацию и управление.<br><br>"
            "Осталось оставить нам обратную связь — заполните короткую анкету, "
            "и мы начислим баллы на ваш «клиентский счёт». 📝"
        ),
        "image_url": "",
        "delay_ms": 900,
        "is_final": True,
        "google_form_url": GOOGLE_FORM_URL,
        "fallback_step": "clarify",
        "options": [
            {"label": "📝 Пройти анкету", "action": "end"},
            {"label": "🔄 Пройти лекцию заново", "action": "restart"},
            {"label": "⬅️ Назад", "action": "back"},
        ],
    },
]


class Command(BaseCommand):
    help = "Загружает (или обновляет) демонстрационный сценарий лекции."

    @transaction.atomic
    def handle(self, *args, **options):
        greeting_count = 0
        for data in GREETINGS:
            greeting, created = Greeting.objects.update_or_create(
                text=data["text"],
                defaults={
                    "image_url": data["image_url"],
                    "is_active": data["is_active"],
                },
            )
            greeting_count += 1 if created else 0

        steps: dict[str, DialogStep] = {}
        for data in STEPS:
            code = data["code"]
            step, _ = DialogStep.objects.update_or_create(
                code=code,
                defaults={
                    "bot_text": data["bot_text"],
                    "image_url": data["image_url"],
                    "delay_ms": data["delay_ms"],
                    "is_final": data["is_final"],
                    "google_form_url": data["google_form_url"],
                    "is_start": data.get("is_start", False),
                    "fallback_step": None,
                    "timeout_ms": data.get("timeout_ms", 0),
                    "input_kind": data.get("input_kind", ""),
                    "input_label": data.get("input_label", ""),
                    "input_var": data.get("input_var", ""),
                    "input_min": data.get("input_min"),
                    "input_max": data.get("input_max"),
                    "input_error": data.get("input_error", ""),
                    "input_next_step": None,
                    "condition_variable": data.get("condition_variable", ""),
                    "condition_operator": data.get("condition_operator", ""),
                    "condition_value": data.get("condition_value", ""),
                    "condition_target": None,
                },
            )
            steps[code] = step

        for data in STEPS:
            step = steps[data["code"]]
            step.fallback_step = steps.get(data.get("fallback_step") or "")
            step.input_next_step = steps.get(data.get("input_next_step") or "")
            step.condition_target = steps.get(data.get("condition_target") or "")
            step.save(
                update_fields=["fallback_step", "input_next_step", "condition_target"]
            )

        option_count = 0
        for data in STEPS:
            step = steps[data["code"]]
            for order, option_data in enumerate(data["options"], start=1):
                target_code = option_data.get("target")
                DialogOption.objects.update_or_create(
                    step=step,
                    label=option_data["label"],
                    defaults={
                        "order": order,
                        "action": option_data["action"],
                        "target_step": steps.get(target_code) if target_code else None,
                    },
                )
                option_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Сценарий загружен: {greeting_count} новых приветствий, "
                f"{len(steps)} шагов, {option_count} вариантов ответа. "
                "Повторный запуск безопасен."
            )
        )
