import json
import time

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from .models import DialogOption, DialogStep, Greeting

SESSION_HISTORY_KEY = "history"
SESSION_CURRENT_KEY = "current_step"
SESSION_VARS_KEY = "vars"
SESSION_DEADLINE_KEY = "deadline"

GENERIC_FALLBACK_TEXT = (
    "🤔 Хмм, кажется, мы вышли за пределы моего реестра операций. "
    "Такой запрос в банковской выписке не значится. "
    "Давайте вернёмся к началу — нажмите «Начать заново». 🔄"
)

TIMEOUT_TEXT = (
    "⏳ Время ответа истекло. Операционный день закрыт — "
    "начинаем разговор с самого начала. 🔄"
)

END_TEXT = (
    "🏦 Спасибо за визит в наш «дата-банк»! Остаток на счёте знаний только растёт. "
    "До встречи! 👋"
)


# --------------------------------------------------------------------------- helpers


def _start_step() -> DialogStep | None:
    step = DialogStep.objects.filter(is_start=True).order_by("id").first()
    if step is None:
        step = DialogStep.objects.order_by("id").first()
    return step


def _options_payload(step: DialogStep) -> list[dict]:
    return [
        {
            "id": option.id,
            "label": option.label,
            "action": option.action,
        }
        for option in step.options.select_related("target_step").order_by("order", "id")
    ]


def _variables(request) -> dict:
    return dict(request.session.get(SESSION_VARS_KEY, {}))


def _timeout_ms(step: DialogStep) -> int:
    if step.timeout_ms:
        return step.timeout_ms
    return int(getattr(settings, "DIALOG_TIMEOUT_MS", 0))


def _step_payload(step: DialogStep, request=None) -> dict:
    payload = {
        "step_code": step.code,
        "text": step.bot_text,
        "image_url": step.image_url,
        "delay_ms": step.delay_ms,
        "is_final": step.is_final,
        "google_form_url": step.google_form_url,
        "options": _options_payload(step),
        "timeout_ms": _timeout_ms(step),
        "input": None,
    }

    if step.input_kind:
        payload["input"] = {
            "kind": step.input_kind,
            "label": step.input_label,
            "min": step.input_min,
            "max": step.input_max,
            "error": step.input_error,
        }

    # Гейт: анкета недоступна, если возраст меньше минимального
    min_age = int(getattr(settings, "SURVEY_MIN_AGE", 0) or 0)
    if payload["google_form_url"] and min_age and request is not None:
        age = _variables(request).get("age")
        if age is not None and str(age).strip().isdigit() and int(age) < min_age:
            payload["google_form_url"] = ""
            payload["blocked_reason"] = (
                f"Анкета доступна только с {min_age} лет — укажите возраст заново."
            )

    return payload


def _random_greeting() -> dict | None:
    greeting = Greeting.objects.filter(is_active=True).order_by("?").first()
    if greeting is None:
        return None
    return {"text": greeting.text, "image_url": greeting.image_url}


def _history(request) -> list[str]:
    return list(request.session.get(SESSION_HISTORY_KEY, []))


def _push_history(request, step_code: str) -> None:
    history = _history(request)
    history.append(step_code)
    request.session[SESSION_HISTORY_KEY] = history


def _reset_session(request) -> None:
    request.session[SESSION_HISTORY_KEY] = []
    request.session.pop(SESSION_CURRENT_KEY, None)
    request.session.pop(SESSION_DEADLINE_KEY, None)


def _set_deadline(request, step: DialogStep) -> None:
    timeout = _timeout_ms(step)
    if timeout:
        request.session[SESSION_DEADLINE_KEY] = time.time() + timeout / 1000
    else:
        request.session.pop(SESSION_DEADLINE_KEY, None)


def _is_expired(request) -> bool:
    deadline = request.session.get(SESSION_DEADLINE_KEY)
    return bool(deadline) and time.time() > deadline


def _numbers(value) -> tuple[float | None, float | None]:
    try:
        return float(value), None
    except (TypeError, ValueError):
        return None, None


def _evaluate_condition(step: DialogStep, variables: dict) -> bool:
    """Проверяет условие шага по значению переменной из сессии."""
    name = step.condition_variable
    if not name or not step.condition_operator:
        return False

    value = variables.get(name)
    operator = step.condition_operator
    target = step.condition_value

    if operator == "empty":
        return value in (None, "")
    if operator == "not_empty":
        return value not in (None, "")
    if value is None:
        return False

    left_number, _ = _numbers(value)
    right_number, _ = _numbers(target)
    numeric = left_number is not None and right_number is not None

    if operator == "eq":
        return (numeric and left_number == right_number) or str(value) == str(target)
    if operator == "ne":
        return not (
            (numeric and left_number == right_number) or str(value) == str(target)
        )
    if operator == "gte":
        return numeric and left_number >= right_number
    if operator == "gt":
        return numeric and left_number > right_number
    if operator == "lte":
        return numeric and left_number <= right_number
    if operator == "lt":
        return numeric and left_number < right_number
    if operator == "contains":
        return str(target) in str(value)
    return False


# --------------------------------------------------------------------------- views


@require_GET
def index(request):
    return render(request, "chatbot/chat.html")


@require_POST
def api_start(request):
    """Сбрасывает навигацию диалога и отдаёт приветствие и первый шаг."""
    payload = _read_json(request)
    timed_out = bool(payload.get("timed_out"))

    _reset_session(request)
    start = _start_step()
    if start is None:
        return JsonResponse(
            {
                "ok": False,
                "error": "Сценарий не загружен. Выполните: python manage.py load_scenario",
            },
            status=503,
        )
    request.session[SESSION_CURRENT_KEY] = start.code
    _set_deadline(request, start)
    return JsonResponse(
        {
            "ok": True,
            "result": "restart" if timed_out else "step",
            "timed_out": timed_out,
            "text": TIMEOUT_TEXT if timed_out else "",
            "greeting": _random_greeting(),
            "step": _step_payload(start, request),
        }
    )


@require_POST
def api_choose(request):
    """Обрабатывает нажатие кнопки и возвращает следующий шаг."""
    payload = _read_json(request)
    step_code = payload.get("step_code") or ""
    option_id = payload.get("option_id")

    current = _current_step(request)

    if _is_expired(request):
        return _restart_response(request, timed_out=True)

    option = None
    if option_id is not None:
        option = (
            DialogOption.objects.filter(pk=option_id, step=current)
            .select_related("target_step")
            .first()
        )

    if option is None:
        if option_id is None:
            return _restart_response(request)
        return _fallback_response(request, current)

    if option.action == DialogOption.ACTION_GOTO:
        target = option.target_step or current.fallback_step or current
        return _goto(request, current, target)

    if option.action == DialogOption.ACTION_BACK:
        return _back(request, current)

    if option.action == DialogOption.ACTION_RESTART:
        return _restart_response(request)

    # ACTION_END
    _reset_session(request)
    return JsonResponse({"ok": True, "result": "end", "text": END_TEXT})


@require_POST
def api_input(request):
    """Принимает значение, введённое пользователем (например, возраст)."""
    payload = _read_json(request)
    current = _current_step(request)
    if current is None:
        return JsonResponse(
            {"ok": False, "error": "Сценарий не загружен. Выполните load_scenario."},
            status=503,
        )

    if _is_expired(request):
        return _restart_response(request, timed_out=True)

    if not current.input_kind:
        return _fallback_response(request, current)

    raw_value = payload.get("value")
    value = "" if raw_value is None else str(raw_value).strip()

    if not value:
        return JsonResponse(
            {
                "ok": False,
                "error": current.input_error or "Введите значение.",
            },
            status=400,
        )

    if current.input_kind == DialogStep.INPUT_NUMBER:
        number, _ = _numbers(value)
        if number is None:
            return JsonResponse(
                {
                    "ok": False,
                    "error": current.input_error or "Введите число.",
                },
                status=400,
            )
        if current.input_min is not None and number < current.input_min:
            return JsonResponse(
                {
                    "ok": False,
                    "error": current.input_error or f"Минимальное значение — {current.input_min}.",
                },
                status=400,
            )
        if current.input_max is not None and number > current.input_max:
            return JsonResponse(
                {
                    "ok": False,
                    "error": current.input_error or f"Максимальное значение — {current.input_max}.",
                },
                status=400,
            )
        value = str(int(number)) if float(number).is_integer() else str(number)

    variables = _variables(request)
    variables[current.input_var] = value
    request.session[SESSION_VARS_KEY] = variables

    target = None
    if _evaluate_condition(current, variables) and current.condition_target_id:
        target = current.condition_target
    elif current.input_next_step_id:
        target = current.input_next_step
    else:
        first_goto = current.options.filter(action=DialogOption.ACTION_GOTO).first()
        target = first_goto.target_step if first_goto else None

    if target is None:
        return _fallback_response(request, current)

    return _goto(request, current, target)


# --------------------------------------------------------------------------- internals


def _read_json(request) -> dict:
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _current_step(request) -> DialogStep:
    code = request.session.get(SESSION_CURRENT_KEY)
    current = DialogStep.objects.filter(code=code).first() if code else None
    if current is None:
        current = _start_step()
    if current is None:
        raise DialogStep.DoesNotExist
    return current


def _goto(request, current: DialogStep, target: DialogStep) -> JsonResponse:
    _push_history(request, current.code)
    request.session[SESSION_CURRENT_KEY] = target.code
    _set_deadline(request, target)
    return JsonResponse(
        {"ok": True, "result": "step", "step": _step_payload(target, request)}
    )


def _back(request, current: DialogStep) -> JsonResponse:
    history = _history(request)
    previous = None
    if history:
        previous_code = history.pop()
        request.session[SESSION_HISTORY_KEY] = history
        previous = DialogStep.objects.filter(code=previous_code).first()
    if previous is None:
        previous = _start_step() or current
    request.session[SESSION_CURRENT_KEY] = previous.code
    _set_deadline(request, previous)
    return JsonResponse(
        {"ok": True, "result": "step", "step": _step_payload(previous, request)}
    )


def _fallback_response(request, current: DialogStep) -> JsonResponse:
    if current.fallback_step_id:
        return _goto(request, current, current.fallback_step)
    return JsonResponse(
        {
            "ok": True,
            "result": "fallback",
            "step": {
                "step_code": current.code,
                "text": GENERIC_FALLBACK_TEXT,
                "image_url": "",
                "delay_ms": 400,
                "is_final": False,
                "google_form_url": "",
                "timeout_ms": 0,
                "input": None,
                "options": [
                    {"id": None, "label": "🔄 Начать заново", "action": "restart"}
                ],
            },
        }
    )


def _restart_response(request, timed_out: bool = False) -> JsonResponse:
    _reset_session(request)
    start = _start_step()
    if start is None:
        return JsonResponse({"ok": False, "error": "Сценарий не загружен."}, status=503)
    request.session[SESSION_CURRENT_KEY] = start.code
    _set_deadline(request, start)
    return JsonResponse(
        {
            "ok": True,
            "result": "restart",
            "timed_out": timed_out,
            "text": TIMEOUT_TEXT if timed_out else "",
            "greeting": _random_greeting(),
            "step": _step_payload(start, request),
        }
    )
