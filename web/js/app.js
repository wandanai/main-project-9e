(function () {
  "use strict";

  const cfg = Object.assign(
    { apiBase: "", askTimeoutMs: 120000, maxQuestionChars: 1000, maxHistoryTurns: 3, suggestions: [] },
    window.CHAT_CONFIG || {}
  );
  const api = window.ChatApi;
  const fmt = window.ChatFormat;

  const el = {
    form: document.getElementById("ask-form"),
    input: document.getElementById("question"),
    send: document.getElementById("send"),
    counter: document.getElementById("counter"),
    main: document.getElementById("main"),
    log: document.getElementById("log"),
    welcome: document.getElementById("welcome"),
    suggestions: document.getElementById("suggest-list"),
    newTopic: document.getElementById("new-topic"),
    statusDot: document.getElementById("status-dot"),
    statusText: document.getElementById("status-text"),
    checkedOn: document.getElementById("checked-on"),
    banner: document.getElementById("status-banner"),
    bannerText: document.getElementById("status-banner-text"),
    retryHealth: document.getElementById("retry-health"),
    pending: document.getElementById("pending"),
    pendingText: document.getElementById("pending-text"),
    pendingTime: document.getElementById("pending-time"),
    cancel: document.getElementById("cancel"),
  };

  const maxChars = Number(cfg.maxQuestionChars) > 0 ? Number(cfg.maxQuestionChars) : 1000;
  const maxHistoryTurns = Number(cfg.maxHistoryTurns) > 0 ? Number(cfg.maxHistoryTurns) : 3;

  const state = {
    history: [],
    pending: null,
    requestSeq: 0,
    messageSeq: 0,
  };

  const prefersReducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- สถานะระบบ ----------

  function setStatus(stateName, text) {
    el.statusDot.dataset.state = stateName;
    el.statusText.textContent = text;
  }

  function showBanner(text) {
    el.bannerText.textContent = text;
    el.banner.hidden = false;
  }

  function hideBanner() {
    el.banner.hidden = true;
  }

  async function refreshHealth() {
    setStatus("checking", "กำลังตรวจสอบ…");
    try {
      const health = await api.getHealth();
      const ok = health.status === "ok";
      setStatus(ok ? "ok" : "degraded", ok ? "พร้อมใช้งาน" : "โหมดจำกัด");
      const checked = fmt.formatThaiDate(health.checked_on);
      if (checked) el.checkedOn.textContent = health.stale ? `${checked} · เกินกำหนดทบทวน` : checked;
      if (ok) {
        hideBanner();
      } else {
        showBanner(
          health.note ||
            "ระบบบางส่วนยังไม่พร้อม คำตอบจากข้อความที่ยืนยันไว้ยังใช้ได้ แต่การค้นเว็บด้วยโมเดลอาจใช้ไม่ได้"
        );
      }
    } catch (error) {
      setStatus("offline", "ยังไม่เชื่อมต่อ");
      showBanner("ยังติดต่อระบบตอบคำถามไม่ได้ ตรวจสอบว่าเซิร์ฟเวอร์ของวิทยาลัยเปิดอยู่ แล้วกดตรวจสอบอีกครั้ง");
    }
  }

  // ---------- เลื่อนจอ ----------

  function scrollToBottom() {
    el.main.scrollTo({ top: el.main.scrollHeight, behavior: prefersReducedMotion() ? "auto" : "smooth" });
  }

  function showConversation() {
    el.welcome.hidden = true;
    el.newTopic.hidden = false;
  }

  // ---------- ข้อความ ----------

  function appendUserMessage(text) {
    const article = document.createElement("article");
    article.className = "msg msg--user";
    const bubble = document.createElement("div");
    bubble.className = "bubble bubble--user";
    bubble.textContent = text;
    article.append(bubble);
    el.log.append(article);
  }

  function createBubbleHead(kind) {
    const head = document.createElement("header");
    head.className = "bubble__head";

    const who = document.createElement("span");
    who.className = "bubble__who";
    who.textContent = "ผู้ช่วย";
    head.append(who);

    const meta = fmt.describeKind(kind);
    if (meta) {
      const badge = document.createElement("span");
      badge.className = `badge badge--${meta.tone}`;
      badge.textContent = meta.label;
      head.append(badge);
    }
    return head;
  }

  function appendBotMessage(result) {
    state.messageSeq += 1;
    const article = document.createElement("article");
    article.className = "msg msg--bot";

    const card = document.createElement("div");
    card.className = "bubble bubble--bot";

    const head = createBubbleHead(result.kind);
    const timing = fmt.formatSecs(result.secs);
    if (timing) {
      const time = document.createElement("span");
      time.className = "bubble__time";
      time.textContent = timing;
      head.append(time);
    }
    card.append(head);
    fmt.renderAnswer(card, result, state.messageSeq);
    article.append(card);
    el.log.append(article);
  }

  function appendErrorMessage(message, onRetry) {
    const article = document.createElement("article");
    article.className = "msg msg--bot";

    const card = document.createElement("div");
    card.className = "bubble bubble--bot bubble--error";

    const head = document.createElement("header");
    head.className = "bubble__head";
    const who = document.createElement("span");
    who.className = "bubble__who";
    who.textContent = "ผู้ช่วย";
    const badge = document.createElement("span");
    badge.className = "badge badge--danger";
    badge.textContent = "ส่งไม่สำเร็จ";
    head.append(who, badge);
    card.append(head);

    const body = document.createElement("div");
    body.className = "bubble__body";
    const paragraph = document.createElement("p");
    paragraph.className = "answer__p";
    paragraph.textContent = message;
    body.append(paragraph);
    card.append(body);

    if (onRetry) {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "btn-retry";
      retry.textContent = "ลองอีกครั้ง";
      retry.addEventListener("click", onRetry);
      card.append(retry);
    }

    article.append(card);
    el.log.append(article);
    return article;
  }

  function appendNotice(text) {
    const notice = document.createElement("p");
    notice.className = "notice";
    notice.textContent = text;
    el.log.append(notice);
  }

  // ---------- ช่องพิมพ์ ----------

  function updateSendState() {
    el.send.disabled = Boolean(state.pending) || el.input.value.trim().length === 0;
  }

  function updateCounter() {
    const length = el.input.value.length;
    const nearLimit = length > maxChars * 0.8;
    el.counter.textContent = nearLimit ? `${length}/${maxChars}` : "";
    if (nearLimit && length >= maxChars) el.counter.dataset.warn = "true";
    else delete el.counter.dataset.warn;
  }

  function autoGrow() {
    const maxHeight = 176;
    el.input.style.height = "auto";
    const height = Math.min(el.input.scrollHeight, maxHeight);
    el.input.style.height = `${height}px`;
    el.input.style.overflowY = el.input.scrollHeight > maxHeight ? "auto" : "hidden";
  }

  function setPending(pending) {
    if (state.pending && state.pending.timer) window.clearInterval(state.pending.timer);
    state.pending = pending;
    el.pending.hidden = !pending;
    if (pending) {
      el.pendingText.textContent = "กำลังค้นหาคำตอบ…";
      el.pendingTime.textContent = "0 วิ";
      pending.timer = window.setInterval(() => {
        const secs = Math.floor((Date.now() - pending.startedAt) / 1000);
        el.pendingTime.textContent = `${secs} วิ`;
      }, 250);
    }
    updateSendState();
  }

  // ---------- ถาม-ตอบ ----------

  async function ask(question, options) {
    if (state.pending) return;
    const retryOf = options && options.retryOf;
    if (retryOf) retryOf.remove();
    else appendUserMessage(question);

    const requestId = ++state.requestSeq;
    showConversation();
    scrollToBottom();

    const controller = new AbortController();
    setPending({ controller, startedAt: Date.now(), timer: null });

    try {
      const result = await api.askQuestion({
        question,
        history: state.history.slice(-maxHistoryTurns),
        signal: controller.signal,
      });
      if (requestId !== state.requestSeq) return;
      appendBotMessage(result);
      state.history = state.history.concat([[question, result.answer]]).slice(-maxHistoryTurns);
    } catch (error) {
      if (requestId !== state.requestSeq) return;
      if (error && error.name === "AbortError") {
        appendNotice("ยกเลิกคำถามนี้แล้ว");
      } else {
        const message = error && error.message ? error.message : "ส่งคำถามไม่สำเร็จ ลองใหม่อีกครั้ง";
        let node = null;
        node = appendErrorMessage(message, () => ask(question, { retryOf: node }));
      }
    } finally {
      if (requestId === state.requestSeq) {
        setPending(null);
        scrollToBottom();
        el.input.focus({ preventScroll: true });
      }
    }
  }

  function submitInput() {
    if (state.pending) return;
    const question = el.input.value.replace(/\s+/gu, " ").trim();
    if (!question) {
      el.input.focus();
      return;
    }
    el.input.value = "";
    autoGrow();
    updateCounter();
    updateSendState();
    ask(question.slice(0, maxChars));
  }

  function startNewTopic() {
    state.requestSeq += 1; // ทิ้งผลของคำถามที่ยังค้างอยู่
    if (state.pending) state.pending.controller.abort();
    setPending(null);
    state.history = [];
    el.log.replaceChildren();
    el.welcome.hidden = false;
    el.newTopic.hidden = true;
    el.input.focus();
    el.main.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
  }

  // ---------- คำถามตัวอย่าง ----------

  function renderSuggestions() {
    const items = Array.isArray(cfg.suggestions) ? cfg.suggestions : [];
    const fragment = document.createDocumentFragment();
    for (const text of items) {
      if (typeof text !== "string" || !text.trim()) continue;
      const li = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip";
      button.textContent = text;
      button.addEventListener("click", () => {
        if (state.pending) return;
        el.input.value = text;
        submitInput();
      });
      li.append(button);
      fragment.append(li);
    }
    el.suggestions.replaceChildren(fragment);
  }

  // ---------- เริ่มทำงาน ----------

  function init() {
    el.input.maxLength = maxChars;
    renderSuggestions();
    updateSendState();
    refreshHealth();

    el.form.addEventListener("submit", (event) => {
      event.preventDefault();
      submitInput();
    });

    el.input.addEventListener("input", () => {
      autoGrow();
      updateCounter();
      updateSendState();
    });

    el.input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || event.shiftKey) return;
      // Enter ที่ใช้ยืนยันตัวอักษรจาก IME (ไทย/จีน/ญี่ปุ่น) ต้องไม่ส่งคำถาม
      if (event.isComposing || event.keyCode === 229) return;
      event.preventDefault();
      submitInput();
    });

    el.cancel.addEventListener("click", () => {
      if (state.pending) state.pending.controller.abort();
    });

    el.newTopic.addEventListener("click", startNewTopic);
    el.retryHealth.addEventListener("click", refreshHealth);

    if (window.matchMedia("(min-width: 768px)").matches) el.input.focus({ preventScroll: true });
  }

  init();
})();
