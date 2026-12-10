/**
 * Chowaniak AI Assistant — встраиваемый чат-виджет.
 *
 * Подключение на любой сайт одной строкой:
 *   <script src="https://<api-host>/widget.js" defer></script>
 *
 * Необязательные data-атрибуты:
 *   data-api="https://<api-host>"   — адрес API (по умолчанию тот же, откуда загружен скрипт)
 *   data-lang="uk|ru|pl"            — язык интерфейса (по умолчанию из URL: /uk, /ru, иначе <html lang>)
 *   data-position="right|left"      — угол экрана (по умолчанию right)
 *   data-open="true"                — открыть чат сразу
 *
 * Без зависимостей и сборки. Стили изолированы через Shadow DOM, чтобы CSS сайта
 * не ломал виджет, а CSS виджета не ломал сайт.
 */
(function () {
  "use strict";

  if (window.ChowaniakWidget) return; // защита от двойного подключения

  var script = document.currentScript;
  var dataset = (script && script.dataset) || {};
  var API_BASE = (dataset.api || (script ? new URL(script.src).origin : "")).replace(/\/$/, "");
  var POSITION = dataset.position === "left" ? "left" : "right";
  var STORAGE_KEY = "chowaniak-widget:v1";
  var REQUEST_TIMEOUT_MS = 120000; // локальная модель на ноутбуке может думать долго
  var PHONE = "+48 727 777 775";

  var TEXTS = {
    uk: {
      title: "Асистент Chowaniak",
      subtitle: "Відповідаю за матеріалами сайту",
      greeting:
        "Вітаю! Я асистент Centrum Edukacyjne Chowaniak. Запитайте про курси польської, державні іспити та telc, вступ до ВНЗ чи присяжні переклади.",
      placeholder: "Напишіть питання…",
      send: "Надіслати",
      sources: "Джерела:",
      typing: "Асистент пише…",
      call: "Зателефонувати",
      register: "Записатися",
      open: "Відкрити чат",
      close: "Закрити чат",
      clear: "Очистити",
      errorShort: "Питання має бути від 2 до 1000 символів.",
      errorDown: "Асистент тимчасово недоступний. Зателефонуйте нам: " + PHONE,
      errorTimeout: "Відповідь затягнулася. Спробуйте ще раз або зателефонуйте: " + PHONE,
      faq: [
        "Скільки коштує іспит B1?",
        "Коли найближчий державний іспит?",
        "Як записатися на іспит telc з польської?",
        "Скільки коштує присяжний переклад?",
      ],
      registerUrl: "https://chowaniak-school.pl/uk/page/rejestracja-online",
    },
    ru: {
      title: "Ассистент Chowaniak",
      subtitle: "Отвечаю по материалам сайта",
      greeting:
        "Здравствуйте! Я ассистент Centrum Edukacyjne Chowaniak. Спросите о курсах польского, государственных экзаменах и telc, поступлении в вузы или присяжных переводах.",
      placeholder: "Напишите вопрос…",
      send: "Отправить",
      sources: "Источники:",
      typing: "Ассистент печатает…",
      call: "Позвонить",
      register: "Записаться",
      open: "Открыть чат",
      close: "Закрыть чат",
      clear: "Очистить",
      errorShort: "Вопрос должен быть от 2 до 1000 символов.",
      errorDown: "Ассистент временно недоступен. Позвоните нам: " + PHONE,
      errorTimeout: "Ответ занял слишком много времени. Попробуйте ещё раз или позвоните: " + PHONE,
      faq: [
        "Сколько стоит экзамен B1?",
        "Когда ближайший государственный экзамен?",
        "Как записаться на экзамен telc по польскому?",
        "Сколько стоит присяжный перевод?",
      ],
      registerUrl: "https://chowaniak-school.pl/ru/page/rejestracja-online",
    },
    pl: {
      title: "Asystent Chowaniak",
      subtitle: "Odpowiadam na podstawie strony",
      greeting:
        "Dzień dobry! Jestem asystentem Centrum Edukacyjnego Chowaniak. Zapytaj o kursy polskiego, egzaminy państwowe i telc, rekrutację na studia lub tłumaczenia przysięgłe.",
      placeholder: "Napisz pytanie…",
      send: "Wyślij",
      sources: "Źródła:",
      typing: "Asystent pisze…",
      call: "Zadzwoń",
      register: "Zapisz się",
      open: "Otwórz czat",
      close: "Zamknij czat",
      clear: "Wyczyść",
      errorShort: "Pytanie musi mieć od 2 do 1000 znaków.",
      errorDown: "Asystent jest chwilowo niedostępny. Zadzwoń do nas: " + PHONE,
      errorTimeout: "Odpowiedź trwa zbyt długo. Spróbuj ponownie lub zadzwoń: " + PHONE,
      faq: [
        "Ile kosztuje egzamin B1?",
        "Kiedy jest najbliższy egzamin państwowy?",
        "Jak zapisać się na egzamin telc z polskiego?",
        "Ile kosztuje tłumaczenie przysięgłe?",
      ],
      registerUrl: "https://chowaniak-school.pl/page/rejestracja-online",
    },
  };

  function detectPageLanguage() {
    if (TEXTS[dataset.lang]) return dataset.lang;
    var prefix = window.location.pathname.split("/")[1];
    if (TEXTS[prefix]) return prefix;
    var htmlLang = (document.documentElement.lang || "").slice(0, 2).toLowerCase();
    return TEXTS[htmlLang] ? htmlLang : "uk";
  }

  var LANG = detectPageLanguage();
  var T = TEXTS[LANG];

  // ---------- state ----------

  var state = loadState();

  function loadState() {
    try {
      var saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "null");
      if (saved && Array.isArray(saved.messages)) return saved;
    } catch (e) {
      /* sessionStorage недоступен (приватный режим) — начинаем с чистого листа */
    }
    return { open: dataset.open === "true", messages: [] };
  }

  function saveState() {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) {
      /* не критично */
    }
  }

  // ---------- DOM helpers ----------

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "className") node.className = attrs[key];
      else if (key === "text") node.textContent = attrs[key];
      else if (key.indexOf("on") === 0) node.addEventListener(key.slice(2), attrs[key]);
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) {
      if (child) node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    });
    return node;
  }

  var URL_PATTERN = /(https?:\/\/[^\s)]+[^\s).,;:!?])/g;

  // Ответ модели — недоверенный текст: никакого innerHTML, только текстовые узлы и <a>.
  function linkify(text) {
    var fragment = document.createDocumentFragment();
    text.split(URL_PATTERN).forEach(function (part, index) {
      if (index % 2 === 1) {
        fragment.appendChild(el("a", { href: part, target: "_blank", rel: "noopener noreferrer", text: part }));
      } else if (part) {
        fragment.appendChild(document.createTextNode(part));
      }
    });
    return fragment;
  }

  // ---------- styles ----------

  var STYLES = [
    ":host { all: initial; }",
    "* { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }",
    ".launcher { position: fixed; bottom: 20px; " + POSITION + ": 20px; width: 60px; height: 60px; border-radius: 50%;",
    "  border: none; cursor: pointer; background: #e5326f; color: #fff; box-shadow: 0 6px 20px rgba(0,0,0,.25);",
    "  display: flex; align-items: center; justify-content: center; z-index: 2147483646; transition: transform .15s; }",
    ".launcher:hover { transform: scale(1.06); } .launcher:active { transform: scale(.96); }",
    ".launcher svg { width: 28px; height: 28px; }",
    ".panel { position: fixed; bottom: 92px; " + POSITION + ": 20px; width: 380px; max-width: calc(100vw - 24px);",
    "  height: 600px; max-height: calc(100vh - 120px); background: #fff; border-radius: 16px;",
    "  box-shadow: 0 12px 40px rgba(0,0,0,.25); display: flex; flex-direction: column; overflow: hidden;",
    "  z-index: 2147483647; color: #1d1d1f; font-size: 14px; line-height: 1.45; }",
    ".panel[hidden] { display: none; }",
    ".header { background: #e5326f; color: #fff; padding: 14px 16px; display: flex; align-items: center; gap: 8px; }",
    ".header-text { flex: 1; } .title { font-weight: 600; font-size: 15px; } .subtitle { font-size: 12px; opacity: .85; }",
    ".icon-btn { background: transparent; border: none; color: #fff; cursor: pointer; font-size: 12px; padding: 6px; border-radius: 6px; }",
    ".icon-btn:hover { background: rgba(255,255,255,.15); }",
    ".messages { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 10px; background: #f6f6f8; }",
    ".msg { max-width: 85%; padding: 10px 12px; border-radius: 14px; white-space: pre-wrap; word-wrap: break-word; }",
    ".msg a { color: inherit; text-decoration: underline; word-break: break-all; }",
    ".bot { align-self: flex-start; background: #fff; border: 1px solid #e6e6ea; border-bottom-left-radius: 4px; }",
    ".user { align-self: flex-end; background: #e5326f; color: #fff; border-bottom-right-radius: 4px; }",
    ".error { align-self: flex-start; background: #fff4f4; border: 1px solid #f3c2c2; color: #8a1c1c; }",
    ".typing { align-self: flex-start; color: #6b6b73; font-size: 13px; font-style: italic; }",
    ".sources { margin-top: 8px; padding-top: 8px; border-top: 1px solid #eee; font-size: 12px; white-space: normal; }",
    ".sources-label { color: #6b6b73; margin-bottom: 4px; }",
    ".sources a { display: block; color: #c0225a; text-decoration: none; margin: 2px 0; word-break: normal; }",
    ".sources a:hover { text-decoration: underline; }",
    ".chips { display: flex; flex-wrap: wrap; gap: 6px; }",
    ".chip { background: #fff; border: 1px solid #e5326f; color: #c0225a; border-radius: 999px; padding: 6px 10px;",
    "  font-size: 12px; cursor: pointer; text-align: left; }",
    ".chip:hover { background: #fdeef3; }",
    ".actions { display: flex; gap: 8px; padding: 8px 12px 0; background: #fff; }",
    ".action { flex: 1; text-align: center; font-size: 12px; padding: 7px; border-radius: 8px; border: 1px solid #e6e6ea;",
    "  color: #1d1d1f; text-decoration: none; }",
    ".action:hover { background: #f6f6f8; }",
    "form { display: flex; gap: 8px; padding: 10px 12px 12px; background: #fff; }",
    "textarea { flex: 1; resize: none; border: 1px solid #d9d9de; border-radius: 10px; padding: 9px 10px; font-size: 14px;",
    "  height: 40px; max-height: 120px; outline: none; color: #1d1d1f; background: #fff; }",
    "textarea:focus { border-color: #e5326f; }",
    ".send { background: #e5326f; color: #fff; border: none; border-radius: 10px; padding: 0 14px; cursor: pointer; font-size: 14px; }",
    ".send:disabled { opacity: .5; cursor: default; }",
    "@media (max-width: 480px) { .panel { " + POSITION + ": 12px; bottom: 84px; height: calc(100vh - 100px); } }",
    "@media (prefers-reduced-motion: reduce) { .launcher { transition: none; } }",
  ].join("\n");

  var CHAT_ICON =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>';
  var CLOSE_ICON =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">' +
    '<path d="M18 6 6 18M6 6l12 12"/></svg>';

  // ---------- UI ----------

  var host = el("div", { id: "chowaniak-widget" });
  var root = host.attachShadow({ mode: "open" });
  root.appendChild(el("style", { text: STYLES }));

  var launcher = el("button", { className: "launcher", type: "button", "aria-label": T.open });
  var messagesBox = el("div", { className: "messages", role: "log", "aria-live": "polite" });
  var textarea = el("textarea", { placeholder: T.placeholder, rows: "1", maxlength: "1000", "aria-label": T.placeholder });
  var sendButton = el("button", { className: "send", type: "submit", text: T.send });
  var form = el("form", {}, [textarea, sendButton]);

  var panel = el("div", { className: "panel", role: "dialog", "aria-label": T.title }, [
    el("div", { className: "header" }, [
      el("div", { className: "header-text" }, [
        el("div", { className: "title", text: T.title }),
        el("div", { className: "subtitle", text: T.subtitle }),
      ]),
      el("button", { className: "icon-btn", type: "button", text: T.clear, onclick: clearChat }),
      el("button", { className: "icon-btn", type: "button", "aria-label": T.close, text: "✕", onclick: toggle }),
    ]),
    messagesBox,
    el("div", { className: "actions" }, [
      el("a", { className: "action", href: "tel:" + PHONE.replace(/\s/g, ""), text: "📞 " + T.call }),
      el("a", { className: "action", href: T.registerUrl, target: "_blank", rel: "noopener noreferrer", text: "✍️ " + T.register }),
    ]),
    form,
  ]);

  root.appendChild(panel);
  root.appendChild(launcher);

  launcher.addEventListener("click", toggle);
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    ask(textarea.value);
  });
  textarea.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      ask(textarea.value);
    }
  });

  var pending = false;

  function renderLauncher() {
    launcher.innerHTML = state.open ? CLOSE_ICON : CHAT_ICON; // статичные SVG-константы, не пользовательский ввод
    launcher.setAttribute("aria-label", state.open ? T.close : T.open);
    panel.hidden = !state.open;
  }

  function renderMessage(message) {
    if (message.role === "user") return el("div", { className: "msg user", text: message.text });
    if (message.role === "error") return el("div", { className: "msg error", text: message.text });

    var bubble = el("div", { className: "msg bot" }, [linkify(message.text)]);
    if (message.sources && message.sources.length) {
      var list = el("div", { className: "sources" }, [el("div", { className: "sources-label", text: T.sources })]);
      message.sources.forEach(function (source) {
        list.appendChild(el("a", { href: source.url, target: "_blank", rel: "noopener noreferrer", text: "↗ " + source.title }));
      });
      bubble.appendChild(list);
    }
    return bubble;
  }

  function render() {
    renderLauncher();
    messagesBox.textContent = "";
    messagesBox.appendChild(renderMessage({ role: "bot", text: T.greeting })); // статичное приветствие, без LLM

    if (!state.messages.length) {
      var chips = el("div", { className: "chips" });
      T.faq.forEach(function (question) {
        chips.appendChild(el("button", { className: "chip", type: "button", text: question, onclick: function () { ask(question); } }));
      });
      messagesBox.appendChild(chips);
    }

    state.messages.forEach(function (message) {
      messagesBox.appendChild(renderMessage(message));
    });
    if (pending) messagesBox.appendChild(el("div", { className: "typing", text: T.typing }));

    sendButton.disabled = pending;
    messagesBox.scrollTop = messagesBox.scrollHeight;
  }

  function toggle() {
    state.open = !state.open;
    saveState();
    render();
    if (state.open) textarea.focus();
  }

  function clearChat() {
    state.messages = [];
    saveState();
    render();
  }

  function errorText(status) {
    if (status === 422) return T.errorShort;
    if (status === "timeout") return T.errorTimeout;
    return T.errorDown;
  }

  function ask(rawQuestion) {
    var question = (rawQuestion || "").trim();
    if (pending || !question) return;
    if (question.length < 2 || question.length > 1000) {
      state.messages.push({ role: "error", text: T.errorShort });
      return render();
    }

    textarea.value = "";
    state.messages.push({ role: "user", text: question });
    pending = true;
    saveState();
    render();

    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, REQUEST_TIMEOUT_MS);

    fetch(API_BASE + "/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: question, page_language: LANG }),
      signal: controller.signal,
    })
      .then(function (response) {
        if (!response.ok) throw { status: response.status };
        return response.json();
      })
      .then(function (data) {
        state.messages.push({ role: "bot", text: data.answer, sources: data.sources || [] });
      })
      .catch(function (error) {
        var status = error && error.name === "AbortError" ? "timeout" : error && error.status;
        if (window.console) console.warn("[Chowaniak widget] request failed", error);
        state.messages.push({ role: "error", text: errorText(status) });
      })
      .then(function () {
        clearTimeout(timer);
        pending = false;
        saveState();
        render();
      });
  }

  function mount() {
    document.body.appendChild(host);
    render();
  }

  if (document.body) mount();
  else document.addEventListener("DOMContentLoaded", mount);

  window.ChowaniakWidget = {
    open: function () { if (!state.open) toggle(); },
    close: function () { if (state.open) toggle(); },
    ask: function (question) { if (!state.open) toggle(); ask(question); },
  };
})();
