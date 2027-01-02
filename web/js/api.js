(function () {
  "use strict";

  const cfg = window.CHAT_CONFIG || {};
  const base = String(cfg.apiBase || "").replace(/\/+$/, "");

  class ApiError extends Error {
    constructor(message, options) {
      super(message);
      this.name = "ApiError";
      this.code = (options && options.code) || "error";
      this.status = (options && options.status) || 0;
    }
  }

  function abortError() {
    const error = new Error("ยกเลิกแล้ว");
    error.name = "AbortError";
    return error;
  }

  async function readJson(response) {
    try {
      return await response.json();
    } catch (error) {
      return null;
    }
  }

  function errorFromResponse(response, payload) {
    const message = payload && typeof payload.message === "string" ? payload.message.trim() : "";
    const code = payload && typeof payload.error === "string" ? payload.error : `http_${response.status}`;
    if (message) return new ApiError(message, { status: response.status, code });
    if (response.status === 503) {
      return new ApiError("ระบบตอบคำถามยังไม่พร้อมใช้งาน ลองใหม่อีกครั้ง", { status: 503, code });
    }
    return new ApiError(`ระบบตอบคำถามตอบกลับผิดพลาด (HTTP ${response.status})`, { status: response.status, code });
  }

  async function getHealth(options) {
    const signal = options && options.signal;
    let response;
    try {
      response = await fetch(`${base}/api/health`, {
        signal,
        cache: "no-store",
        headers: { Accept: "application/json" },
      });
    } catch (error) {
      if (error && error.name === "AbortError") throw error;
      throw new ApiError("ยังติดต่อระบบตอบคำถามไม่ได้", { code: "network" });
    }
    const payload = await readJson(response);
    if (!response.ok) throw errorFromResponse(response, payload);
    if (!payload || typeof payload !== "object" || typeof payload.status !== "string") {
      throw new ApiError("ระบบตอบคำถามตอบกลับไม่ถูกต้อง", { code: "bad_response" });
    }
    return payload;
  }

  function normalizeSource(source, index) {
    if (!source || typeof source !== "object") return null;
    let url;
    try {
      url = new URL(String(source.url));
    } catch (error) {
      return null;
    }
    if (url.protocol !== "http:" && url.protocol !== "https:") return null;
    return {
      n: Number.isInteger(source.n) ? source.n : index,
      url: url.href,
      label: typeof source.label === "string" ? source.label.slice(0, 300) : "",
      score: typeof source.score === "number" && isFinite(source.score) ? source.score : null,
    };
  }

  function normalizeAnswer(payload) {
    return {
      answer: payload.answer,
      kind: typeof payload.kind === "string" ? payload.kind : "",
      sources: Array.isArray(payload.sources)
        ? payload.sources.map(normalizeSource).filter(Boolean)
        : [],
      secs: typeof payload.secs === "number" && isFinite(payload.secs) ? payload.secs : null,
    };
  }

  async function askQuestion(options) {
    const question = options.question;
    const history = Array.isArray(options.history) ? options.history : [];
    const outerSignal = options.signal;
    const timeoutMs = Number(cfg.askTimeoutMs) > 0 ? Number(cfg.askTimeoutMs) : 120000;

    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
    const onOuterAbort = () => controller.abort();
    if (outerSignal) {
      if (outerSignal.aborted) controller.abort();
      else outerSignal.addEventListener("abort", onOuterAbort, { once: true });
    }

    try {
      let response;
      try {
        response = await fetch(`${base}/api/ask`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ question, history }),
          signal: controller.signal,
        });
      } catch (error) {
        if (outerSignal && outerSignal.aborted) throw abortError();
        if (timedOut) {
          throw new ApiError("รอคำตอบนานเกินไป ระบบอาจยังประมวลผลอยู่ ลองส่งอีกครั้ง", { code: "timeout" });
        }
        throw new ApiError("เชื่อมต่อระบบตอบคำถามไม่ได้ ตรวจสอบว่าเซิร์ฟเวอร์ของวิทยาลัยเปิดอยู่ แล้วลองอีกครั้ง", {
          code: "network",
        });
      }
      const payload = await readJson(response);
      if (!response.ok) throw errorFromResponse(response, payload);
      if (!payload || typeof payload !== "object" || typeof payload.answer !== "string") {
        throw new ApiError("ระบบตอบคำถามตอบกลับไม่ถูกต้อง ลองใหม่อีกครั้ง", { code: "bad_response" });
      }
      return normalizeAnswer(payload);
    } finally {
      clearTimeout(timer);
      if (outerSignal) outerSignal.removeEventListener("abort", onOuterAbort);
    }
  }

  window.ChatApi = { getHealth, askQuestion, ApiError };
})();
