// Renders frames of the composition: `node frames.mjs stills 1.2 5 ...` or `node frames.mjs all`
import { spawn } from "node:child_process";
import { writeFileSync, rmSync, mkdirSync } from "node:fs";
const [,, mode, ...times] = process.argv;
const FPS = 30, DUR = 40;
const prof = new URL("./chrome-prof3", import.meta.url).pathname; rmSync(prof, { recursive: true, force: true });
const chrome = spawn("google-chrome-stable", ["--headless=new","--no-sandbox","--disable-gpu","--hide-scrollbars","--force-color-profile=srgb","--remote-debugging-port=9337","--window-size=1920,1080",`--user-data-dir=${prof}`,"about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
let ws; for (let i = 0; i < 40; i++) { try { const l = await (await fetch("http://127.0.0.1:9337/json")).json(); const p = l.find(t => t.type === "page"); if (p) { ws = new WebSocket(p.webSocketDebuggerUrl); break; } } catch {} await sleep(250); }
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map(); const errs = [];
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d.result); pend.delete(d.id); } if (d.method === "Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description); };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expression) => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
await send("Page.enable"); await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: "http://127.0.0.1:8766/index.html" });
await sleep(1500);
await ev(`window.waitReady()`);
await sleep(500);
const grab = async (t, file, fmt = "png") => {
  await ev(`window.renderAt(${t}); new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))`);
  const r = await send("Page.captureScreenshot", { format: fmt, quality: fmt === "jpeg" ? 95 : undefined });
  writeFileSync(file, Buffer.from(r.data, "base64"));
};
if (mode === "stills") {
  mkdirSync("stills", { recursive: true });
  for (const t of times) await grab(Number(t), `stills/t${String(t).padStart(5, "0")}.png`);
} else {
  mkdirSync("frames", { recursive: true });
  const total = FPS * DUR;
  for (let f = 0; f < total; f++) {
    await grab(f / FPS, `frames/${String(f).padStart(4, "0")}.png`);
    if (f % 150 === 0) console.log("frame", f, "/", total);
  }
}
console.log("errors:", errs.length ? errs : "none");
chrome.kill(); process.exit(0);
