(function () {
  "use strict";

  const root = document.getElementById("map-app");
  if (!root || !window.CampusMap) return;

  const map = window.CampusMap.mount(root, { mode: "page" });
  if (!map) {
    root.textContent = "โหลดแผนที่ไม่สำเร็จ ลองรีเฟรชหน้านี้อีกครั้ง";
  }
})();
