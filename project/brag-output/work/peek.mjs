import { spawn } from "node:child_process";
import { writeFileSync, rmSync } from "node:fs";
const [,, url, out] = process.argv;
const prof = new URL("./chrome-prof2", import.meta.url).pathname; rmSync(prof, { recursive: true, force: true });
const chrome = spawn("google-chrome-stable", ["--headless=new","--no-sandbox","--disable-gpu","--hide-scrollbars","--remote-debugging-port=9336","--window-size=1920,1080",`--user-data-dir=${prof}`,"about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
let ws; for (let i = 0; i < 40; i++) { try { const l = await (await fetch("http://127.0.0.1:9336/json")).json(); const p = l.find(t => t.type === "page"); if (p) { ws = new WebSocket(p.webSocketDebuggerUrl); break; } } catch {} await sleep(250); }
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map(); ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d.result); pend.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expression) => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
await send("Page.enable"); await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: "http://localhost:8000/legal" }); await sleep(700);
await ev(`localStorage.setItem('unisup_lang','fr'); true`);
await send("Page.navigate", { url }); await sleep(3500);
const r = await send("Page.captureScreenshot", { format: "png" }); writeFileSync(out, Buffer.from(r.data, "base64"));
console.log(await ev(`[...document.querySelectorAll('#main-content h1, #main-content .kicker, #main-content p')].slice(0,6).map(n=>n.className+': '+n.textContent.trim().slice(0,90)).join('\\n')`));
console.log("hero section classes:", await ev(`[...document.querySelectorAll('#main-content > *')].map(n=>n.tagName+'.'+n.className).join(' | ')`));
chrome.kill(); process.exit(0);
