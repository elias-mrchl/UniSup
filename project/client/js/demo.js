// /dev/demo: a guided walkthrough of the real pages for presenting UniSup.
// It signs in a throwaway demo student, shortens onboarding to a few pre-filled questions and
// adds a step bar (Back / Next / Restart / Exit). Every page underneath is the normal one.
(function () {
  const app = globalThis.UniSupApp;
  if (!app) return;
  const { api, el, state } = app;

  const ROUTE = "/dev/demo";
  const STEP_KEY = "unisup_demo_step";
  const CREDS_KEY = "unisup_demo_creds";
  const PREV_TOKEN_KEY = "unisup_demo_prev_token";
  const DEMO_DOMAIN = "@demo.unisup.eu";

  const QUESTION_KEYS = ["home_country", "home_city", "distance_pref", "fields", "grade_range", "tuition_range"];
  // A student from Lille who likes computer science, with good grades and a moderate budget
  const PERSONA = {
    home_country: "FR",
    home_city: "Lille",
    home_lat: 50.6339,
    home_lon: 3.0551,
    distance_pref: "150",
    fields: ["cs_ai"],
    grade_range: "good",
    tuition_range: "3000",
  };
  const EXPLORE_QUERY = "city=Lille&field=cs_ai&country=FR";
  const TUTOR_PROMPT = {
    en: "I live in Lille, my grades are good, I love coding and AI, and my budget is under €3,000 a year. Where should I apply?",
    fr: "J'habite à Lille, j'ai de bonnes notes, j'adore le code et l'IA, et mon budget est de moins de 3 000 € par an. Où devrais-je postuler ?",
  };
  const TUTOR_CAREER = { en: "Data scientist", fr: "Data scientist" };

  const STEPS = [
    { id: "onboarding", en: "Onboarding", fr: "Questionnaire" },
    { id: "matches", en: "Your matches", fr: "Vos résultats" },
    { id: "school", en: "School sheet", fr: "Fiche école" },
    { id: "explore", en: "Explore", fr: "Explorer" },
    { id: "tutor", en: "AI tutor", fr: "Tuteur IA" },
    { id: "account", en: "Your profile", fr: "Votre profil" },
    { id: "sponsor", en: "For schools", fr: "Côté écoles" },
  ];
  const stepIndex = (id) => STEPS.findIndex((s) => s.id === id);

  const isFr = () => api.getLang() === "fr";
  const tr = (en, fr) => (isFr() ? fr : en);
  let renderSeq = 0;
  let busy = false;

  function urlStep() {
    const id = new URLSearchParams(globalThis.location.search).get("step");
    if (stepIndex(id) >= 0) return id;
    try {
      const saved = sessionStorage.getItem(STEP_KEY);
      if (stepIndex(saved) >= 0) return saved;
    } catch (_) { /* storage blocked */ }
    return "onboarding";
  }

  function stepUrl(id) {
    return id === "explore" ? `${ROUTE}?step=explore&${EXPLORE_QUERY}` : `${ROUTE}?step=${id}`;
  }

  function setStep(id, { replace = false } = {}) {
    if (state.demo) state.demo.step = id;
    try { sessionStorage.setItem(STEP_KEY, id); } catch (_) { /* storage blocked */ }
    const url = stepUrl(id);
    if (replace) globalThis.history.replaceState({}, "", url);
    else globalThis.history.pushState({}, "", url);
  }

  function goTo(id) {
    setStep(id);
    app.renderRoute();
    globalThis.scrollTo({ top: 0, behavior: "instant" });
  }

  // ---- demo account ----
  const isDemoUser = () => Boolean(state.user && String(state.user.email || "").endsWith(DEMO_DOMAIN));
  function randomId(length = 12) {
    const alphabet = "abcdefghijklmnopqrstuvwxyz0123456789";
    const bytes = new Uint32Array(length);
    crypto.getRandomValues(bytes);
    return Array.from(bytes, (b) => alphabet[b % alphabet.length]).join("");
  }

  function buildDemoCreds() {
    return {
      email: ["demo", randomId(10)].join("-") + DEMO_DOMAIN,
      password: [randomId(10), randomId(10)].join("-"),
    };
  }

  function exitDemo() {
    state.demo = null;
    try {
      const prev = sessionStorage.getItem(PREV_TOKEN_KEY);
      if (prev) {
        sessionStorage.removeItem(PREV_TOKEN_KEY);
        api.setToken(prev);
        app.refreshSession();
      }
    } catch (_) { /* storage blocked */ }
  }

  async function signIn(creds) {
    const res = await api.request("/api/auth/login", { method: "POST", body: JSON.stringify(creds) });
    api.setToken(res.token);
    await app.refreshSession();
    return isDemoUser();
  }

  async function ensureDemoUser() {
    if (isDemoUser()) return;
    try {
      const current = api.getToken();
      if (current && !sessionStorage.getItem(PREV_TOKEN_KEY)) sessionStorage.setItem(PREV_TOKEN_KEY, current);
    } catch (_) { /* storage blocked */ }

    let creds = null;
    try { creds = JSON.parse(sessionStorage.getItem(CREDS_KEY) || "null"); } catch (_) { creds = null; }
    if (creds && creds.email && creds.password) {
      try {
        if (await signIn(creds)) return;
      } catch (_) { /* account gone (fresh database): make a new one */ }
    }

    creds = buildDemoCreds();
    const res = await api.request("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        ...creds,
        full_name: "Camille Martin",
        home_country: PERSONA.home_country,
        home_city: PERSONA.home_city,
        preferred_lang: api.getLang(),
      }),
    });
    api.setToken(res.token);
    try { sessionStorage.setItem(CREDS_KEY, JSON.stringify(creds)); } catch (_) { /* storage blocked */ }
    await app.refreshSession();
  }

  // Fresh onboarding state with the persona's answers already chosen
  function loadPersona() {
    app.resetOnboarding();
    const ob = state.onboarding;
    Object.entries(PERSONA).forEach(([k, v]) => {
      ob.answers[k] = Array.isArray(v) ? v.slice() : v;
    });
    ob.swipeKey = "";
    ob.revisitAll = true;
    ob.hydrated = true;
    ob.step = 0;
    ob.currentKey = "";
  }

  async function start(step) {
    await ensureDemoUser();
    state.demo = { step, questionKeys: QUESTION_KEYS.slice() };
    loadPersona();
  }

  async function ensureMatches() {
    const ob = state.onboarding;
    if (ob.done && ob.suggestions) return;
    await app.completeOnboarding();
  }

  // ---- step navigation (no visible controls: arrow keys and the pages' own links) ----
  async function advance() {
    if (busy || !state.demo) return;
    const idx = stepIndex(state.demo.step);
    if (idx >= STEPS.length - 1) return;
    if (STEPS[idx].id === "onboarding") {
      busy = true;
      try {
        await ensureMatches();
      } catch (err) {
        busy = false;
        alertInPage(err.message);
        return;
      }
      busy = false;
    }
    goTo(STEPS[idx + 1].id);
  }

  function prev() {
    if (busy || !state.demo) return;
    const idx = stepIndex(state.demo.step);
    if (idx <= 0) return;
    const target = STEPS[idx - 1].id;
    if (target === "onboarding") state.onboarding.done = false;
    goTo(target);
  }

  function alertInPage(message) {
    const root = document.getElementById("main-content");
    if (!root) return;
    root.querySelectorAll(".demo-error").forEach((n) => n.remove());
    const box = el("div", { class: "container demo-error" }, el("div", { class: "alert alert-error", role: "alert", text: message }));
    root.prepend(box);
  }

  async function renderInitialDemo(root, seq, step) {
    root.appendChild(el("p", { class: "container demo-wait", text: tr("Loading…", "Chargement…") }));
    try {
      await start(step);
    } catch (err) {
      if (seq !== renderSeq) return;
      root.innerHTML = "";
      root.appendChild(el("div", { class: "container demo-error" }, el("div", { class: "alert alert-error", role: "alert", text: err.message })));
      return;
    }
    if (seq === renderSeq) app.renderRoute();
  }

  function resolveDemoStep(step, ob) {
    if (step === "onboarding" && ob.done) return "matches";
    if ((step === "matches" || step === "school") && !ob.done && ob.suggestions) return "onboarding";
    return step;
  }

  async function renderMatchesOrSchoolStep(page, seq, step, ob) {
    if (!ob.done || !ob.suggestions) {
      page.appendChild(el("p", { class: "container demo-wait", text: tr("Finding the matches…", "Recherche des résultats…") }));
      try {
        await ensureMatches();
      } catch (err) {
        if (seq !== renderSeq) return;
        page.innerHTML = "";
        page.appendChild(el("div", { class: "container demo-error" }, el("div", { class: "alert alert-error", role: "alert", text: err.message })));
        return;
      }
      if (seq !== renderSeq) return;
      page.innerHTML = "";
    }
    app.renderOnboarding(page);
    const first = (state.onboarding.suggestions || [])[0];
    if (step === "school" && first) app.openUniversityModal(first.id).catch((err) => { console.error(err); });
  }

  function renderTutorDemoStep(page) {
    app.renderTutor(page);
    const lang = isFr() ? "fr" : "en";
    const prompt = page.querySelector("#tutor-prompt");
    const career = page.querySelector("#tutor-career");
    if (prompt && !prompt.value) prompt.value = TUTOR_PROMPT[lang];
    if (career && !career.value) career.value = TUTOR_CAREER[lang];
  }

  function renderSponsorDemoStep(page) {
    page.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "kicker", style: "margin-bottom:14px;", text: tr("School space", "Espace école") }),
        globalThis.UniSupSponsor
          ? globalThis.UniSupSponsor.schoolPanel({ preview: true })
          : el("p", { text: tr("Not available.", "Indisponible.") }),
      ])
    );
  }

  // ---- rendering ----
  async function render(root) {
    const seq = ++renderSeq;
    const rawStep = urlStep();
    if (!state.demo) {
      await renderInitialDemo(root, seq, rawStep);
      return;
    }

    const step = resolveDemoStep(rawStep, state.onboarding);
    if (step === "explore" && !new URLSearchParams(globalThis.location.search).has("city")) {
      globalThis.history.replaceState({}, "", stepUrl("explore"));
    }
    setStep(step, { replace: true });

    const page = el("div", { class: "demo-page" });
    root.appendChild(page);

    if (step === "matches" || step === "school") {
      await renderMatchesOrSchoolStep(page, seq, step, state.onboarding);
      return;
    }
    if (step === "explore") app.renderExplore(page);
    else if (step === "tutor") renderTutorDemoStep(page);
    else if (step === "account") app.renderAccount(page);
    else if (step === "sponsor") renderSponsorDemoStep(page);
    else app.renderOnboarding(page);
  }

  // Links inside the demo to pages it covers become demo steps; anything else leaves the demo
  function handleNavigate(path) {
    const clean = String(path || "").split("?")[0];
    if (clean === ROUTE) {
      app.renderRoute();
      return true;
    }
    const map = { "/onboarding": "onboarding", "/explore": "explore", "/lookup": "explore", "/tutor": "tutor", "/account": "account" };
    const target = map[clean];
    if (!target) {
      exitDemo();
      return false;
    }
    goTo(target === "onboarding" && state.onboarding.done ? "matches" : target);
    return true;
  }

  // Back/forward out of /dev/demo ends the demo mode (registered before app.js's own listener)
  globalThis.addEventListener("popstate", () => {
    if (globalThis.location.pathname !== ROUTE) exitDemo();
  });

  // Arrow keys move between steps while presenting, unless typing or a dialog is open
  document.addEventListener("keydown", (e) => {
    if (!state.demo || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const tgt = e.target;
    if (tgt && (tgt.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(tgt.tagName))) return;
    if (document.getElementById("uni-detail-modal")) return;
    // On the questions the arrows swipe the cards (handled by app.js)
    if (state.demo.step === "onboarding") return;
    e.preventDefault();
    if (e.key === "ArrowRight") advance().catch((err) => { console.error(err); });
    else prev();
  });

  globalThis.UniSupDemo = { handleNavigate };
  globalThis.UniSupRoutes = Object.assign(globalThis.UniSupRoutes || {}, { [ROUTE]: render });
})();
