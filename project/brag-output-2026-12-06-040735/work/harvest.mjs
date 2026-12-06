// Drives the real /dev/demo in French and saves each screen's markup for the video.
import { spawn } from "node:child_process";
import { writeFileSync, rmSync } from "node:fs";
const BASE = "http://localhost:8000";
const OUT = new URL("./snap/", import.meta.url).pathname;
const prof = new URL("./chrome-prof", import.meta.url).pathname;
rmSync(prof, { recursive: true, force: true });
const chrome = spawn("google-chrome-stable", ["--headless=new","--no-sandbox","--disable-gpu","--hide-scrollbars","--remote-debugging-port=9335","--window-size=1920,1080",`--user-data-dir=${prof}`,"about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
let ws;
for (let i = 0; i < 40; i++) { try { const l = await (await fetch("http://127.0.0.1:9335/json")).json(); const p = l.find(t => t.type === "page"); if (p) { ws = new WebSocket(p.webSocketDebuggerUrl); break; } } catch {} await sleep(250); }
await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d.result); pend.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expression) => (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })).result?.value;
const waitFor = async (expr, ms = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (await ev(expr)) return true; await sleep(150); } throw new Error("timeout: " + expr); };
const save = (name, html) => { writeFileSync(OUT + name + ".html", html); console.log("saved", name, html.length); };
await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: BASE + "/legal" });
await sleep(800);
await ev(`localStorage.setItem('unisup_lang','fr'); localStorage.setItem('unisup_onb_mode','swipe'); localStorage.removeItem('unisup_theme'); true`);

// Landing + header
await send("Page.navigate", { url: BASE + "/" });
await waitFor(`document.querySelector('.hero h1')`); await sleep(1200);
save("header", await ev(`document.querySelector('.site-header').outerHTML`));
save("landing", await ev(`document.querySelector('.hero').outerHTML`));

// Demo: swipe questions
await send("Page.navigate", { url: BASE + "/dev/demo" });
await waitFor(`document.querySelector('.demo-bar') && document.querySelector('.btn-circle-next')`); await sleep(600);
await ev(`document.querySelector('.btn-circle-next').click()`); await sleep(700);
await ev(`document.querySelector('.btn-circle-next').click()`); await sleep(900);
await waitFor(`document.querySelector('.ob-swipe-card')`);
save("q_distance", await ev(`document.querySelector('.demo-page').innerHTML`));
await ev(`document.querySelector('.ob-swipe-btn.keep').click()`); await sleep(900);
save("q_fields", await ev(`document.querySelector('.demo-page').innerHTML`));
await ev(`document.querySelector('.ob-swipe-btn.keep').click()`); await sleep(900);
await ev(`document.querySelector('.ob-swipe-footer .btn-primary').click()`); await sleep(900);
save("q_grade", await ev(`document.querySelector('.demo-page').innerHTML`));

// Matches + school sheet
await ev(`document.querySelector('.demo-bar .btn-primary').click()`);
await waitFor(`location.search.includes('step=matches') && document.querySelector('.sug-cards')`); await sleep(600);
save("matches", await ev(`document.querySelector('.demo-page').innerHTML`));
await ev(`document.querySelector('.demo-bar .btn-primary').click()`);
await waitFor(`document.querySelector('#uni-modal-title')`); await sleep(500);
save("modal", await ev(`document.querySelector('#uni-detail-modal').outerHTML`));
await ev(`document.querySelector('.uni-modal-close').click()`); await sleep(300);

// Explore: loader markup, results, map image and pin positions
await ev(`document.querySelector('.demo-bar .btn-primary').click()`);
await waitFor(`document.querySelector('.lookup-loading')`, 5000);
save("explore_loading", await ev(`document.querySelector('.demo-page').innerHTML`));
await waitFor(`document.querySelectorAll('.lookup-item').length > 0`); await sleep(2500);
await ev(`document.querySelectorAll('.leaflet-marker-pane,.leaflet-shadow-pane').forEach(n=>n.style.visibility='hidden'); window.scrollTo(0,0); true`);
await sleep(400);
const rect = JSON.parse(await ev(`JSON.stringify(document.querySelector('.lookup-map').getBoundingClientRect())`));
const shotMap = await send("Page.captureScreenshot", { format: "png", clip: { x: rect.x, y: rect.y, width: rect.width, height: Math.min(rect.height, 1080 - rect.y), scale: 1 } });
writeFileSync(OUT + "map.png", Buffer.from(shotMap.data, "base64"));
const pins = await ev(`JSON.stringify([...document.querySelectorAll('.leaflet-marker-icon')].map(m=>{const r=m.getBoundingClientRect(), mr=document.querySelector('.lookup-map').getBoundingClientRect(); return {x:r.x-mr.x, y:r.y-mr.y, w:r.width, h:r.height};}).filter(p=>p.x>-30&&p.y>-50&&p.x<mr_w()&&true))`.replace("&&p.x<mr_w()", ""));
writeFileSync(OUT + "map.json", JSON.stringify({ rect, pins: JSON.parse(pins) }));
await ev(`document.querySelectorAll('.leaflet-marker-pane,.leaflet-shadow-pane').forEach(n=>n.style.visibility=''); true`);
save("explore", await ev(`document.querySelector('.demo-page').innerHTML`));

// Tutor with a real answer from the app
await ev(`document.querySelector('.demo-bar .btn-primary').click()`);
await waitFor(`document.querySelector('#tutor-prompt') && document.querySelector('#tutor-prompt').value`); await sleep(300);
save("tutor_empty", await ev(`document.querySelector('.demo-page').innerHTML`));
await ev(`document.querySelector('.demo-page form').requestSubmit(); true`);
await waitFor(`document.querySelector('.demo-page [aria-live] > *')`, 40000); await sleep(800);
save("tutor_answer", await ev(`document.querySelector('.demo-page').innerHTML`));
console.log("theme:", await ev(`document.documentElement.getAttribute('data-theme')`));
await ev(`[...document.querySelectorAll('.demo-bar .btn')].find(b=>/Quitter|Exit/.test(b.getAttribute('aria-label')||b.textContent)).click(); true`);
await sleep(1000);
chrome.kill(); process.exit(0);
