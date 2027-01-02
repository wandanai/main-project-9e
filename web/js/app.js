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

  function appendBotMessage(result, question) {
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

    // คำถามเรื่องสถานที่: แสดงแผนที่นำทางพร้อมเส้นทางในคำตอบเลย
    // (ถ้าตึกนั้นยังไม่มีตำแหน่งในแผนที่ หรือยังไม่มีเส้นทาง ให้ปุ่มเปิดผังวิทยาลัยแทน)
    if (result.kind === "location") {
      const destination = mapDestination(result.answer, question);
      if (destination) appendMapCard(card, destination);
      else appendMapFallback(card);
    } else if (result.kind === "no-route") {
      appendMapFallback(card);
    }

    article.append(card);
    el.log.append(article);
  }

  // ---------- แผนที่นำทางในคำตอบ ----------

  const START_ID = 14; // ป้อมยาม

  function mapDestination(answer, question) {
    const map = window.CAMPUS_MAP;
    const api = window.CampusMap;
    if (!map || !api) return null;

    const text = String(answer || "");
    const ask = String(question || "");

    const roomMatch =
      /ห้อง\s*(\d{3})(?!\d)/.exec(text) ||
      /ห้อง(?:เรียน)?\s*(?:ที่\s*|เลข\s*)?(\d{3})(?!\d)/.exec(ask) ||
      /^\s*(\d{3})\s*(?=อยู่|ไป|ตึกไหน|อาคารไหน|ชั้นไหน|คือห้อง)/.exec(ask);
    if (roomMatch) {
      const room = api.checkRoom(roomMatch[1]);
      if (room.ok) return { building: room.building, room: roomMatch[1] };
    }

    const buildingMatch =
      /คือหมายเลข\s*(\d{1,2})/.exec(text) ||
      /(?:อาคาร|ตึก)\s*(?:ที่\s*|หมายเลข\s*|เลข\s*)?(\d{1,2})(?!\d)/.exec(ask);
    if (buildingMatch) {
      const building = Number(buildingMatch[1]);
      if (Number.isInteger(building) && Object.prototype.hasOwnProperty.call(map.names, building)) {
        return { building, room: "" };
      }
    }
    return null;
  }

  function appendMapCard(card, destination) {
    const map = window.CAMPUS_MAP;
    const target = destination.room ? `ห้อง ${destination.room}` : `ตึก ${destination.building}`;

    const section = document.createElement("section");
    section.className = "mapcard";
    section.setAttribute("aria-label", "แผนที่นำทาง");

    const head = document.createElement("div");
    head.className = "mapcard__head";
    const title = document.createElement("span");
    title.className = "mapcard__title";
    title.textContent = "แผนที่นำทาง";
    const route = document.createElement("span");
    route.className = "mapcard__route";
    route.textContent = `${map.names[START_ID]} → ${target}`;
    head.append(title, route);

    const mapEl = document.createElement("div");
    mapEl.className = "mapcard__map";
    try {
      window.CampusMap.mount(mapEl, {
        mode: "preview",
        from: START_ID,
        to: destination.building,
        room: destination.room,
      });
    } catch (error) {
      return;
    }

    const foot = document.createElement("div");
    foot.className = "mapcard__foot";
    const hint = document.createElement("p");
    hint.className = "mapcard__hint";
    hint.textContent = "เริ่มจากป้อมยาม — เปลี่ยนจุดเริ่มต้นได้ในหน้าแผนที่";
    const link = document.createElement("a");
    link.className = "mapcard__open";
    link.href = `map.html#from=${START_ID}&to=${destination.room || destination.building}`;
    link.textContent = "เปิดแผนที่เต็มจอ";
    foot.append(hint, link);

    section.append(head, mapEl, foot);
    card.append(section);
  }

  function appendMapFallback(card) {
    const row = document.createElement("div");
    row.className = "noroute-cta";
    const text = document.createElement("p");
    text.className = "noroute-cta__text";
    text.textContent = "จุดนี้ยังไม่มีในแผนที่นำทาง ลองเปิดผังวิทยาลัยเพื่อดูตำแหน่งอาคาร";
    const link = document.createElement("a");
    link.className = "mapcard__open";
    link.href = "map.html";
    link.textContent = "เปิดแผนที่วิทยาลัย";
    row.append(text, link);
    card.append(row);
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
      appendBotMessage(result, question);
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

    // ลิงก์จากหน้าแรก (chat.html?q=...) — ถามให้ทันทีแล้วล้างคำถามออกจาก URL
    const prefill = new URLSearchParams(window.location.search).get("q");
    if (prefill && prefill.trim()) {
      const question = prefill.replace(/\s+/gu, " ").trim().slice(0, maxChars);
      window.history.replaceState(null, "", window.location.pathname + window.location.hash);
      ask(question);
      return;
    }

    if (window.matchMedia("(min-width: 768px)").matches) el.input.focus({ preventScroll: true });
  }

  init();
})();
