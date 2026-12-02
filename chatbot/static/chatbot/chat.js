(function () {
  "use strict";

  const chat = document.getElementById("chat");
  const buttons = document.getElementById("buttons");
  const inputArea = document.getElementById("input-area");
  const timerBar = document.getElementById("timer");
  const csrfToken = document.querySelector("#csrf-form input[name=csrfmiddlewaretoken]").value;

  let currentStepCode = null;
  let busy = false;
  let typingNode = null;
  let timerId = null;
  let timerDeadline = null;

  const BOT_AVATAR =
    '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#f2d08a" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' +
    '<ellipse cx="12" cy="5.5" rx="7.5" ry="3"/>' +
    '<path d="M4.5 5.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/>' +
    '<path d="M4.5 11.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/>' +
    "</svg>";

  const USER_AVATAR =
    '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#0b2239" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
    '<circle cx="12" cy="8" r="3.6"/>' +
    '<path d="M4.5 20c0-4 3.4-6.4 7.5-6.4s7.5 2.4 7.5 6.4"/>' +
    "</svg>";

  // ------------------------------------------------------------------ утилиты

  function scrollToBottom() {
    chat.scrollTo({ top: chat.scrollHeight, behavior: "smooth" });
  }

  function postJSON(url, body) {
    return fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
        "X-Requested-With": "XMLHttpRequest",
      },
      body: JSON.stringify(body),
    }).then((response) =>
      response.json().then((data) => {
        if (!response.ok && data && data.ok !== false) {
          throw new Error("HTTP " + response.status);
        }
        return data;
      })
    );
  }

  function makeBubble(isUser, html) {
    const wrapper = document.createElement("div");
    wrapper.className = "msg" + (isUser ? " user" : "");

    const avatar = document.createElement("div");
    avatar.className = "avatar" + (isUser ? " user" : "");
    avatar.innerHTML = isUser ? USER_AVATAR : BOT_AVATAR;
    avatar.setAttribute("aria-hidden", "true");

    const body = document.createElement("div");
    body.className = "bubble";
    if (html) body.innerHTML = html;

    wrapper.appendChild(avatar);
    wrapper.appendChild(body);
    return wrapper;
  }

  function addMessage(isUser, html) {
    const node = makeBubble(isUser, html);
    chat.appendChild(node);
    scrollToBottom();
    return node.querySelector(".bubble");
  }

  function addNotice(text) {
    const node = document.createElement("div");
    node.className = "notice";
    node.textContent = text;
    chat.appendChild(node);
    scrollToBottom();
  }

  function addImage(container, url) {
    if (!url || !container) return;
    const img = document.createElement("img");
    img.src = url;
    img.alt = "Иллюстрация к теме лекции";
    img.loading = "lazy";
    img.addEventListener("error", () => img.remove());
    container.appendChild(img);
  }

  function showTyping() {
    hideTyping();
    const node = makeBubble(false, "");
    const bubble = node.querySelector(".bubble");
    bubble.classList.add("typing-bubble");
    bubble.innerHTML = "<span></span><span></span><span></span>";
    bubble.setAttribute("aria-label", "консультант печатает");
    chat.appendChild(node);
    typingNode = node;
    scrollToBottom();
  }

  function hideTyping() {
    if (typingNode) {
      typingNode.remove();
      typingNode = null;
    }
  }

  function wait(ms) {
    return new Promise((resolve) => setTimeout(resolve, Math.max(0, ms || 0)));
  }

  // ------------------------------------------------------------------ таймер

  function clearTimer() {
    if (timerId) {
      clearInterval(timerId);
      timerId = null;
    }
    timerDeadline = null;
    timerBar.classList.add("d-none");
    timerBar.textContent = "";
  }

  function startTimer(ms) {
    clearTimer();
    if (!ms || ms <= 0) return;

    timerDeadline = Date.now() + ms;
    timerBar.classList.remove("d-none");

    const tick = () => {
      const left = Math.max(0, timerDeadline - Date.now());
      const total = Math.ceil(left / 1000);
      const minutes = String(Math.floor(total / 60)).padStart(2, "0");
      const seconds = String(total % 60).padStart(2, "0");
      timerBar.textContent = "⏳ Ответьте в течение " + minutes + ":" + seconds;
      timerBar.classList.toggle("timer-urgent", total <= 15);
      if (left <= 0) {
        clearTimer();
        onTimeout();
      }
    };

    tick();
    timerId = setInterval(tick, 1000);
  }

  async function onTimeout() {
    if (busy) return;
    busy = true;
    showTyping();
    try {
      const data = await postJSON("/api/start/", { timed_out: true });
      await wait(data.step ? data.step.delay_ms : 0);
      hideTyping();
      chat.innerHTML = "";
      typingNode = null;
      addNotice(data.text || "⏳ Время ответа истекло — начнём заново.");
      if (data.greeting) {
        addImage(addMessage(false, data.greeting.text), data.greeting.image_url);
      }
      renderStep(data.step);
    } catch (error) {
      hideTyping();
      addNotice("⚠️ Не удалось перезапустить диалог. Обновите страницу.");
    } finally {
      busy = false;
    }
  }

  // ------------------------------------------------------------------ ввод

  function renderInput(spec) {
    inputArea.innerHTML = "";
    if (!spec) return;

    const form = document.createElement("form");
    form.className = "input-row";

    const label = document.createElement("label");
    label.className = "input-label";
    label.textContent = spec.label || "Ваш ответ";

    const field = document.createElement("input");
    field.type = spec.kind === "number" ? "number" : "text";
    field.className = "form-control";
    field.name = "value";
    field.placeholder = spec.kind === "number" ? "Например, 25" : "Введите значение";
    field.required = true;
    if (spec.kind === "number") {
      if (spec.min !== null && spec.min !== undefined) field.min = spec.min;
      if (spec.max !== null && spec.max !== undefined) field.max = spec.max;
    }

    const submit = document.createElement("button");
    submit.type = "submit";
    submit.className = "btn btn-choose btn-accent";
    submit.textContent = "Ответить";

    const error = document.createElement("div");
    error.className = "input-error d-none";

    field.addEventListener("input", () => {
      error.classList.add("d-none");
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (busy) return;
      busy = true;
      submit.disabled = true;
      field.disabled = true;
      error.classList.add("d-none");

      const value = field.value.trim();
      addMessage(true, spec.label + ": " + value);
      showTyping();

      try {
        const data = await postJSON("/api/input/", {
          step_code: currentStepCode,
          value: value,
        });
        await wait(data.step ? data.step.delay_ms : 0);
        hideTyping();
        inputArea.innerHTML = "";
        if (!data.ok) {
          error.textContent = data.error || "Некорректное значение.";
          error.classList.remove("d-none");
          submit.disabled = false;
          field.disabled = false;
          field.focus();
          return;
        }
        handleResponse(data);
      } catch (error) {
        hideTyping();
        error.textContent = "Ошибка связи. Попробуйте ещё раз.";
        error.classList.remove("d-none");
        submit.disabled = false;
        field.disabled = false;
      } finally {
        busy = false;
      }
    });

    form.appendChild(label);
    form.appendChild(field);
    form.appendChild(submit);
    form.appendChild(error);
    inputArea.appendChild(form);
    field.focus();
  }

  // ------------------------------------------------------------------ рендеринг

  function renderStep(step) {
    const bubble = addMessage(false, step.text);
    addImage(bubble, step.image_url);

    if (step.blocked_reason) {
      const note = document.createElement("div");
      note.className = "input-error mt-2";
      note.textContent = step.blocked_reason;
      bubble.appendChild(note);
    }

    if (step.is_final && step.google_form_url) {
      const link = document.createElement("a");
      link.href = step.google_form_url;
      link.target = "_blank";
      link.rel = "noopener";
      link.className = "survey-btn";
      link.textContent = "📝 Заполнить анкету (Google Форма)";
      bubble.appendChild(link);
    }

    currentStepCode = step.step_code || currentStepCode;
    renderButtons(step.options || []);
    renderInput(step.input);
    startTimer(step.timeout_ms);
  }

  function renderButtons(options) {
    buttons.innerHTML = "";
    options.forEach((option) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-choose";
      button.textContent = option.label;
      button.addEventListener("click", () => choose(option));
      buttons.appendChild(button);
    });
  }

  async function choose(option) {
    if (busy) return;
    busy = true;
    clearTimer();

    addMessage(true, option.label);
    buttons.innerHTML = "";
    showTyping();

    try {
      const data = await postJSON("/api/choose/", {
        step_code: currentStepCode,
        option_id: option.id === null || option.id === undefined ? null : option.id,
      });
      await wait(data.step ? data.step.delay_ms : 0);
      hideTyping();
      handleResponse(data);
    } catch (error) {
      hideTyping();
      addMessage(false, "⚠️ Кажется, связь с «дата-банком» прервалась. Попробуйте обновить страницу.");
    } finally {
      busy = false;
    }
  }

  function handleResponse(data) {
    if (!data || !data.ok) {
      addMessage(false, "⚠️ " + ((data && data.error) || "Неизвестная ошибка сервера."));
      return;
    }

    if (data.result === "end") {
      clearTimer();
      inputArea.innerHTML = "";
      addMessage(false, data.text || "");
      buttons.innerHTML = "";
      return;
    }

    if (data.result === "restart") {
      clearTimer();
      chat.innerHTML = "";
      typingNode = null;
      if (data.text) addNotice(data.text);
      if (data.greeting) {
        addImage(addMessage(false, data.greeting.text), data.greeting.image_url);
      }
      renderStep(data.step);
      return;
    }

    if (data.step) {
      renderStep(data.step);
    }
  }

  async function start() {
    if (busy) return;
    busy = true;
    clearTimer();
    chat.innerHTML = "";
    buttons.innerHTML = "";
    inputArea.innerHTML = "";
    typingNode = null;
    showTyping();

    try {
      const data = await postJSON("/api/start/", {});
      await wait(data.step ? data.step.delay_ms : 0);
      hideTyping();
      if (!data.ok) {
        addMessage(false, "⚠️ " + (data.error || "Сценарий не загружен."));
        return;
      }
      if (data.greeting) {
        addImage(addMessage(false, data.greeting.text), data.greeting.image_url);
      }
      renderStep(data.step);
    } catch (error) {
      hideTyping();
      addMessage(false, "⚠️ Не удалось начать диалог. Проверьте, что сервер запущен.");
    } finally {
      busy = false;
    }
  }

  document.getElementById("restart-top").addEventListener("click", start);

  start();
})();
