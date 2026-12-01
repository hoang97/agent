"use strict";
// Nạp đồng bộ trong <head> để đặt data-theme trước lần vẽ đầu (CSP chặn script inline). Khoá không gắn người dùng: trang đăng nhập cũng dùng.
const theme = {
  KEY: "aiops:theme",
  dark: matchMedia("(prefers-color-scheme: dark)"),
  // Chưa bấm lần nào thì không có khoá và theo hệ thống, kể cả khi hệ thống đổi lúc đang mở.
  saved() { try { return localStorage.getItem(this.KEY); } catch { return null; } },
  current() { const p = this.saved(); return p === "light" || p === "dark" ? p : (this.dark.matches ? "dark" : "light"); },
  apply() { document.documentElement.dataset.theme = this.current(); },
  set(p) { try { localStorage.setItem(this.KEY, p); } catch {} this.apply(); },
};
theme.apply();
theme.dark.addEventListener("change", () => theme.apply());
addEventListener("storage", (e) => { if (e.key === theme.KEY) theme.apply(); });
