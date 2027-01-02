// แผนที่นำทางภายในวิทยาลัย — ใช้ได้ทั้งหน้าเต็มจอ (map.html) และแผนที่ตัวอย่างในหน้าเว็บ
// ข้อมูลแผนผัง/เส้นทางอยู่ใน nav-data.js (window.CAMPUS_MAP)
(function () {
  "use strict";

  const D = window.CAMPUS_MAP;
  if (!D) return;

  const SVG_NS = "http://www.w3.org/2000/svg";
  const START_ID = 14; // ป้อมยาม — จุดเริ่มต้นเมื่อไม่ได้ระบุในลิงก์
  const ROUTE = "#131313";
  const START = "#ffd400";
  const END = "#131313";
  const CASING = "#ffd400";
  let instances = 0;

  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const floorName = (f) => (f === 1 ? "ชั้นล่าง" : `ชั้น ${f}`);

  // ---------- รหัสห้อง 3 หลัก: ตึก · ชั้น · ลำดับห้อง ----------

  function roomError(q) {
    const [b, f, o] = q;
    const max = D.floors[b];
    if (b === "0" || f === "0" || o === "0" || !D.names[b]) return "ไม่มีเลขห้องนี้ ลองตรวจตารางเรียนอีกครั้ง";
    if (max && +f > max) return `ตึก ${b} มี ${max} ชั้น ลองตรวจเลขห้องอีกครั้ง`;
    return "";
  }

  function checkRoom(code) {
    const q = String(code || "");
    if (!/^\d{3}$/.test(q)) return { ok: false, message: "เลขห้องต้องมี 3 หลัก" };
    const message = roomError(q);
    if (message) return { ok: false, message };
    return { ok: true, building: +q[0], floor: +q[1], order: +q[2], message: "" };
  }

  // ---------- ตัวแผนที่ ----------

  function mount(root, options) {
    if (!root) return null;
    const opts = Object.assign(
      { mode: "page", from: START_ID, to: null, room: "", fromRoom: "", unknown: "" },
      options || {}
    );
    const page = opts.mode === "page";
    instances += 1;

    let from = opts.from;
    let to = opts.to;
    let room = opts.room || "";
    let fromRoom = opts.fromRoom || "";
    let unknown = opts.unknown || "";
    let field = "to";
    let box = { x: 0, y: 0, w: 900 };
    let drawn = "";
    let tags = [];
    const els = {};
    let svg;

    if (page) {
      root.classList.add("nav-app");
      root.innerHTML = `
        <header class="nav-head">
          <button class="nav-row" type="button" data-nav="from"><i class="nav-dot nav-dot--from" aria-hidden="true"></i><span>อยู่ที่</span><b data-el="fromName"></b></button>
          <button class="nav-row nav-row--to" type="button" data-nav="to"><i class="nav-dot nav-dot--to" aria-hidden="true"></i><span>ไปที่</span><b data-el="toName">แตะเพื่อเลือกปลายทาง</b></button>
        </header>
        <main class="nav-main">
          <svg class="nav-map" role="img" aria-label="แผนผังวิทยาลัยเทคนิคน่าน"></svg>
          <div class="nav-ctl">
            <button type="button" data-el="zoomIn" aria-label="ซูมเข้า">+</button>
            <button type="button" data-el="zoomOut" aria-label="ซูมออก">−</button>
            <button type="button" data-el="overview" aria-label="ดูทั้งวิทยาลัย"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" focusable="false"><path d="M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
          </div>
        </main>
        <section class="nav-sheet" data-el="sheet" aria-label="เส้นทางและขั้นตอนเดิน">
          <div class="nav-text" data-el="text">
            <h2 class="nav-dest" data-el="dest">ไปไหนดี?</h2>
            <p class="nav-sub" data-el="sub"></p>
            <ol class="nav-steps" data-el="steps"></ol>
            <p class="nav-info" data-el="info">กด "ไปที่" ด้านบน หรือแตะตึกบนแผนที่</p>
          </div>
          <button class="nav-more" type="button" data-el="more" hidden></button>
        </section>
        <div class="nav-picker" role="dialog" aria-modal="true" aria-label="เลือกสถานที่" hidden>
          <div class="nav-picker__bar">
            <input class="nav-picker__q" data-el="q" type="search" autocomplete="off" enterkeyhint="go" aria-label="ค้นหาสถานที่หรือเลขห้อง">
            <button class="nav-picker__close" type="button" data-el="close">ปิด</button>
          </div>
          <p class="nav-picker__hint" data-el="hint"></p>
          <div class="nav-picker__list" data-el="list"></div>
        </div>`;

      svg = root.querySelector(".nav-map");
      els.app = root;
      els.goFrom = root.querySelector('[data-nav="from"]');
      els.goTo = root.querySelector('[data-nav="to"]');
      for (const name of ["fromName", "toName", "zoomIn", "zoomOut", "overview", "sheet", "text", "dest", "sub", "steps", "info", "more", "q", "close", "hint", "list"]) {
        els[name] = root.querySelector(`[data-el="${name}"]`);
      }
      els.picker = root.querySelector(".nav-picker");
    } else {
      root.classList.add("nav-preview");
      svg = document.createElementNS(SVG_NS, "svg");
      svg.setAttribute("class", "nav-map");
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", mapLabel());
      root.append(svg);
    }

    function mapLabel() {
      if (to) {
        const target = room ? `ห้อง ${room}` : D.names[to];
        return `แผนผังวิทยาลัยเทคนิคน่าน เส้นทางจาก${D.names[from]}ไป${target}`;
      }
      return "แผนผังวิทยาลัยเทคนิคน่าน";
    }

    const center = (n) => {
      const r = D.rects[n];
      return r ? [r[0] + r[2] / 2, r[1] + r[3] / 2] : D.spots[n];
    };
    const ratio = () => svg.clientWidth / svg.clientHeight || 1;
    const scale = () => box.w / (svg.clientWidth || 900); // หน่วยแผนที่ต่อ 1 พิกเซลจอ

    function el(tag, attrs, parent) {
      const node = document.createElementNS(SVG_NS, tag);
      for (const key in attrs) node.setAttribute(key, attrs[key]);
      (parent || svg).append(node);
      return node;
    }

    // ---------- วาด ----------

    function render() {
      svg.replaceChildren();
      tags = [];
      const k = scale();
      el("path", { d: "M40 165L90 80L235 45", fill: "none", stroke: "#d8d3c3", "stroke-width": 14 });
      el("rect", { x: 300, y: 180, width: 266, height: 108, rx: 54, fill: "#d8d3c3" });
      el("path", { class: "road", d: "M40 335H840M280 305V163H590V326M280 305H590M100 291H280M200 291V176L212 163M280 163H212V130H510V163M590 163H645V193H855M590 259H750" });
      const text = (parent, x, y, value, px, cls) => {
        const node = el("text", { x, y, "font-size": px * k, class: cls || "" }, parent);
        node.textContent = value;
      };
      if (400 / k > 60) text(svg, 433, 234, "สนามฟุตบอล", 13, "sub");
      el("rect", { x: 302, y: 140, width: 12, height: 8, class: "bridge" });
      el("rect", { x: 400, y: 140, width: 11, height: 8, class: "bridge" });
      el("rect", { x: 238, y: 123, width: 10, height: 10, class: "bridge" });

      for (const n of Object.keys(D.spots).map(Number)) {
        const r = D.rects[n];
        const end = n === to;
        const start = n === from && !end;
        if (!r && !end && !start) continue;
        const g = el("g", { class: "b" + (end ? " end" : start ? " start" : "") });
        g.dataset.id = n;
        const [cx, cy] = center(n);
        if (r) {
          const [x, y, w, h] = r;
          el("rect", { x, y: y + 4, width: w, height: h, rx: 3, class: "side" }, g);
          el("rect", { x, y, width: w, height: h, rx: 3, class: "roof" }, g);
          const wp = w / k;
          const hp = h / k;
          const name = D.short[n];
          const two = name && hp >= 32 && wp >= name.length * 7 + 4;
          if (wp >= 15 && hp >= 13) {
            text(g, cx, two ? cy - 7 * k : cy, n, 13, "");
            if (two) text(g, cx, cy + 8 * k, name, 11, "sub");
          }
        } else {
          el("circle", { cx, cy, r: 11 * k, class: "roof" }, g);
          text(g, cx, cy, n, 12, "");
        }
      }

      const way = D.routes[from + "-" + to];
      const line = (p, color, width, dash) =>
        el("polyline", Object.assign(
          { class: "route", points: p.join(" "), stroke: color, "stroke-width": width },
          dash ? { "stroke-dasharray": "2 7" } : {}
        ));

      if (way && plan()[1]) {
        // เส้นทางที่ใช้สะพาน: ลากผ่านตึกที่เชื่อมกัน
        const p = bridgeLine();
        line(p, CASING, 9);
        line(p, ROUTE, 5);
        const passed = from === 12 || to === 12 ? [7, 12] : [5, 6, 7].filter((n) => n >= Math.min(from, to) && n <= Math.max(from, to));
        for (const n of passed) {
          const [x, y] = center(n);
          const mine = n === from || n === to;
          el("circle", { class: "stop", cx: x, cy: y, r: 10 * k, fill: n === to ? END : n === from ? START : "#ffffff", stroke: ROUTE, "stroke-width": 2 * k, "pointer-events": "none" });
          const num = el("text", { x, y, "font-size": 12 * k, class: mine ? (n === from ? "stop-n stop-n--mine stop-n--start" : "stop-n stop-n--mine") : "stop-n" });
          num.textContent = n;
        }
      } else if (way) {
        line(way[0], CASING, 9);
        line(way[0], ROUTE, 5);
        // เส้นประจากทางเดินหยุดที่ขอบตึก จะได้ไม่ทับเลขและชื่อตึก
        const edge = (n, p) => {
          const r = D.rects[n];
          const c = center(n);
          if (!r) return c;
          const dx = p[0] - c[0];
          const dy = p[1] - c[1];
          const t = Math.min(1, r[2] / 2 / Math.abs(dx || 1e-9), r[3] / 2 / Math.abs(dy || 1e-9));
          return [c[0] + dx * t, c[1] + dy * t];
        };
        const first = way[0][0];
        const last = way[0][way[0].length - 1];
        line([edge(from, first), first], ROUTE, 4, true);
        line([last, edge(to, last)], ROUTE, 4, true);
      }

      const tag = (n, label, color, darkText) => {
        const [x, cy] = center(n);
        const r = D.rects[n];
        const g = el("g", { "pointer-events": "none" });
        const arrow = el("path", { fill: color }, g);
        const back = el("rect", { height: 23 * k, rx: 11 * k, fill: color }, g);
        const t = el("text", { x, y: cy, "font-size": 13 * k, class: darkText ? "tag-t tag-t--dark" : "tag-t" }, g);
        t.textContent = label;
        const w = t.getComputedTextLength() + 18 * k;
        back.setAttribute("width", w);
        tags.push({ n, g, t, back, arrow, x, w, top: (r ? r[1] : cy - 11 * k) - 4 * k, bottom: (r ? r[1] + r[3] + 4 : cy + 11 * k) + 4 * k });
      };
      if (to && to !== from) tag(to, D.names[to], END);
      tag(from, "คุณอยู่นี่", START, true);
    }

    // ---------- ขั้นตอนเดิน ----------

    const bridgeFloor = (a, b) => D.bridges.find(([g]) => a !== b && g.includes(a) && g.includes(b))?.[1] ?? 0;
    const climb = (a, b) => `${b > a ? "ขึ้น" : "ลง"}จากชั้น ${a} ไปชั้น ${b}`;

    function trip(a, af, b, bf, order) {
      const find = `หาห้องที่ ${order} นับจากซ้าย`;
      if (a === b) {
        if (!bf) return [["คุณอยู่ที่ตึกนี้แล้ว"], false];
        if (!af) return [["คุณอยู่ที่ตึกนี้แล้ว", `ไป${floorName(bf)} ${find}`], false];
        if (af === bf) return [[`คุณอยู่${floorName(bf)}ของตึกนี้แล้ว`, find], false];
        return [[climb(af, bf), find], false];
      }
      const lv = bridgeFloor(a, b);
      const via = Math.min(a, b) === 5 && Math.max(a, b) === 7 ? " ผ่านตึก 6" : "";
      if (lv && af === lv && !bf) return [[`ที่ชั้น ${lv} เดินข้ามสะพาน${via} ไปตึก ${b} ได้เลย`], true];
      if (lv && af && bf && Math.abs(af - lv) + Math.abs(bf - lv) < af + bf - 2) {
        const s = af !== lv ? [climb(af, lv)] : [];
        s.push(`ที่ชั้น ${lv} เดินข้ามสะพาน${via} ไปตึก ${b}`);
        if (bf !== lv) s.push(climb(lv, bf));
        s.push(find);
        return [s, true];
      }
      const s = [];
      if (af > 1) s.push(`ลงจากชั้น ${af} มาชั้นล่าง`);
      else if (lv && !af) s.push("ถ้าตอนนี้อยู่ชั้น " + lv + " เดินข้ามสะพานไปได้เลย ไม่ต้องลงตึก");
      s.push(...D.routes[a + "-" + b][1].slice(1));
      if (bf) s.push(bf === 1 ? `ห้องอยู่ชั้นล่าง ${find}` : `ขึ้นไปชั้น ${bf} ${find}`);
      return [s, false];
    }

    const floorOf = (code) => (code ? +code[1] : 0);
    const plan = () => trip(from, floorOf(fromRoom), to, floorOf(room), room ? +room[2] : 0);

    // ตึก 5-7 อยู่แถวเดียวกัน ส่วน 7-12 ข้ามที่สะพานเล็กด้านซ้าย
    function bridgeLine() {
      const a = center(from);
      const b = center(to);
      if (from !== 12 && to !== 12) return [a, b];
      const p = [center(7), [243, center(7)[1]], [243, center(12)[1]], center(12)];
      return from === 7 ? p : p.reverse();
    }

    // ---------- กล้อง ----------

    function show() {
      const h = box.w / ratio();
      box.x = clamp(box.x + box.w / 2, 130, 760) - box.w / 2;
      box.y = clamp(box.y + h / 2, 90, 310) - h / 2;
      svg.setAttribute("viewBox", `${box.x} ${box.y} ${box.w} ${h}`);
      const key = [from, to, box.w, svg.clientWidth].join();
      if (key !== drawn) {
        drawn = key;
        render();
      }
      placeTags();
    }

    // ป้ายชื่อ: อยู่ในจอเสมอถ้าตึกอยู่ในจอ ไม่ทับกัน และไม่บังตึกต้นทาง/ปลายทางอีกฝั่ง
    const boxOf = (n) => {
      const r = D.rects[n];
      const [x, y] = center(n);
      return r ?? [x - 11 * scale(), y - 11 * scale(), 22 * scale(), 22 * scale()];
    };

    function placeTags() {
      const k = scale();
      const done = [];
      for (const tag of tags) {
        const { n, t, back, arrow, x, w, top, bottom } = tag;
        const half = w / 2 + 4 * k;
        const cx = x > box.x && x < box.x + box.w ? clamp(x, box.x + half, box.x + box.w - half) : x;
        const covers = (y) => tags.some((o) => {
          if (o.n === n) return false;
          const [bx, by, bw, bh] = boxOf(o.n);
          return cx - w / 2 < bx + bw && bx < cx + w / 2 && y < by + bh && by < y + 23 * k;
        });
        const below = covers(top - 25 * k) && !covers(bottom + 6 * k);
        let y = below ? bottom + 6 * k : top - 25 * k;
        for (const o of done) {
          if (Math.abs(cx - o.cx) < (w + o.w) / 2 && Math.abs(y - o.y) < 25 * k) y = below ? o.y + 27 * k : o.y - 27 * k;
        }
        back.setAttribute("x", cx - w / 2);
        back.setAttribute("y", y);
        t.setAttribute("x", cx);
        t.setAttribute("y", y + 11.5 * k);
        arrow.setAttribute("d", below ? `M${x - 6 * k} ${y + k}h${12 * k}l${-6 * k} ${-7 * k}z` : `M${x - 6 * k} ${y + 22 * k}h${12 * k}l${-6 * k} ${7 * k}z`);
        done.push({ cx, w, y });
      }
    }

    function fit(points, min) {
      const xs = points.map((p) => p[0]);
      const ys = points.map((p) => p[1]);
      const r = ratio();
      const x0 = Math.min(...xs);
      const x1 = Math.max(...xs);
      const y0 = Math.min(...ys);
      const y1 = Math.max(...ys);
      // หน้าเต็มจอเว้นด้านขวาให้ปุ่มซูม แต่แผนที่ตัวอย่างไม่มีปุ่ม
      const reserve = page ? 150 : 24;
      const free = Math.max(0.6, 1 - reserve / (svg.clientWidth || 900));
      const w = Math.max((x1 - x0 + 60) / free, (y1 - y0 + 110) * r, min);
      box = { x: (x0 + x1) / 2 - (w * free) / 2, y: (y0 + y1 - w / r) / 2 - 8, w };
      show();
    }

    const overview = () => fit([[110, 75], [750, 335]], 0);

    function focus() {
      if (!to) return ratio() < 1.45 ? fit([center(from), [center(from)[0] - 260, 120]], 360) : overview();
      const whole = (n) => {
        const r = D.rects[n];
        const c = center(n);
        return r ? [[r[0], r[1]], [r[0] + r[2], r[1] + r[3]]] : [[c[0] - 12, c[1] - 12], [c[0] + 12, c[1] + 12]];
      };
      const walk = from === to ? [] : plan()[1] ? bridgeLine() : D.routes[from + "-" + to][0];
      fit([...walk, ...whole(from), ...whole(to)], 340);
    }

    function zoom(f, fx = 0.5, fy = 0.5) {
      const r = ratio();
      const w = clamp(box.w * f, 150, Math.max(900, 300 * r));
      box = { x: box.x + (box.w - w) * fx, y: box.y + ((box.w - w) / r) * fy, w };
      show();
    }

    const at = (x, y) => {
      const c = svg.getBoundingClientRect();
      return [(x - c.left) / c.width, (y - c.top) / c.height];
    };

    // ---------- แผงล่าง ----------

    function update() {
      if (!page) {
        focus();
        svg.setAttribute("aria-label", mapLabel());
        return;
      }
      els.fromName.textContent = fromRoom ? `ห้อง ${fromRoom} (ตึก ${from})` : D.names[from];
      els.sheet.classList.remove("big");
      if (to) {
        els.toName.textContent = room ? `ห้อง ${room}` : D.names[to];
        els.dest.textContent = (room ? `ห้อง ${room} · ` : "") + `ตึก ${to} ${D.names[to]}`;
        els.sub.textContent = room ? `${floorName(+room[1])} · ห้องที่ ${room[2]} นับจากซ้าย` : to === 40 ? "รับถ่ายเอกสาร ขายของและขนม" : "";
        const [list, onBridge] = plan();
        const bridge = "มีสะพานเชื่อมตึก 5, 6, 7 ที่ชั้น 3";
        els.info.textContent = unknown
          ? `ยังไม่ทราบว่า "${unknown}" อยู่ตึกไหน ให้ถามที่ประชาสัมพันธ์`
          : onBridge
            ? ""
            : ({ 5: bridge, 6: bridge, 7: bridge + " และจาก 7 ไป 12 ที่ชั้น 2", 12: "มีสะพานจากตึก 7 มาตึก 12 ที่ชั้น 2" }[to] || "");
        els.steps.replaceChildren(...list.map((line) => Object.assign(document.createElement("li"), { textContent: line })));
        if (unknown) els.sub.textContent = "ไปถามที่ประชาสัมพันธ์ก่อน";
        els.text.scrollTop = 0;
        drawn = "";
      }
      checkMore();
      focus();
      svg.setAttribute("aria-label", mapLabel());
    }

    // ปุ่มขยายแผงล่าง โผล่เฉพาะตอนข้อความล้น
    function checkMore() {
      const big = els.sheet.classList.contains("big");
      els.more.hidden = !(big || els.text.scrollHeight > els.text.clientHeight + 2);
      els.more.textContent = big ? "ย่อ ▼" : "ดูเพิ่ม ▲";
    }

    function setRoute(route) {
      if (!route) return;
      if (route.from != null) {
        from = route.from;
        fromRoom = route.fromRoom || "";
      }
      if ("to" in route) {
        to = route.to == null ? null : +route.to;
        room = route.room || "";
        unknown = route.unknown || "";
      }
      drawn = "";
      update();
    }

    // ---------- การโต้ตอบ (เฉพาะหน้าแผนที่เต็มจอ) ----------

    if (page) {
      els.zoomIn.addEventListener("click", () => zoom(0.7));
      els.zoomOut.addEventListener("click", () => zoom(1.4));
      els.overview.addEventListener("click", overview);
      svg.addEventListener("wheel", (event) => {
        event.preventDefault();
        zoom(event.deltaY > 0 ? 1.15 : 0.87, ...at(event.clientX, event.clientY));
      }, { passive: false });

      const fingers = new Map();
      let moved = 0;
      let hit = null;
      svg.addEventListener("pointerdown", (event) => {
        if (!fingers.size) {
          moved = 0;
          hit = event.target.closest(".b")?.dataset.id;
        } else moved = 99;
        fingers.set(event.pointerId, [event.clientX, event.clientY]);
        try { svg.setPointerCapture(event.pointerId); } catch (error) { /* บางเบราว์เซอร์ไม่รองรับ */ }
      });
      svg.addEventListener("pointermove", (event) => {
        const old = fingers.get(event.pointerId);
        if (!old) return;
        const now = [event.clientX, event.clientY];
        const other = [...fingers].find(([id]) => id !== event.pointerId)?.[1];
        const k = scale();
        const part = other ? 0.5 : 1;
        moved += Math.hypot(now[0] - old[0], now[1] - old[1]);
        fingers.set(event.pointerId, now);
        if (moved < 8 && !other) return;
        box.x -= (now[0] - old[0]) * k * part;
        box.y -= (now[1] - old[1]) * k * part;
        const d = (p) => Math.hypot(p[0] - other[0], p[1] - other[1]);
        if (other && d(now) > 10 && d(old) > 10) zoom(d(old) / d(now), ...at((now[0] + other[0]) / 2, (now[1] + other[1]) / 2));
        else show();
      });
      svg.addEventListener("pointerup", (event) => {
        const had = fingers.delete(event.pointerId);
        if (had && !fingers.size && moved < 8 && hit) choose("to", +hit);
      });
      svg.addEventListener("pointercancel", (event) => fingers.delete(event.pointerId));

      // ---------- หน้าค้นหา ----------

      const all = [
        ...D.places,
        ...D.unknown.map((t) => [t, 0, ""]),
        ...Object.entries(D.names).map(([i, n]) => [`ตึก ${i} ${n}`, +i, ""]),
      ];

      function item(label, fn) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        if (fn) button.addEventListener("click", fn);
        else button.disabled = true;
        els.list.append(button);
      }

      const squash = (s) => s.toLowerCase().replace(/\s+/g, "");

      function match(q) {
        const key = squash(q);
        return all.filter(([t, , k = ""]) => [t, ...k.split(" ")].some((x) => x && squash(x).includes(key)));
      }

      function search() {
        const q = els.q.value.trim().toLowerCase()
          .replace(/[๐-๙]/g, (c) => "๐๑๒๓๔๕๖๗๘๙".indexOf(c))
          .replace(/^(ห้อง|ตึก|อาคาร)\s*(?=\d)/, "")
          .replace(/(\d)[\s.-]+(?=\d)/g, "$1");
        els.list.replaceChildren();
        if (!q) {
          for (const [t, i] of D.places) item(t, () => choose(field, i));
          return;
        }
        if (/^\d{3}$/.test(q)) {
          const [b, f, o] = q;
          const error = roomError(q);
          if (error) return item(error);
          return item(`ห้อง ${q} → ตึก ${b} ชั้น ${f} ห้องที่ ${o}`, () => choose(field, +b, q));
        }
        if (/^\d{4,}$/.test(q)) return item("ตอนนี้อ่านได้เฉพาะเลขห้อง 3 หลัก ลองค้นด้วยเลขตึกหรือชื่อแผนก");
        if (/^\d{1,2}$/.test(q)) {
          if (D.names[q]) item(`ตึก ${q} ${D.names[q]}`, () => choose(field, +q));
          else item("ไม่มีตึกเลขนี้บนแผนที่");
          return;
        }
        let found = match(q);
        if (!found.length) found = match(q.replace(/^(ตึก|อาคาร|แผนก|ห้อง|ช่าง)\s*/, "") || q);
        if (field === "from") {
          found = found.filter(([, i]) => i);
          if (!found.length) return item("ไม่รู้ว่าอยู่ตึกไหน ลองพิมพ์เลขตึกที่เห็นใกล้ตัว");
        }
        found = found.slice(0, 12);
        for (const [t, i] of found) item(t, () => (i ? choose(field, i) : choose(field, 15, "", t)));
        if (!found.length) item("ไม่พบ → ไปถามที่ประชาสัมพันธ์", () => choose(field, 15, "", q));
      }

      let backing = false;
      const remember = () => {
        if (!history.state?.picker) history.pushState({ picker: 1 }, "");
      };
      window.addEventListener("popstate", () => {
        if (backing) {
          backing = false;
          if (!els.picker.hidden) remember();
        } else close();
      });

      function open(which) {
        field = which;
        els.picker.hidden = false;
        if (!backing) remember();
        els.q.value = "";
        els.q.placeholder = which === "from" ? "ตอนนี้อยู่ที่ไหน" : "จะไปไหน";
        els.hint.textContent = which === "from"
          ? "พิมพ์เลขตึกที่เห็นใกล้ตัว เลขห้องที่อยู่ หรือเลือกจากรายการ"
          : "พิมพ์เลขห้องจากตารางเรียน (เช่น 543) หรือชื่อแผนก / สถานที่";
        search();
        if (matchMedia("(pointer:fine)").matches) els.q.focus();
      }

      function close() {
        els.q.blur();
        els.picker.hidden = true;
        if (!backing && history.state?.picker) {
          backing = true;
          history.back();
        }
      }

      function choose(which, id, code = "", missing = "") {
        if (which === "from") {
          from = id;
          fromRoom = code;
        } else {
          to = id;
          room = code;
          unknown = missing;
        }
        close();
        update();
      }

      els.more.addEventListener("click", () => {
        els.sheet.classList.toggle("big");
        els.text.scrollTop = 0;
        checkMore();
        focus();
      });
      window.addEventListener("resize", checkMore);
      els.goFrom.addEventListener("click", () => open("from"));
      els.goTo.addEventListener("click", () => open("to"));
      els.close.addEventListener("click", close);
      els.q.addEventListener("input", search);
      els.q.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.isComposing && event.keyCode !== 229) els.list.firstChild?.click();
        if (event.key === "Escape") close();
      });

      // ลิงก์/QR รับได้ทั้งเลขตึกและเลขห้อง เช่น #from=5&to=732
      function fromLink() {
        const p = new URLSearchParams(location.hash.slice(1));
        const read = (v) => (!v ? null : Object.prototype.hasOwnProperty.call(D.names, v) ? [+v, ""] : /^\d{3}$/.test(v) && !roomError(v) ? [+v[0], v] : null);
        const a = read(p.get("from"));
        const b = read(p.get("to"));
        if (a) {
          from = a[0];
          fromRoom = a[1];
        }
        if (b) {
          to = b[0];
          room = b[1];
          unknown = "";
        }
      }

      window.addEventListener("hashchange", () => {
        fromLink();
        update();
      });
      fromLink();
      update();
    } else {
      focus();
      svg.setAttribute("aria-label", mapLabel());
    }

    let seenWidth = 0;
    new ResizeObserver(() => {
      const w = svg.clientWidth;
      if (w !== seenWidth) {
        seenWidth = w;
        focus();
      } else show();
    }).observe(svg);

    return { setRoute };
  }

  window.CampusMap = { mount, checkRoom, START_ID };
})();
