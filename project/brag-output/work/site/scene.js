// Every frame is a pure function of t (seconds). Cuts sit on the 120 BPM grid (0.5 s beats).
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const seg = (t, a, b) => clamp((t - a) / (b - a));
const easeOut = (p) => 1 - Math.pow(1 - p, 3);
const easeInOut = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
const easeIn = (p) => p * p * p;
const backOut = (p) => { const c1 = 1.5, c3 = c1 + 1; return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2); };

const SCENES = [
  ["s-hook", 0.0, 3.0],
  ["s-landing", 3.0, 7.0],
  ["s-title", 7.0, 10.0],
  ["s-swipe", 10.0, 15.0],
  ["s-results", 15.0, 19.5],
  ["s-sheet", 19.5, 24.5],
  ["s-explore", 24.5, 28.5],
  ["s-tutor", 28.5, 32.0],
  ["s-close", 32.0, 35.0],
];

// Text that lands: fades and rises a little, then holds
function land(node, t, at, dur = 0.28, dy = 26) {
  const p = easeOut(seg(t, at, at + dur));
  node.style.opacity = String(p);
  node.style.transform = `translateY(${(1 - p) * dy}px)`;
}

// ---- one-time setup on the captured markup ----
function setup() {
  // Explore: the selects keep their chosen values, the map becomes the captured image + pins
  const ex = $("#s-explore");
  const field = $("#lk-field", ex); if (field) field.value = "cs_ai";
  const country = $("#lk-country", ex); if (country) country.value = "FR";
  const city = $("#lk-city", ex); if (city) city.value = "Lille";
  const map = $(".lookup-map", ex);
  if (map) {
    map.innerHTML = "";
    const img = document.createElement("img");
    img.className = "mapimg"; img.src = "/assets/map.png"; img.alt = "";
    map.appendChild(img);
    PINS.forEach(([x, y], i) => {
      const pin = document.createElement("div");
      pin.className = "pin"; pin.dataset.i = i;
      pin.style.left = `${x}px`; pin.style.top = `${y - MAP_SHIFT}px`;
      map.appendChild(pin);
    });
  }
  const results = $(".lookup-results", ex);
  if (results) {
    const holder = document.createElement("div");
    holder.id = "ex-loader"; holder.innerHTML = LOADER_HTML;
    results.prepend(holder);
  }
  // Tutor: the career field is filled, the question is typed by the timeline
  const tut = $("#s-tutor");
  const career = $("#tutor-career", tut); if (career) career.value = "Data scientist";
}

const QUESTION = "J'habite à Lille, j'ai de bonnes notes, j'adore le code et l'IA, et mon budget est de moins de 3 000 € par an. Où devrais-je postuler ?";

// ---- scenes ----
function hook(t) {
  land($("#hook-1"), t, 0.05, 0.3, 40);
  land($("#hook-2"), t, 0.5, 0.3, 40);
  land($("#hook-3"), t, 1.5, 0.3, 24);
  $("#hook-stack").style.transform = `scale(${1 + 0.03 * seg(t, 0, 3)})`;
}

function landing(t) {
  const p = easeInOut(seg(t, 3.0, 7.0));
  const cam = $("#cam-landing");
  cam.style.transformOrigin = "30% 0";
  cam.style.transform = `scale(${1.0 + 0.08 * p})`;
  const hero = $("#s-landing .hero-content");
  if (hero) {
    const kids = [...hero.children];
    kids.forEach((k, i) => land(k, t, 3.1 + i * 0.12, 0.3, 18));
  }
}

function title(t) {
  ["#tw-1", "#tw-2", "#tw-3", "#tw-4"].forEach((id, i) => {
    const at = 7.0 + i * 0.25;
    const p = seg(t, at, at + 0.22);
    const n = $(id);
    n.style.opacity = String(p > 0 ? 1 : 0);
    n.style.transform = `scale(${1 + 0.18 * (1 - easeOut(p))})`;
  });
  land($("#title-sub"), t, 8.0, 0.3, 16);
  land($("#title-btns"), t, 8.25, 0.3, 16);
  // the check button pulses on each beat once it is in
  const keep = $("#title-keep");
  if (t >= 8.5) {
    const beatP = ((t - 8.5) % 0.5) / 0.5;
    keep.style.transform = `scale(${1 + 0.12 * Math.max(0, 1 - beatP * 3)})`;
  } else keep.style.transform = "";
}

function swipeCard(cam, t, flyAt, enterAt) {
  const card = $(".ob-swipe-card", cam);
  const keepStamp = $(".ob-swipe-stamp.keep", cam);
  const keepBtn = $(".ob-swipe-btn.keep", cam);
  // the card rises from under the deck when its question appears
  const e = easeOut(seg(t, enterAt, enterAt + 0.25));
  let tf = `translate3d(0, ${(1 - e) * 14}px, 0) scale(${0.96 + 0.04 * e})`;
  let op = 1;
  // a short drag lean before the throw
  const lean = easeInOut(seg(t, flyAt - 0.3, flyAt));
  const fly = easeIn(seg(t, flyAt, flyAt + 0.32));
  if (lean > 0) tf = `translate3d(${lean * 60 + fly * 760}px, ${fly * 30}px, 0) rotate(${lean * 4 + fly * 16}deg)`;
  if (fly > 0) op = 1 - fly;
  card.style.transform = tf;
  card.style.opacity = String(op);
  if (keepStamp) keepStamp.style.opacity = String(clamp(lean * 1.2 + fly));
  if (keepBtn) keepBtn.style.transform = `scale(${1 + 0.12 * Math.sin(Math.PI * seg(t, flyAt - 0.15, flyAt + 0.2))})`;
}

function swipe(t) {
  const windows = [["#sw-1", 10.0, 11.5, 11.0], ["#sw-2", 11.5, 13.0, 12.5], ["#sw-3", 13.0, 15.0, 14.0]];
  windows.forEach(([id, a, b, flyAt]) => {
    const cam = $(id);
    const on = t >= a && t < b;
    cam.style.display = on ? "block" : "none";
    if (!on) return;
    cam.style.transformOrigin = "50% 22%";
    cam.style.transform = `scale(${1.32 + 0.03 * seg(t, 10.0, 15.0)})`;
    swipeCard(cam, t, flyAt, a === 10.0 ? 9.9 : a);
  });
  land($("#cap-swipe"), t, 10.35, 0.3, 20);
}

function results(t) {
  const cam = $("#cam-results");
  cam.style.transformOrigin = "50% 0";
  cam.style.transform = `scale(${1.18 + 0.03 * seg(t, 15, 19.5)}) translateY(${-6 * seg(t, 15, 19.5)}px)`;
  const head = $("#s-results .suggestions-head");
  if (head) land(head, t, 15.05, 0.3, 16);
  $$("#s-results .sug-card").forEach((c, i) => {
    const at = 15.35 + i * 0.07;
    const p = easeOut(seg(t, at, at + 0.3));
    c.style.opacity = String(p);
    c.style.transform = `translateX(${(1 - p) * -22}px)`;
    if (i === 0) c.style.borderColor = t >= 17.0 ? "var(--accent-ink)" : "";
  });
}

function countTo(node, t, a, b, target, fmt) {
  const p = easeOut(seg(t, a, b));
  node.textContent = fmt(target * p);
}

function sheet(t) {
  const cam = $("#cam-sheet");
  cam.style.transformOrigin = "50% 50%";
  cam.style.transform = `translateX(330px) scale(${0.95 + 0.02 * seg(t, 19.5, 24.5)})`;
  const box = $("#s-sheet .modal-box");
  const p = easeOut(seg(t, 19.6, 19.85));
  box.style.opacity = "1";
  box.style.transform = `translateY(${(1 - p) * 28}px)`;
  const scrim = $("#s-sheet .modal-scrim");
  scrim.style.opacity = "1";
  const dd = $$("#s-sheet .uni-modal-figure dd");
  if (dd[0]) countTo(dd[0], t, 19.9, 20.9, 170, (v) => `${Math.round(v)} €`);
  if (dd[1]) countTo(dd[1], t, 20.0, 21.0, 67.8, (v) => `${v.toFixed(1).replace(".", ",")} %`);
  if (dd[2]) countTo(dd[2], t, 20.1, 21.1, 11.8, (v) => `${v.toFixed(1).replace(".", ",")}/20`);
  land($("#cap-sheet"), t, 21.0, 0.3, 20);
}

function explore(t) {
  const cam = $("#cam-explore");
  const pan = easeInOut(seg(t, 26.3, 27.0));
  cam.style.transformOrigin = "50% 0";
  cam.style.transform = `scale(1.3) translateY(${-400 * pan}px)`;
  const loader = $("#ex-loader");
  const step = $("#ex-loader .lookup-loading-step");
  const bar = $("#ex-loader .lookup-loading-bar");
  const inResults = t >= 26.5;
  const res = $("#s-explore .lookup-results");
  [...res.children].forEach((ch) => { ch.style.display = ch === loader ? (inResults ? "none" : "block") : (inResults ? "" : "none"); });
  if (!inResults) {
    if (step) step.textContent = t < 24.9 ? "Recherche…" : t < 26.1 ? "Sélection des écoles autour de Lille…" : "Traitement des résultats…";
    if (bar) bar.style.transform = `scaleX(${t < 24.9 ? 0.3 * seg(t, 24.5, 24.9) + 0.04 : t < 26.1 ? 0.3 + 0.35 * seg(t, 24.9, 26.1) : 0.65 + 0.35 * seg(t, 26.1, 26.45)})`;
    return;
  }
  const head = $("#s-explore .lookup-head");
  if (head) land(head, t, 26.5, 0.25, 12);
  $$("#s-explore .lookup-list li").forEach((li, i) => {
    const at = 26.6 + i * 0.05;
    const p = easeOut(seg(t, at, at + 0.25));
    li.style.opacity = String(p);
    li.style.transform = `translateY(${(1 - p) * 14}px)`;
  });
  $$("#s-explore .pin").forEach((pin, i) => {
    const at = 26.75 + i * 0.25;
    const p = seg(t, at, at + 0.3);
    pin.style.opacity = String(p > 0 ? 1 : 0);
    pin.style.transform = `translateY(${(1 - backOut(p)) * -40}px)`;
  });
}

function tutor(t) {
  const cam = $("#cam-tutor");
  cam.style.transformOrigin = "50% 0";
  const pan = easeInOut(seg(t, 30.0, 30.6));
  cam.style.transform = `scale(${1.22 + 0.02 * pan})`;
  const ta = $("#s-tutor #tutor-prompt");
  const n = Math.round(QUESTION.length * seg(t, 28.6, 29.9));
  if (ta) ta.value = QUESTION.slice(0, n);
  const ans = $("#s-tutor .tutor-answer");
  if (ans) {
    land(ans, t, 30.2, 0.3, 16);
    $$("li", ans).forEach((li, i) => land(li, t, 30.35 + i * 0.18, 0.25, 10));
  }
}

function close(t) {
  const logo = $("#close-logo");
  const p = easeOut(seg(t, 32.05, 32.35));
  logo.style.opacity = String(p);
  logo.style.transform = `scale(${3.2 - 0.2 * (1 - p)})`;
  land($("#close-1"), t, 32.5, 0.3, 24);
  land($("#close-2"), t, 33.0, 0.3, 24);
  land($("#close-3"), t, 33.5, 0.3, 14);
}

const RENDER = { "s-hook": hook, "s-landing": landing, "s-title": title, "s-swipe": swipe, "s-results": results, "s-sheet": sheet, "s-explore": explore, "s-tutor": tutor, "s-close": close };

let ready = false;
window.renderAt = function (t) {
  if (!ready) { setup(); ready = true; }
  SCENES.forEach(([id, a, b]) => {
    const node = document.getElementById(id);
    const on = t >= a && t < b || (id === "s-close" && t >= b);
    node.style.display = on ? "block" : "none";
    if (!on) return;
    // dip through the background: in over 0.2 s, out over the last 0.15 s
    const first = a === 0;
    const last = id === "s-close";
    const fin = first ? 1 : easeOut(seg(t, a, a + 0.2));
    const fout = last ? 1 : 1 - seg(t, b - 0.15, b);
    node.style.opacity = String(Math.min(fin, fout));
    RENDER[id](t);
  });
  return true;
};

window.waitReady = async function () {
  await document.fonts.ready;
  await Promise.all([...document.images].map((img) => (img.complete ? 0 : new Promise((r) => { img.onload = img.onerror = r; }))));
  window.renderAt(0);
  await document.fonts.ready;
  return true;
};
