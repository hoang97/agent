// node scripts/user_guide_shots.mjs scripts/user_guide_shots.json docs/images/user-guide — chụp aiops demo bằng Chrome headless qua CDP.
import { spawn } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [shotsFile, outDir] = process.argv.slice(2);
const cfg = JSON.parse(readFileSync(shotsFile, "utf8"));
const BASE = cfg.base, PW = cfg.password;
mkdirSync(outDir, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const port = 9333;
const chrome = spawn("google-chrome", ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "cdp-"))}`,
  "--no-first-run", "--no-default-browser-check", "--disable-gpu", "--hide-scrollbars", "--lang=vi", "about:blank"], { stdio: "ignore" });
let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page"); } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let seq = 0; const pending = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise((r) => { const id = ++seq; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); return r.result?.result?.value ?? r.result?.exceptionDetails?.exception?.description; };
await send("Page.enable"); await send("Network.enable");
const W = cfg.width || 1440, H = cfg.height || 900;
await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
if (cfg.theme) await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: cfg.theme }] });

let who, tenants = {};
async function login(user) {
  if (who === user) return;
  await send("Network.clearBrowserCookies");
  await send("Page.navigate", { url: BASE + "/" }); await sleep(800);
  await ev(`localStorage.clear()`);
  if (user) {
    await ev(`fetch('/api/auth/login',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({username:${JSON.stringify(user)},password:${JSON.stringify(PW)}})}).then(r=>r.status)`);
    const me = JSON.parse(await ev(`fetch('/api/me').then(r=>r.text())`));
    tenants = Object.fromEntries(me.tenants.map((t) => [t.name, t.id]));
  }
  who = user;
}
for (const s of cfg.shots) {
  if (cfg.only && !cfg.only.includes(s.file)) continue;
  await login(s.user ?? null);
  const tid = tenants[s.tenant || "team-paas"];
  const getj = (u) => ev(`fetch(${JSON.stringify(u)},{headers:{'X-Tenant-Id':'${tid}'}}).then(r=>r.text())`).then(JSON.parse);
  if (s.path && s.path.includes("{inc}")) { const l = await getj("/api/incidents?status=all"); const items = l.items || l; s.path = s.path.replace("{inc}", items.find((x) => new RegExp(s.inc).test(x.title)).id); }
  if (s.path && s.path.includes("{conv}")) { const l = await getj("/api/conversations"); s.path = s.path.replace("{conv}", l.find((x) => new RegExp(s.conv, "i").test(x.title)).id); }
  const url = s.path == null ? BASE + "/" : `${BASE}/#/t/${tid}/${s.path}`;
  await send("Page.navigate", { url: "about:blank" });
  await send("Page.navigate", { url }); await sleep(s.wait ?? 1800);
  for (const js of [].concat(s.js || [])) { const out = await ev(js); if (out !== undefined && s.log) console.log(s.file, "js:", String(out).slice(0, 400)); await sleep(s.jsWait ?? 700); }
  const params = { format: "png" };
  if (s.clip) params.clip = { ...s.clip, scale: 1 };
  const shot = await send("Page.captureScreenshot", params);
  writeFileSync(join(outDir, s.file), Buffer.from(shot.result.data, "base64"));
  console.log("ok", s.file);
}
ws.close(); chrome.kill();
