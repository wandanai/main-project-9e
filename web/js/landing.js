(function () {
  "use strict";

  const map = window.CAMPUS_MAP;
  const campus = window.CampusMap;

  // ---------- ถอดรหัสห้อง ----------

  const input = document.getElementById("room-code");
  const result = document.getElementById("decode-result");
  const go = document.getElementById("decode-go");
  const digits = {
    building: document.querySelector('[data-digit="building"]'),
    floor: document.querySelector('[data-digit="floor"]'),
    order: document.querySelector('[data-digit="order"]'),
  };

  function setGoEnabled(enabled) {
    if (enabled) {
      go.removeAttribute("aria-disabled");
      return;
    }
    go.removeAttribute("href");
    go.setAttribute("aria-disabled", "true");
  }

  function renderCode() {
    if (!input || !result || !go || !map || !campus) return;
    const raw = input.value.replace(/\D/g, "").slice(0, 3);
    if (raw !== input.value) input.value = raw;

    digits.building.textContent = raw[0] || "–";
    digits.floor.textContent = raw[1] || "–";
    digits.order.textContent = raw[2] || "–";

    if (raw.length < 3) {
      result.dataset.state = "hint";
      result.textContent = "พิมพ์เลขห้องให้ครบ 3 หลัก เช่น 543";
      setGoEnabled(false);
      return;
    }

    const room = campus.checkRoom(raw);
    if (!room.ok) {
      result.dataset.state = "error";
      result.textContent = room.message;
      setGoEnabled(false);
      return;
    }

    const floor = room.floor === 1 ? "ชั้นล่าง" : `ชั้น ${room.floor}`;
    result.dataset.state = "ok";
    result.textContent = `ตึก ${room.building} (${map.names[room.building]}) · ${floor} · ห้องที่ ${room.order} นับจากซ้าย`;
    go.href = `map.html#from=${campus.START_ID}&to=${raw}`;
    setGoEnabled(true);
  }

  if (input && go && campus && map) {
    input.addEventListener("input", renderCode);
    input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" || event.isComposing || event.keyCode === 229) return;
      event.preventDefault();
      if (go.getAttribute("aria-disabled") !== "true" && go.getAttribute("href")) location.href = go.getAttribute("href");
    });
    renderCode();
  }

  // ---------- แผนที่ตัวอย่าง ----------

  const preview = document.getElementById("landing-map");
  if (preview && campus && map) {
    try {
      campus.mount(preview, { mode: "preview", from: campus.START_ID, to: 5, room: "543" });
    } catch (error) {
      preview.hidden = true;
    }
  }

  // ---------- วันที่ตรวจข้อมูลล่าสุด ----------

  const checkedAll = document.querySelectorAll("[data-checked-on]");
  if (checkedAll.length && window.ChatApi) {
    window.ChatApi.getHealth()
      .then((health) => {
        const formatted = window.ChatFormat ? window.ChatFormat.formatThaiDate(health.checked_on) : "";
        if (formatted) for (const node of checkedAll) node.textContent = formatted;
      })
      .catch(() => {
        // ไม่ต่อ API ได้ (เช่นเปิดไฟล์ตรง ๆ) ก็ปล่อยเป็น —
      });
  }
})();
