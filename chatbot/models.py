from django.core.exceptions import ValidationError
from django.db import models


class Greeting(models.Model):
    """Приветственное сообщение, показываемое в начале диалога."""

    text = models.TextField(
        "Текст приветствия",
        help_text="Может содержать HTML, эмодзи и ссылки.",
    )
    image_url = models.CharField(
        "URL изображения",
        max_length=500,
        blank=True,
        help_text="Абсолютный URL или путь вида /static/chatbot/img/hero.svg",
    )
    is_active = models.BooleanField("Активно", default=True)

    class Meta:
        verbose_name = "Приветствие"
        verbose_name_plural = "Приветствия"
        ordering = ["id"]

    def __str__(self):
        return self.text[:60]


class DialogStep(models.Model):
    """Один шаг (реплика) диалога."""

    code = models.SlugField("Код шага", max_length=64, unique=True)
    bot_text = models.TextField(
        "Текст бота",
        help_text="Может содержать HTML, эмодзи, ссылки и <img>.",
    )
    image_url = models.CharField(
        "URL изображения",
        max_length=500,
        blank=True,
        help_text="Абсолютный URL или путь вида /static/chatbot/img/hero.svg",
    )
    delay_ms = models.PositiveIntegerField("Задержка ответа, мс", default=0)
    is_final = models.BooleanField("Финальный шаг", default=False)
    google_form_url = models.URLField("Ссылка на Google-форму", blank=True)
    fallback_step = models.ForeignKey(
        "self",
        verbose_name="Шаг при неверном выборе",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="fallback_targets",
    )
    is_start = models.BooleanField("Начальный шаг", default=False)

    # ---- Таймаут на ответ ----
    timeout_ms = models.PositiveIntegerField(
        "Таймаут ответа, мс",
        default=0,
        help_text="0 — использовать общий таймаут из настроек. По истечении диалог возвращается в начало.",
    )

    # ---- Ввод значения пользователем (например, возраст) ----
    INPUT_NONE = ""
    INPUT_NUMBER = "number"
    INPUT_TEXT = "text"
    INPUT_KIND_CHOICES = [
        (INPUT_NONE, "Без ввода (обычный шаг)"),
        (INPUT_NUMBER, "Число"),
        (INPUT_TEXT, "Текст"),
    ]

    input_kind = models.CharField(
        "Поле ввода",
        max_length=10,
        choices=INPUT_KIND_CHOICES,
        default=INPUT_NONE,
        blank=True,
    )
    input_label = models.CharField(
        "Подпись поля",
        max_length=200,
        blank=True,
        help_text="Вопрос, который увидит пользователь.",
    )
    input_var = models.CharField(
        "Имя переменной",
        max_length=50,
        blank=True,
        help_text="Например, age — значение сохранится в сессии под этим именем.",
    )
    input_min = models.PositiveIntegerField("Минимум", null=True, blank=True)
    input_max = models.PositiveIntegerField("Максимум", null=True, blank=True)
    input_error = models.CharField(
        "Текст ошибки",
        max_length=300,
        blank=True,
        help_text="Показывается, если значение не прошло проверку.",
    )
    input_next_step = models.ForeignKey(
        "self",
        verbose_name="Шаг после ввода",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="input_sources",
    )

    # ---- Условный переход по значению переменной ----
    CONDITION_CHOICES = [
        ("", "Без условия"),
        ("gte", "больше или равно"),
        ("gt", "больше"),
        ("lte", "меньше или равно"),
        ("lt", " меньше"),
        ("eq", "равно"),
        ("ne", "не равно"),
        ("contains", "содержит"),
        ("empty", "переменная пустая"),
        ("not_empty", "переменная заполнена"),
    ]

    condition_variable = models.CharField("Переменная условия", max_length=50, blank=True)
    condition_operator = models.CharField(
        "Оператор",
        max_length=10,
        choices=CONDITION_CHOICES,
        default="",
        blank=True,
    )
    condition_value = models.CharField("Значение условия", max_length=50, blank=True)
    condition_target = models.ForeignKey(
        "self",
        verbose_name="Шаг при выполнении условия",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="condition_sources",
    )

    class Meta:
        verbose_name = "Шаг диалога"
        verbose_name_plural = "Шаги диалога"
        ordering = ["id"]

    def clean(self):
        super().clean()
        if self.input_kind:
            if not self.input_var:
                raise ValidationError(
                    {"input_var": "Для поля ввода нужно указать имя переменной (например, age)."}
                )
            if not self.input_label:
                raise ValidationError(
                    {"input_label": "Для поля ввода нужен текст вопроса."}
                )
        if self.condition_variable:
            if not self.condition_operator:
                raise ValidationError(
                    {"condition_operator": "Выберите оператор условия."}
                )
            if not self.condition_target_id:
                raise ValidationError(
                    {"condition_target": "Для условия нужно указать целевой шаг."}
                )

    def __str__(self):
        return self.code


class DialogOption(models.Model):
    """Кнопка (вариант ответа) на шаге диалога."""

    ACTION_GOTO = "goto"
    ACTION_BACK = "back"
    ACTION_RESTART = "restart"
    ACTION_END = "end"

    ACTION_CHOICES = [
        (ACTION_GOTO, "Перейти к шагу"),
        (ACTION_BACK, "Назад"),
        (ACTION_RESTART, "Начать заново"),
        (ACTION_END, "Завершить"),
    ]

    step = models.ForeignKey(
        DialogStep,
        verbose_name="Шаг",
        on_delete=models.CASCADE,
        related_name="options",
    )
    label = models.CharField("Подпись кнопки", max_length=200)
    order = models.PositiveIntegerField("Порядок", default=0)
    action = models.CharField("Действие", max_length=10, choices=ACTION_CHOICES)
    target_step = models.ForeignKey(
        DialogStep,
        verbose_name="Целевой шаг",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="targeted_by",
    )

    class Meta:
        verbose_name = "Вариант ответа"
        verbose_name_plural = "Варианты ответа"
        ordering = ["order", "id"]

    def clean(self):
        super().clean()
        if self.action == self.ACTION_GOTO and not self.target_step_id:
            raise ValidationError(
                {"target_step": "Для действия «Перейти к шагу» нужно указать целевой шаг."}
            )
        if self.action != self.ACTION_GOTO and self.target_step_id:
            raise ValidationError(
                {"target_step": "Целевой шаг указывается только для действия «Перейти к шагу»."}
            )

    def __str__(self):
        return f"{self.step.code}: {self.label} [{self.action}]"
