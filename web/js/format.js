(function () {
  "use strict";

  const THAI_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."];

  // kind ของคำตอบจาก ask.answer_events -> ป้ายกำกับบนหน้าเว็บ
  const KIND_RULES = [
    [/^safety-/, { label: "ความปลอดภัย", tone: "danger" }],
    [/^privacy-/, { label: "ความเป็นส่วนตัว", tone: "neutral" }],
    [/^rag$/, { label: "ค้นจากเว็บและคู่มือ", tone: "rag" }],
    [/^(rejected|low-evidence|unverified|unclear|empty|no-index|no-route|no-headcount|ollama-down)$/, { label: "ยังยืนยันไม่ได้", tone: "warn" }],
    [/^general$/, { label: "ความรู้ทั่วไป ควรตรวจกับครูผู้สอน", tone: "warn" }],
    [/^(small-talk|clock|greeting|thanks|arithmetic)$/, { label: "สนทนาทั่วไป", tone: "neutral" }],
  ];
  const DEFAULT_KIND = { label: "จากข้อมูลที่ยืนยันไว้", tone: "verified" };

  const TOKEN_PATTERN = /(https?:\/\/[^\s<>"'”’]+)|\[(\d+)\]/g;
  const TRAILING_PUNCTUATION = ".,;:!?»”’";
  const BULLET_PATTERN = /^[•\-–*]\s+/;
  const LEAD_PATTERN = /^(ขั้นตอนที่ \d+|จุดสังเกต|ทางเลือกอีกทาง|หมายเหตุ)\s*:/;

  function describeKind(kind) {
    if (!kind) return null;
    for (const [pattern, meta] of KIND_RULES) {
      if (pattern.test(kind)) return meta;
    }
    return DEFAULT_KIND;
  }

  function formatThaiDate(iso) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ""));
    if (!match) return "";
    const month = Number(match[2]);
    if (month < 1 || month > 12) return "";
    const year = Number(match[1]) + 543;
    return `${Number(match[3])} ${THAI_MONTHS[month - 1]} ${year}`;
  }

  function formatSecs(secs) {
    if (typeof secs !== "number" || !isFinite(secs) || secs < 0) return "";
    return secs < 10 ? `${secs.toFixed(1)} วิ` : `${Math.round(secs)} วิ`;
  }

  function safeUrl(raw) {
    try {
      const url = new URL(String(raw));
      return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
    } catch (error) {
      return null;
    }
  }

  function hostOf(url) {
    try {
      return new URL(url).hostname.replace(/^www\./, "");
    } catch (error) {
      return "";
    }
  }

  function displayUrl(url) {
    try {
      const parsed = new URL(url);
      let rest = parsed.pathname + parsed.search;
      try {
        rest = decodeURIComponent(rest);
      } catch (error) {
        // เก็บรูปแบบเดิมถ้า decode ไม่ได้
      }
      return parsed.hostname.replace(/^www\./, "") + rest;
    } catch (error) {
      return url;
    }
  }

  function countChar(text, char) {
    let total = 0;
    for (const ch of text) if (ch === char) total += 1;
    return total;
  }

  function splitTrailing(raw) {
    let url = raw;
    let trailing = "";
    while (url.length > 0) {
      const last = url[url.length - 1];
      if (TRAILING_PUNCTUATION.includes(last)) {
        trailing = last + trailing;
        url = url.slice(0, -1);
        continue;
      }
      if (last === ")" && countChar(url, "(") < countChar(url, ")")) {
        trailing = last + trailing;
        url = url.slice(0, -1);
        continue;
      }
      if (last === "]" && countChar(url, "[") < countChar(url, "]")) {
        trailing = last + trailing;
        url = url.slice(0, -1);
        continue;
      }
      break;
    }
    return { url, trailing };
  }

  function createInlineLink(url) {
    const anchor = document.createElement("a");
    anchor.className = "inline-link";
    anchor.href = url;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer nofollow";
    anchor.textContent = displayUrl(url);
    anchor.title = url;
    return anchor;
  }

  function appendInline(parent, text, sourcesByNumber) {
    let last = 0;
    let match;
    TOKEN_PATTERN.lastIndex = 0;
    while ((match = TOKEN_PATTERN.exec(text)) !== null) {
      if (match.index > last) parent.append(document.createTextNode(text.slice(last, match.index)));
      if (match[1]) {
        const parts = splitTrailing(match[1]);
        const url = safeUrl(parts.url);
        if (url) parent.append(createInlineLink(url));
        else parent.append(document.createTextNode(match[0]));
        if (parts.trailing) parent.append(document.createTextNode(parts.trailing));
      } else {
        const number = Number(match[2]);
        const source = sourcesByNumber.get(number);
        if (source) {
          const cite = document.createElement("a");
          cite.className = "cite";
          cite.href = "#" + source.anchor;
          cite.textContent = `[${number}]`;
          cite.setAttribute("aria-label", `ดูแหล่งที่มา ${number}`);
          parent.append(cite);
        } else {
          parent.append(document.createTextNode(match[0]));
        }
      }
      last = match.index + match[0].length;
    }
    if (last < text.length) parent.append(document.createTextNode(text.slice(last)));
  }

  function renderAnswerBody(container, text, sourcesByNumber) {
    const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
    let list = null;
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) {
        list = null;
        continue;
      }
      if (BULLET_PATTERN.test(line)) {
        if (!list) {
          list = document.createElement("ul");
          list.className = "answer__list";
          container.append(list);
        }
        const item = document.createElement("li");
        appendInline(item, line.replace(BULLET_PATTERN, ""), sourcesByNumber);
        list.append(item);
        continue;
      }
      list = null;
      const paragraph = document.createElement("p");
      paragraph.className = "answer__p";
      const lead = LEAD_PATTERN.exec(line);
      if (lead) {
        const strong = document.createElement("strong");
        strong.textContent = `${lead[1]}:`;
        paragraph.append(strong);
        appendInline(paragraph, line.slice(lead[0].length), sourcesByNumber);
      } else {
        appendInline(paragraph, line, sourcesByNumber);
      }
      container.append(paragraph);
    }
  }

  function anchorFor(prefix, n) {
    return `source-${prefix}-${n}`;
  }

  function renderSources(card, sources, prefix) {
    const section = document.createElement("div");
    section.className = "sources";

    const title = document.createElement("p");
    title.className = "sources__title";
    title.textContent = "แหล่งข้อมูลที่ใช้";
    section.append(title);

    const list = document.createElement("ol");
    list.className = "sources__list";
    for (const source of sources) {
      const url = safeUrl(source.url);
      if (!url) continue;
      const item = document.createElement("li");
      item.className = "sources__item";
      item.id = anchorFor(prefix, source.n);

      const badge = document.createElement("span");
      badge.className = "sources__n";
      badge.textContent = `[${source.n}]`;

      const link = document.createElement("a");
      link.className = "sources__link";
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer nofollow";
      link.textContent = source.label || displayUrl(url);
      link.title = url;

      const host = document.createElement("span");
      host.className = "sources__host";
      host.textContent = hostOf(url);

      item.append(badge, link, host);
      list.append(item);
    }
    if (list.childElementCount === 0) return;
    section.append(list);
    card.append(section);
  }

  function renderAnswer(card, result, prefix) {
    const byNumber = new Map();
    for (const source of result.sources || []) {
      byNumber.set(source.n, { anchor: anchorFor(prefix, source.n) });
    }
    const body = document.createElement("div");
    body.className = "bubble__body";
    renderAnswerBody(body, result.answer, byNumber);
    card.append(body);
    if (result.sources && result.sources.length) renderSources(card, result.sources, prefix);
  }

  window.ChatFormat = { describeKind, formatThaiDate, formatSecs, renderAnswer };
})();
