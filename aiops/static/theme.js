"use strict";
// Nạp đồng bộ trong <head> để đặt data-theme trước lần vẽ đầu (CSP chặn script inline). Khoá không gắn người dùng: trang đăng nhập cũng dùng.
const theme = {
  KEY: "aiops:theme",
  dark: matchMedia("(prefers-color-scheme: dark)"),
  pref() { try { return localStorage.getItem(this.KEY) || "system"; } catch { return "system"; } },
  apply() { const p = this.pref(); document.documentElement.dataset.theme = p === "system" ? (this.dark.matches ? "dark" : "light") : p; },
  set(p) { try { if (p === "system") localStorage.removeItem(this.KEY); else localStorage.setItem(this.KEY, p); } catch {} this.apply(); },
};
theme.apply();
theme.dark.addEventListener("change", () => theme.apply());
addEventListener("storage", (e) => { if (e.key === theme.KEY) theme.apply(); });
