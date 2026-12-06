(function () {
  const api = window.UniSupApi;
  const HOUSING_VALUES = ["with_parents", "dorms", "rental_ease"];

  function logAsyncError(err) {
    console.error(err);
  }

  function defaultOnboardingAnswers() {
    return {
      home_country: "",
      home_city: "",
      home_lat: null,
      home_lon: null,
      distance_pref: "",
      countries: [],
      target_cities: [],
      study_duration: "",
      diplomas: [],
      fields: [],
      tuition_range: "",
      total_budget: "",
      aid_options: [],
      salary_range: "",
      career_support: [],
      career_path: "",
      sector: "",
      category_codes: [],
      teaching_style: "",
      assessment_method: "",
      academic_extras: [],
      intl_mobility: [],
      intl_ratio: "",
      grade_range: "",
      entry_style: [],
      class_env: [],
      loc_vibe: [],
      housing_prefs: [],
      transport_modes: [],
      campus_facilities: [],
      student_life: [],
    };
  }

  const state = {
    user: null,
    categories: [],
    groups: [],
    criteriaByCode: {},
    preferences: null,
    onboarding: {
      step: 0,
      optIdx: 0,
      swipeHistory: [],
      mode: loadOnboardingMode(),
      currentKey: "",
      revisitAll: false,
      savedKeys: {},
      hydrated: false,
      dir: "next",
      done: false,
      relaxed: false,
      distanceNote: "",
      notes: [],
      loading: false,
      lastSearchBody: null,
      suggestions: null,
      answers: defaultOnboardingAnswers(),
    },
    exploreTab: "unisup",
    adminTab: "overview",
    wishlistIds: new Set(),
    wishlistItems: [],
  };

  const WISHLIST_STORAGE_KEY = "unisup_wishlist_v1";

  function readGuestWishlist() {
    try {
      const raw = JSON.parse(localStorage.getItem(WISHLIST_STORAGE_KEY) || "null");
      if (!raw || !Array.isArray(raw.items)) return { ids: [], items: [] };
      const items = raw.items.filter((item) => item && Number.isFinite(Number(item.id)) && Number(item.id) > 0);
      return { ids: items.map((item) => Number(item.id)), items };
    } catch (_) {
      return { ids: [], items: [] };
    }
  }

  function writeGuestWishlist(items) {
    try {
      localStorage.setItem(WISHLIST_STORAGE_KEY, JSON.stringify({ ids: items.map((u) => Number(u.id)), items }));
    } catch (_) { /* storage blocked */ }
  }

  function clearGuestWishlist() {
    try { localStorage.removeItem(WISHLIST_STORAGE_KEY); } catch (_) { /* storage blocked */ }
  }

  function wishlistSummary(u) {
    return {
      id: Number(u.id),
      name: u.name || "",
      city: u.city || "",
      country_code: u.country_code || "",
      category_name: u.category_name || "",
      tuition_annual_eur: u.tuition_annual_eur ?? null,
      tuition_is_estimate: Boolean(u.tuition_is_estimate),
      website: u.website || "",
      lat: u.lat ?? null,
      lon: u.lon ?? null,
    };
  }

  function svgBookmark() {
    return svgIcon([["path", { d: "M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" }]], 18, 1.9);
  }

  function wishlistActionLabel(name, saved) {
    const fr = api.getLang() === "fr";
    if (saved) return fr ? `Retirer ${name} de la liste de souhaits` : `Remove ${name} from wishlist`;
    return fr ? `Ajouter ${name} à la liste de souhaits` : `Add ${name} to wishlist`;
  }

  function syncWishlistButtonState(btn) {
    const uid = Number(btn.getAttribute("data-wishlist-btn"));
    const name = btn.getAttribute("data-uni-name") || "";
    const saved = state.wishlistIds.has(uid);
    const fr = api.getLang() === "fr";
    const label = wishlistActionLabel(name, saved);
    btn.classList.toggle("is-saved", saved);
    btn.setAttribute("aria-pressed", String(saved));
    btn.setAttribute("aria-label", label);
    btn.title = label;
    const textNode = btn.querySelector(".wishlist-btn-label");
    if (textNode) {
      textNode.textContent = saved
        ? (fr ? "Dans ma liste" : "Saved to wishlist")
        : (fr ? "Ajouter aux souhaits" : "Add to wishlist");
    }
  }

  let activeWishlistPaint = null;

  function syncWishlistUI() {
    const count = state.wishlistIds.size;
    const badge = document.getElementById("drawer-wishlist-badge");
    if (badge) {
      badge.hidden = count <= 0;
      badge.textContent = count > 99 ? "99+" : String(count);
    }
    document.querySelectorAll("[data-wishlist-count]").forEach((node) => {
      node.textContent = count > 0 ? `(${count})` : "";
      node.hidden = count <= 0;
    });
    document.querySelectorAll("[data-wishlist-btn]").forEach(syncWishlistButtonState);
    if (typeof activeWishlistPaint === "function") {
      if (document.querySelector(".wishlist-page")) activeWishlistPaint();
      else activeWishlistPaint = null;
    }
  }

  async function loadWishlist() {
    if (state.user) {
      try {
        const guest = readGuestWishlist();
        const res = guest.ids.length > 0
          ? await api.request("/api/wishlist/merge", {
              method: "POST",
              body: JSON.stringify({ university_ids: guest.ids }),
            })
          : await api.request("/api/wishlist");
        if (guest.ids.length > 0) clearGuestWishlist();
        state.wishlistItems = res.wishlist || [];
        state.wishlistIds = new Set((res.ids || state.wishlistItems.map((u) => u.id)).map(Number));
      } catch (_) {
        state.wishlistItems = [];
        state.wishlistIds = new Set();
      }
    } else {
      const guest = readGuestWishlist();
      state.wishlistItems = guest.items;
      state.wishlistIds = new Set(guest.ids);
    }
    syncWishlistUI();
  }

  const wishlistPendingSeq = new Map();

  async function toggleWishlist(uni, { onToggle, onError } = {}) {
    const uid = Number(uni && uni.id);
    if (!uid) return;
    const mySeq = (wishlistPendingSeq.get(uid) || 0) + 1;
    wishlistPendingSeq.set(uid, mySeq);
    const wasSaved = state.wishlistIds.has(uid);

    if (wasSaved) {
      state.wishlistIds.delete(uid);
      state.wishlistItems = state.wishlistItems.filter((item) => Number(item.id) !== uid);
    } else {
      state.wishlistIds.add(uid);
      state.wishlistItems = [wishlistSummary(uni), ...state.wishlistItems.filter((item) => Number(item.id) !== uid)];
    }
    syncWishlistUI();
    if (onToggle) onToggle(!wasSaved);

    if (state.user) {
      try {
        if (wasSaved) {
          await api.request(`/api/wishlist/${uid}`, { method: "DELETE" });
        } else {
          await api.request("/api/wishlist", { method: "POST", body: JSON.stringify({ university_id: uid }) });
        }
      } catch (err) {
        if (wishlistPendingSeq.get(uid) === mySeq) {
          if (wasSaved) {
            state.wishlistIds.add(uid);
            state.wishlistItems = [wishlistSummary(uni), ...state.wishlistItems.filter((item) => Number(item.id) !== uid)];
          } else {
            state.wishlistIds.delete(uid);
            state.wishlistItems = state.wishlistItems.filter((item) => Number(item.id) !== uid);
          }
          syncWishlistUI();
          if (onToggle) onToggle(wasSaved);
        }
        if (onError) onError(err);
      }
    } else {
      writeGuestWishlist(state.wishlistItems);
    }
  }

  function wishlistButton(u, { compact = false, onToggle = null, onError = null } = {}) {
    const fr = api.getLang() === "fr";
    const saved = state.wishlistIds.has(Number(u.id));
    const label = wishlistActionLabel(u.name || "", saved);
    const btn = el("button", {
      type: "button",
      class: `wishlist-btn${compact ? " wishlist-btn-compact" : " btn btn-secondary wishlist-btn-full"}${saved ? " is-saved" : ""}`,
      "data-wishlist-btn": String(u.id),
      "data-uni-name": u.name || "",
      "aria-pressed": String(saved),
      "aria-label": label,
      title: label,
      onClick: (e) => {
        e.stopPropagation();
        toggleWishlist(u, { onToggle, onError }).catch(logAsyncError);
      },
    }, [
      svgBookmark(),
      compact ? null : el("span", {
        class: "wishlist-btn-label",
        text: saved ? (fr ? "Dans ma liste" : "Saved to wishlist") : (fr ? "Ajouter aux souhaits" : "Add to wishlist"),
      }),
    ].filter(Boolean));
    return btn;
  }

  function hydrateOnboardingState(revisitAll = false) {
    const answers = defaultOnboardingAnswers();
    const savedKeys = {};
    const u = state.user;
    if (u && u.onboarding_answers && typeof u.onboarding_answers === "object") {
      Object.keys(answers).forEach((k) => {
        const v = u.onboarding_answers[k];
        if (Array.isArray(v) && v.length > 0) {
          answers[k] = v.slice();
          savedKeys[k] = true;
        } else if (typeof v === "string" && v.trim() !== "") {
          answers[k] = v;
          savedKeys[k] = true;
        } else if (typeof v === "number" && Number.isFinite(v)) {
          answers[k] = v;
          savedKeys[k] = true;
        }
      });
    }
    // "meals" and "transit" used to live in housing_prefs; transport now has its own question.
    if (answers.housing_prefs.includes("transit") && answers.transport_modes.length === 0) {
      answers.transport_modes = ["public_transit"];
      savedKeys.transport_modes = true;
    }
    answers.housing_prefs = answers.housing_prefs.filter((v) => HOUSING_VALUES.includes(v));
    if (answers.housing_prefs.length === 0) delete savedKeys.housing_prefs;

    if (!answers.home_country && u?.home_country) {
      answers.home_country = u.home_country;
      savedKeys.home_country = true;
    }
    if (!answers.home_city && u?.home_city) {
      answers.home_city = u.home_city;
      savedKeys.home_city = true;
    }
    if (!answers.grade_range && u?.grade_avg !== null && u?.grade_avg !== undefined) {
      const g = Number(u.grade_avg);
      answers.grade_range = g >= 16 ? "high" : g >= 13 ? "good" : "pass";
      savedKeys.grade_range = true;
    }
    if (!answers.study_duration && Array.isArray(answers.diplomas) && answers.diplomas.length > 0) {
      const d = answers.diplomas[0];
      answers.study_duration = d === "BTS" ? "2" : d === "PASS" ? "6+" : ["Ecole d'Ingénieur", "Ecole de Commerce", "CPGE"].includes(d) ? "5" : "3";
      savedKeys.study_duration = true;
    }
    if (!answers.tuition_range && u?.budget_max_eur !== null && u?.budget_max_eur !== undefined) {
      const b = Number(u.budget_max_eur);
      answers.tuition_range = b <= 700 ? "700" : b <= 3000 ? "3000" : b <= 10000 ? "10000" : "any";
      savedKeys.tuition_range = true;
    }
    return { answers, savedKeys, revisitAll };
  }

  function resetOnboarding(options = {}) {
    const { answers, savedKeys, revisitAll } = hydrateOnboardingState(Boolean(options.revisitAll));
    state.onboarding = {
      step: 0,
      optIdx: 0,
      swipeHistory: [],
      mode: loadOnboardingMode(),
      currentKey: "",
      revisitAll,
      savedKeys,
      hydrated: Boolean(state.user),
      dir: "next",
      done: false,
      relaxed: false,
      distanceNote: "",
      notes: [],
      loading: false,
      lastSearchBody: null,
      suggestions: null,
      answers,
    };
  }

  function t(key) {
    const dict = window.UNISUP_I18N[api.getLang()] || window.UNISUP_I18N.en;
    return dict[key] || window.UNISUP_I18N.en[key] || key;
  }

  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => {
      if (v === null || v === undefined) return;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "hidden" || k === "checked" || k === "disabled" || k === "selected") node[k] = Boolean(v);
      else if (k.startsWith("on") && typeof v === "function") {
        node.addEventListener(k.slice(2).toLowerCase(), v);
      } else {
        node.setAttribute(k, String(v));
      }
    });
    (Array.isArray(children) ? children : [children]).forEach((c) => {
      if (c === null || c === undefined) return;
      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return node;
  }

  let activeLangDropdown = null;

  function closeOpenLangDropdown() {
    if (activeLangDropdown) {
      activeLangDropdown.close();
      activeLangDropdown = null;
    }
  }

  function svgChevronDown() {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("width", "16");
    s.setAttribute("height", "16");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("fill", "none");
    s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", "2.2");
    s.setAttribute("stroke-linecap", "round");
    s.setAttribute("stroke-linejoin", "round");
    s.setAttribute("class", "lang-dd-chevron");
    s.setAttribute("aria-hidden", "true");
    const p = document.createElementNS(ns, "polyline");
    p.setAttribute("points", "6 9 12 15 18 9");
    s.appendChild(p);
    return s;
  }

  const LANG_FLAG_SVG = {
    en: '<rect width="20" height="14" fill="#012169"/><path d="M0,0 L20,14 M20,0 L0,14" stroke="#fff" stroke-width="2.6"/><path d="M0,0 L20,14 M20,0 L0,14" stroke="#C8102E" stroke-width="1.4"/><path d="M10,0 V14 M0,7 H20" stroke="#fff" stroke-width="4.2"/><path d="M10,0 V14 M0,7 H20" stroke="#C8102E" stroke-width="2.4"/>',
    fr: '<rect width="6.7" height="14" fill="#0055A4"/><rect x="6.7" width="6.7" height="14" fill="#fff"/><rect x="13.3" width="6.7" height="14" fill="#EF4135"/>',
    de: '<rect width="20" height="4.7" fill="#000"/><rect y="4.7" width="20" height="4.7" fill="#D00"/><rect y="9.3" width="20" height="4.7" fill="#FFCE00"/>',
    es: '<rect width="20" height="14" fill="#AA151B"/><rect y="3.5" width="20" height="7" fill="#F1BF00"/><rect x="4" y="5" width="2.5" height="4" rx="0.5" fill="#AA151B"/>',
    it: '<rect width="6.7" height="14" fill="#009246"/><rect x="6.7" width="6.7" height="14" fill="#fff"/><rect x="13.3" width="6.7" height="14" fill="#CE2B37"/>',
    pt: '<rect width="8" height="14" fill="#006600"/><rect x="8" width="12" height="14" fill="#FF0000"/><circle cx="8" cy="7" r="2.6" fill="#FF0"/>',
    nl: '<rect width="20" height="4.7" fill="#AE1C28"/><rect y="4.7" width="20" height="4.7" fill="#fff"/><rect y="9.3" width="20" height="4.7" fill="#21468B"/>',
    pl: '<rect width="20" height="7" fill="#fff"/><rect y="7" width="20" height="7" fill="#DC143C"/>',
    ro: '<rect width="6.7" height="14" fill="#002B7F"/><rect x="6.7" width="6.7" height="14" fill="#FCD116"/><rect x="13.3" width="6.7" height="14" fill="#CE1126"/>',
    el: '<rect width="20" height="14" fill="#0D5EAF"/><path d="M0,2.3 H20 M0,5.4 H20 M0,8.6 H20 M0,11.7 H20" stroke="#fff" stroke-width="1.5"/><rect width="8" height="7.8" fill="#0D5EAF"/><path d="M4,0 V7.8 M0,3.9 H8" stroke="#fff" stroke-width="1.6"/>',
    cs: '<rect width="20" height="7" fill="#fff"/><rect y="7" width="20" height="7" fill="#D7141A"/><polygon points="0,0 10,7 0,14" fill="#11457E"/>',
    hu: '<rect width="20" height="4.7" fill="#CE2939"/><rect y="4.7" width="20" height="4.7" fill="#fff"/><rect y="9.3" width="20" height="4.7" fill="#477050"/>',
    sv: '<rect width="20" height="14" fill="#006AA7"/><path d="M7,0 V14 M0,7 H20" stroke="#FECC00" stroke-width="2.6"/>',
    bg: '<rect width="20" height="4.7" fill="#fff"/><rect y="4.7" width="20" height="4.7" fill="#00966E"/><rect y="9.3" width="20" height="4.7" fill="#D62612"/>',
    da: '<rect width="20" height="14" fill="#C60C30"/><path d="M7,0 V14 M0,7 H20" stroke="#fff" stroke-width="2.4"/>',
    fi: '<rect width="20" height="14" fill="#fff"/><path d="M7,0 V14 M0,7 H20" stroke="#003580" stroke-width="2.8"/>',
    sk: '<rect width="20" height="4.7" fill="#fff"/><rect y="4.7" width="20" height="4.7" fill="#0B4EA2"/><rect y="9.3" width="20" height="4.7" fill="#EE1C25"/><rect x="4.2" y="4.3" width="3.4" height="5" rx="1" fill="#EE1C25" stroke="#fff" stroke-width="0.6"/>',
    hr: '<rect width="20" height="4.7" fill="#FF0000"/><rect y="4.7" width="20" height="4.7" fill="#fff"/><rect y="9.3" width="20" height="4.7" fill="#171796"/><rect x="8.2" y="4.4" width="3.6" height="4.6" fill="#FF0000"/>',
    lt: '<rect width="20" height="4.7" fill="#FDB913"/><rect y="4.7" width="20" height="4.7" fill="#006A44"/><rect y="9.3" width="20" height="4.7" fill="#C1272D"/>',
    sl: '<rect width="20" height="4.7" fill="#fff"/><rect y="4.7" width="20" height="4.7" fill="#005DA4"/><rect y="9.3" width="20" height="4.7" fill="#ED1C24"/><rect x="4" y="3.5" width="2.8" height="3.2" fill="#005DA4"/>',
    lv: '<rect width="20" height="14" fill="#9E3039"/><rect y="5.6" width="20" height="2.8" fill="#fff"/>',
    et: '<rect width="20" height="4.7" fill="#0072CE"/><rect y="4.7" width="20" height="4.7" fill="#000"/><rect y="9.3" width="20" height="4.7" fill="#fff"/>',
    ga: '<rect width="6.7" height="14" fill="#169B62"/><rect x="6.7" width="6.7" height="14" fill="#fff"/><rect x="13.3" width="6.7" height="14" fill="#FF883E"/>',
    mt: '<rect width="10" height="14" fill="#fff"/><rect x="10" width="10" height="14" fill="#CF142B"/><path d="M3,2 V5 M1.5,3.5 H4.5" stroke="#94A3B8" stroke-width="1.2"/>',
  };

  function svgLangFlag(code) {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("width", "20");
    s.setAttribute("height", "14");
    s.setAttribute("viewBox", "0 0 20 14");
    s.setAttribute("aria-hidden", "true");
    s.setAttribute("class", "lang-dd-flag");
    s.innerHTML = LANG_FLAG_SVG[code] || '<rect width="20" height="14" fill="#cbd5e1"/>';
    return s;
  }

  function createLangDropdown({ id, value, compact = false, ariaLabel = "", onChange = null }) {
    const langs = window.UNISUP_EU_LANGS || [
      { code: "en", label: "EN · English" },
      { code: "fr", label: "FR · Français" },
    ];
    let selectedCode = langs.some((l) => l.code === value) ? value : langs[0].code;
    let isOpen = false;
    let filtered = langs.slice();
    let highlightIdx = -1;

    const findLabel = (code) => (langs.find((l) => l.code === code) || langs[0]).label;

    const wrap = el("div", { class: `lang-dd${compact ? " lang-dd-compact" : ""}` });
    const flagSlot = el("span", { class: "lang-dd-flag-wrap" }, svgLangFlag(selectedCode));
    const labelSpan = el("span", { class: "lang-dd-label", text: findLabel(selectedCode) });
    const trigger = el(
      "button",
      {
        id,
        type: "button",
        class: "lang-dd-trigger",
        "aria-haspopup": "listbox",
        "aria-expanded": "false",
        "aria-label": ariaLabel || null,
      },
      [el("span", { class: "lang-dd-trigger-main" }, [flagSlot, labelSpan]), svgChevronDown()]
    );

    const searchInp = el("input", {
      type: "text",
      class: "lang-dd-search",
      placeholder: api.getLang() === "fr" ? "Rechercher une langue..." : "Search language...",
      autocapitalize: "none",
      autocorrect: "off",
      autocomplete: "off",
      spellcheck: "false",
      "aria-label": "Filter languages",
    });
    const listEl = el("div", { class: "lang-dd-list", role: "listbox" });
    const menu = el("div", { class: "lang-dd-menu", hidden: true }, [
      el("div", { class: "lang-dd-search-wrap" }, searchInp),
      listEl,
    ]);

    function setValue(code, notify = false) {
      if (!langs.some((l) => l.code === code)) return;
      const changed = code !== selectedCode;
      selectedCode = code;
      flagSlot.innerHTML = "";
      flagSlot.appendChild(svgLangFlag(code));
      labelSpan.textContent = findLabel(code);
      if (notify && changed && typeof onChange === "function") {
        onChange(selectedCode);
      }
    }

    function renderOptions() {
      const q = searchInp.value.trim().toLowerCase();
      filtered = q
        ? langs.filter((l) => l.label.toLowerCase().includes(q) || l.code.toLowerCase().includes(q))
        : langs.slice();
      listEl.innerHTML = "";

      if (filtered.length === 0) {
        listEl.appendChild(
          el("div", {
            class: "lang-dd-empty",
            text: api.getLang() === "fr" ? "Aucune langue trouvée" : "No language found",
          })
        );
        return;
      }

      if (highlightIdx >= filtered.length) highlightIdx = filtered.length - 1;
      filtered.forEach((item, idx) => {
        const isSel = item.code === selectedCode;
        const optBtn = el(
          "button",
          {
            type: "button",
            role: "option",
            class: `lang-dd-option${isSel ? " is-selected" : ""}${idx === highlightIdx ? " is-highlighted" : ""}`,
            "aria-selected": String(isSel),
            "data-code": item.code,
            onClick: (e) => {
              e.stopPropagation();
              close();
              setValue(item.code, true);
              trigger.focus({ preventScroll: true });
            },
          },
          [
            el("span", { class: "lang-dd-opt-main" }, [
              svgLangFlag(item.code),
              el("span", { text: item.label }),
            ]),
          ]
        );
        listEl.appendChild(optBtn);
      });
    }

    function scrollHighlightedIntoView() {
      const target =
        listEl.querySelector(".lang-dd-option.is-highlighted") ||
        listEl.querySelector(".lang-dd-option.is-selected");
      if (target) target.scrollIntoView({ block: "nearest" });
    }

    function open() {
      if (isOpen) return;
      closeOpenLangDropdown();
      isOpen = true;
      activeLangDropdown = controller;

      const rect = trigger.getBoundingClientRect();
      const spaceBelow = window.innerHeight - rect.bottom;
      const spaceAbove = rect.top;
      wrap.classList.toggle("open-up", spaceBelow < 290 && spaceAbove > spaceBelow);
      wrap.classList.add("is-open");
      trigger.setAttribute("aria-expanded", "true");

      searchInp.value = "";
      searchInp.placeholder = api.getLang() === "fr" ? "Rechercher une langue..." : "Search language...";
      highlightIdx = langs.findIndex((l) => l.code === selectedCode);
      renderOptions();
      menu.hidden = false;

      requestAnimationFrame(() => {
        scrollHighlightedIntoView();
        if (window.matchMedia("(pointer: fine)").matches) {
          searchInp.focus({ preventScroll: true });
        }
      });
    }

    function close() {
      if (!isOpen) return;
      isOpen = false;
      menu.hidden = true;
      wrap.classList.remove("is-open", "open-up");
      trigger.setAttribute("aria-expanded", "false");
      if (activeLangDropdown === controller) {
        activeLangDropdown = null;
      }
    }

    function moveHighlight(delta) {
      if (filtered.length === 0) return;
      highlightIdx = (highlightIdx + delta + filtered.length) % filtered.length;
      renderOptions();
      scrollHighlightedIntoView();
    }

    function handleKeyNav(e) {
      if (!isOpen) {
        if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === " ") {
          e.preventDefault();
          open();
        }
        return;
      }
      if (e.key === "ArrowDown") {
        e.preventDefault();
        moveHighlight(1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        moveHighlight(-1);
      } else if (e.key === "Home") {
        e.preventDefault();
        highlightIdx = 0;
        renderOptions();
        scrollHighlightedIntoView();
      } else if (e.key === "End") {
        e.preventDefault();
        highlightIdx = Math.max(0, filtered.length - 1);
        renderOptions();
        scrollHighlightedIntoView();
      } else if (e.key === "Enter") {
        e.preventDefault();
        const pick = filtered[Math.max(0, highlightIdx)];
        if (pick) {
          close();
          setValue(pick.code, true);
          trigger.focus({ preventScroll: true });
        }
      } else if (e.key === "Escape") {
        e.preventDefault();
        close();
        trigger.focus({ preventScroll: true });
      }
    }

    trigger.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (isOpen) close();
      else open();
    });
    trigger.addEventListener("keydown", handleKeyNav);

    searchInp.addEventListener("input", () => {
      highlightIdx = 0;
      renderOptions();
    });
    searchInp.addEventListener("keydown", handleKeyNav);
    menu.addEventListener("click", (e) => e.stopPropagation());

    Object.defineProperty(trigger, "value", {
      get: () => selectedCode,
      set: (next) => {
        setValue(next, false);
      },
      configurable: true,
    });

    wrap.append(trigger, menu);
    const controller = {
      el: wrap,
      trigger,
      open,
      close,
      get value() {
        return selectedCode;
      },
      set value(next) {
        setValue(next, false);
      },
      contains: (target) => wrap.contains(target),
    };
    return controller;
  }

  function syncThemeControls(mode) {
    const active = mode || (window.UniSupTheme ? window.UniSupTheme.getTheme() : "light");
    document.querySelectorAll("[data-theme-choice]").forEach((btn) => {
      const isSelected = btn.getAttribute("data-theme-choice") === active;
      btn.classList.toggle("active", isSelected);
      btn.setAttribute("aria-pressed", String(isSelected));
    });
  }

  function updateHeader() {
    const path = window.location.pathname || "/";
    document.querySelectorAll(".nav-link, .drawer-link").forEach((a) => {
      const active = a.getAttribute("data-route") === path;
      a.classList.toggle("active", active);
      if (active) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    const lang = api.getLang();
    document.documentElement.lang = lang;
    const drawerLang = document.getElementById("drawer-lang-select");
    if (drawerLang && drawerLang.value !== lang) {
      drawerLang.value = lang;
    }

    const signedIn = Boolean(state.user);
    const dOnb = document.getElementById("drawer-onboarding-link");
    const dOnbLbl = document.getElementById("drawer-onboarding-label");
    if (dOnb && dOnbLbl) {
      // Shown to visitors and to students who skipped the questions at sign-up; once answers are
      // saved, they are edited from the results page instead.
      dOnbLbl.setAttribute("data-i18n", "drawer_onboarding");
      dOnb.hidden = signedIn && hasSavedOnboardingAnswers(state.user);
    }

    document.querySelectorAll("[data-i18n]").forEach((node) => {
      node.textContent = t(node.getAttribute("data-i18n"));
    });

    const isAdmin = Boolean(state.user && state.user.role === "admin");
    const navAcc = document.getElementById("nav-account-link");
    const navAdmin = document.getElementById("nav-admin-link");
    if (navAcc) navAcc.hidden = !signedIn;
    if (navAdmin) navAdmin.hidden = !isAdmin;

    const dUserBox = document.getElementById("drawer-user-box");
    if (dUserBox) {
      dUserBox.hidden = !signedIn;
      if (signedIn) {
        const who = state.user.full_name || state.user.email;
        document.getElementById("drawer-user-name").textContent = who;
        document.getElementById("drawer-user-email").textContent = state.user.email;
        dUserBox.dataset.initial = who.trim().charAt(0).toUpperCase();
      }
    }
    const dAcc = document.getElementById("drawer-account-link");
    const dAdmin = document.getElementById("drawer-admin-link");
    const dLogout = document.getElementById("drawer-logout-btn");
    const dFooter = document.getElementById("drawer-footer");
    const dAuthRow = document.getElementById("drawer-auth-row");
    const dLogin = document.getElementById("drawer-login-link");
    const dReg = document.getElementById("drawer-register-link");
    if (dAcc) dAcc.hidden = !signedIn;
    if (dAdmin) dAdmin.hidden = !isAdmin;
    if (dLogout) dLogout.hidden = !signedIn;
    if (dFooter) dFooter.hidden = !signedIn;
    if (dAuthRow) dAuthRow.hidden = signedIn;
    if (dLogin) dLogin.hidden = signedIn;
    if (dReg) dReg.hidden = signedIn;

    if (window.UniSupSchool) window.UniSupSchool.syncNav();
    syncThemeControls();
  }

  let drawerTimer = 0;

  function setPageInert(isInert) {
    const header = document.querySelector(".site-header");
    const main = document.getElementById("main-content");
    const footer = document.querySelector(".site-footer");
    if (header) header.inert = isInert;
    if (main) main.inert = isInert;
    if (footer) footer.inert = isInert;
  }

  function openDrawer() {
    const drawer = document.getElementById("nav-drawer");
    const scrim = document.getElementById("drawer-scrim");
    const btn = document.getElementById("menu-toggle-btn");
    if (!drawer || !scrim) return;
    window.clearTimeout(drawerTimer);
    drawer.hidden = false;
    scrim.hidden = false;
    drawer.querySelectorAll(".drawer-link:not([hidden])").forEach((a, i) => {
      a.style.setProperty("--i", String(i + 1));
    });
    setPageInert(true);
    void drawer.offsetWidth;
    drawer.classList.add("open");
    scrim.classList.add("open");
    document.getElementById("drawer-close-btn")?.focus();
    if (btn) btn.setAttribute("aria-expanded", "true");
  }

  function closeDrawer() {
    closeOpenLangDropdown();
    const drawer = document.getElementById("nav-drawer");
    const scrim = document.getElementById("drawer-scrim");
    const btn = document.getElementById("menu-toggle-btn");
    if (!drawer || !scrim) return;
    setPageInert(false);
    if (drawer.contains(document.activeElement) && btn) btn.focus();
    drawer.classList.remove("open");
    scrim.classList.remove("open");
    if (btn) btn.setAttribute("aria-expanded", "false");
    window.clearTimeout(drawerTimer);
    drawerTimer = window.setTimeout(() => {
      drawer.hidden = true;
      scrim.hidden = true;
    }, 260);
  }

  async function performLogout() {
    closeDrawer();
    try {
      await api.request("/api/auth/logout", { method: "POST", body: "{}" });
    } catch (_) {
      // Clear local session even if the server cannot be reached.
    } finally {
      api.setToken("");
      state.user = null;
      state.preferences = null;
      resetOnboarding();
      await loadWishlist();
      navigate("/");
    }
  }

  function navigate(path) {
    // Inside /dev/demo, links to pages the demo covers move between its steps instead
    if (state.demo && window.UniSupDemo && window.UniSupDemo.handleNavigate(path)) return;
    if (window.location.pathname !== path) {
      window.history.pushState({}, "", path);
    }
    renderRoute();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  async function loadMetadata() {
    const [catRes, critRes] = await Promise.all([
      api.request("/api/categories"),
      api.request("/api/criteria"),
    ]);
    state.categories = catRes.categories || [];
    state.groups = critRes.groups || [];
    state.criteriaByCode = {};
    state.groups.forEach((g) => {
      g.criteria.forEach((c) => {
        state.criteriaByCode[c.code] = c;
      });
    });
  }

  async function refreshSession() {
    if (!api.getToken()) {
      state.user = null;
      state.preferences = null;
      await loadWishlist();
      return;
    }
    try {
      const me = await api.request("/api/auth/me");
      state.user = me.user;
      state.preferences = await api.request("/api/preferences");
    } catch (err) {
      if (err && (err.status === 401 || err.status === 403)) {
        api.setToken("");
      }
      state.user = null;
      state.preferences = null;
    }
    await loadWishlist();
  }

  /* ---------------- LANDING PAGE (/) ---------------- */
  function renderLanding(root) {
    const hero = el("section", { class: "hero" }, [
      el("img", { src: "/assets/hero-grid.svg", alt: "", "aria-hidden": "true", class: "hero-bg" }),
      el("div", { class: "hero-vignette", "aria-hidden": "true" }),
      el("div", { class: "container hero-content" }, [
        el("div", { class: "kicker", text: t("land_kicker") }),
        el("h1", {}, (() => {
          // The product name is drawn in the brand blue; translations may add a suffix (UniSuppal).
          const title = t("land_title");
          const at = title.indexOf("UniSup");
          if (at < 0) return [title];
          return [title.slice(0, at), el("span", { class: "brand-word", text: "UniSup" }), title.slice(at + 6)];
        })()),
        el("p", { class: "hero-lead measure", text: t("land_lead") }),
        el("div", { class: "hero-cta-row" }, [
          el("a", {
            href: state.user ? "/explore" : "/register",
            class: "btn btn-primary",
            onClick: (e) => {
              e.preventDefault();
              navigate(state.user ? "/explore" : "/register");
            },
          }, [
            el("span", { text: state.user ? t("nav_explore") : t("hero_cta_primary") }),
            icon("arrowRight", 16),
          ]),
          state.user ? null : el("a", {
            href: "/explore",
            class: "btn btn-secondary",
            onClick: (e) => {
              e.preventDefault();
              navigate("/explore");
            },
          }, [
            icon("compass", 16),
            el("span", { text: t("hero_cta_secondary") }),
          ]),
        ]),
        el("div", { class: "hero-metrics" }, [
          el("div", {}, [
            el("div", { class: "metric-head" }, [
              icon("building", 20),
              el("span", { class: "metric-value tabular", text: t("land_m1_val") }),
            ]),
            el("span", { class: "metric-label", text: t("land_m1_lbl") }),
          ]),
          el("div", {}, [
            el("div", { class: "metric-head green" }, [
              icon("globe", 20),
              el("span", { class: "metric-value green tabular", text: t("land_m2_val") }),
            ]),
            el("span", { class: "metric-label", text: t("land_m2_lbl") }),
          ]),
          el("div", {}, [
            el("div", { class: "metric-head" }, [
              icon("mapPin", 20),
              el("span", { class: "metric-value tabular", text: t("land_m3_val") }),
            ]),
            el("span", { class: "metric-label", text: t("land_m3_lbl") }),
          ]),
        ]),
      ]),
    ]);

    // Presentation video. youtube-nocookie: YouTube sets no cookies until the visitor presses play.
    const videoBand = el("section", { class: "band band-video", "aria-labelledby": "video-heading" }, [
      el("div", { class: "container" }, [
        el("div", { "data-reveal": "left" }, [
          el("div", { class: "kicker", text: t("land_video_kicker") }),
          el("h2", { id: "video-heading", style: "margin-top:8px; font-size:26px;", text: t("land_video_title") }),
        ]),
        el("div", { class: "video-frame", "data-reveal": "up" }, [
          el("iframe", {
            src: "https://www.youtube-nocookie.com/embed/ILXSHSJtcDs?rel=0",
            title: t("land_video_frame"),
            loading: "lazy",
            allow: "accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share",
            referrerpolicy: "strict-origin-when-cross-origin",
            allowfullscreen: "",
          }),
        ]),
      ]),
    ]);

    const howBand = el("section", { class: "band" }, [
      el("div", { class: "container" }, [
        el("div", { "data-reveal": "left" }, [
          el("div", { class: "kicker kicker-green", text: t("land_how_kicker") }),
          el("h2", { style: "margin-top:8px; font-size:26px;", text: t("land_how_title") }),
        ]),
        el("ol", { class: "steps-strip" }, [
          ["01", t("land_s1_title")],
          ["02", t("land_s2_title")],
          ["03", t("land_s3_title")],
        ].map(([num, title], i) =>
          el("li", {
            class: "step-block",
            "data-reveal": i === 0 ? "left" : i === 2 ? "right" : "up",
            "data-reveal-delay": String(i),
          }, [
            el("span", { class: "step-num tabular", text: num }),
            el("h3", { text: title }),
          ])
        )),
      ]),
    ]);

    const featureItems = [
      ["layers", "blue", t("land_f1_title"), t("land_f1_desc")],
      ["award", "green", t("land_f2_title"), t("land_f2_desc")],
      ["mapPin", "blue", t("land_f3_title"), t("land_f3_desc")],
      ["wallet", "green", t("land_f4_title"), t("land_f4_desc")],
      ["chat", "blue", t("land_f5_title"), t("land_f5_desc")],
      ["globe", "green", t("land_f6_title"), t("land_f6_desc")],
    ];

    const featuresBand = el("section", { class: "band band-features" }, [
      el("div", { class: "container" }, [
        el("div", { "data-reveal": "left" }, [
          el("div", { class: "kicker", text: t("land_feat_sub") }),
          el("h2", { style: "margin-top:8px; font-size:26px;", text: t("land_feat_title") }),
        ]),
        el("div", { class: "feat-sections-grid" }, featureItems.map(([iconName, tone, title, desc], i) =>
          el("article", {
            class: "feat-section-card",
            "data-reveal": i % 2 === 0 ? "left" : "right",
            "data-reveal-delay": String(i % 2),
          }, [
            el("span", { class: tone === "green" ? "feat-icon-wrap green" : "feat-icon-wrap" }, icon(iconName, 20)),
            el("div", { class: "feat-section-copy" }, [
              el("h3", { text: title }),
              el("p", { text: desc }),
            ]),
          ])
        )),
      ]),
    ]);

    const faqItems = [
      [t("land_faq_q1"), t("land_faq_a1")],
      [t("land_faq_q2"), t("land_faq_a2")],
      [t("land_faq_q3"), t("land_faq_a3")],
      [t("land_faq_q6"), t("land_faq_a6")],
    ];

    const faqBand = el("section", { class: "band band-faq", "aria-labelledby": "faq-heading" }, [
      el("div", { class: "container" }, [
        el("div", { class: "faq-header", "data-reveal": "up" }, [
          el("div", { class: "kicker", text: t("land_faq_kicker") }),
          el("h2", { id: "faq-heading", style: "margin-top:8px; font-size:26px;", text: t("land_faq_title") }),
        ]),
        el("div", { class: "faq-list", "data-reveal": "up", "data-reveal-delay": "1" }, faqItems.map(([q, a]) =>
          el("details", { class: "faq-item" }, [
            el("summary", { class: "faq-summary" }, [
              el("span", { class: "faq-chevron", "aria-hidden": "true" }, svgIcon([["polyline", { points: "6 9 12 15 18 9" }]], 16, 2)),
              el("span", { text: q }),
            ]),
            el("div", { class: "faq-answer" }, [
              el("p", { text: a }),
            ]),
          ])
        )),
      ]),
    ]);

    root.appendChild(hero);
    root.appendChild(videoBand);
    root.appendChild(howBand);
    root.appendChild(featuresBand);
    root.appendChild(faqBand);

    if (window.UniSupHeroAtlas) {
      window.UniSupHeroAtlas.mount(hero);
    }
  }

  /* ---------------- LOGIN PAGE (/login) ---------------- */
  function svgEye(visible) {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("width", "18");
    s.setAttribute("height", "18");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("fill", "none");
    s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", "1.8");
    s.setAttribute("stroke-linecap", "round");
    s.setAttribute("stroke-linejoin", "round");
    s.setAttribute("aria-hidden", "true");
    if (visible) {
      const p1 = document.createElementNS(ns, "path");
      p1.setAttribute("d", "M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94");
      const p2 = document.createElementNS(ns, "path");
      p2.setAttribute("d", "M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19");
      const p3 = document.createElementNS(ns, "line");
      p3.setAttribute("x1", "1");
      p3.setAttribute("y1", "1");
      p3.setAttribute("x2", "23");
      p3.setAttribute("y2", "23");
      s.append(p1, p2, p3);
    } else {
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", "M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z");
      const c = document.createElementNS(ns, "circle");
      c.setAttribute("cx", "12");
      c.setAttribute("cy", "12");
      c.setAttribute("r", "3");
      s.append(p, c);
    }
    return s;
  }

  function passwordField(id, passInp, label = t("password")) {
    const toggleBtn = el("button", {
      type: "button",
      class: "password-toggle",
      "aria-label": t("show_password"),
      "aria-pressed": "false",
    }, svgEye(false));

    toggleBtn.addEventListener("click", () => {
      const showing = passInp.type === "text";
      passInp.type = showing ? "password" : "text";
      toggleBtn.setAttribute("aria-label", showing ? t("show_password") : t("hide_password"));
      toggleBtn.setAttribute("aria-pressed", String(!showing));
      toggleBtn.innerHTML = "";
      toggleBtn.appendChild(svgEye(!showing));
    });

    return el("div", { class: "field" }, [
      el("label", { for: id, text: label }),
      el("div", { class: "password-wrap" }, [passInp, toggleBtn]),
    ]);
  }

  function renderLogin(root) {
    const feedback = el("div", { "aria-live": "polite" });
    const emailInp = el("input", { id: "login-email", name: "email", type: "email", autocomplete: "username", spellcheck: "false", required: true });
    const passInp = el("input", { id: "login-password", name: "password", type: "password", autocomplete: "current-password", required: true });

    const form = el("form", {
      class: "form-grid",
      onSubmit: async (e) => {
        e.preventDefault();
        feedback.innerHTML = "";
        try {
          const res = await api.request("/api/auth/login", {
            method: "POST",
            body: JSON.stringify({ email: emailInp.value.trim(), password: passInp.value }),
          });
          api.setToken(res.token);
          await refreshSession();
          const hasPrefs = state.preferences && state.preferences.preferences.length > 0;
          navigate((window.UniSupSchool && window.UniSupSchool.redirectAfterLogin()) || (hasPrefs ? "/account" : "/onboarding"));
        } catch (err) {
          feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
        }
      },
    }, [
      el("div", { class: "field" }, [el("label", { for: "login-email", text: t("email") }), emailInp]),
      passwordField("login-password", passInp),
      el("button", { type: "submit", class: "btn btn-primary", text: t("login_submit") }),
    ]);

    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "auth-shell" }, [
          el("div", { class: "auth-header" }, [
            el("div", { class: "kicker", text: t("login_kicker") }),
            el("h1", { text: t("login_title") }),
            el("p", { text: t("login_sub") }),
          ]),
          form,
          feedback,
          el("p", { style: "margin-top:16px; font-size:14px;" }, [
            el("a", {
              href: "/register",
              style: "color:var(--blue-primary); font-weight:600;",
              text: t("login_switch"),
              onClick: (e) => { e.preventDefault(); navigate("/register"); },
            }),
          ]),
        ]),
      ])
    );
  }

  function countrySelect(id, selected, emptyLabel) {
    const lang = api.getLang();
    const sel = el("select", { id }, [
      el("option", { value: "", text: emptyLabel }),
      ...EU_COUNTRIES.slice()
        .sort((a, b) => countryName(a, lang).localeCompare(countryName(b, lang), lang))
        .map((c) => el("option", { value: c.code, text: countryName(c, lang) })),
    ]);
    sel.value = selected || "";
    return sel;
  }

  // Best-effort default from the browser locale ("fr-FR" -> FR); only if it is a supported country.
  function guessCountryFromLocale() {
    const region = String(navigator.language || "").split("-")[1] || "";
    const code = region.toUpperCase();
    return EU_COUNTRIES.some((c) => c.code === code) ? code : "";
  }

  /* ---------------- REGISTER PAGE (/register) ---------------- */
  // Right after sign-up: start the questions now, or skip them and come back later from the menu.
  function showOnboardingChoice(root) {
    root.innerHTML = "";
    const startBtn = el("button", {
      type: "button",
      class: "btn btn-primary",
      onClick: () => navigate("/onboarding"),
    }, [el("span", { text: t("reg_done_start") }), icon("arrowRight", 16)]);
    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "auth-shell reg-choice" }, [
          el("div", { class: "auth-header" }, [
            el("div", { class: "kicker kicker-green", text: t("reg_done_kicker") }),
            el("h1", { text: t("reg_done_title") }),
            el("p", { text: t("reg_done_text").replace("{menu}", t("drawer_onboarding")) }),
          ]),
          el("div", { class: "reg-choice-actions" }, [
            startBtn,
            el("button", {
              type: "button",
              class: "btn btn-secondary",
              text: t("reg_done_skip"),
              onClick: () => navigate("/explore"),
            }),
          ]),
        ]),
      ])
    );
    startBtn.focus();
  }

  function hasSavedOnboardingAnswers(user) {
    const saved = user && user.onboarding_answers;
    if (!saved || typeof saved !== "object") return false;
    return Object.values(saved).some((v) => (Array.isArray(v) ? v.length > 0 : v !== null && v !== undefined && String(v).trim() !== ""));
  }

  function renderRegister(root) {
    const feedback = el("div", { "aria-live": "polite" });
    const nameInp = el("input", { id: "reg-name", name: "full_name", type: "text", autocomplete: "name", required: true });
    const emailInp = el("input", { id: "reg-email", name: "email", type: "email", autocomplete: "username", spellcheck: "false", required: true });
    const passInp = el("input", { id: "reg-pass", name: "password", type: "password", minlength: "6", autocomplete: "new-password", required: true });
    const countryInp = countrySelect("reg-country", guessCountryFromLocale(), t("choose_country"));
    const cityInp = el("input", { id: "reg-city", name: "home_city", type: "text", autocomplete: "address-level2", placeholder: t("q_home_placeholder") });
    const langSel = createLangDropdown({
      id: "reg-lang",
      value: api.getLang(),
      ariaLabel: t("pref_lang"),
    });

    const form = el("form", {
      class: "form-grid",
      onSubmit: async (e) => {
        e.preventDefault();
        feedback.innerHTML = "";
        try {
          const res = await api.request("/api/auth/register", {
            method: "POST",
            body: JSON.stringify({
              full_name: nameInp.value.trim(),
              email: emailInp.value.trim(),
              password: passInp.value,
              home_country: countryInp.value,
              home_city: cityInp.value.trim(),
              preferred_lang: langSel.value,
            }),
          });
          api.setToken(res.token);
          api.setLang(langSel.value);
          await refreshSession();
          resetOnboarding();
          showOnboardingChoice(root);
        } catch (err) {
          feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
        }
      },
    }, [
      el("div", { class: "field" }, [el("label", { for: "reg-name", text: t("full_name") }), nameInp]),
      el("div", { class: "field" }, [el("label", { for: "reg-email", text: t("email") }), emailInp]),
      passwordField("reg-pass", passInp),
      el("div", { class: "form-row-2" }, [
        el("div", { class: "field" }, [el("label", { for: "reg-country", text: t("home_country") }), countryInp]),
        el("div", { class: "field" }, [el("label", { for: "reg-city", text: t("home_city") }), cityInp]),
      ]),
      el("div", { class: "field" }, [el("label", { for: "reg-lang", text: t("pref_lang") }), langSel.el]),
      el("button", { type: "submit", class: "btn btn-green", text: t("reg_submit") }),
    ]);

    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "auth-shell" }, [
          el("div", { class: "auth-header" }, [
            el("div", { class: "kicker kicker-green", text: t("reg_kicker") }),
            el("h1", { text: t("reg_title") }),
            el("p", { text: t("reg_sub") }),
          ]),
          form,
          feedback,
          el("p", { style: "margin-top:16px; font-size:14px;" }, [
            el("a", {
              href: "/login",
              style: "color:var(--blue-primary); font-weight:600;",
              text: t("reg_switch"),
              onClick: (e) => { e.preventDefault(); navigate("/login"); },
            }),
          ]),
        ]),
      ])
    );
  }

  /* ---------------- ONBOARDING (/onboarding) ---------------- */
  function svgArrowRight() {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("width", "20");
    s.setAttribute("height", "20");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("fill", "none");
    s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", "2.2");
    s.setAttribute("stroke-linecap", "round");
    s.setAttribute("stroke-linejoin", "round");
    s.setAttribute("aria-hidden", "true");
    const l = document.createElementNS(ns, "line");
    l.setAttribute("x1", "5");
    l.setAttribute("y1", "12");
    l.setAttribute("x2", "19");
    l.setAttribute("y2", "12");
    const p = document.createElementNS(ns, "polyline");
    p.setAttribute("points", "12 5 19 12 12 19");
    s.append(l, p);
    return s;
  }

  function svgIcon(paths, size = 22, strokeWidth = 2.2) {
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("width", String(size));
    s.setAttribute("height", String(size));
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("fill", "none");
    s.setAttribute("stroke", "currentColor");
    s.setAttribute("stroke-width", String(strokeWidth));
    s.setAttribute("stroke-linecap", "round");
    s.setAttribute("stroke-linejoin", "round");
    s.setAttribute("aria-hidden", "true");
    paths.forEach(([tag, attrs]) => {
      const node = document.createElementNS(ns, tag);
      Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
      s.appendChild(node);
    });
    return s;
  }

  const ICONS = {
    home: [["path", { d: "M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" }], ["polyline", { points: "9 22 9 12 15 12 15 22" }]],
    more: [["circle", { cx: "5", cy: "12", r: "1.5" }], ["circle", { cx: "12", cy: "12", r: "1.5" }], ["circle", { cx: "19", cy: "12", r: "1.5" }]],
    chevronDown: [["polyline", { points: "6 9 12 15 18 9" }]],
    compass: [["circle", { cx: "12", cy: "12", r: "10" }], ["polygon", { points: "16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" }]],
    mapPin: [["path", { d: "M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" }], ["circle", { cx: "12", cy: "10", r: "3" }]],
    navigation: [["polygon", { points: "3 11 22 2 13 21 11 13 3 11" }]],
    globe: [["circle", { cx: "12", cy: "12", r: "10" }], ["line", { x1: "2", y1: "12", x2: "22", y2: "12" }], ["path", { d: "M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" }]],
    building: [["rect", { x: "4", y: "2", width: "16", height: "20", rx: "2" }], ["line", { x1: "9", y1: "22", x2: "9", y2: "18" }], ["line", { x1: "15", y1: "22", x2: "15", y2: "18" }], ["line", { x1: "8", y1: "6", x2: "10", y2: "6" }], ["line", { x1: "14", y1: "6", x2: "16", y2: "6" }], ["line", { x1: "8", y1: "10", x2: "10", y2: "10" }], ["line", { x1: "14", y1: "10", x2: "16", y2: "10" }], ["line", { x1: "8", y1: "14", x2: "10", y2: "14" }], ["line", { x1: "14", y1: "14", x2: "16", y2: "14" }]],
    book: [["path", { d: "M4 19.5A2.5 2.5 0 0 1 6.5 17H20" }], ["path", { d: "M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" }]],
    award: [["circle", { cx: "12", cy: "8", r: "7" }], ["polyline", { points: "8.21 13.89 7 23 12 20 17 23 15.79 13.88" }]],
    wallet: [["path", { d: "M21 12V7H5a2 2 0 0 1 0-4h14v4" }], ["path", { d: "M3 5v14a2 2 0 0 0 2 2h16v-5" }], ["path", { d: "M18 12a2 2 0 0 0 0 4h4v-4z" }]],
    briefcase: [["rect", { x: "2", y: "7", width: "20", height: "14", rx: "2" }], ["path", { d: "M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" }]],
    trendingUp: [["polyline", { points: "23 6 13.5 15.5 8.5 10.5 1 18" }], ["polyline", { points: "17 6 23 6 23 12" }]],
    layers: [["polygon", { points: "12 2 2 7 12 12 22 7 12 2" }], ["polyline", { points: "2 17 12 22 22 17" }], ["polyline", { points: "2 12 12 17 22 12" }]],
    users: [["path", { d: "M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" }], ["circle", { cx: "9", cy: "7", r: "4" }], ["path", { d: "M23 21v-2a4 4 0 0 0-3-3.87" }], ["path", { d: "M16 3.13a4 4 0 0 1 0 7.75" }]],
    chat: [["path", { d: "M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" }]],
    search: [["circle", { cx: "11", cy: "11", r: "8" }], ["line", { x1: "21", y1: "21", x2: "16.65", y2: "16.65" }]],
    rotateCcw: [["polyline", { points: "1 4 1 10 7 10" }], ["path", { d: "M3.51 15a9 9 0 1 0 2.13-9.36L1 10" }]],
    sliders: [["line", { x1: "4", y1: "6", x2: "20", y2: "6" }], ["line", { x1: "4", y1: "12", x2: "20", y2: "12" }], ["line", { x1: "4", y1: "18", x2: "20", y2: "18" }], ["circle", { cx: "9", cy: "6", r: "2" }], ["circle", { cx: "15", cy: "12", r: "2" }], ["circle", { cx: "7", cy: "18", r: "2" }]],
    arrowRight: [["line", { x1: "5", y1: "12", x2: "19", y2: "12" }], ["polyline", { points: "12 5 19 12 12 19" }]],
    arrowLeft: [["line", { x1: "19", y1: "12", x2: "5", y2: "12" }], ["polyline", { points: "12 19 5 12 12 5" }]],
    code: [["polyline", { points: "16 18 22 12 16 6" }], ["polyline", { points: "8 6 2 12 8 18" }]],
    cpu: [["rect", { x: "4", y: "4", width: "16", height: "16", rx: "2" }], ["rect", { x: "9", y: "9", width: "6", height: "6" }], ["line", { x1: "9", y1: "1", x2: "9", y2: "4" }], ["line", { x1: "15", y1: "1", x2: "15", y2: "4" }], ["line", { x1: "9", y1: "20", x2: "9", y2: "23" }], ["line", { x1: "15", y1: "20", x2: "15", y2: "23" }], ["line", { x1: "20", y1: "9", x2: "23", y2: "9" }], ["line", { x1: "20", y1: "14", x2: "23", y2: "14" }], ["line", { x1: "1", y1: "9", x2: "4", y2: "9" }], ["line", { x1: "1", y1: "14", x2: "4", y2: "14" }]],
    heart: [["path", { d: "M22 12h-4l-3 9L9 3l-3 9H2" }]],
    scale: [["path", { d: "M12 3v18" }], ["path", { d: "M3 7h18" }], ["path", { d: "M5 7l-2 7h4l-2-7z" }], ["path", { d: "M19 7l-2 7h4l-2-7z" }]],
    palette: [["path", { d: "M12 19l7-7 3 3-7 7-3-3z" }], ["path", { d: "M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z" }], ["path", { d: "M2 2l7.586 7.586" }]],
    checkSquare: [["polyline", { points: "9 11 12 14 22 4" }], ["path", { d: "M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" }]],
    coffee: [["path", { d: "M18 8h1a4 4 0 0 1 0 8h-1" }], ["path", { d: "M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z" }], ["line", { x1: "6", y1: "1", x2: "6", y2: "4" }], ["line", { x1: "10", y1: "1", x2: "10", y2: "4" }], ["line", { x1: "14", y1: "1", x2: "14", y2: "4" }]],
    car: [["path", { d: "M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2" }], ["circle", { cx: "7", cy: "17", r: "2" }], ["path", { d: "M9 17h6" }], ["circle", { cx: "17", cy: "17", r: "2" }]],
    bike: [["circle", { cx: "18.5", cy: "17.5", r: "3.5" }], ["circle", { cx: "5.5", cy: "17.5", r: "3.5" }], ["circle", { cx: "15", cy: "5", r: "1" }], ["path", { d: "M12 17.5V14l-3-3 4-3 2 3h2" }]],
    footprints: [["path", { d: "M4 16v-2.38C4 11.5 2.97 10.5 3 8c.03-2.72 1.49-6 4.5-6C9.37 2 10 3.8 10 5.5c0 3.11-2 5.66-2 8.68V16a2 2 0 1 1-4 0Z" }], ["path", { d: "M20 20v-2.38c0-2.12 1.03-3.12 1-5.62-.03-2.72-1.49-6-4.5-6C14.63 6 14 7.8 14 9.5c0 3.11 2 5.66 2 8.68V20a2 2 0 1 0 4 0Z" }], ["path", { d: "M16 17h4" }], ["path", { d: "M4 13h4" }]],
    train: [["rect", { x: "4", y: "3", width: "16", height: "16", rx: "2" }], ["path", { d: "M4 11h16" }], ["path", { d: "M12 3v8" }], ["path", { d: "M8 19l-2 3" }], ["path", { d: "M18 22l-2-3" }]],
    plane: [["path", { d: "M17.8 19.2L16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z" }]],
    save: [["path", { d: "M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z" }], ["polyline", { points: "17 21 17 13 7 13 7 21" }], ["polyline", { points: "7 3 7 8 15 8" }]],
    database: [["ellipse", { cx: "12", cy: "5", rx: "9", ry: "3" }], ["path", { d: "M21 12c0 1.66-4 3-9 3s-9-1.34-9-3" }], ["path", { d: "M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5" }]],
  };

  function icon(name, size = 16, strokeWidth = 2) {
    return svgIcon(ICONS[name] || ICONS.compass, size, strokeWidth);
  }

  const QUESTION_ICONS = {
    home_country: "globe",
    home_city: "mapPin",
    distance_pref: "navigation",
    countries: "globe",
    target_cities: "mapPin",
    grade_range: "award",
    diplomas: "book",
    study_duration: "book",
    fields: "layers",
    category_codes: "building",
    tuition_range: "wallet",
    sector: "building",
    housing_prefs: "home",
    transport_modes: "train",
    total_budget: "wallet",
    aid_options: "briefcase",
    teaching_style: "book",
    academic_extras: "globe",
    intl_mobility: "plane",
    career_support: "briefcase",
    salary_range: "trendingUp",
    entry_style: "checkSquare",
    class_env: "users",
    loc_vibe: "compass",
  };

  const OPTION_ICONS = {
    "2": "briefcase",
    "3": "book",
    "5": "award",
    "6+": "heart",
    "35": "home",
    "150": "navigation",
    national: "mapPin",
    europe: "globe",
    high: "award",
    good: "trendingUp",
    pass: "checkSquare",
    Licence: "book",
    BUT: "cpu",
    BTS: "briefcase",
    CPGE: "award",
    "Ecole d'Ingénieur": "cpu",
    "Ecole de Commerce": "trendingUp",
    PASS: "heart",
    Art: "palette",
    cs_ai: "code",
    engineering: "cpu",
    business: "trendingUp",
    health: "heart",
    law: "scale",
    arts: "palette",
    humanities: "book",
    sciences: "compass",
    general_university: "building",
    engineering_school: "cpu",
    business_school: "trendingUp",
    applied_sciences: "layers",
    grande_ecole: "award",
    medical_health: "heart",
    law_political: "scale",
    vocational_alternance: "briefcase",
    art_conservatory: "palette",
    "700": "wallet",
    "3000": "wallet",
    "10000": "wallet",
    any: "globe",
    "8000": "wallet",
    "13000": "wallet",
    "20000": "wallet",
    public: "building",
    private: "briefcase",
    with_parents: "home",
    dorms: "building",
    rental_ease: "home",
    car: "car",
    bike: "bike",
    walk: "footprints",
    public_transit: "train",
    need_aid: "wallet",
    merit: "award",
    alternance: "briefcase",
    part_time: "coffee",
    hands_on_project: "cpu",
    theoretical_lecture: "book",
    flipped_hybrid: "layers",
    english: "globe",
    bilingual: "globe",
    local: "mapPin",
    double_major: "layers",
    research: "search",
    erasmus: "plane",
    double_degree: "award",
    mandatory_abroad: "globe",
    fast_job: "trendingUp",
    internships: "briefcase",
    alumni: "users",
    startups: "cpu",
    "28000": "trendingUp",
    "35000": "trendingUp",
    "45000": "trendingUp",
    "60000": "trendingUp",
    open_admission: "checkSquare",
    grades_only: "award",
    exam_required: "book",
    interview_portfolio: "chat",
    small: "users",
    medium: "users",
    large: "building",
    recorded: "layers",
    major_metropolis: "building",
    mid_student_town: "compass",
    rural_campus: "home",
    clubs_social: "users",
    sports_labs: "cpu",
    library: "book",
    health_disability: "heart",
  };

  function isPhoneViewport() {
    return window.matchMedia("(max-width: 767px)").matches;
  }

  function loadOnboardingMode() {
    try {
      const saved = localStorage.getItem("unisup_onb_mode");
      if (saved === "swipe" || saved === "list") return saved;
    } catch (_) {}
    return "swipe";
  }

  function saveOnboardingMode(mode) {
    try {
      localStorage.setItem("unisup_onb_mode", mode);
    } catch (_) {}
  }

  function isSwipeModeActive(ob) {
    if (ob.mode === "swipe") return true;
    if (ob.mode === "list") return false;
    return isPhoneViewport();
  }

  // All EU member states, the EFTA countries that take part in Erasmus+, and the UK.
  // Names are localised with Intl.DisplayNames; en/fr are the fallback.
  const EU_COUNTRIES = [
    { code: "AT", en: "Austria", fr: "Autriche" },
    { code: "BE", en: "Belgium", fr: "Belgique" },
    { code: "BG", en: "Bulgaria", fr: "Bulgarie" },
    { code: "HR", en: "Croatia", fr: "Croatie" },
    { code: "CY", en: "Cyprus", fr: "Chypre" },
    { code: "CZ", en: "Czechia", fr: "Tchéquie" },
    { code: "DK", en: "Denmark", fr: "Danemark" },
    { code: "EE", en: "Estonia", fr: "Estonie" },
    { code: "FI", en: "Finland", fr: "Finlande" },
    { code: "FR", en: "France", fr: "France" },
    { code: "DE", en: "Germany", fr: "Allemagne" },
    { code: "GR", en: "Greece", fr: "Grèce" },
    { code: "HU", en: "Hungary", fr: "Hongrie" },
    { code: "IE", en: "Ireland", fr: "Irlande" },
    { code: "IT", en: "Italy", fr: "Italie" },
    { code: "LV", en: "Latvia", fr: "Lettonie" },
    { code: "LT", en: "Lithuania", fr: "Lituanie" },
    { code: "LU", en: "Luxembourg", fr: "Luxembourg" },
    { code: "MT", en: "Malta", fr: "Malte" },
    { code: "NL", en: "Netherlands", fr: "Pays-Bas" },
    { code: "PL", en: "Poland", fr: "Pologne" },
    { code: "PT", en: "Portugal", fr: "Portugal" },
    { code: "RO", en: "Romania", fr: "Roumanie" },
    { code: "SK", en: "Slovakia", fr: "Slovaquie" },
    { code: "SI", en: "Slovenia", fr: "Slovénie" },
    { code: "ES", en: "Spain", fr: "Espagne" },
    { code: "SE", en: "Sweden", fr: "Suède" },
    { code: "CH", en: "Switzerland", fr: "Suisse" },
    { code: "NO", en: "Norway", fr: "Norvège" },
    { code: "IS", en: "Iceland", fr: "Islande" },
    { code: "LI", en: "Liechtenstein", fr: "Liechtenstein" },
    { code: "GB", en: "United Kingdom", fr: "Royaume-Uni" },
  ];

  // Town autocomplete is served by GET /api/places (GeoNames gazetteer, whole EU).
  async function fetchPlaces(query, countryCode) {
    const q = String(query || "").trim();
    if (!q) return [];
    const params = new URLSearchParams({ q, limit: "8" });
    if (countryCode) params.set("country", countryCode);
    try {
      const data = await api.request(`/api/places?${params.toString()}`);
      return data.places || [];
    } catch (_) {
      return [];
    }
  }

  function placeSubLabel(p) {
    const parts = [];
    if (p.near) parts.push(t("place_near").replace("{city}", p.near));
    parts.push(p.country || p.country_code);
    return parts.join(" · ");
  }

  function livesOnlyWithParents(a) {
    return a.housing_prefs.length === 1 && a.housing_prefs[0] === "with_parents";
  }

  function sanitizeDependentAnswers(a) {
    if (a.distance_pref === "35") {
      a.countries = [];
      a.target_cities = [];
    } else if (a.distance_pref === "150" || a.distance_pref === "national") {
      a.countries = [];
    }
    if (a.tuition_range === "700") {
      a.sector = "public";
    }
    if (livesOnlyWithParents(a)) {
      a.total_budget = "";
    }
    if (a.diplomas.length === 1) {
      const only = a.diplomas[0];
      if (only === "PASS") {
        if (!a.fields.includes("health")) a.fields = ["health"];
        if (a.category_codes.length === 0) a.category_codes = ["medical_health"];
      } else if (only === "Art" && a.category_codes.length === 0) {
        a.category_codes = ["art_conservatory"];
      } else if (only === "Ecole d'Ingénieur" && a.category_codes.length === 0) {
        a.category_codes = ["engineering_school"];
      } else if (only === "Ecole de Commerce" && a.category_codes.length === 0) {
        a.category_codes = ["business_school"];
      }
    }
  }

  function getOnboardingQuestions(options = {}) {
    const fr = api.getLang() === "fr";
    const ob = state.onboarding;
    const a = options.answersOverride || ob.answers;
    sanitizeDependentAnswers(a);

    const fieldCatMap = {
      cs_ai: ["engineering_school", "applied_sciences", "grande_ecole", "vocational_alternance", "research_institute"],
      engineering: ["engineering_school", "applied_sciences", "grande_ecole", "vocational_alternance", "research_institute"],
      business: ["business_school", "grande_ecole", "applied_sciences", "vocational_alternance"],
      health: ["medical_health", "research_institute"],
      law: ["law_political", "grande_ecole"],
      arts: ["art_conservatory", "applied_sciences"],
      humanities: ["teacher_education", "journalism_media", "social_work", "grande_ecole"],
      sciences: ["research_institute", "sports_staps", "agricultural_vet", "applied_sciences"],
    };
    const specializedCodes = [
      "engineering_school",
      "business_school",
      "applied_sciences",
      "grande_ecole",
      "medical_health",
      "law_political",
      "vocational_alternance",
      "art_conservatory",
      "agricultural_vet",
      "journalism_media",
      "hospitality_tourism",
      "teacher_education",
      "social_work",
      "sports_staps",
      "research_institute",
    ];
    const allowedFromFields = a.fields.length > 0
      ? new Set(a.fields.flatMap((f) => fieldCatMap[f] || []))
      : null;

    const filteredSpecialized = specializedCodes.filter((code) => {
      if (a.tuition_range === "700" && code === "business_school") return false;
      if (allowedFromFields && !allowedFromFields.has(code)) return false;
      return true;
    });
    const catOpts = [
      {
        value: "general_university",
        label: fr ? "Université généraliste (Licence / Bachelor / Master)" : "General University (Bachelor / Master)",
      },
      ...filteredSpecialized
        .map((code) => {
          const cat = state.categories.find((c) => c.code === code);
          return cat ? { value: code, label: cat.name } : null;
        })
        .filter(Boolean),
    ];

    const housingOpts = [
      { value: "with_parents", label: fr ? "Chez mes parents (trajet quotidien)" : "Living with parents (commuting)" },
      { value: "dorms", label: fr ? "Résidence universitaire / CROUS" : "University dorms / CROUS" },
      { value: "rental_ease", label: fr ? "Logement privé / colocation" : "Private rental / flatshare" },
    ].filter((opt) => !(a.distance_pref === "europe" && opt.value === "with_parents"));

    const transportOpts = [
      { value: "public_transit", label: fr ? "Transports en commun" : "Public transport" },
      { value: "bike", label: fr ? "Vélo" : "Bike" },
      { value: "walk", label: fr ? "À pied" : "On foot" },
      { value: "car", label: fr ? "Voiture" : "Car" },
    ];

    const locVibeOpts = [
      { value: "major_metropolis", label: fr ? "Grande métropole (Paris, Lyon, Munich...)" : "Big city energy (Paris, Munich...)" },
      { value: "mid_student_town", label: fr ? "Ville étudiante (Lille, Louvain...)" : "Lively student town (Lille, Leuven...)" },
      { value: "rural_campus", label: fr ? "Campus calme & vert" : "Quiet, green campus" },
      { value: "clubs_social", label: fr ? "Associations actives & vie sociale" : "Active student clubs & social life" },
      { value: "sports_labs", label: fr ? "Labos modernes & infrastructures sportives" : "Modern labs & sports facilities" },
      { value: "library", label: fr ? "Bibliothèque & espaces de travail 24/7" : "24/7 library & study spaces" },
      { value: "health_disability", label: fr ? "Santé, soutien psy & aménagements TND/handicap" : "Health, counseling & learning support" },
    ].filter((opt) => !(a.distance_pref === "35" && ["major_metropolis", "mid_student_town", "rural_campus"].includes(opt.value)));

    const singleImplicitCat = (a.study_duration === "6+" && a.fields.length === 1 && a.fields[0] === "health")
      || (a.diplomas.length === 1 && ["PASS", "Art", "Ecole d'Ingénieur", "Ecole de Commerce"].includes(a.diplomas[0]));

    const allQuestions = [
      {
        key: "home_country",
        type: "country_single",
        kicker: fr ? "Votre point de départ" : "Your Location",
        title: t("q_home_country_title"),
        desc: t("q_home_country_desc"),
        when: (_ans, u, stateOb) => stateOb.revisitAll || !(u?.home_country || "").trim(),
      },
      {
        key: "home_city",
        type: "city_single",
        kicker: fr ? "Votre point de départ" : "Your Location",
        title: t("q_home_title"),
        desc: t("q_home_desc"),
        when: (_ans, u, stateOb) => stateOb.revisitAll || !(u?.home_city || "").trim(),
      },
      {
        key: "distance_pref",
        multi: false,
        cols: 2,
        kicker: fr ? "Distance & Mobilité" : "Distance",
        title: t("q_distance_title"),
        desc: t("q_distance_desc"),
        options: [
          { value: "35", label: fr ? "Même ville / trajet quotidien (< 35 km)" : "Same city / daily commute (< 35 km)" },
          { value: "150", label: fr ? "Même région (< 150 km)" : "Same region (< 150 km)" },
          { value: "national", label: fr ? "Partout dans mon pays" : "Anywhere in my home country" },
          { value: "europe", label: fr ? "Partout en Europe" : "Anywhere in Europe" },
        ],
      },
      {
        key: "countries",
        type: "country_autofill",
        kicker: fr ? "Localisation" : "Target Countries",
        title: t("q_country_title"),
        desc: t("q_country_desc"),
        when: (ans) => !["35", "150", "national"].includes(ans.distance_pref),
      },
      {
        key: "target_cities",
        type: "city_multi",
        kicker: fr ? "Localisation" : "Target Cities",
        title: t("q_target_cities_title"),
        desc: t("q_target_cities_desc"),
        when: (ans) => ans.distance_pref !== "35",
      },
      {
        key: "grade_range",
        multi: false,
        autoDeduceLast: true,
        cols: 2,
        kicker: fr ? "Profil scolaire" : "Academic Profile",
        title: t("q_grade_title"),
        desc: t("q_grade_desc"),
        when: (_ans, u, stateOb) => stateOb.revisitAll || u?.grade_avg === null || u?.grade_avg === undefined,
        options: [
          { value: "high", label: fr ? "Excellent (≈ 16–20 / 20)" : "Excellent (≈ 16–20 / 20)", sub: fr ? "DE 1,0–1,5 · ES 9–10 · IT 28–30 · PL 4,5–5" : "DE 1.0–1.5 · ES 9–10 · IT 28–30 · PL 4.5–5" },
          { value: "good", label: fr ? "Bon (≈ 13–15,9 / 20)" : "Good (≈ 13–15.9 / 20)", sub: fr ? "DE 1,6–2,5 · ES 7–8,9 · IT 24–27 · PL 3,5–4,4" : "DE 1.6–2.5 · ES 7–8.9 · IT 24–27 · PL 3.5–4.4" },
          { value: "pass", label: fr ? "Moyen (≈ 10–12,9 / 20)" : "Average (≈ 10–12.9 / 20)", sub: fr ? "DE 2,6–4,0 · ES 5–6,9 · IT 18–23 · PL 3–3,4" : "DE 2.6–4.0 · ES 5–6.9 · IT 18–23 · PL 3–3.4" },
        ],
      },
      {
        key: "study_duration",
        multi: false,
        cols: 2,
        kicker: fr ? "Durée d'études" : "Study Duration",
        title: t("q_duration_title"),
        desc: t("q_duration_desc"),
        options: [
          { value: "2", label: fr ? "2 ans (Bac+2 · BTS, cycle court)" : "2 years (Short vocational · BTS / HND)", sub: fr ? "Insertion pro rapide" : "Fast track to career" },
          { value: "3", label: fr ? "3 ans (Bac+3 · Licence, Bachelor, BUT)" : "3 years (Bachelor's / Licence / BUT)", sub: fr ? "Premier cycle universitaire" : "Undergraduate degree" },
          { value: "5", label: fr ? "5 ans (Bac+5 · Master, Ingénieur, Commerce)" : "5 years (Master's / Engineering / Business)", sub: fr ? "Diplôme long ou Grande École" : "Master's or Grande École" },
          { value: "6+", label: fr ? "6+ ans (Médecine, Santé, Doctorat)" : "6+ years (Medicine, Health & PhD)", sub: fr ? "Études longues & recherche" : "Medical & doctoral tracks" },
        ],
      },
      {
        key: "fields",
        multi: true,
        cols: 2,
        kicker: fr ? "Domaine d'études" : "Field of Study",
        title: t("q_field_title"),
        desc: t("q_field_desc"),
        when: (ans) => !(ans.diplomas.length === 1 && ans.diplomas[0] === "PASS"),
        options: [
          { value: "cs_ai", label: fr ? "Informatique, Data & IA" : "Computer Science, Data & AI" },
          { value: "engineering", label: fr ? "Ingénierie & Industrie" : "Engineering & Industry" },
          { value: "business", label: fr ? "Commerce, Finance & Gestion" : "Business, Finance & Management" },
          { value: "health", label: fr ? "Médecine, Santé & Biologie" : "Medicine, Health & Biology" },
          { value: "law", label: fr ? "Droit & Sciences Politiques" : "Law & Political Science" },
          { value: "arts", label: fr ? "Arts, Design & Architecture" : "Arts, Design & Architecture" },
          { value: "humanities", label: fr ? "Lettres, Langues & Sciences Humaines" : "Humanities, Languages & Education" },
          { value: "sciences", label: fr ? "Maths, Physique, Chimie & STAPS" : "Math, Physics, Chemistry & Sports" },
        ],
      },
      {
        key: "category_codes",
        multi: true,
        cols: 2,
        scrollable: true,
        kicker: fr ? "Type d'établissement" : "School Format",
        title: t("q_cat_title"),
        desc: t("q_cat_desc"),
        when: () => !singleImplicitCat && catOpts.length > 1,
        options: catOpts,
      },
      {
        key: "tuition_range",
        multi: false,
        cols: 2,
        kicker: fr ? "Budget & Aides" : "Budget & Aid",
        title: t("q_tuition_title"),
        desc: t("q_tuition_desc"),
        when: (_ans, u, stateOb) => stateOb.revisitAll || u?.budget_max_eur === null || u?.budget_max_eur === undefined,
        options: [
          { value: "700", label: fr ? "Moins de 700 € / an" : "Under €700 / yr", sub: fr ? "Public / quasi gratuit en Europe" : "Public / near-free in most of Europe" },
          { value: "3000", label: fr ? "700 € – 3 000 € / an" : "€700 – €3,000 / yr", sub: fr ? "Frais modérés" : "Moderate tuition" },
          { value: "10000", label: fr ? "3 000 € – 10 000 € / an" : "€3,000 – €10,000 / yr", sub: fr ? "Écoles privées" : "Private schools" },
          { value: "any", label: fr ? "10 000 €+ / Tout budget" : "€10,000+ / Any", sub: fr ? "Toutes écoles" : "All schools" },
        ],
      },
      {
        key: "sector",
        multi: false,
        autoDeduceLast: true,
        cols: 1,
        kicker: fr ? "Statut de l'école" : "School Sector",
        title: t("q_sector_title"),
        desc: t("q_sector_desc"),
        when: (ans) => ans.tuition_range !== "700",
        options: [
          { value: "public", label: fr ? "Public (financé par l'État)" : "Public (state-funded)" },
          { value: "private", label: fr ? "Privé" : "Private" },
          { value: "any", label: fr ? "Peu importe" : "Either", skipInSwipe: true },
        ],
      },
      {
        key: "housing_prefs",
        multi: true,
        cols: 2,
        kicker: fr ? "Logement & Quotidien" : "Housing & Daily Life",
        title: t("q_housing_title"),
        desc: t("q_housing_desc"),
        options: housingOpts,
      },
      {
        key: "transport_modes",
        multi: true,
        cols: 2,
        kicker: fr ? "Transports" : "Getting Around",
        title: t("q_transport_title"),
        desc: t("q_transport_desc"),
        options: transportOpts,
      },
      {
        key: "total_budget",
        multi: false,
        cols: 2,
        kicker: fr ? "Budget & Aides" : "Budget & Aid",
        title: t("q_total_budget_title"),
        desc: t("q_total_budget_desc"),
        when: (ans) => !livesOnlyWithParents(ans) && ans.distance_pref !== "35",
        options: [
          { value: "8000", label: fr ? "Moins de 8 000 € / an" : "Under €8,000 / yr", sub: fr ? "Ville abordable" : "Affordable city" },
          { value: "13000", label: fr ? "8 000 € – 13 000 € / an" : "€8,000 – €13,000 / yr", sub: fr ? "Budget standard" : "Standard budget" },
          { value: "20000", label: fr ? "13 000 € – 20 000 € / an" : "€13,000 – €20,000 / yr", sub: fr ? "Grandes métropoles" : "Major cities" },
          { value: "any", label: fr ? "20 000 €+ / Aucune limite" : "€20,000+ / No limit", sub: fr ? "Tout inclure" : "Include all" },
        ],
      },
      {
        key: "aid_options",
        multi: true,
        cols: 2,
        kicker: fr ? "Budget & Aides" : "Budget & Aid",
        title: t("q_aid_title"),
        desc: t("q_aid_desc"),
        options: [
          { value: "need_aid", label: fr ? "Bourses sur critères sociaux" : "Need-based grants" },
          { value: "merit", label: fr ? "Bourses au mérite" : "Merit scholarships" },
          { value: "alternance", label: fr ? "Alternance (salaire + frais payés)" : "Work-study (alternance)" },
          { value: "part_time", label: fr ? "Jobs étudiants sur place" : "Part-time student jobs" },
        ],
      },
      {
        key: "teaching_style",
        multi: false,
        autoDeduceLast: true,
        cols: 1,
        kicker: fr ? "Pédagogie & Rythme" : "Learning & Grading",
        title: t("q_teach_title"),
        desc: t("q_teach_desc"),
        options: [
          { value: "hands_on_project", label: fr ? "Projets concrets, TP & contrôle continu" : "Hands-on projects & continuous grading" },
          { value: "theoretical_lecture", label: fr ? "Cours magistraux, théorie & examens finaux" : "Lectures, deep theory & final exams" },
          { value: "flipped_hybrid", label: fr ? "Un équilibre entre projets et examens" : "Balanced mix of projects & exams" },
        ],
      },
      {
        key: "academic_extras",
        multi: true,
        cols: 2,
        kicker: fr ? "Langues & Cursus" : "Language & Curriculum",
        title: t("q_acad_extra_title"),
        desc: t("q_acad_extra_desc"),
        options: [
          { value: "english", label: fr ? "Cours en anglais" : "English-taught courses" },
          { value: "bilingual", label: fr ? "Campus bilingue / très international" : "Bilingual / international campus" },
          { value: "local", label: fr ? "Langue locale uniquement" : "Local language only" },
          { value: "double_major", label: fr ? "Doubles licences & choix de modules" : "Double majors & flexible electives" },
          { value: "research", label: fr ? "Recherche dès la licence" : "Early undergrad research" },
        ],
      },
      {
        key: "intl_mobility",
        multi: true,
        cols: 2,
        kicker: fr ? "International" : "Study Abroad",
        title: t("q_intl_mob_title"),
        desc: t("q_intl_mob_desc"),
        when: (ans) => ans.distance_pref !== "35" || ans.academic_extras.includes("english") || ans.academic_extras.includes("bilingual"),
        options: [
          { value: "erasmus", label: fr ? "Échanges Erasmus+ étendus" : "Strong Erasmus+ exchanges" },
          { value: "double_degree", label: fr ? "Doubles diplômes internationaux" : "International double degrees" },
          { value: "mandatory_abroad", label: fr ? "Semestre obligatoire à l'étranger" : "Mandatory semester abroad" },
        ],
      },
      {
        key: "career_support",
        multi: true,
        cols: 2,
        kicker: fr ? "Carrière & Débouchés" : "Career & Outcomes",
        title: t("q_career_sup_title"),
        desc: t("q_career_sup_desc"),
        options: [
          { value: "fast_job", label: fr ? "Insertion rapide (90%+ à 6 mois)" : "Fast job placement (90%+ in 6 mo)" },
          { value: "internships", label: fr ? "Stages rémunérés & liens entreprises" : "Paid internships & company fairs" },
          { value: "alumni", label: fr ? "Réseau alumni & leadership" : "Strong alumni & leadership network" },
          { value: "startups", label: fr ? "Incubateur & entrepreneuriat" : "Startup incubators" },
        ],
      },
      {
        key: "salary_range",
        multi: false,
        cols: 2,
        kicker: fr ? "Carrière & Débouchés" : "Career & Outcomes",
        title: t("q_salary_title"),
        desc: t("q_salary_desc"),
        options: [
          { value: "28000", label: "28 000 €+ / an" },
          { value: "35000", label: "35 000 €+ / an" },
          { value: "45000", label: "45 000 €+ / an" },
          { value: "60000", label: "60 000 €+ / an" },
        ],
      },
      {
        key: "entry_style",
        multi: true,
        cols: 2,
        kicker: fr ? "Admissions" : "Admissions",
        title: t("q_entry_title"),
        desc: t("q_entry_desc"),
        options: [
          { value: "open_admission", label: fr ? "Non sélective / accès ouvert" : "Open admission" },
          { value: "grades_only", label: fr ? "Sélection sur dossier scolaire" : "Grades / transcript review" },
          { value: "exam_required", label: fr ? "Concours d'entrée" : "Entrance exam" },
          { value: "interview_portfolio", label: fr ? "Entretien ou portfolio" : "Interview or portfolio" },
        ],
      },
      {
        key: "class_env",
        multi: true,
        cols: 2,
        kicker: fr ? "Format des cours" : "Class Format",
        title: t("q_class_env_title"),
        desc: t("q_class_env_desc"),
        options: [
          { value: "small", label: fr ? "Petites classes (< 40 étudiants)" : "Small classes (< 40 students)" },
          { value: "medium", label: fr ? "Promos moyennes (40–100)" : "Medium classes (40–100)" },
          { value: "large", label: fr ? "Grands amphis (100+)" : "Large lecture halls (100+)" },
          { value: "recorded", label: fr ? "Cours enregistrés / assiduité souple" : "Recorded lectures & flexible attendance" },
        ],
      },
      {
        key: "loc_vibe",
        multi: true,
        cols: 2,
        kicker: fr ? "Vie de campus" : "Campus Vibe",
        title: t("q_loc_vibe_title"),
        desc: t("q_loc_vibe_desc"),
        options: locVibeOpts,
      },
    ];

    if (options.includeAll) return allQuestions;
    const branchVisible = allQuestions.filter((q) => !q.when || q.when(a, state.user, ob));
    // /dev/demo: a short, fixed set of questions in this order
    if (state.demo && Array.isArray(state.demo.questionKeys)) {
      return state.demo.questionKeys
        .map((k) => branchVisible.find((q) => q.key === k) || allQuestions.find((q) => q.key === k))
        .filter(Boolean);
    }
    if (ob.revisitAll) return branchVisible;
    const unanswered = branchVisible.filter((q) => !ob.savedKeys[q.key]);
    return unanswered.length > 0 ? unanswered : branchVisible;
  }

  function mapAnswersToQuery(answersOverride = null) {
    const a = answersOverride || state.onboarding.answers;
    const gradeMap = { high: 17.0, good: 14.5, pass: 11.5 };
    const grade_avg = gradeMap[a.grade_range] ?? null;

    let budget_max_eur = null;
    if (a.tuition_range && a.tuition_range !== "any") {
      budget_max_eur = Number(a.tuition_range);
    } else if (a.total_budget === "8000") {
      budget_max_eur = 1000;
    } else if (a.total_budget === "13000") {
      budget_max_eur = 3500;
    } else if (a.total_budget === "20000") {
      budget_max_eur = 12000;
    }

    const expandedCatCodes = [];
    a.category_codes.forEach((code) => {
      if (code === "general_university") {
        expandedCatCodes.push("public_university", "private_university", "general_university");
      } else {
        expandedCatCodes.push(code);
      }
    });
    const category_ids = expandedCatCodes
      .map((code) => state.categories.find((c) => c.code === code)?.id)
      .filter((id) => id !== undefined);
    const is_public = a.sector === "public" ? true : a.sector === "private" ? false : null;

    const prefs = [];
    const prefIndexById = {};
    const addPref = (code, extra) => {
      const def = state.criteriaByCode[code];
      if (!def) return;
      const existingIdx = prefIndexById[def.id];
      if (existingIdx !== undefined) {
        const cur = prefs[existingIdx];
        const nextWeight = Math.max(cur.weight || 0, extra.weight || 0);
        Object.assign(cur, extra, { criterion_id: def.id, weight: nextWeight });
        return;
      }
      prefIndexById[def.id] = prefs.length;
      prefs.push(Object.assign({ criterion_id: def.id }, extra));
    };

    if (budget_max_eur !== null) {
      addPref("tuition_annual_eur", { target_num: budget_max_eur, weight: 2.2 });
    }
    if (a.total_budget && a.total_budget !== "any") {
      addPref("total_annual_budget_eur", { target_num: Number(a.total_budget), weight: 2.0 });
    }
    if (a.aid_options.includes("need_aid")) addPref("parents_income_aid_threshold_eur", { weight: 1.6 });
    if (a.aid_options.includes("merit")) addPref("merit_scholarships_available", { target_bool: true, weight: 1.8 });
    if (a.aid_options.includes("alternance")) addPref("alternance_available", { target_bool: true, weight: 2.4 });
    if (a.aid_options.includes("part_time")) addPref("part_time_work_availability", { weight: 1.5 });
    if (a.aid_options.includes("hardship")) addPref("emergency_hardship_funds", { target_bool: true, weight: 1.4 });

    if (a.salary_range) addPref("wanted_salary_start_eur", { target_num: Number(a.salary_range), weight: 2.0 });
    if (a.career_support.includes("fast_job")) addPref("graduate_employment_rate_pct", { target_num: 94, weight: 2.0 });
    if (a.career_support.includes("internships")) {
      addPref("mandatory_internships_score", { weight: 1.8 });
      addPref("on_campus_recruiting_score", { weight: 1.6 });
    }
    if (a.career_support.includes("alumni")) addPref("alumni_network_score", { weight: 1.7 });
    if (a.career_support.includes("startups")) addPref("entrepreneurship_support_score", { weight: 1.6 });

    const inferredCareerPath = a.career_path
      || (a.academic_extras.includes("research") ? "research_academic"
      : a.career_support.includes("alumni") ? "prestige_driven"
      : a.career_support.includes("internships") ? "skill_portfolio_driven"
      : "");
    if (inferredCareerPath) {
      addPref("industry_alignment_type", { target_text: inferredCareerPath, weight: 1.8 });
      if (inferredCareerPath === "research_academic") addPref("further_study_pathway_pct", { weight: 1.8 });
    }

    if (a.teaching_style) {
      addPref("teaching_style", { target_text: a.teaching_style, weight: 1.8 });
      const assessMap = {
        hands_on_project: "continuous_projects",
        theoretical_lecture: "final_exams",
        flipped_hybrid: "mixed",
      };
      const assess = a.assessment_method || assessMap[a.teaching_style];
      if (assess) addPref("assessment_method", { target_text: assess, weight: 1.6 });
    }

    const langs = a.academic_extras.filter((x) => x === "english" || x === "bilingual" || x === "local");
    if (langs.length === 1) {
      const lMap = { english: "english_taught", bilingual: "bilingual", local: "local_only" };
      addPref("instruction_language", { target_text: lMap[langs[0]], weight: 2.0 });
    }
    if (a.academic_extras.includes("double_major")) {
      addPref("interdisciplinary_flexibility", { target_bool: true, weight: 1.7 });
      addPref("curriculum_elective_flexibility", { weight: 1.5 });
    }
    if (a.academic_extras.includes("research")) addPref("undergrad_research_opportunities", { target_bool: true, weight: 1.8 });

    if (a.intl_mobility.includes("erasmus")) addPref("erasmus_bilateral_partners_count", { weight: 1.8 });
    if (a.intl_mobility.includes("double_degree")) addPref("double_degree_international", { target_bool: true, weight: 1.8 });
    if (a.intl_mobility.includes("mandatory_abroad")) addPref("mandatory_study_abroad", { target_bool: true, weight: 1.6 });
    const inferredIntlRatio = a.intl_ratio
      || (a.academic_extras.includes("bilingual") ? "30"
      : a.academic_extras.includes("english") ? "25"
      : a.academic_extras.includes("local") ? "5"
      : "");
    if (inferredIntlRatio) addPref("international_student_ratio_pct", { target_num: Number(inferredIntlRatio), weight: 1.6 });

    if (a.entry_style.length === 1) {
      addPref("entry_requirement_type", { target_text: a.entry_style[0], weight: 1.8 });
    }
    if (a.class_env.includes("small") && !a.class_env.includes("large")) {
      addPref("typical_class_size", { target_num: 35, weight: 2.0 });
      addPref("faculty_student_ratio_score", { weight: 1.6 });
    } else if (a.class_env.includes("medium")) {
      addPref("typical_class_size", { target_num: 70, weight: 1.6 });
    }
    if (a.class_env.includes("recorded")) addPref("flexible_attendance_recorded", { target_bool: true, weight: 1.5 });

    const cities = a.loc_vibe.filter((x) => x === "major_metropolis" || x === "mid_student_town" || x === "rural_campus");
    if (cities.length === 1) addPref("city_size_vibe", { target_text: cities[0], weight: 2.0 });
    if (a.loc_vibe.includes("rural_campus")) addPref("campus_layout_type", { target_text: "self_contained_green", weight: 1.5 });
    if (a.loc_vibe.includes("clubs_social")) {
      addPref("student_clubs_score", { weight: 1.6 });
      addPref("social_scene_intensity", { target_num: 8, weight: 1.5 });
    }
    if (a.loc_vibe.includes("sports_labs")) {
      addPref("department_facilities_score", { weight: 1.6 });
      addPref("sports_facilities_score", { weight: 1.6 });
    }
    if (a.loc_vibe.includes("library")) addPref("library_study_24_7", { target_bool: true, weight: 1.7 });
    if (a.loc_vibe.includes("health_disability")) {
      addPref("health_mental_services_score", { weight: 1.6 });
      addPref("disability_neurodiversity_support", { target_bool: true, weight: 2.2 });
    }

    if (a.housing_prefs.includes("dorms")) addPref("on_campus_housing_guaranteed", { target_bool: true, weight: 2.0 });
    if (a.housing_prefs.includes("rental_ease")) addPref("off_campus_rental_ease", { weight: 1.6 });

    // Living with parents means a daily commute, so transit matters more. No parking data exists, so "car" adds nothing.
    const modes = a.transport_modes;
    if (modes.includes("public_transit")) {
      addPref("local_transit_quality_score", { weight: a.housing_prefs.includes("with_parents") ? 1.8 : 1.6 });
    }
    if (modes.includes("bike") || modes.includes("walk")) addPref("safety_walkability_score", { weight: 1.6 });
    if (modes.includes("walk")) addPref("housing_proximity_minutes", { weight: 1.4 });

    const max_distance_km = (a.distance_pref === "35" || a.distance_pref === "150")
      ? Number(a.distance_pref)
      : null;

    const homeCity = (a.home_city || state.user?.home_city || "").trim();
    const homeCountry = (a.home_country || state.user?.home_country || "").toUpperCase();

    let country_codes = a.countries.slice();
    if (country_codes.length === 0 && a.distance_pref === "national" && homeCountry) {
      country_codes = [homeCountry];
    }

    const diplomas = [];
    if (a.study_duration === "2") {
      diplomas.push("BTS");
    } else if (a.study_duration === "3") {
      diplomas.push("Licence", "Bachelor", "BUT");
      if (a.fields.includes("health")) diplomas.push("IFSI");
      if (a.fields.includes("arts")) diplomas.push("Art");
    } else if (a.study_duration === "5") {
      diplomas.push("Master", "CPGE");
      if (a.fields.includes("engineering") || a.fields.includes("cs_ai") || a.fields.length === 0) diplomas.push("Ecole d'Ingénieur");
      if (a.fields.includes("business") || a.fields.length === 0) diplomas.push("Ecole de Commerce");
      if (a.fields.includes("arts")) diplomas.push("Art");
      if (a.fields.includes("health")) diplomas.push("PASS", "Licence_Las");
    } else if (a.study_duration === "6+") {
      if (a.fields.includes("health") || a.fields.length === 0) diplomas.push("PASS", "Licence_Las");
      diplomas.push("Master");
      if (a.fields.includes("engineering") || a.fields.includes("cs_ai")) diplomas.push("Ecole d'Ingénieur");
      addPref("further_study_pathway_pct", { weight: 1.8 });
    } else {
      a.diplomas.forEach((d) => {
        if (d === "PASS") {
          diplomas.push("PASS", "Licence_Las", "IFSI");
        } else {
          diplomas.push(d);
        }
      });
    }

    // How much closeness matters: living with parents / a stated radius -> a lot, "anywhere in
    // Europe" -> almost nothing. The server turns this into the weight of the location score.
    let distance_importance = 1;
    if (a.housing_prefs.includes("with_parents") || a.distance_pref === "35") distance_importance = 4;
    else if (a.distance_pref === "150") distance_importance = 3;
    else if (a.distance_pref === "national") distance_importance = 1.5;
    else if (a.distance_pref === "europe") distance_importance = 0.3;

    const hasPickedCoords =
      Number.isFinite(a.home_lat) && Number.isFinite(a.home_lon) && homeCity === (a.home_city || "").trim();

    return {
      grade_avg,
      budget_max_eur,
      is_public,
      category_ids,
      country_codes,
      target_cities: a.target_cities.slice(),
      diplomas,
      fields: a.fields.slice(),
      home_country: homeCountry,
      home_city: homeCity,
      home_lat: hasPickedCoords ? a.home_lat : null,
      home_lon: hasPickedCoords ? a.home_lon : null,
      max_distance_km,
      distance_importance,
      preferences: prefs,
    };
  }

  // Shared by both town pickers: debounced, stale-response-safe suggestions from /api/places.
  function createPlaceSuggester(getCountry, onPick, isExcluded) {
    let timer = null;
    let seq = 0;
    return function suggest(query, render) {
      clearTimeout(timer);
      const mySeq = ++seq;
      if (!query.trim()) {
        render([]);
        return;
      }
      timer = setTimeout(async () => {
        const found = await fetchPlaces(query, getCountry());
        if (mySeq !== seq) return; // a newer keystroke superseded this answer
        render(found.filter((p) => !(isExcluded && isExcluded(p))));
      }, 180);
    };
  }

  function buildCitySingleAutocomplete(ob, refreshProgressBar) {
    const wrap = el("div", { class: "ob-auto-wrap" });
    const inp = el("input", {
      type: "text",
      placeholder: t("q_home_placeholder"),
      "aria-label": t("q_home_placeholder"),
      value: ob.answers.home_city || "",
      autocomplete: "off",
    });
    const list = el("div", { class: "ob-auto-list", role: "listbox", hidden: true });
    let activeIdx = 0;
    let matches = [];

    function pick(p) {
      inp.value = p.name;
      ob.answers.home_city = p.name;
      ob.answers.home_lat = p.lat;
      ob.answers.home_lon = p.lon;
      if (!ob.answers.home_country) ob.answers.home_country = p.country_code;
      list.hidden = true;
      refreshProgressBar();
    }

    const suggest = createPlaceSuggester(() => ob.answers.home_country || "", pick);

    function renderList(found) {
      matches = found;
      list.innerHTML = "";
      if (matches.length === 0) {
        list.hidden = true;
        return;
      }
      if (activeIdx >= matches.length) activeIdx = matches.length - 1;
      matches.forEach((p, idx) => {
        list.appendChild(
          el("button", {
            type: "button",
            class: `ob-auto-item ${idx === activeIdx ? "active" : ""}`,
            role: "option",
            onMouseDown: (e) => {
              e.preventDefault();
              pick(p);
            },
          }, [
            el("span", { text: p.name }),
            el("span", { class: "brand-sub", text: placeSubLabel(p) }),
          ])
        );
      });
      list.hidden = false;
    }

    inp.addEventListener("focus", () => { activeIdx = 0; suggest(inp.value, renderList); });
    inp.addEventListener("input", () => {
      // Typing again invalidates a previously picked place: the server re-resolves the text.
      ob.answers.home_city = inp.value.trim();
      ob.answers.home_lat = null;
      ob.answers.home_lon = null;
      activeIdx = 0;
      suggest(inp.value, renderList);
      refreshProgressBar();
    });
    inp.addEventListener("blur", () => { setTimeout(() => { list.hidden = true; }, 120); });
    inp.addEventListener("keydown", (e) => {
      const n = matches.length;
      if (e.key === "ArrowDown" && n > 0) {
        e.preventDefault();
        activeIdx = (activeIdx + 1) % n;
        renderList(matches);
      } else if (e.key === "ArrowUp" && n > 0) {
        e.preventDefault();
        activeIdx = (activeIdx - 1 + n) % n;
        renderList(matches);
      } else if (e.key === "Enter" && !list.hidden && n > 0) {
        e.preventDefault();
        pick(matches[Math.max(0, activeIdx)]);
      } else if (e.key === "Escape") {
        list.hidden = true;
      }
    });

    wrap.append(
      el("div", { class: "ob-auto-field" }, [
        el("span", { class: "ob-auto-input-icon" }, icon("mapPin", 18)),
        inp,
      ]),
      list
    );
    return wrap;
  }

  function buildCityMultiAutocomplete(ob, refreshProgressBar) {
    const wrap = el("div", { class: "ob-auto-wrap" });
    const inp = el("input", {
      type: "text",
      placeholder: t("q_target_cities_placeholder"),
      "aria-label": t("q_target_cities_placeholder"),
      autocomplete: "off",
    });
    const list = el("div", { class: "ob-auto-list", role: "listbox", hidden: true });
    const tagsRow = el("div", { class: "ob-tag-row" });
    let activeIdx = 0;
    let matches = [];

    function renderTags() {
      tagsRow.innerHTML = "";
      ob.answers.target_cities.forEach((place) => {
        tagsRow.appendChild(
          el("span", { class: "ob-tag" }, [
            icon("mapPin", 13),
            el("span", { text: place }),
            el("button", {
              type: "button",
              class: "ob-tag-remove",
              "aria-label": `Remove ${place}`,
              text: "×",
              onClick: () => {
                ob.answers.target_cities = ob.answers.target_cities.filter((c) => c !== place);
                renderTags();
                refreshProgressBar();
              },
            }),
          ])
        );
      });
    }

    function addPlace(place) {
      if (place && !ob.answers.target_cities.includes(place)) {
        ob.answers.target_cities.push(place);
      }
      inp.value = "";
      activeIdx = 0;
      list.hidden = true;
      renderTags();
      refreshProgressBar();
    }

    // Search where the student wants to study: the chosen study country, else their home country.
    const studyCountry = () => (ob.answers.countries.length === 1 ? ob.answers.countries[0] : "");
    const suggest = createPlaceSuggester(
      studyCountry,
      (p) => addPlace(p.name),
      (p) => ob.answers.target_cities.includes(p.name)
    );

    function renderList(found) {
      matches = found;
      list.innerHTML = "";
      if (matches.length === 0) {
        list.hidden = true;
        return;
      }
      if (activeIdx >= matches.length) activeIdx = matches.length - 1;
      matches.forEach((p, idx) => {
        list.appendChild(
          el("button", {
            type: "button",
            class: `ob-auto-item ${idx === activeIdx ? "active" : ""}`,
            role: "option",
            onMouseDown: (e) => {
              e.preventDefault();
              addPlace(p.name);
            },
          }, [
            el("span", { text: p.name }),
            el("span", { class: "brand-sub", text: placeSubLabel(p) }),
          ])
        );
      });
      list.hidden = false;
    }

    inp.addEventListener("focus", () => { activeIdx = 0; suggest(inp.value, renderList); });
    inp.addEventListener("input", () => { activeIdx = 0; suggest(inp.value, renderList); });
    inp.addEventListener("blur", () => { setTimeout(() => { list.hidden = true; }, 120); });
    inp.addEventListener("keydown", (e) => {
      const n = matches.length;
      if (e.key === "ArrowDown" && n > 0) {
        e.preventDefault();
        activeIdx = (activeIdx + 1) % n;
        renderList(matches);
      } else if (e.key === "ArrowUp" && n > 0) {
        e.preventDefault();
        activeIdx = (activeIdx - 1 + n) % n;
        renderList(matches);
      } else if (e.key === "Enter" && inp.value.trim() !== "") {
        e.preventDefault();
        if (!list.hidden && n > 0) addPlace(matches[Math.max(0, activeIdx)].name);
        else addPlace(inp.value.trim());
      } else if (e.key === "Escape") {
        list.hidden = true;
      }
    });

    renderTags();
    wrap.append(
      el("div", { class: "ob-auto-field" }, [
        el("span", { class: "ob-auto-input-icon" }, icon("mapPin", 18)),
        inp,
      ]),
      list,
      tagsRow
    );
    return wrap;
  }

  function countryName(entry, lang) {
    if (!entry) return "";
    try {
      const dn = new Intl.DisplayNames([lang], { type: "region" });
      return dn.of(entry.code) || (lang === "fr" ? entry.fr : entry.en);
    } catch (_) {
      return lang === "fr" ? entry.fr : entry.en;
    }
  }

  // opts.key    answers key to edit ("countries" = study countries, "home_country" = residence)
  // opts.single store one code as a string instead of a list
  function buildCountryAutocomplete(ob, refreshProgressBar, opts = {}) {
    const key = opts.key || "countries";
    const single = Boolean(opts.single);
    const lang = api.getLang();
    const wrap = el("div", { class: "ob-auto-wrap" });
    const inp = el("input", {
      type: "text",
      placeholder: single ? t("q_home_country_placeholder") : t("q_country_placeholder"),
      "aria-label": single ? t("q_home_country_placeholder") : t("q_country_placeholder"),
      autocapitalize: "none",
      autocorrect: "off",
      autocomplete: "off",
      spellcheck: "false",
    });
    const list = el("div", { class: "ob-auto-list", role: "listbox", hidden: true });
    const tagsRow = el("div", { class: "ob-tag-row" });
    let activeIdx = -1;
    let matches = [];

    const getCodes = () => (single ? (ob.answers[key] ? [ob.answers[key]] : []) : ob.answers[key]);
    const setCodes = (codes) => { ob.answers[key] = single ? (codes[0] || "") : codes; };
    const byName = (a, b) => countryName(a, lang).localeCompare(countryName(b, lang), lang);
    const norm = (v) => String(v).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

    function renderTags() {
      tagsRow.innerHTML = "";
      getCodes().forEach((code) => {
        const entry = EU_COUNTRIES.find((c) => c.code === code);
        const label = entry ? `${countryName(entry, lang)} (${entry.code})` : code;
        tagsRow.appendChild(
          el("span", { class: "ob-tag" }, [
            icon("globe", 13),
            el("span", { text: label }),
            el("button", {
              type: "button",
              class: "ob-tag-remove",
              "aria-label": `Remove ${label}`,
              text: "×",
              onClick: () => {
                setCodes(getCodes().filter((c) => c !== code));
                if (key === "home_country") {
                  ob.answers.home_city = "";
                  ob.answers.home_lat = null;
                  ob.answers.home_lon = null;
                }
                renderTags();
                renderList();
                refreshProgressBar();
              },
            }),
          ])
        );
      });
    }

    function addCountry(code) {
      if (single) {
        // A different residence country invalidates the town picked for the previous one.
        if (key === "home_country" && ob.answers.home_country !== code) {
          ob.answers.home_city = "";
          ob.answers.home_lat = null;
          ob.answers.home_lon = null;
        }
        setCodes([code]);
      } else if (!getCodes().includes(code)) {
        setCodes([...getCodes(), code]);
      }
      inp.value = "";
      activeIdx = -1;
      list.hidden = true;
      renderTags();
      refreshProgressBar();
    }

    function renderList() {
      const q = norm(inp.value.trim());
      matches = EU_COUNTRIES.filter((c) => {
        if (getCodes().includes(c.code)) return false;
        if (!q) return true;
        return (
          norm(countryName(c, lang)).includes(q) ||
          norm(c.en).includes(q) ||
          norm(c.fr).includes(q) ||
          c.code.toLowerCase() === q
        );
      }).sort(byName);
      list.innerHTML = "";
      if (matches.length === 0) {
        list.hidden = true;
        return;
      }
      if (activeIdx >= matches.length) activeIdx = matches.length - 1;
      matches.slice(0, 8).forEach((c, idx) => {
        const btn = el("button", {
          type: "button",
          class: `ob-auto-item ${idx === activeIdx ? "active" : ""}`,
          role: "option",
          onMouseDown: (e) => {
            e.preventDefault();
            addCountry(c.code);
          },
        }, [
          el("span", { text: countryName(c, lang) }),
          el("span", { class: "brand-sub tabular", text: c.code }),
        ]);
        list.appendChild(btn);
      });
      list.hidden = false;
    }

    inp.addEventListener("focus", () => {
      activeIdx = 0;
      renderList();
    });
    inp.addEventListener("input", () => {
      activeIdx = 0;
      renderList();
    });
    inp.addEventListener("blur", () => {
      setTimeout(() => { list.hidden = true; }, 120);
    });
    inp.addEventListener("keydown", (e) => {
      const visibleCount = Math.min(matches.length, 8);
      if (e.key === "ArrowDown" && visibleCount > 0) {
        e.preventDefault();
        activeIdx = (activeIdx + 1) % visibleCount;
        renderList();
      } else if (e.key === "ArrowUp" && visibleCount > 0) {
        e.preventDefault();
        activeIdx = (activeIdx - 1 + visibleCount) % visibleCount;
        renderList();
      } else if (e.key === "Enter" && !list.hidden && visibleCount > 0 && inp.value.trim() !== "") {
        e.preventDefault();
        addCountry(matches[Math.max(0, activeIdx)].code);
      } else if (e.key === "Escape") {
        list.hidden = true;
      }
    });

    renderTags();
    wrap.append(
      el("div", { class: "ob-auto-field" }, [
        el("span", { class: "ob-auto-input-icon" }, icon("globe", 18)),
        inp,
      ]),
      list,
      tagsRow
    );
    return wrap;
  }

  function hasQuestionAnswer(q) {
    const val = state.onboarding.answers[q.key];
    return Array.isArray(val) ? val.length > 0 : Boolean(val);
  }

  function computeOnboardingProgress(questions) {
    const ob = state.onboarding;
    if (ob.done) return 100;
    const currentAnswered = hasQuestionAnswer(questions[ob.step]) ? 1 : 0;
    return Math.min(100, Math.round(((ob.step + currentAnswered) / questions.length) * 100));
  }

  // Third-party data (OpenAlex homepages) must never become a javascript: / data: link.
  function safeHttpUrl(raw) {
    if (!raw) return null;
    try {
      const parsed = new URL(String(raw).trim());
      return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.href : null;
    } catch (_) {
      return null;
    }
  }

  // ---- result formatting shared by the suggestions page and the explorer ----
  function fmtTuition(u) {
    const v = u.tuition_annual_eur;
    if (v === null || v === undefined) return t("sug_na");
    return `${u.tuition_is_estimate ? "~" : ""}€${Math.round(v).toLocaleString(api.getLang())}`;
  }

  function admissionCell(u) {
    const p = u.admission_probability;
    if (p === null || p === undefined) {
      return el("td", { class: "tabular", title: t("sug_no_admission"), text: t("sug_na") });
    }
    const band = u.admission_band ? ` · ${t("sug_band_" + u.admission_band)}` : "";
    return el("td", { class: "tabular", text: `${p}%${band}` });
  }

  function placeLine(u) {
    const entry = EU_COUNTRIES.find((c) => c.code === u.country_code);
    const country = entry ? countryName(entry, api.getLang()) : u.country_code;
    const parts = [`${u.city}, ${country}`];
    if (u.distance_km !== undefined && u.distance_km !== null) parts.push(`${u.distance_km} km`);
    return parts.join(" · ");
  }

  function lowDataBadge(u) {
    const total = (u.known_criteria || 0) + (u.unknown_criteria || 0);
    if (total === 0 || u.coverage === undefined || u.coverage >= 0.5) return null;
    return el("span", { class: "brand-sub", title: t("sug_low_data"), style: "margin-left:6px; font-style:italic;", text: `· ${t("sug_low_data_short")}` });
  }

  const FIELD_LABELS = {
    cs_ai: ["Computer science & AI", "Informatique & IA"],
    engineering: ["Engineering", "Ingénierie"],
    business: ["Business & economics", "Commerce & économie"],
    health: ["Health & life sciences", "Santé & sciences du vivant"],
    law: ["Law & politics", "Droit & politique"],
    arts: ["Arts & design", "Arts & design"],
    humanities: ["Humanities & social sciences", "Lettres & sciences humaines"],
    sciences: ["Natural sciences", "Sciences"],
  };

  function fieldProfileLine(u) {
    const profile = u.field_profile || {};
    const top = Object.entries(profile)
      .filter(([k, v]) => FIELD_LABELS[k] && v >= 0.12)
      .sort((x, y) => y[1] - x[1])
      .slice(0, 3)
      .map(([k]) => FIELD_LABELS[k][api.getLang() === "fr" ? 1 : 0]);
    if (top.length === 0) return null;
    return el("li", {}, [el("span", { text: t("sug_research") }), el("strong", { text: top.join(", ") })]);
  }

  function resultRow(u, idx, onClick) {
    const rowAttrs = onClick
      ? {
          tabindex: "0",
          class: "is-clickable",
          onClick: () => onClick(u),
          onKeydown: (e) => {
            if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onClick(u); }
          },
        }
      : {};
    const admission = admissionCell(u);
    admission.classList.add("num");
    return el("tr", rowAttrs, [
      el("td", {}, [
        el("strong", { style: "display:block;", text: u.name }),
        el("span", { class: "brand-sub", text: placeLine(u) }),
        lowDataBadge(u),
      ].filter(Boolean)),
      el("td", { text: u.category_name }),
      el("td", { class: "tabular num", title: u.tuition_is_estimate ? t("sug_estimate_hint") : "", text: fmtTuition(u) }),
      el("td", { class: `tabular num ${u.match_score >= 75 ? "score-good" : "score-mid"}`, text: `${u.match_score}%` }),
      admission,
    ]);
  }

  let uniModalSeq = 0;

  async function openUniversityModal(uniId) {
    const mySeq = ++uniModalSeq;
    const existing = document.getElementById("uni-detail-modal");
    if (existing) {
      if (typeof existing._closeModal === "function") existing._closeModal({ restoreFocus: false });
      else existing.remove();
    }
    const fr = api.getLang() === "fr";
    const tr = (en, frText) => (fr ? frText : en);
    const opener = document.activeElement;

    const scrim = el("div", { id: "uni-detail-modal", class: "modal-scrim uni-modal-scrim", role: "dialog", "aria-modal": "true", "aria-labelledby": "uni-modal-title" });
    const box = el("div", { class: "modal-box uni-modal" }, [
      el("div", { class: "uni-modal-loading", text: t("sug_loading") }),
    ]);
    scrim.appendChild(box);

    const close = ({ restoreFocus = true } = {}) => {
      scrim.remove();
      document.removeEventListener("keydown", onKey);
      setPageInert(false);
      if (restoreFocus && opener && typeof opener.focus === "function" && document.contains(opener)) opener.focus();
    };
    scrim._closeModal = close;
    function onKey(e) {
      if (!document.contains(scrim)) { document.removeEventListener("keydown", onKey); return; }
      if (e.key === "Escape") { e.preventDefault(); close(); }
    }
    document.addEventListener("keydown", onKey);
    scrim.addEventListener("click", (e) => {
      if (e.target === scrim) close();
    });
    document.body.appendChild(scrim);
    setPageInert(true);

    try {
      const res = await api.request(`/api/universities/${encodeURIComponent(uniId)}`);
      if (mySeq !== uniModalSeq || !document.contains(scrim)) return;
      const u = res.university;
      const websiteHref = safeHttpUrl(u.website);
      const known = (v) => v !== null && v !== undefined;
      const country = countryNames(u.country_code);

      // The three numbers a student compares first; unknown ones are left out rather than shown as n/a
      const figures = [
        [tr("Tuition per year", "Frais par an"), fmtTuition(u), u.tuition_is_estimate ? t("sug_estimate_hint") : ""],
        known(u.acceptance_rate) ? [tr("Acceptance rate", "Taux d'admission"), `${u.acceptance_rate}%`, ""] : null,
        known(u.min_grade) ? [tr("Estimated min. grade", "Note min. estimée"), `${u.min_grade}/20`, ""] : null,
      ].filter(Boolean);

      const details = [
        u.students ? el("li", {}, [el("span", { text: t("sug_students") }), el("strong", { class: "tabular", text: Number(u.students).toLocaleString(api.getLang()) })]) : null,
        fieldProfileLine(u),
      ].filter(Boolean);

      const programs = u.parcoursup_formations || [];

      const closeBtn = el("button", {
        type: "button",
        class: "uni-modal-close",
        "aria-label": t("sug_close"),
        onClick: close,
      });
      closeBtn.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

      box.innerHTML = "";
      box.append(
        el("header", { class: "uni-modal-head" }, [
          el("div", { class: "uni-modal-title-wrap" }, [
            el("p", { class: "uni-modal-place", text: [[u.city, country].filter(Boolean).join(", "), u.category_name].filter(Boolean).join(" · ") }),
            el("h2", { id: "uni-modal-title", class: "uni-modal-title", text: u.name }),
          ]),
          closeBtn,
        ]),
        el("div", { class: "modal-body uni-modal-body" }, [
          el("dl", { class: "uni-modal-figures" }, figures.map(([label, value, hint]) =>
            el("div", { class: "uni-modal-figure" }, [
              el("dt", { text: label }),
              el("dd", { class: "tabular", title: hint || null, text: value }),
            ])
          )),
          el("div", { class: "uni-modal-actions" }, [
            wishlistButton(u, { compact: false }),
          ]),
          u.summary ? el("p", { class: "uni-modal-summary", text: u.summary }) : null,
          details.length ? el("ul", { class: "key-value-list uni-modal-details" }, details) : null,
          programs.length
            ? el("section", { class: "uni-modal-programs" }, [
                el("h3", { text: `${t("sug_programs")} · ${programs.length}` }),
                el("ul", { class: "key-value-list" }, programs.slice(0, 6).map((pf) =>
                  el("li", {}, [
                    el("span", { text: pf.lib_for_voe_ins || pf.fili }),
                    el("strong", { class: "tabular", text: known(pf.taux_acces_ens) ? `${pf.taux_acces_ens}%` : "—" }),
                  ])
                )),
              ])
            : null,
          // the official site lives in the "How to apply" block that school.js appends
          websiteHref && !window.UniSupSchool
            ? el("a", { class: "uni-modal-link", href: websiteHref, target: "_blank", rel: "noopener noreferrer", text: t("sug_website") })
            : null,
        ].filter(Boolean))
      );
      closeBtn.focus();
      if (window.UniSupSchool) window.UniSupSchool.decorateUniversityDialog(box.querySelector(".modal-body"), u);
    } catch (err) {
      if (mySeq !== uniModalSeq || !document.contains(scrim)) return;
      box.innerHTML = "";
      box.appendChild(el("div", { class: "modal-body" }, el("div", { class: "alert alert-error", text: err.message })));
    }
  }

  // "FR,BE" -> "France, Belgium" in the interface language
  function countryNames(codes) {
    let names = null;
    try { names = new Intl.DisplayNames([api.getLang()], { type: "region" }); } catch (_) { /* old browser */ }
    return String(codes || "").split(",").filter(Boolean)
      .map((c) => (names && names.of(c.toUpperCase())) || c)
      .join(", ");
  }

  async function runOnboardingSearch(baseSearch) {
    const runQuery = (body) =>
      api.request("/api/search", { method: "POST", body: JSON.stringify(body) });

    let searchRes = await runQuery(baseSearch);
    let relaxed = false;
    let distanceNote = "";
    if ((searchRes.results || []).length === 0) {
      relaxed = true;
      // Soft filters first; the place is only widened below, step by step, with a note saying so.
      const fallbacks = [
        Object.assign({}, baseSearch, { max_budget_eur: null }),
        Object.assign({}, baseSearch, { max_budget_eur: null, category_ids: [], is_public: null }),
        Object.assign({}, baseSearch, { max_budget_eur: null, category_ids: [], is_public: null, diplomas: [], fields: [] }),
      ];
      for (const fb of fallbacks) {
        searchRes = await runQuery(fb);
        if ((searchRes.results || []).length > 0) break;
      }
    }
    // Still nothing: widen the place in steps (radius, then the home country, then Europe) so the
    // student always gets schools, and say exactly what was widened.
    if ((searchRes.results || []).length === 0) {
      const fr = api.getLang() === "fr";
      const soft = { max_budget_eur: null, category_ids: [], is_public: null, diplomas: [], fields: baseSearch.fields };
      const home = (baseSearch.home_country || state.user?.home_country || "").toUpperCase();
      const steps = [];
      if (baseSearch.max_distance_km && baseSearch.max_distance_km < 150) {
        steps.push({ body: { ...baseSearch, ...soft, max_distance_km: 150 }, note: fr ? "Aucun établissement dans votre rayon : recherche élargie à 150 km." : "Nothing within your radius: widened to 150 km." });
      }
      if (home && (baseSearch.max_distance_km || (baseSearch.target_cities || []).length)) {
        steps.push({ body: { ...baseSearch, ...soft, max_distance_km: null, target_cities: [], country_codes: [home] }, note: fr ? `Rien à proximité : résultats dans tout le pays (${countryNames(home)}).` : `Nothing nearby: showing results across ${countryNames(home)}.` });
      }
      steps.push({ body: { ...baseSearch, ...soft, max_distance_km: null, target_cities: [], country_codes: [] }, note: fr ? "Rien dans les pays choisis : résultats dans toute l'Europe." : "Nothing in the chosen countries: showing results across Europe." });
      steps.push({ body: { ...baseSearch, ...soft, fields: [], max_distance_km: null, target_cities: [], country_codes: [] }, note: fr ? "Résultats sans aucun filtre." : "Showing results without any filter." });
      for (const step of steps) {
        searchRes = await runQuery(step.body);
        if ((searchRes.results || []).length > 0) {
          distanceNote = step.note;
          break;
        }
      }
    }
    if ((searchRes.results || []).length === 0 && baseSearch.max_distance_km && baseSearch.home_city) {
      const fr = api.getLang() === "fr";
      distanceNote = fr
        ? `Aucun établissement trouvé à moins de ${baseSearch.max_distance_km} km de ${baseSearch.home_city} dans la base active.`
        : `No institution found within ${baseSearch.max_distance_km} km of ${baseSearch.home_city} in the active database.`;
    }
    return {
      results: searchRes.results || [],
      total: searchRes.total_matched ?? (searchRes.results || []).length,
      relaxed,
      distanceNote,
      notes: (searchRes.meta && searchRes.meta.notes) || [],
    };
  }

  // One result: rank, name and acceptance rate. Opening it shows a handful of facts and a link
  // to the full sheet; only one card is open at a time so the list stays readable.
  function suggestionCard(u, idx, fr) {
    const bodyId = `sug-card-${u.id}`;
    const pct = (v) => (v === null || v === undefined ? "—" : `${Math.round(Number(v))}%`);
    const place = [u.city, countryNames(u.country_code)].filter(Boolean).join(", ");
    const dist = Number.isFinite(u.distance_km) ? ` · ${u.distance_km} km` : "";
    const chance = u.admission_probability === null || u.admission_probability === undefined
      ? "—"
      : `${pct(u.admission_probability)}${u.admission_band ? ` · ${t("sug_band_" + u.admission_band)}` : ""}`;

    const facts = [
      [fr ? "Lieu" : "Location", `${place}${dist}`],
      [fr ? "Type" : "Type", u.category_name],
      [fr ? "Frais annuels" : "Tuition / year", fmtTuition(u)],
      [fr ? "Vos chances" : "Your chances", chance],
    ];
    const body = el("div", { id: bodyId, class: "sug-card-body", hidden: true }, [
      el("dl", { class: "sug-facts" }, facts.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { class: "tabular", text: v || "—" })])),
      el("button", {
        type: "button",
        class: "btn btn-secondary btn-sm",
        text: fr ? "Fiche complète" : "Full details",
        onClick: () => openUniversityModal(u.id),
      }),
    ]);
    const head = el("button", {
      type: "button",
      class: "sug-card-head",
      "aria-expanded": "false",
      "aria-controls": bodyId,
      onClick: () => {
        const open = head.getAttribute("aria-expanded") !== "true";
        const list = head.closest(".sug-cards");
        if (list && open) {
          list.querySelectorAll('.sug-card-head[aria-expanded="true"]').forEach((other) => {
            other.setAttribute("aria-expanded", "false");
            other.closest(".sug-card").classList.remove("is-open");
            document.getElementById(other.getAttribute("aria-controls")).hidden = true;
          });
        }
        head.setAttribute("aria-expanded", String(open));
        head.closest(".sug-card").classList.toggle("is-open", open);
        body.hidden = !open;
      },
    }, [
      el("span", { class: "sug-rank tabular", text: String(idx + 1) }),
      el("span", { class: "sug-name", text: u.name }),
      el("span", { class: "sug-accept" }, [
        el("strong", { class: "tabular", text: pct(u.acceptance_rate) }),
        el("span", { text: fr ? "admis" : "accepted" }),
      ]),
    ]);
    return el("li", { class: "sug-card" }, [head, body]);
  }

  function renderSuggestions(root) {
    const ob = state.onboarding;
    const rows = ob.suggestions || [];
    const subText = t("sug_sub").replace("{count}", String(ob.total || rows.length));
    const lastBody = ob.lastSearchBody;
    const fr = api.getLang() === "fr";

    const emptyActions = [
      el("button", {
        type: "button",
        class: "btn btn-primary",
        text: t("sug_edit"),
        onClick: () => {
          ob.done = false;
          ob.revisitAll = true;
          ob.step = 0;
          ob.currentKey = "";
          ob.dir = "prev";
          renderRoute();
        },
      }),
    ];
    if (lastBody && lastBody.max_distance_km && lastBody.max_distance_km < 150) {
      emptyActions.push(
        el("button", {
          type: "button",
          class: "btn btn-secondary",
          text: fr ? "Élargir à 150 km" : "Expand radius to 150 km",
          onClick: async () => {
            try {
              const expanded = Object.assign({}, lastBody, { max_distance_km: 150 });
              const out = await runOnboardingSearch(expanded);
              ob.lastSearchBody = expanded;
              ob.suggestions = out.results;
              ob.relaxed = out.relaxed;
              ob.distanceNote = out.distanceNote;
              ob.notes = out.notes;
              ob.total = out.total;
              renderRoute();
            } catch (_) { /* keep current view on network failure */ }
          },
        })
      );
    }
    if (lastBody && lastBody.max_distance_km) {
      emptyActions.push(
        el("button", {
          type: "button",
          class: "btn btn-secondary",
          text: fr ? "Chercher partout dans le pays" : "Search anywhere in country",
          onClick: async () => {
            try {
              // "Anywhere in the country" must stay in the country, not open up all of Europe
              const home = (lastBody.home_country || state.user?.home_country || "").toUpperCase();
              const expanded = Object.assign({}, lastBody, {
                max_distance_km: null,
                country_codes: lastBody.country_codes && lastBody.country_codes.length
                  ? lastBody.country_codes
                  : (home ? [home] : []),
              });
              const out = await runOnboardingSearch(expanded);
              ob.lastSearchBody = expanded;
              ob.suggestions = out.results;
              ob.relaxed = out.relaxed;
              ob.distanceNote = out.distanceNote;
              ob.notes = out.notes;
              ob.total = out.total;
              renderRoute();
            } catch (_) { /* keep current view on network failure */ }
          },
        })
      );
    }
    emptyActions.push(
      el("button", {
        type: "button",
        class: "btn btn-secondary",
        text: t("sug_explore"),
        onClick: () => navigate("/explore"),
      })
    );

    const content = rows.length === 0
      ? el("div", { class: "panel" }, [
          el("p", { text: ob.distanceNote || t("sug_empty") }),
          el("div", { style: "margin-top:14px; display:flex; gap:10px; flex-wrap:wrap;" }, emptyActions),
        ])
      : el("ol", { class: "sug-cards" }, rows.map((u, idx) => suggestionCard(u, idx, fr)));

    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "suggestions-shell" }, [
          el("div", { class: "suggestions-head" }, [
            el("div", {}, [
              el("div", { class: "kicker kicker-green", text: t("sug_kicker") }),
              el("h1", { style: "font-size:30px; margin-top:6px;", text: t("sug_title") }),
              el("p", { style: "margin-top:6px;", text: subText }),
            ]),
            el("div", { style: "display:flex; gap:10px; flex-wrap:wrap;" }, [
              el("button", {
                type: "button",
                class: "btn btn-secondary",
                text: t("sug_edit"),
                onClick: () => {
                  ob.done = false;
                  ob.revisitAll = true;
                  ob.step = 0;
                  ob.currentKey = "";
                  ob.dir = "prev";
                  renderRoute();
                },
              }),
              el("button", {
                type: "button",
                class: "btn btn-primary",
                text: t("sug_explore"),
                onClick: () => navigate("/explore"),
              }),
            ]),
          ]),
          ob.relaxed && rows.length > 0 ? el("div", {
            class: "alert alert-info",
            style: "margin-bottom:16px;",
            text: ob.distanceNote || t("sug_relaxed"),
          }) : null,
          ...(ob.notes || []).map((n) => {
            const key = `sug_note_${n.code === "distance_bound_ignored" ? "distance_ignored" : n.code}`;
            return el("div", {
              class: "alert alert-info",
              style: "margin-bottom:12px;",
              text: t(key).replace("{detail}", n.code === "distance_bound_country" ? countryNames(n.detail) : (n.detail || "")),
            });
          }),
          rows.length > 0 && window.UniSupSponsor ? window.UniSupSponsor.slot("matches", lastBody) : null,
          content,
          rows.length > 0
            ? el("p", { class: "brand-sub", style: "margin-top:12px;", text: `${t("sug_estimate_hint")}. ${t("sug_data_credit")}` })
            : null,
        ]),
      ])
    );
  }

  // Save the answers, then run the search and keep the results on state.onboarding.
  // Used by the last onboarding question and by the /dev/demo walkthrough.
  async function completeOnboarding() {
    const ob = state.onboarding;
    const mapped = mapAnswersToQuery();
    await api.request("/api/preferences", {
      method: "PUT",
      body: JSON.stringify({
        grade_avg: mapped.grade_avg,
        budget_max_eur: mapped.budget_max_eur,
        home_city: mapped.home_city || undefined,
        home_country: mapped.home_country || undefined,
        onboarding_answers: ob.answers,
        preferences: mapped.preferences,
      }),
    });
    await refreshSession();
    const baseSearch = {
      is_public: mapped.is_public,
      category_ids: mapped.category_ids,
      country_codes: mapped.country_codes,
      target_cities: mapped.target_cities,
      diplomas: mapped.diplomas,
      fields: mapped.fields,
      home_country: mapped.home_country || undefined,
      home_city: mapped.home_city || undefined,
      home_lat: mapped.home_lat ?? undefined,
      home_lon: mapped.home_lon ?? undefined,
      max_distance_km: mapped.max_distance_km,
      distance_importance: mapped.distance_importance,
      student_grade: mapped.grade_avg,
      max_budget_eur: mapped.budget_max_eur,
      preferences: mapped.preferences,
      limit: 25,
    };
    ob.lastSearchBody = baseSearch;
    const out = await runOnboardingSearch(baseSearch);
    ob.relaxed = out.relaxed;
    ob.distanceNote = out.distanceNote;
    ob.notes = out.notes;
    ob.total = out.total;
    ob.suggestions = out.results;
    ob.done = true;
  }

  function renderOnboarding(root) {
    if (!state.user) {
      navigate("/register");
      return;
    }
    if (!state.onboarding.hydrated) {
      resetOnboarding();
    }
    const ob = state.onboarding;
    if (!ob.answers.home_city && state.user.home_city) {
      ob.answers.home_city = state.user.home_city;
    }
    if (ob.done) {
      renderSuggestions(root);
      return;
    }

    const questions = getOnboardingQuestions();
    let idx = ob.currentKey ? questions.findIndex((item) => item.key === ob.currentKey) : ob.step;
    if (idx < 0) idx = Math.min(ob.step, questions.length - 1);
    if (idx < 0) idx = 0;
    ob.step = idx;
    const q = questions[idx];
    ob.currentKey = q.key;
    const isLast = idx === questions.length - 1;

    const feedback = el("div", { "aria-live": "polite" });
    const pct = computeOnboardingProgress(questions);
    const pctLabel = el("span", { class: "tabular", text: `${pct}%` });
    const progressFill = el("div", { class: "ob-progress-fill", style: `width:${pct}%` });

    function refreshProgressBar() {
      const nextPct = computeOnboardingProgress(questions);
      progressFill.style.width = `${nextPct}%`;
      pctLabel.textContent = `${nextPct}%`;
    }

    let bodyControl;
    if (q.type === "country_autofill") {
      bodyControl = buildCountryAutocomplete(ob, refreshProgressBar);
    } else if (q.type === "country_single") {
      bodyControl = buildCountryAutocomplete(ob, refreshProgressBar, { key: "home_country", single: true });
    } else if (q.type === "city_single") {
      bodyControl = buildCitySingleAutocomplete(ob, refreshProgressBar);
    } else if (q.type === "city_multi") {
      bodyControl = buildCityMultiAutocomplete(ob, refreshProgressBar);
    } else {
      const optionsWrap = el("div", {
        class: `ob-options ${q.cols === 2 ? "cols-2" : ""} ${q.scrollable ? "scrollable" : ""}`,
        role: q.multi ? "group" : "radiogroup",
      });
      q.options.forEach((opt) => {
        const val = ob.answers[q.key];
        const isChecked = q.multi ? val.includes(opt.value) : val === opt.value;

        const optBtn = el("button", {
          type: "button",
          class: `ob-option ${isChecked ? "checked" : ""}`,
          role: q.multi ? "checkbox" : "radio",
          "aria-checked": String(isChecked),
          "data-value": opt.value,
          onClick: () => {
            if (q.multi) {
              const arr = ob.answers[q.key];
              const nextChecked = !arr.includes(opt.value);
              if (nextChecked) {
                arr.push(opt.value);
              } else {
                ob.answers[q.key] = arr.filter((item) => item !== opt.value);
              }
              optBtn.classList.toggle("checked", nextChecked);
              optBtn.setAttribute("aria-checked", String(nextChecked));
            } else {
              const nextChecked = ob.answers[q.key] !== opt.value;
              ob.answers[q.key] = nextChecked ? opt.value : "";
              optionsWrap.querySelectorAll(".ob-option").forEach((node) => {
                const active = node === optBtn && nextChecked;
                node.classList.toggle("checked", active);
                node.setAttribute("aria-checked", String(active));
              });
            }
            refreshProgressBar();
          },
        }, [
          el("span", { class: "ob-opt-icon" }, icon(OPTION_ICONS[opt.value] || QUESTION_ICONS[q.key] || "compass", 17)),
          el("span", { class: "ob-option-text" }, [
            el("span", { class: "ob-option-title", text: opt.label }),
            opt.sub ? el("span", { class: "ob-option-sub", text: opt.sub }) : null,
          ].filter(Boolean)),
        ]);

        optionsWrap.appendChild(optBtn);
      });
      bodyControl = optionsWrap;
    }

    async function handleAdvance() {
      const nextQuestions = getOnboardingQuestions();
      const curIdx = nextQuestions.findIndex((item) => item.key === q.key);
      const effectiveIdx = curIdx >= 0 ? curIdx : ob.step;
      if (effectiveIdx < nextQuestions.length - 1) {
        ob.dir = "next";
        ob.step = effectiveIdx + 1;
        ob.optIdx = 0;
        ob.currentKey = nextQuestions[ob.step].key;
        renderRoute();
        return;
      }
      if (ob.loading) return;
      ob.loading = true;
      feedback.innerHTML = "";
      try {
        await completeOnboarding();
        renderRoute();
      } catch (err) {
        feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
      } finally {
        ob.loading = false;
      }
    }

    const counterText = t("onb_q_counter")
      .replace("{n}", String(ob.step + 1))
      .replace("{total}", String(questions.length));

    const swipeActive = isSwipeModeActive(ob);
    const hasSwipeOptions = Array.isArray(q.options) && q.options.length > 0;
    const modeSwitch = hasSwipeOptions
      ? el("div", { class: "ob-mode-switch", role: "group", "aria-label": "Onboarding mode" }, [
          el("button", {
            type: "button",
            class: `ob-mode-btn${!swipeActive ? " active" : ""}`,
            "aria-pressed": String(!swipeActive),
            onClick: () => {
              ob.mode = "list";
              saveOnboardingMode("list");
              ob.optIdx = 0;
              renderRoute();
            },
          }, [
            svgIcon([
              ["line", { x1: "8", y1: "6", x2: "21", y2: "6" }],
              ["line", { x1: "8", y1: "12", x2: "21", y2: "12" }],
              ["line", { x1: "8", y1: "18", x2: "21", y2: "18" }],
              ["line", { x1: "3", y1: "6", x2: "3.01", y2: "6" }],
              ["line", { x1: "3", y1: "12", x2: "3.01", y2: "12" }],
              ["line", { x1: "3", y1: "18", x2: "3.01", y2: "18" }],
            ], 14, 2.2),
            el("span", { text: t("onb_mode_list") }),
          ]),
          el("button", {
            type: "button",
            class: `ob-mode-btn${swipeActive ? " active" : ""}`,
            "aria-pressed": String(swipeActive),
            onClick: () => {
              ob.mode = "swipe";
              saveOnboardingMode("swipe");
              ob.optIdx = 0;
              renderRoute();
            },
          }, [
            svgIcon([
              ["rect", { x: "5", y: "4", width: "14", height: "16", rx: "2" }],
              ["path", { d: "M9 2h6" }],
            ], 14, 2.2),
            el("span", { text: t("onb_mode_swipe") }),
          ]),
        ])
      : null;

    if (swipeActive && hasSwipeOptions) {
      const swipeOpts = q.options.filter((o) => !o.skipInSwipe);
      const activeOpts = swipeOpts.length > 0 ? swipeOpts : q.options;
      const skipOpt = q.options.find((o) => o.skipInSwipe);
      // /dev/demo: open each question on the pre-filled answer, so one swipe right confirms it
      if (state.demo && ob.swipeKey !== q.key) {
        ob.swipeKey = q.key;
        const cur = ob.answers[q.key];
        const pick = activeOpts.findIndex((o) => (q.multi ? (cur || []).includes(o.value) : o.value === cur));
        if (pick > 0) ob.optIdx = pick;
      }
      if (ob.optIdx < 0 || ob.optIdx >= activeOpts.length) ob.optIdx = 0;
      const opt = activeOpts[ob.optIdx];
      const val = ob.answers[q.key];
      const isAlreadySelected = q.multi ? val.includes(opt.value) : val === opt.value;
      const selectedCount = q.multi ? val.length : (val ? 1 : 0);

      const keepStamp = el("span", { class: "ob-swipe-stamp keep", text: t("onb_swipe_keep") });
      const passStamp = el("span", { class: "ob-swipe-stamp pass", text: t("onb_swipe_pass") });
      const swipeCard = el("div", {
        class: `ob-swipe-card ${isAlreadySelected ? "is-selected-state" : ""}`,
        tabindex: "0",
        role: "region",
        "aria-label": opt.label,
      }, [
        keepStamp,
        passStamp,
        el("div", { class: "ob-swipe-body" }, [
          el("div", { class: "ob-swipe-title-row" }, [
            el("div", { class: "ob-swipe-icon-badge" }, icon(OPTION_ICONS[opt.value] || QUESTION_ICONS[q.key] || "compass", 20)),
            el("div", { class: "ob-swipe-option-label", text: opt.label }),
          ]),
          opt.sub ? el("div", { class: "ob-swipe-option-sub", text: opt.sub }) : null,
        ].filter(Boolean)),
        el("div", { class: "ob-swipe-hint", text: t("onb_swipe_hint") }),
      ]);

      let busy = false;
      function advanceSwipeMulti() {
        sanitizeDependentAnswers(ob.answers);
        const nextQuestions = getOnboardingQuestions();
        const nextQ = nextQuestions.find((item) => item.key === q.key);
        const nextOpts = nextQ ? nextQ.options.filter((o) => !o.skipInSwipe) : [];
        const remainingVals = activeOpts.slice(ob.optIdx + 1).map((o) => o.value);
        const nextIdx = nextOpts.findIndex((o) => remainingVals.includes(o.value));
        if (nextIdx >= 0) {
          ob.optIdx = nextIdx;
          renderRoute();
        } else {
          ob.optIdx = 0;
          handleAdvance().catch(logAsyncError);
        }
      }

      function commitSwipe(dir) {
        if (busy) return;
        busy = true;
        const prevVal = Array.isArray(ob.answers[q.key]) ? ob.answers[q.key].slice() : ob.answers[q.key];
        ob.swipeHistory.push({ key: q.key, step: ob.step, optIdx: ob.optIdx, prevVal });

        if (dir === "keep") {
          if (q.multi) {
            if (!ob.answers[q.key].includes(opt.value)) ob.answers[q.key].push(opt.value);
            advanceSwipeMulti();
          } else {
            ob.answers[q.key] = opt.value;
            ob.optIdx = 0;
            handleAdvance().catch(logAsyncError);
          }
          return;
        }

        if (q.multi) {
          ob.answers[q.key] = ob.answers[q.key].filter((item) => item !== opt.value);
          advanceSwipeMulti();
          return;
        } else if (ob.answers[q.key] === opt.value) {
          ob.answers[q.key] = "";
        }

        if (!q.multi && q.autoDeduceLast && ob.optIdx === activeOpts.length - 2) {
          ob.answers[q.key] = activeOpts[activeOpts.length - 1].value;
          ob.optIdx = 0;
          handleAdvance().catch(logAsyncError);
          return;
        }

        if (ob.optIdx < activeOpts.length - 1) {
          ob.optIdx += 1;
          renderRoute();
        } else {
          ob.optIdx = 0;
          handleAdvance().catch(logAsyncError);
        }
      }

      function flyOutAndCommit(dir) {
        if (busy) return;
        const sign = dir === "keep" ? 1 : -1;
        keepStamp.style.opacity = dir === "keep" ? "1" : "0";
        passStamp.style.opacity = dir === "pass" ? "1" : "0";
        swipeCard.classList.remove("is-dragging", "is-snapping");
        swipeCard.classList.add("is-flying");
        swipeCard.style.transform = `translate3d(${sign * 360}px, 16px, 0) rotate(${sign * 18}deg)`;
        swipeCard.style.opacity = "0";
        window.setTimeout(() => commitSwipe(dir), 170);
      }

      let startX = 0;
      let startY = 0;
      let dx = 0;
      let dy = 0;
      let dragging = false;

      swipeCard.addEventListener("pointerdown", (e) => {
        if (busy || e.button > 0) return;
        dragging = true;
        startX = e.clientX;
        startY = e.clientY;
        dx = 0;
        dy = 0;
        swipeCard.classList.remove("is-snapping", "is-flying");
        swipeCard.classList.add("is-dragging");
        try {
          swipeCard.setPointerCapture(e.pointerId);
        } catch (_) {}
      });

      swipeCard.addEventListener("pointermove", (e) => {
        if (!dragging || busy) return;
        dx = e.clientX - startX;
        dy = e.clientY - startY;
        if (Math.abs(dx) < 5) return;
        const rot = dx * 0.045;
        swipeCard.style.transform = `translate3d(${dx}px, ${dy * 0.2}px, 0) rotate(${rot}deg)`;
        const ratio = Math.min(1, Math.abs(dx) / 85);
        if (dx > 0) {
          keepStamp.style.opacity = String(ratio);
          passStamp.style.opacity = "0";
        } else {
          passStamp.style.opacity = String(ratio);
          keepStamp.style.opacity = "0";
        }
      });

      function endDrag() {
        if (!dragging) return;
        dragging = false;
        swipeCard.classList.remove("is-dragging");
        if (Math.abs(dx) >= 85) {
          flyOutAndCommit(dx > 0 ? "keep" : "pass");
          return;
        }
        swipeCard.classList.add("is-snapping");
        swipeCard.style.transform = "";
        keepStamp.style.opacity = "0";
        passStamp.style.opacity = "0";
      }

      swipeCard.addEventListener("pointerup", endDrag);
      swipeCard.addEventListener("pointercancel", endDrag);

      const deckChildren = [];
      const hasMoreAfterThis = ob.optIdx < activeOpts.length - 1 && !(q.autoDeduceLast && ob.optIdx >= activeOpts.length - 2);
      if (hasMoreAfterThis) {
        deckChildren.push(el("div", { class: "ob-swipe-under", "aria-hidden": "true" }));
      }
      deckChildren.push(swipeCard);

      const undoBtn = el("button", {
        type: "button",
        class: "ob-swipe-btn undo",
        "aria-label": t("onb_swipe_undo"),
        disabled: ob.swipeHistory.length === 0,
        onClick: () => {
          const prev = ob.swipeHistory.pop();
          if (!prev) return;
          ob.answers[prev.key] = prev.prevVal;
          ob.step = prev.step;
          ob.currentKey = prev.key;
          ob.optIdx = prev.optIdx;
          ob.dir = "prev";
          renderRoute();
        },
      }, svgIcon([
        ["path", { d: "M3 7v6h6" }],
        ["path", { d: "M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13" }],
      ], 19, 2));

      const passBtn = el("button", {
        type: "button",
        class: "ob-swipe-btn pass",
        "aria-label": t("onb_swipe_pass"),
        onClick: () => flyOutAndCommit("pass"),
      }, svgIcon([
        ["line", { x1: "18", y1: "6", x2: "6", y2: "18" }],
        ["line", { x1: "6", y1: "6", x2: "18", y2: "18" }],
      ], 24, 2.4));

      const keepBtn = el("button", {
        type: "button",
        class: "ob-swipe-btn keep",
        "aria-label": t("onb_swipe_keep"),
        onClick: () => flyOutAndCommit("keep"),
      }, svgIcon([
        ["polyline", { points: "20 6 9 17 4 12" }],
      ], 24, 2.4));

      const optCounterText = t("onb_swipe_opt_of")
        .replace("{n}", String(ob.optIdx + 1))
        .replace("{total}", String(q.autoDeduceLast ? Math.max(1, activeOpts.length - 1) : activeOpts.length));

      root.appendChild(
        el("section", { class: "page-section container" }, [
          el("div", { class: "ob-stage" }, [
            el("div", { class: "ob-progress-wrap" }, [
              el("div", { class: "ob-progress-meta" }, [
                el("span", { class: "tabular", text: counterText }),
                el("div", { class: "ob-progress-right" }, [modeSwitch, pctLabel].filter(Boolean)),
              ]),
              el("div", { class: "ob-progress-track" }, progressFill),
            ]),
            el("div", { class: "ob-swipe-header" }, [
              el("div", { class: "kicker kicker-green", text: q.kicker || t("onb_kicker") }),
              el("div", { class: "ob-q-head" }, [
                el("span", { class: "ob-q-icon" }, icon(QUESTION_ICONS[q.key] || "compass", 20)),
                el("h1", { class: "ob-q-title", text: q.title }),
              ]),
              el("p", { class: "ob-q-desc", text: q.desc }),
              el("div", { class: "ob-swipe-meta" }, [
                el("span", { class: "tabular", text: optCounterText }),
                selectedCount > 0
                  ? el("span", { class: "ob-swipe-selected-count tabular", text: t("onb_swipe_selected").replace("{n}", String(selectedCount)) })
                  : null,
              ].filter(Boolean)),
            ]),
            el("div", { class: "ob-deck" }, deckChildren),
            el("div", { class: "ob-swipe-controls" }, [passBtn, undoBtn, keepBtn]),
            el("div", { class: "ob-swipe-footer" }, [
              el("button", {
                type: "button",
                class: "btn btn-ghost btn-sm",
                text: t("onb_skip"),
                onClick: () => navigate("/explore"),
              }),
              q.multi && selectedCount > 0
                ? el("button", {
                    type: "button",
                    class: isLast ? "btn btn-green btn-sm" : "btn btn-primary btn-sm",
                    text: isLast ? t("onb_see_suggestions") : t("onb_swipe_done_q"),
                    onClick: () => {
                      ob.optIdx = 0;
                      handleAdvance().catch(logAsyncError);
                    },
                  })
                : el("button", {
                    type: "button",
                    class: "btn btn-secondary btn-sm",
                    text: skipOpt ? skipOpt.label : t("onb_not_sure"),
                    onClick: () => {
                      ob.answers[q.key] = skipOpt ? skipOpt.value : (Array.isArray(ob.answers[q.key]) ? [] : "");
                      ob.optIdx = 0;
                      handleAdvance().catch(logAsyncError);
                    },
                  }),
            ]),
            feedback,
          ]),
        ])
      );
      window._obAdvanceHandler = () => flyOutAndCommit("keep");
      window._obSwipeLeftHandler = () => flyOutAndCommit("pass");
      window._obSwipeRightHandler = () => flyOutAndCommit("keep");
      return;
    }

    window._obSwipeLeftHandler = null;
    window._obSwipeRightHandler = null;

    const actionBtn = isLast
      ? el("button", {
          type: "button",
          class: "btn btn-green",
          text: t("onb_see_suggestions"),
          onClick: handleAdvance,
        })
      : el("button", {
          type: "button",
          class: "btn-circle-next",
          "aria-label": t("onb_next_aria"),
          onClick: handleAdvance,
        }, svgArrowRight());

    const notSureBtn = el("button", {
      type: "button",
      class: "btn btn-secondary btn-sm",
      text: t("onb_not_sure"),
      onClick: () => {
        ob.answers[q.key] = Array.isArray(ob.answers[q.key]) ? [] : "";
        handleAdvance().catch(logAsyncError);
      },
    });

    // Slide the card in only when the question changes, not when the next option of the same question shows.
    const questionChanged = ob.animKey !== q.key;
    ob.animKey = q.key;
    const animClass = !questionChanged ? "" : ob.dir === "prev" ? "anim-prev" : ob.dir === "next" ? "anim-next" : "";
    const card = el("div", { class: `ob-card ${animClass}`.trim() }, [
      el("div", { class: "kicker kicker-green", text: q.kicker || t("onb_kicker") }),
      el("div", { class: "ob-q-head" }, [
        el("span", { class: "ob-q-icon" }, icon(QUESTION_ICONS[q.key] || "compass", 20)),
        el("h1", { class: "ob-q-title", text: q.title }),
      ]),
      el("p", { class: "ob-q-desc", text: q.desc }),
      bodyControl,
      el("div", { class: "ob-actions" }, [
        el("div", { class: "ob-actions-left" }, [
          ob.step > 0
            ? el("button", {
                type: "button",
                class: "btn btn-secondary btn-sm",
                onClick: () => {
                  ob.dir = "prev";
                  ob.step = Math.max(0, ob.step - 1);
                  ob.optIdx = 0;
                  ob.currentKey = questions[ob.step]?.key || "";
                  renderRoute();
                },
              }, [icon("arrowLeft", 14), el("span", { text: t("onb_back") })])
            : null,
          el("button", {
            type: "button",
            class: "btn btn-ghost btn-sm",
            text: t("onb_skip"),
            onClick: () => navigate("/explore"),
          }),
        ].filter(Boolean)),
        el("div", { class: "ob-actions-right" }, [
          notSureBtn,
          actionBtn,
        ]),
      ]),
    ]);

    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "ob-stage" }, [
          el("div", { class: "ob-progress-wrap" }, [
            el("div", { class: "ob-progress-meta" }, [
              el("span", { class: "tabular", text: counterText }),
              el("div", { class: "ob-progress-right" }, [modeSwitch, pctLabel].filter(Boolean)),
            ]),
            el("div", { class: "ob-progress-track" }, progressFill),
          ]),
          card,
          feedback,
        ]),
      ])
    );

    card.dataset.advanceReady = "true";
    window._obAdvanceHandler = handleAdvance;
  }

  /* ---------------- ACCOUNT PAGE (/account) ---------------- */
  function renderAccount(root) {
    if (!state.user) {
      navigate("/login");
      return;
    }
    const u = state.user;

    function showResult(slot, ok, text) {
      slot.innerHTML = "";
      slot.appendChild(el("div", { class: `alert ${ok ? "alert-success" : "alert-error"}`, text }));
    }

    function memberSince() {
      const created = new Date(String(u.created_at || "").replace(" ", "T") + "Z");
      if (Number.isNaN(created.getTime())) return "";
      const date = new Intl.DateTimeFormat(api.getLang(), { dateStyle: "long" }).format(created);
      return t("acc_member_since").replace("{date}", date);
    }

    function initials() {
      const source = (u.full_name || u.email || "").trim();
      const parts = source.split(/[\s@._-]+/).filter(Boolean);
      return ((parts[0] || "")[0] + ((parts[1] || "")[0] || "")).toUpperCase() || "?";
    }

    // Current values shown on each closed row, recomputed after every save
    const summaries = [];
    function refreshSummaries() {
      summaries.forEach(({ node, get }) => { node.textContent = get(state.user || u) || "—"; });
    }

    function money(n) {
      return new Intl.NumberFormat(api.getLang(), { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(n);
    }

    // One collapsible settings row: title + current values when closed, the form when open.
    // name="account" keeps a single row open at a time where the browser supports it.
    function accountSection({ titleId, title, desc, summary, body, danger = false }) {
      const summaryNode = el("span", { class: "account-row-value" });
      if (summary) summaries.push({ node: summaryNode, get: summary });
      return el("details", { class: `account-row${danger ? " account-row-danger" : ""}`, name: "account" }, [
        el("summary", {}, [
          el("h2", { id: titleId, text: title }),
          summary ? summaryNode : null,
          el("span", { class: "account-row-chevron", "aria-hidden": "true" }, icon("chevronDown", 18)),
        ].filter(Boolean)),
        el("div", { class: "account-row-body" }, [
          desc ? el("p", { class: "account-row-desc", text: desc }) : null,
          ...body,
        ].filter(Boolean)),
      ]);
    }

    // Personal information
    const infoResult = el("div", { "aria-live": "polite" });
    const nameInp = el("input", { id: "acc-name", type: "text", maxlength: "120", autocomplete: "name", value: u.full_name || "" });
    const emailInp = el("input", { id: "acc-email", type: "email", required: true, autocomplete: "email", value: u.email });
    const countryInp = countrySelect("acc-country", u.home_country || "", t("choose_country"));
    const cityInp = el("input", { id: "acc-city", type: "text", maxlength: "120", placeholder: t("q_home_placeholder"), value: u.home_city || "" });
    const langSel = createLangDropdown({ id: "acc-lang", value: u.preferred_lang || api.getLang(), ariaLabel: t("pref_lang") });

    const infoPanel = accountSection({
      titleId: "acc-personal-title",
      title: t("acc_personal"),
      summary: (x) => [x.full_name, x.email, x.home_city].filter(Boolean).join(" · "),
      body: [
      el("form", {
        class: "form-grid",
        onSubmit: async (e) => {
          e.preventDefault();
          try {
            const res = await api.request("/api/auth/me", {
              method: "PUT",
              body: JSON.stringify({
                full_name: nameInp.value.trim(),
                email: emailInp.value.trim(),
                home_country: countryInp.value,
                home_city: cityInp.value.trim(),
                preferred_lang: langSel.value,
              }),
            });
            state.user = res.user;
            if (res.user.preferred_lang !== api.getLang()) {
              // The whole interface switches language, so the page is rebuilt.
              api.setLang(res.user.preferred_lang);
              await loadMetadata();
              renderRoute();
              return;
            }
            updateHeader();
            refreshIdentity();
            refreshSummaries();
            showResult(infoResult, true, t("acc_saved"));
          } catch (err) {
            showResult(infoResult, false, err.message);
          }
        },
      }, [
        el("div", { class: "form-row-2" }, [
          el("div", { class: "field" }, [el("label", { for: "acc-name", text: t("full_name") }), nameInp]),
          el("div", { class: "field" }, [el("label", { for: "acc-email", text: t("email") }), emailInp]),
        ]),
        el("div", { class: "form-row-2" }, [
          el("div", { class: "field" }, [el("label", { for: "acc-country", text: t("home_country") }), countryInp]),
          el("div", { class: "field" }, [el("label", { for: "acc-city", text: t("home_city") }), cityInp]),
        ]),
        el("div", { class: "field" }, [el("label", { for: "acc-lang", text: t("pref_lang") }), langSel.el]),
        el("div", { class: "account-actions" }, [
          el("button", { type: "submit", class: "btn btn-primary", text: t("acc_save") }),
        ]),
      ]),
      infoResult,
    ] });

    // Academic profile
    const academicResult = el("div", { "aria-live": "polite" });
    const gradeInp = el("input", { id: "acc-grade", type: "number", step: "0.1", min: "0", max: "20", value: u.grade_avg ?? "" });
    const budgetInp = el("input", { id: "acc-budget", type: "number", min: "0", step: "100", value: u.budget_max_eur ?? "" });

    const academicPanel = accountSection({
      titleId: "acc-academic-title",
      title: t("acc_academic"),
      desc: t("acc_academic_desc"),
      summary: (x) => [
        x.grade_avg != null && x.grade_avg !== "" ? `${x.grade_avg}/20` : "",
        x.budget_max_eur ? money(x.budget_max_eur) : "",
      ].filter(Boolean).join(" · "),
      body: [
      el("form", {
        class: "form-grid",
        onSubmit: async (e) => {
          e.preventDefault();
          try {
            await api.request("/api/preferences", {
              method: "PUT",
              body: JSON.stringify({
                grade_avg: gradeInp.value !== "" ? Number(gradeInp.value) : null,
                budget_max_eur: budgetInp.value !== "" ? Number(budgetInp.value) : null,
              }),
            });
            await refreshSession();
            refreshSummaries();
            showResult(academicResult, true, t("acc_saved"));
          } catch (err) {
            showResult(academicResult, false, err.message);
          }
        },
      }, [
        el("div", { class: "form-row-2" }, [
          el("div", { class: "field" }, [el("label", { for: "acc-grade", text: t("onb_grade") }), gradeInp]),
          el("div", { class: "field" }, [el("label", { for: "acc-budget", text: t("onb_budget") }), budgetInp]),
        ]),
        el("div", { class: "account-actions" }, [
          el("button", { type: "submit", class: "btn btn-primary", text: t("acc_save") }),
        ]),
      ]),
      academicResult,
    ] });

    // Password
    const pwResult = el("div", { "aria-live": "polite" });
    const curPwInp = el("input", { id: "acc-cur-pw", type: "password", required: true, autocomplete: "current-password" });
    const newPwInp = el("input", { id: "acc-new-pw", type: "password", required: true, minlength: "6", autocomplete: "new-password" });

    const passwordPanel = accountSection({ titleId: "acc-pw-title", title: t("acc_security"), summary: () => "••••••••", body: [
      el("form", {
        class: "form-grid",
        onSubmit: async (e) => {
          e.preventDefault();
          try {
            await api.request("/api/auth/password", {
              method: "PUT",
              body: JSON.stringify({ current_password: curPwInp.value, new_password: newPwInp.value }),
            });
            curPwInp.value = "";
            newPwInp.value = "";
            showResult(pwResult, true, t("acc_pw_ok"));
          } catch (err) {
            showResult(pwResult, false, err.message);
          }
        },
      }, [
        el("div", { class: "form-row-2" }, [
          passwordField("acc-cur-pw", curPwInp, t("acc_cur_pw")),
          passwordField("acc-new-pw", newPwInp, t("acc_new_pw")),
        ]),
        el("div", { class: "account-actions" }, [
          el("button", { type: "submit", class: "btn btn-secondary", text: t("acc_pw_btn") }),
        ]),
      ]),
      pwResult,
    ] });

    // Account deletion
    const deleteResult = el("div", { "aria-live": "polite" });
    const deletePwInp = el("input", { id: "acc-delete-pw", type: "password", required: true, autocomplete: "current-password" });

    const deletePanel = accountSection({ titleId: "acc-delete-title", title: t("acc_delete_title"), desc: t("acc_delete_desc"), danger: true, body: [
      el("form", {
        class: "form-grid",
        onSubmit: async (e) => {
          e.preventDefault();
          try {
            await api.request("/api/auth/me", {
              method: "DELETE",
              body: JSON.stringify({ password: deletePwInp.value }),
            });
            api.setToken("");
            state.user = null;
            state.preferences = null;
            resetOnboarding();
            await loadWishlist();
            navigate("/");
          } catch (err) {
            showResult(deleteResult, false, err.message);
          }
        },
      }, [
        passwordField("acc-delete-pw", deletePwInp, t("acc_delete_confirm")),
        el("div", { class: "account-actions" }, [
          el("button", { type: "submit", class: "btn btn-danger", text: t("acc_delete_btn") }),
        ]),
      ]),
      deleteResult,
    ] });

    // Identity row: who is signed in, with the rarely used actions tucked into a menu
    const nameNode = el("strong");
    const metaNode = el("span");
    function refreshIdentity() {
      const x = state.user || u;
      nameNode.textContent = x.full_name || x.email;
      metaNode.textContent = [x.full_name ? x.email : "", memberSince()].filter(Boolean).join(" · ");
    }
    refreshIdentity();

    const menuBtn = el("button", {
      type: "button",
      class: "account-menu-btn",
      "aria-label": t("drawer_settings"),
      "aria-haspopup": "menu",
      "aria-expanded": "false",
      "aria-controls": "account-menu",
    }, icon("more", 20));
    const menu = el("div", { id: "account-menu", class: "account-menu", role: "menu", hidden: true }, [
      el("button", {
        type: "button",
        role: "menuitem",
        text: t("nav_explore"),
        onClick: () => navigate("/explore"),
      }),
      el("button", { type: "button", role: "menuitem", text: t("nav_logout"), onClick: performLogout }),
    ]);

    function setMenu(open, focusBtn = false) {
      menu.hidden = !open;
      menuBtn.setAttribute("aria-expanded", String(open));
      if (open) menu.querySelector("button").focus();
      else if (focusBtn) menuBtn.focus();
    }
    menuBtn.addEventListener("click", () => setMenu(menu.hidden));
    menu.addEventListener("keydown", (e) => {
      const items = Array.from(menu.querySelectorAll("button"));
      const idx = items.indexOf(document.activeElement);
      if (e.key === "Escape") { e.preventDefault(); setMenu(false, true); }
      else if (e.key === "ArrowDown") { e.preventDefault(); items[(idx + 1) % items.length].focus(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); items[(idx - 1 + items.length) % items.length].focus(); }
    });
    // Close on any click or focus outside; the listener removes itself once the page is replaced
    function onOutside(e) {
      if (!menu.isConnected) {
        document.removeEventListener("pointerdown", onOutside);
        document.removeEventListener("focusin", onOutside);
        return;
      }
      if (!menu.hidden && !menu.contains(e.target) && !menuBtn.contains(e.target)) setMenu(false);
    }
    document.addEventListener("pointerdown", onOutside);
    document.addEventListener("focusin", onOutside);

    refreshSummaries();

    root.appendChild(
      el("section", { class: "page-section container account-page" }, [
        el("h1", { class: "account-title", text: t("acc_title") }),
        el("div", { class: "account-identity" }, [
          el("span", { class: "account-monogram", "aria-hidden": "true", text: initials() }),
          el("div", { class: "account-identity-text" }, [nameNode, metaNode]),
          el("div", { class: "account-menu-wrap" }, [menuBtn, menu]),
        ]),
        el("div", { class: "account-rows" }, [infoPanel, academicPanel, passwordPanel, deletePanel]),
      ])
    );
  }

  /* ---------------- ADMIN CONSOLE (/admin) ---------------- */
  async function renderAdminOverview(body) {
    const feedback = el("div", { "aria-live": "polite" });
    body.appendChild(feedback);
    try {
      const stats = await api.request("/api/admin/stats");
      const psup = stats.parcoursup || {};
      const bySrc = Object.entries(stats.universities_by_source || {})
        .map(([k, v]) => `${k}: ${v}`)
        .join(" · ");

      const syncBtn = el("button", {
        type: "button",
        class: "btn btn-primary",
        text: t("adm_sync_btn"),
        onClick: async () => {
          syncBtn.disabled = true;
          syncBtn.textContent = t("adm_sync_running");
          feedback.innerHTML = "";
          try {
            const res = await api.request("/api/gov/parcoursup/sync", { method: "POST", body: "{}" });
            feedback.appendChild(el("div", {
              class: "alert alert-success",
              text: `Synced ${res.total_records_synced ?? res.formations_synced ?? 0} records (${res.total_universities_in_db ?? stats.universities_total} institutions).`,
            }));
          } catch (err) {
            feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
          } finally {
            syncBtn.disabled = false;
            syncBtn.textContent = t("adm_sync_btn");
          }
        },
      });

      body.appendChild(el("div", { class: "grid-2" }, [
        el("div", { class: "panel" }, [
          el("h2", { style: "font-size:19px;", text: "Platform Metrics" }),
          el("ul", { class: "key-value-list" }, [
            el("li", {}, [el("span", { text: "Users" }), el("strong", { class: "tabular", text: `${stats.users_total} (${stats.admins_count} admin)` })]),
            el("li", {}, [el("span", { text: "Universities" }), el("strong", { class: "tabular", text: String(stats.universities_total) })]),
            el("li", {}, [el("span", { text: "Sources" }), el("strong", { text: bySrc || "—" })]),
            el("li", {}, [el("span", { text: "Criteria" }), el("strong", { class: "tabular", text: String(stats.criteria_count) })]),
          ]),
        ]),
        el("div", { class: "panel" }, [
          el("h2", { style: "font-size:19px;", text: "Parcoursup Open Data" }),
          el("ul", { class: "key-value-list", style: "margin-bottom:16px;" }, [
            el("li", {}, [el("span", { text: "Status" }), el("strong", { text: psup.synced ? "Synced" : "Not synced" })]),
            el("li", {}, [el("span", { text: "Formations" }), el("strong", { class: "tabular", text: String(psup.formations_count || 0) })]),
            el("li", {}, [el("span", { text: "Institutions" }), el("strong", { class: "tabular", text: String(psup.institutions_count || 0) })]),
            el("li", {}, [el("span", { text: "Last Sync" }), el("strong", { class: "tabular", text: psup.last_synced_at || "—" })]),
          ]),
          syncBtn,
        ]),
      ]));
    } catch (err) {
      feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
    }
  }

  function renderAdminUniversities(body) {
    const feedback = el("div", { "aria-live": "polite" });
    const listSlot = el("div", { style: "margin-top:16px;" });
    const qInp = el("input", { id: "adm-uni-search", type: "text", placeholder: "Search universities...", "aria-label": "Search universities" });
    let uniSeq = 0;

    async function loadUnis() {
      const mySeq = ++uniSeq;
      listSlot.innerHTML = "";
      try {
        const res = await api.request(`/api/universities?limit=25&q=${encodeURIComponent(qInp.value.trim())}`);
        if (mySeq !== uniSeq) return;
        const rows = res.universities || [];
        if (rows.length === 0) {
          listSlot.appendChild(el("div", { class: "alert alert-info", text: t("no_results") }));
          return;
        }
        listSlot.appendChild(el("div", { class: "results-table-wrap" }, el("table", { class: "results-table" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { text: "ID" }),
            el("th", { text: "Name" }),
            el("th", { text: "Country / City" }),
            el("th", { text: "Tuition" }),
            el("th", { text: "" }),
          ])),
          el("tbody", {}, rows.map((u) => el("tr", {}, [
            el("td", { class: "tabular", text: String(u.id) }),
            el("td", {}, el("strong", { text: u.name })),
            el("td", { text: `${u.country_code} · ${u.city}` }),
            el("td", { class: "tabular", text: fmtTuition(u) }),
            el("td", {}, el("button", {
              type: "button",
              class: "btn btn-danger-outline btn-sm",
              text: t("adm_delete"),
              onClick: async () => {
                feedback.innerHTML = "";
                try {
                  await api.request(`/api/universities/${u.id}`, { method: "DELETE" });
                  await loadUnis();
                } catch (err) {
                  feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
                }
              },
            })),
          ]))),
        ])));
      } catch (err) {
        if (mySeq !== uniSeq) return;
        listSlot.appendChild(el("div", { class: "alert alert-error", text: err.message }));
      }
    }

    const nameInp = el("input", { id: "adm-uni-name", type: "text", required: true, placeholder: "Université de..." });
    const cityInp = el("input", { id: "adm-uni-city", type: "text", required: true, placeholder: "Lyon" });
    const countrySel = countrySelect("adm-uni-country", "FR", t("choose_country"));
    const catSel = el("select", { id: "adm-uni-cat" }, state.categories.map((c) => el("option", { value: c.code, text: c.name })));
    const tuitionInp = el("input", { id: "adm-uni-tuition", type: "number", min: "0", value: "0" });
    const rateInp = el("input", { id: "adm-uni-rate", type: "number", min: "0", max: "100", step: "0.1", value: "50" });
    const minGradeInp = el("input", { id: "adm-uni-grade", type: "number", min: "0", max: "20", step: "0.1", value: "12" });

    body.appendChild(el("div", { class: "panel" }, [
      feedback,
      el("details", { style: "margin-bottom:16px;" }, [
        el("summary", { style: "cursor:pointer; font-weight:700; font-size:15px;", text: t("adm_add_uni") }),
        el("form", {
          class: "form-grid",
          style: "margin-top:12px;",
          onSubmit: async (e) => {
            e.preventDefault();
            feedback.innerHTML = "";
            try {
              const rawName = nameInp.value.trim();
              const slug = rawName.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || `uni-${Date.now()}`;
              await api.request("/api/universities", {
                method: "POST",
                body: JSON.stringify({
                  slug,
                  name_en: rawName,
                  name_fr: rawName,
                  city: cityInp.value.trim(),
                  country_code: countrySel.value || "FR",
                  category_code: catSel.value,
                  tuition_annual_eur: Number(tuitionInp.value || 0),
                  acceptance_rate: Number(rateInp.value || 50),
                  min_grade: Number(minGradeInp.value || 12),
                }),
              });
              feedback.appendChild(el("div", { class: "alert alert-success", text: `Added ${nameInp.value.trim()}` }));
              nameInp.value = "";
              cityInp.value = "";
              await loadUnis();
            } catch (err) {
              feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
            }
          },
        }, [
          el("div", { class: "form-row-2" }, [
            el("div", { class: "field" }, [el("label", { for: "adm-uni-name", text: "Name" }), nameInp]),
            el("div", { class: "field" }, [el("label", { for: "adm-uni-city", text: "City" }), cityInp]),
          ]),
          el("div", { class: "form-row-2" }, [
            el("div", { class: "field" }, [el("label", { for: "adm-uni-country", text: "Country" }), countrySel]),
            el("div", { class: "field" }, [el("label", { for: "adm-uni-cat", text: "Category" }), catSel]),
          ]),
          el("div", { class: "form-row-2" }, [
            el("div", { class: "field" }, [el("label", { for: "adm-uni-tuition", text: "Tuition (EUR)" }), tuitionInp]),
            el("div", { class: "field" }, [el("label", { for: "adm-uni-rate", text: "Acceptance (%)" }), rateInp]),
          ]),
          el("div", { class: "field" }, [el("label", { for: "adm-uni-grade", text: "Min Grade (/20)" }), minGradeInp]),
          el("button", { type: "submit", class: "btn btn-green btn-sm", text: t("adm_add_uni") }),
        ]),
      ]),
      el("form", {
        class: "form-row-2",
        onSubmit: (e) => { e.preventDefault(); loadUnis().catch(logAsyncError); },
      }, [
        qInp,
        el("button", { type: "submit", class: "btn btn-secondary", text: "Search" }),
      ]),
      listSlot,
    ]));
    loadUnis().catch(logAsyncError);
  }

  function renderAdminCriteria(body) {
    const feedback = el("div", { "aria-live": "polite" });
    const grpSel = el("select", { id: "adm-crit-group" }, state.groups.map((g) => el("option", { value: g.code, text: `${g.code}. ${g.name}` })));
    const codeInp = el("input", { id: "adm-crit-code", type: "text", placeholder: "bike_lanes_score", required: true });
    const nameEnInp = el("input", { id: "adm-crit-label", type: "text", placeholder: "Bike lane safety score", required: true });
    const typeSel = el("select", { id: "adm-crit-type" }, [
      el("option", { value: "numeric", text: "numeric" }),
      el("option", { value: "boolean", text: "boolean" }),
    ]);

    body.appendChild(el("div", { class: "grid-2" }, [
      el("div", { class: "panel" }, [
        el("h2", { style: "font-size:19px; margin-bottom:12px;", text: t("adm_add_crit") }),
        el("form", {
          class: "form-grid",
          onSubmit: async (e) => {
            e.preventDefault();
            feedback.innerHTML = "";
            try {
              await api.request("/api/criteria", {
                method: "POST",
                body: JSON.stringify({
                  group_code: grpSel.value,
                  code: codeInp.value.trim(),
                  name_en: nameEnInp.value.trim(),
                  name_fr: nameEnInp.value.trim(),
                  value_type: typeSel.value,
                }),
              });
              await loadMetadata();
              renderRoute();
            } catch (err) {
              feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
            }
          },
        }, [
          el("div", { class: "form-row-2" }, [
            el("div", { class: "field" }, [el("label", { for: "adm-crit-group", text: "Group" }), grpSel]),
            el("div", { class: "field" }, [el("label", { for: "adm-crit-type", text: "Type" }), typeSel]),
          ]),
          el("div", { class: "field" }, [el("label", { for: "adm-crit-code", text: "Code" }), codeInp]),
          el("div", { class: "field" }, [el("label", { for: "adm-crit-label", text: "Label" }), nameEnInp]),
          el("button", { type: "submit", class: "btn btn-green", text: t("adm_add_crit") }),
          feedback,
        ]),
      ]),
      el("div", { class: "panel" }, [
        el("h2", { style: "font-size:19px; margin-bottom:12px;", text: "Active Criteria" }),
        ...state.groups.map((g) => el("details", { style: "margin-bottom:8px;" }, [
          el("summary", { style: "cursor:pointer; font-weight:600;", text: `${g.code}. ${g.name} (${g.criteria.length})` }),
          el("ul", { class: "key-value-list" }, g.criteria.map((c) => el("li", {}, [
            el("span", { text: c.name }),
            el("strong", { text: `${c.code} · ${c.value_type}` }),
          ]))),
        ])),
      ]),
    ]));
  }

  function renderAdminUsers(body) {
    const feedback = el("div", { "aria-live": "polite" });
    const listSlot = el("div", { style: "margin-top:16px;" });
    const qInp = el("input", { id: "adm-user-search", type: "text", placeholder: "Search email or name...", "aria-label": "Search email or name" });
    let usersSeq = 0;

    async function loadUsers() {
      const mySeq = ++usersSeq;
      listSlot.innerHTML = "";
      try {
        const res = await api.request(`/api/admin/users?limit=50&q=${encodeURIComponent(qInp.value.trim())}`);
        if (mySeq !== usersSeq) return;
        const users = res.users || [];
        listSlot.appendChild(el("div", { class: "results-table-wrap" }, el("table", { class: "results-table" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { text: "ID" }),
            el("th", { text: "Email" }),
            el("th", { text: "Name" }),
            el("th", { text: "Role" }),
            el("th", { text: "" }),
          ])),
          el("tbody", {}, users.map((u) => {
            const nextRole = u.role === "admin" ? "student" : "admin";
            const isSelf = state.user && u.id === state.user.id;
            return el("tr", {}, [
              el("td", { class: "tabular", text: String(u.id) }),
              el("td", { text: u.email }),
              el("td", { text: u.full_name || "—" }),
              el("td", {}, el("strong", { text: u.role })),
              el("td", {}, isSelf ? el("span", { class: "brand-sub", text: "Current" }) : u.role === "school" ? el("span", { class: "brand-sub", text: t("adm_school_managed") }) : el("button", {
                type: "button",
                class: "btn btn-secondary btn-sm",
                text: nextRole === "admin" ? t("adm_make_admin") : t("adm_make_student"),
                onClick: async () => {
                  feedback.innerHTML = "";
                  try {
                    await api.request(`/api/admin/users/${u.id}`, {
                      method: "PATCH",
                      body: JSON.stringify({ role: nextRole }),
                    });
                    await loadUsers();
                  } catch (err) {
                    feedback.appendChild(el("div", { class: "alert alert-error", text: err.message }));
                  }
                },
              })),
            ]);
          })),
        ])));
      } catch (err) {
        if (mySeq !== usersSeq) return;
        listSlot.appendChild(el("div", { class: "alert alert-error", text: err.message }));
      }
    }

    body.appendChild(el("div", { class: "panel" }, [
      feedback,
      el("form", {
        class: "form-row-2",
        onSubmit: (e) => { e.preventDefault(); loadUsers().catch(logAsyncError); },
      }, [
        qInp,
        el("button", { type: "submit", class: "btn btn-secondary", text: "Search" }),
      ]),
      listSlot,
    ]));
    loadUsers().catch(logAsyncError);
  }

  function renderAdmin(root) {
    if (!state.user || state.user.role !== "admin") {
      root.appendChild(el("section", { class: "page-section container" }, [
        el("div", { class: "panel", style: "max-width:560px; margin:0 auto;" }, [
          el("div", { class: "kicker", text: t("adm_kicker") }),
          el("h1", { style: "font-size:26px; margin-top:6px;", text: t("adm_title") }),
          el("div", { class: "alert alert-error", style: "margin-top:16px;", text: t("adm_denied") }),
          el("div", { style: "margin-top:16px;" }, [
            el("button", {
              type: "button",
              class: "btn btn-primary",
              text: state.user ? t("nav_home") : t("nav_login"),
              onClick: () => navigate(state.user ? "/" : "/login"),
            }),
          ]),
        ]),
      ]));
      return;
    }

    const tabs = [
      { id: "overview", label: t("adm_tab_overview") },
      { id: "universities", label: t("adm_tab_universities") },
      { id: "criteria", label: t("adm_tab_criteria") },
      { id: "users", label: t("adm_tab_users") },
      { id: "schools", label: t("adm_tab_schools") },
    ];
    const body = el("div");
    const tabBar = el("div", { class: "segmented-tabs" }, tabs.map((tab) => el("button", {
      type: "button",
      class: `segmented-btn ${state.adminTab === tab.id ? "active" : ""}`,
      text: tab.label,
      onClick: () => { state.adminTab = tab.id; renderRoute(); },
    })));

    root.appendChild(el("section", { class: "page-section container" }, [
      el("div", { class: "admin-head" }, [
        el("div", {}, [
          el("div", { class: "kicker", text: t("adm_kicker") }),
          el("h1", { style: "font-size:30px; margin-top:6px;", text: t("adm_title") }),
        ]),
        // Debug tool: replays every onboarding question for the signed-in admin
        el("button", {
          type: "button",
          class: "btn btn-secondary btn-sm",
          text: "Onboarding-Debug",
          onClick: () => {
            resetOnboarding({ revisitAll: true });
            navigate("/onboarding");
          },
        }),
      ]),
      tabBar,
      body,
    ]));

    if (state.adminTab === "universities") renderAdminUniversities(body);
    else if (state.adminTab === "criteria") renderAdminCriteria(body);
    else if (state.adminTab === "users") renderAdminUsers(body);
    else if (state.adminTab === "schools" && window.UniSupSchool) window.UniSupSchool.renderAdminSchools(body);
    else renderAdminOverview(body).catch(logAsyncError);
  }

  /* ---------------- EXPLORE PAGE (/explore) ---------------- */
  /* ---------------- LOOKUP (/lookup): a few filters, a list and a map ---------------- */
  // For students who already know what they want ("Lille, computer science, France").
  // Uses the same engine as the guided search, with the field acting as a filter, and widens
  // step by step when nothing matches so the page never comes back empty.
  const LOOKUP_FIELDS = [
    ["cs_ai", "Computer Science, Data & AI", "Informatique, Data & IA"],
    ["engineering", "Engineering & Industry", "Ingénierie & Industrie"],
    ["business", "Business, Finance & Management", "Commerce, Finance & Gestion"],
    ["health", "Medicine, Health & Biology", "Médecine, Santé & Biologie"],
    ["law", "Law & Political Science", "Droit & Sciences Politiques"],
    ["arts", "Arts, Design & Architecture", "Arts, Design & Architecture"],
    ["humanities", "Humanities, Languages & Education", "Lettres, Langues & Sciences Humaines"],
    ["sciences", "Math, Physics, Chemistry & Sports", "Maths, Physique, Chimie & STAPS"],
  ];
  const LOOKUP_MIN_FIELD_FIT = 50;
  const LOOKUP_PARAMS = ["city", "field", "country", "radius", "budget", "sector"];
  const EXPLORE_MODE_KEY = "unisup_explore_mode";

  // Explore has two modes on one page: Normal (a few filters, list + map) and Advanced (the full
  // explorer). The URL decides first (?mode=, or lookup filters in it), then the last choice.
  // The Explore URL for a query string; inside /dev/demo it stays on the demo route
  function explorePath(qs) {
    if (state.demo) return `/dev/demo?step=explore${qs ? `&${qs}` : ""}`;
    return `/explore${qs ? `?${qs}` : ""}`;
  }

  function exploreMode() {
    const params = new URLSearchParams(window.location.search);
    const m = params.get("mode");
    if (m === "normal" || m === "advanced") return m;
    if (LOOKUP_PARAMS.some((k) => params.has(k))) return "normal";
    try {
      const saved = localStorage.getItem(EXPLORE_MODE_KEY);
      if (saved === "normal" || saved === "advanced") return saved;
    } catch (_) { /* storage blocked */ }
    return "normal";
  }

  function renderExplore(root) {
    const fr = api.getLang() === "fr";
    const mode = exploreMode();
    const setMode = (next) => {
      if (next === mode) return;
      try { localStorage.setItem(EXPLORE_MODE_KEY, next); } catch (_) { /* storage blocked */ }
      window.history.replaceState({}, "", explorePath(next === "advanced" ? "mode=advanced" : ""));
      renderRoute();
    };
    const modeBtn = (value, label) => el("button", {
      type: "button",
      class: `explore-mode-btn${mode === value ? " active" : ""}`,
      "aria-pressed": String(mode === value),
      text: label,
      onClick: () => setMode(value),
    });
    const lead = mode === "normal"
      ? (fr ? "Cherchez par ville, domaine et pays." : "Search by city, field and country.")
      : (fr ? "On part de vos réponses ; changez ce que vous voulez." : "Start from your answers and adjust anything.");
    const header = el("header", { class: "explore-head" }, [
      el("div", {}, [
        el("h1", { text: t("exp_title") }),
        el("p", { class: "explore-lead", text: lead }),
      ]),
      el("div", { class: "explore-mode", role: "group", "aria-label": fr ? "Mode de recherche" : "Search mode" }, [
        modeBtn("normal", fr ? "Simple" : "Simple"),
        modeBtn("advanced", fr ? "Détaillée" : "Detailed"),
      ]),
    ]);
    if (mode === "normal") renderLookup(root, header);
    else renderExploreAdvanced(root, header);
  }

  // Run a search; if it finds nothing, apply each widening step in turn until something comes back.
  async function searchNeverEmpty(base, steps) {
    const run = (body) => api.request("/api/search", { method: "POST", body: JSON.stringify(body) });
    let body = base;
    let res = await run(body);
    const widened = [];
    for (const step of steps) {
      if ((res.results || []).length > 0) break;
      if (step.when && !step.when(body)) continue;
      body = step.apply(body);
      widened.push(step.note);
      res = await run(body);
    }
    return { res, body, widened };
  }

  function renderLookup(root, header) {
    const fr = api.getLang() === "fr";
    const tr = (en, frText) => (fr ? frText : en);
    const params = new URLSearchParams(window.location.search);

    const cityInp = el("input", {
      id: "lk-city",
      type: "text",
      list: "lk-city-list",
      autocomplete: "off",
      autocorrect: "off",
      spellcheck: "false",
      placeholder: tr("Lille, Lyon, Berlin…", "Lille, Lyon, Berlin…"),
      value: params.get("city") || "",
    });
    const cityList = el("datalist", { id: "lk-city-list" });
    const fieldSel = el("select", { id: "lk-field" }, [
      el("option", { value: "", text: tr("Any field", "Tous les domaines") }),
      ...LOOKUP_FIELDS.map(([v, en, f]) => el("option", { value: v, text: fr ? f : en })),
    ]);
    fieldSel.value = params.get("field") || "";
    const countrySel = countrySelect("lk-country", (params.get("country") || "").toUpperCase(), tr("Any country", "Tous les pays"));
    const radiusSel = el("select", { id: "lk-radius" }, [
      ["10", tr("In the city", "Dans la ville")],
      ["25", "25 km"],
      ["50", "50 km"],
      ["100", "100 km"],
    ].map(([v, text]) => el("option", { value: v, text })));
    radiusSel.value = params.get("radius") || "10";
    const budgetSel = el("select", { id: "lk-budget" }, [
      ["", tr("Any tuition", "Tous frais")],
      ["500", tr("Under €500 / year", "Moins de 500 € / an")],
      ["3000", tr("Under €3,000 / year", "Moins de 3 000 € / an")],
      ["10000", tr("Under €10,000 / year", "Moins de 10 000 € / an")],
    ].map(([v, text]) => el("option", { value: v, text })));
    budgetSel.value = params.get("budget") || "";
    const sectorSel = el("select", { id: "lk-sector" }, [
      ["", tr("Public or private", "Public ou privé")],
      ["public", tr("Public only", "Public uniquement")],
      ["private", tr("Private only", "Privé uniquement")],
    ].map(([v, text]) => el("option", { value: v, text })));
    sectorSel.value = params.get("sector") || "";

    // Town suggestions for the city box, limited to the chosen country when there is one
    const suggestCity = createPlaceSuggester(() => countrySel.value, () => {});
    cityInp.addEventListener("input", () => {
      suggestCity(cityInp.value, (found) => {
        cityList.innerHTML = "";
        found.slice(0, 8).forEach((p) => cityList.appendChild(el("option", { value: p.name, text: p.country || p.country_code })));
      });
    });

    const field = (id, label, control) => el("div", { class: "field lookup-field" }, [el("label", { for: id, text: label }), control]);
    const submitBtn = el("button", { type: "submit", class: "btn btn-primary lookup-submit", text: tr("Search", "Rechercher") });
    const form = el("form", {
      class: "lookup-bar",
      role: "search",
      onSubmit: (e) => {
        e.preventDefault();
        run().catch(logAsyncError);
      },
    }, [
      field("lk-city", tr("City", "Ville"), el("div", {}, [cityInp, cityList])),
      field("lk-field", tr("Field of study", "Domaine"), fieldSel),
      field("lk-country", tr("Country", "Pays"), countrySel),
      el("details", { class: "lookup-more" }, [
        el("summary", { text: tr("More filters", "Plus de filtres") }),
        el("div", { class: "lookup-more-grid" }, [
          field("lk-radius", tr("How far from the city", "Distance max. de la ville"), radiusSel),
          field("lk-budget", tr("Tuition per year", "Frais par an"), budgetSel),
          field("lk-sector", tr("Public or private", "Public ou privé"), sectorSel),
        ]),
      ]),
      submitBtn,
    ]);
    if (params.get("radius") || params.get("budget") || params.get("sector")) form.querySelector(".lookup-more").open = true;

    const resultsSlot = el("div", { class: "lookup-results", "aria-live": "polite" });
    let map = null;
    let seq = 0;

    function currentFilters() {
      return {
        city: cityInp.value.trim(),
        field: fieldSel.value,
        country: countrySel.value,
        radius: Number(radiusSel.value) || 10,
        budget: budgetSel.value ? Number(budgetSel.value) : null,
        sector: sectorSel.value,
      };
    }

    function buildBody(f) {
      return {
        limit: 1000,
        query: "",
        country_codes: f.country ? [f.country] : [],
        target_cities: f.city ? [f.city] : [],
        // The lookup is about the city typed here, not the student's home town
        home_city: "",
        home_country: f.country || "",
        max_distance_km: f.city ? f.radius : null,
        distance_importance: f.city ? 2 : 0,
        fields: f.field ? [f.field] : [],
        fields_importance: f.field ? 3 : 0,
        min_field_fit: f.field ? LOOKUP_MIN_FIELD_FIT : null,
        max_budget_eur: f.budget,
        is_public: f.sector === "public" ? true : f.sector === "private" ? false : null,
        preferences: [],
      };
    }

    function wideningSteps(f) {
      const steps = [];
      if (f.city && f.radius < 50) {
        steps.push({ apply: (b) => ({ ...b, max_distance_km: 50 }), note: tr("widened to 50 km around the city", "élargi à 50 km autour de la ville") });
      }
      if (f.field) {
        steps.push({ apply: (b) => ({ ...b, min_field_fit: null }), note: tr("including schools with little sign of this field", "y compris des écoles peu marquées dans ce domaine") });
      }
      if (f.budget !== null || f.sector) {
        steps.push({ apply: (b) => ({ ...b, max_budget_eur: null, is_public: null }), note: tr("without the tuition and sector filters", "sans les filtres de frais et de statut") });
      }
      if (f.city) {
        steps.push({
          apply: (b) => ({ ...b, target_cities: [], max_distance_km: null, distance_importance: 0 }),
          note: f.country ? tr("across the whole country", "dans tout le pays") : tr("without the city", "sans la ville"),
        });
      }
      if (f.country) {
        steps.push({ apply: (b) => ({ ...b, country_codes: [], home_country: "" }), note: tr("across all of Europe", "dans toute l'Europe") });
      }
      return steps;
    }

    function syncUrl(f) {
      const q = new URLSearchParams();
      if (f.city) q.set("city", f.city);
      if (f.field) q.set("field", f.field);
      if (f.country) q.set("country", f.country);
      if (f.city && f.radius !== 10) q.set("radius", String(f.radius));
      if (f.budget !== null) q.set("budget", String(f.budget));
      if (f.sector) q.set("sector", f.sector);
      const qs = q.toString();
      window.history.replaceState({}, "", explorePath(qs));
    }

    function describe(f) {
      const fieldLabel = LOOKUP_FIELDS.find(([v]) => v === f.field);
      return [
        f.city,
        fieldLabel ? (fr ? fieldLabel[2] : fieldLabel[1]) : "",
        f.country ? countryNames(f.country) : "",
      ].filter(Boolean).join(" · ");
    }

    async function run() {
      const mySeq = ++seq;
      const f = currentFilters();
      syncUrl(f);
      submitBtn.disabled = true;
      resultsSlot.innerHTML = "";
      const loader = loadingView(f);
      resultsSlot.appendChild(loader.node);
      try {
        // The search itself is fast; the short staged wait lets the steps read as a sequence.
        const [out] = await Promise.all([
          searchNeverEmpty(buildBody(f), wideningSteps(f)),
          new Promise((resolve) => setTimeout(resolve, LOADING_MIN_MS)),
        ]);
        if (mySeq !== seq) return;
        await loader.finish();
        if (mySeq !== seq) return;
        renderResults(f, out);
      } catch (err) {
        if (mySeq !== seq) return;
        resultsSlot.innerHTML = "";
        resultsSlot.appendChild(el("div", { class: "alert alert-error", text: err.message }));
      } finally {
        loader.stop();
        if (mySeq === seq) submitBtn.disabled = false;
      }
    }

    // One status line that steps through the search, over a thin progress line
    const LOADING_MIN_MS = 2400;
    function loadingView(f) {
      const steps = [
        tr("Searching…", "Recherche…"),
        f.city
          ? tr(`Matching schools around ${f.city}…`, `Sélection des écoles autour de ${f.city}…`)
          : tr("Matching schools to your filters…", "Sélection des écoles selon vos filtres…"),
        tr("Processing results…", "Traitement des résultats…"),
      ];
      const label = el("p", { class: "lookup-loading-step", role: "status", text: steps[0] });
      const bar = el("div", { class: "lookup-loading-bar" });
      const node = el("div", { class: "lookup-loading" }, [
        label,
        el("div", { class: "lookup-loading-track", "aria-hidden": "true" }, bar),
      ]);
      const stepMs = LOADING_MIN_MS / steps.length;
      const timers = [];
      requestAnimationFrame(() => { bar.style.transform = "scaleX(0.3)"; });
      steps.slice(1).forEach((text, i) => {
        timers.push(setTimeout(() => {
          label.textContent = text;
          bar.style.transform = `scaleX(${0.3 + 0.3 * (i + 1)})`;
        }, stepMs * (i + 1)));
      });
      return {
        node,
        stop: () => timers.forEach(clearTimeout),
        finish: () => new Promise((resolve) => {
          timers.forEach(clearTimeout);
          label.textContent = steps[steps.length - 1];
          bar.style.transform = "scaleX(1)";
          setTimeout(resolve, 260);
        }),
      };
    }

    function renderResults(f, { res, widened, body }) {
      const all = res.results || [];
      let sortMode = f.city ? "near" : "match";
      const PAGE = 20;
      let shown = PAGE;
      resultsSlot.innerHTML = "";
      if (map) { map.remove(); map = null; }

      const sortSel = el("select", { class: "lookup-sort", "aria-label": tr("Sort", "Trier") }, [
        ["match", tr("Best match", "Meilleure correspondance")],
        f.city ? ["near", tr("Nearest", "Plus proche")] : null,
        ["tuition", tr("Lowest tuition", "Frais les plus bas")],
        ["name", tr("Name", "Nom")],
      ].filter(Boolean).map(([v, text]) => el("option", { value: v, text })));
      sortSel.value = sortMode;

      const wishlistLink = el("a", {
        href: "/wishlist",
        class: "btn btn-secondary btn-sm lookup-wishlist-link",
        onClick: (e) => {
          e.preventDefault();
          navigate("/wishlist");
        },
      }, [
        svgBookmark(),
        el("span", { text: t("nav_wishlist") }),
        el("span", {
          class: "tabular",
          "data-wishlist-count": "1",
          hidden: state.wishlistIds.size <= 0,
          text: state.wishlistIds.size > 0 ? `(${state.wishlistIds.size})` : "",
        }),
      ]);

      const what = describe(f);
      const head = el("div", { class: "lookup-head" }, [
        el("p", { class: "lookup-count" }, [
          // Say so if the server stopped before the end, instead of passing the cut-off as the total.
          res.total_matched > all.length ? `${tr("First", "Les")} ` : null,
          el("strong", { class: "tabular", text: String(all.length) }),
          ` ${all.length === 1 ? tr("school", "établissement") : tr("schools", "établissements")}`,
          res.total_matched > all.length ? ` ${tr("of", "sur")} ${res.total_matched}` : null,
          what ? el("span", { class: "lookup-what", text: ` · ${what}` }) : null,
        ].filter(Boolean)),
        el("div", { class: "lookup-head-actions" }, [wishlistLink, sortSel]),
      ]);
      resultsSlot.appendChild(head);
      const notes = (res.meta && res.meta.notes) || [];
      if (f.city && notes.some((n) => n.code === "target_unresolved")) {
        resultsSlot.appendChild(el("p", {
          class: "lookup-widened",
          text: tr(
            `“${f.city}” isn't in our town list, so the distance could not be measured: showing ${f.country ? countryNames(f.country) : "all countries"} instead. Try a nearby larger town.`,
            `« ${f.city} » ne figure pas dans notre liste de villes, la distance n'a pas pu être mesurée : résultats pour ${f.country ? countryNames(f.country) : "tous les pays"}. Essayez une ville plus grande à proximité.`
          ),
        }));
      }
      if (widened.length) {
        resultsSlot.appendChild(el("p", {
          class: "lookup-widened",
          text: `${tr("Nothing matched every filter, so the search was", "Aucun résultat avec tous les filtres : la recherche a été")} ${widened.join(", ")}.`,
        }));
      }

      if (all.length && window.UniSupSponsor) resultsSlot.appendChild(window.UniSupSponsor.slot("explore", body));

      const list = el("ol", { class: "lookup-list" });
      const mapEl = el("div", { class: "lookup-map", role: "region", "aria-label": tr("Map of the results", "Carte des résultats") });
      const moreBtn = el("button", { type: "button", class: "btn btn-secondary lookup-more-btn", text: tr("Show more", "Afficher plus") });
      resultsSlot.appendChild(el("div", { class: "lookup-split" }, [
        el("div", { class: "lookup-list-col" }, [list, moreBtn]),
        el("div", { class: "lookup-map-col" }, mapEl),
      ]));

      const markers = new Map();
      if (typeof L !== "undefined") {
        map = L.map(mapEl, { scrollWheelZoom: false }).setView([48.5, 10.0], 5);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap", maxZoom: 18 }).addTo(map);
        const bounds = [];
        all.forEach((u) => {
          if (!Number.isFinite(u.lat) || !Number.isFinite(u.lon)) return;
          const m = L.marker([u.lat, u.lon]).addTo(map);
          m.bindPopup(el("div", {}, [
            el("strong", { style: "display:block;", text: u.name }),
            el("span", { style: "display:block;font-size:12px;", text: `${u.city || ""} · ${fmtTuition(u)}` }),
          ]));
          m.on("click", () => {
            const row = list.querySelector(`[data-uid="${u.id}"]`);
            if (row) { row.scrollIntoView({ block: "nearest", behavior: "smooth" }); row.classList.add("is-active"); setTimeout(() => row.classList.remove("is-active"), 1200); }
          });
          markers.set(u.id, m);
          bounds.push([u.lat, u.lon]);
        });
        if (bounds.length) map.fitBounds(bounds, { padding: [30, 30], maxZoom: 13 });
        requestAnimationFrame(() => map && map.invalidateSize());
      }

      function sorted() {
        const rows = all.slice();
        const dist = (u) => u.target_distance_km ?? u.distance_km ?? Infinity;
        const fee = (u) => u.tuition_annual_eur ?? Infinity;
        if (sortMode === "near") rows.sort((a, b) => dist(a) - dist(b) || b.rank_score - a.rank_score);
        else if (sortMode === "tuition") rows.sort((a, b) => fee(a) - fee(b));
        else if (sortMode === "name") rows.sort((a, b) => a.name.localeCompare(b.name, api.getLang()));
        return rows;
      }

      function row(u) {
        const d = u.target_distance_km ?? null;
        const meta = [
          [u.city, countryNames(u.country_code)].filter(Boolean).join(", "),
          d !== null && f.city ? `${d} km` : "",
        ].filter(Boolean).join(" · ");
        const focusMarker = () => {
          const m = markers.get(u.id);
          if (m && map) { map.setView(m.getLatLng(), Math.max(map.getZoom(), 12)); m.openPopup(); }
        };
        return el("li", { "data-uid": String(u.id), class: "lookup-row" }, [
          el("button", {
            type: "button",
            class: "lookup-item",
            onClick: () => openUniversityModal(u.id),
            onMouseenter: focusMarker,
            onFocus: focusMarker,
          }, [
            el("span", { class: "lookup-item-main" }, [
              el("strong", { class: "lookup-item-name", text: u.name }),
              meta ? el("span", { class: "lookup-item-meta", text: meta }) : null,
              u.category_name ? el("span", { class: "lookup-item-kind", text: u.category_name }) : null,
            ].filter(Boolean)),
            el("span", { class: "lookup-item-side" }, [
              el("span", { class: "lookup-item-fee tabular", text: fmtTuition(u) }),
              el("span", { class: "lookup-item-unit", text: tr("per year", "par an") }),
            ]),
          ]),
          el("div", { class: "lookup-row-action" }, wishlistButton(u, { compact: true })),
        ]);
      }

      function paint() {
        list.innerHTML = "";
        sorted().slice(0, shown).forEach((u) => list.appendChild(row(u)));
        moreBtn.hidden = shown >= all.length;
      }
      sortSel.addEventListener("change", () => { sortMode = sortSel.value; paint(); });
      moreBtn.addEventListener("click", () => { shown += PAGE; paint(); });
      paint();
    }

    root.appendChild(el("section", { class: "page-section container lookup-page" }, [
      header,
      form,
      resultsSlot,
    ]));

    if (LOOKUP_PARAMS.some((k) => params.has(k))) run().catch(logAsyncError);
    else {
      resultsSlot.appendChild(el("p", {
        class: "lookup-start",
        text: tr("Type a city or pick a field, then press Search.", "Tapez une ville ou choisissez un domaine, puis lancez la recherche."),
      }));
      cityInp.focus();
    }
  }

  function renderExploreAdvanced(root, header) {
    if (!state.onboarding.hydrated) {
      resetOnboarding();
    }
    const fr = api.getLang() === "fr";
    const resultsSlot = el("div", { "aria-live": "polite" });

    const cloneAnswers = (src) => {
      const base = {
        home_country: state.user?.home_country || "",
        home_city: state.user?.home_city || "",
        home_lat: null,
        home_lon: null,
        distance_pref: "",
        countries: [],
        target_cities: [],
        grade_range: "",
        study_duration: "",
        fields: [],
        diplomas: [],
        category_codes: [],
        tuition_range: "",
        sector: "",
        housing_prefs: [],
        total_budget: "",
        aid_options: [],
        teaching_style: "",
        academic_extras: [],
        intl_mobility: [],
        career_support: [],
        salary_range: "",
        entry_style: [],
        class_env: [],
        loc_vibe: [],
        transport_modes: [],
      };
      if (!src) return base;
      Object.keys(base).forEach((k) => {
        if (Array.isArray(base[k])) {
          base[k] = Array.isArray(src[k]) ? src[k].slice() : [];
        } else if (src[k] !== undefined && src[k] !== null) {
          base[k] = src[k];
        }
      });
      return base;
    };

    let expAnswers = cloneAnswers(state.onboarding.answers);
    const overriddenKeys = new Set();
    let sortMode = "match";
    let showUnisupMap = false;
    let psPage = 1;
    let euPage = 1;
    let searchTimer = null;
    let activeSearchSeq = 0;

    const qInp = el("input", {
      id: "exp-q",
      type: "text",
      placeholder: fr ? "ex. Lyon, informatique, Epitech" : "e.g. Lyon, computer science, Epitech",
      autocomplete: "off",
      autocapitalize: "none",
      spellcheck: "false",
    });
    const countryInp = countrySelect(
      "exp-country",
      (expAnswers.countries && expAnswers.countries[0]) || "",
      t("sug_all_countries")
    );
    const gradeInp = el("input", {
      id: "exp-grade",
      type: "number",
      step: "0.1",
      min: "0",
      max: "20",
      value: state.user?.grade_avg ?? "",
      placeholder: "14.5",
    });
    const budgetInp = el("input", {
      id: "exp-budget",
      type: "number",
      min: "0",
      value: state.user?.budget_max_eur ?? "",
      placeholder: "5000",
    });

    const diplomaOptions = [
      { value: "Licence", label: fr ? "Licence (Université)" : "Licence / Bachelor (University)" },
      { value: "Licence_Las", label: fr ? "Licence LAS (Accès Santé)" : "LAS (Health Track)" },
      { value: "PASS", label: fr ? "PASS (Médecine / Santé)" : "PASS (Medicine / Health)" },
      { value: "Bachelor", label: "Bachelor" },
      { value: "BUT", label: fr ? "BUT (IUT · Bac+3)" : "BUT (Technical · 3 yr)" },
      { value: "BTS", label: fr ? "BTS (Cycle court · Bac+2)" : "BTS (Vocational · 2 yr)" },
      { value: "CPGE", label: fr ? "CPGE (Classes Préparatoires)" : "CPGE (Prep Classes)" },
      { value: "Ecole d'Ingénieur", label: fr ? "École d'Ingénieur" : "Engineering School" },
      { value: "Ecole de Commerce", label: fr ? "École de Commerce" : "Business School" },
      { value: "Master", label: "Master" },
      { value: "Art", label: fr ? "École d'Art / Architecture" : "Art & Architecture" },
      { value: "IFSI", label: fr ? "IFSI (Soins infirmiers)" : "IFSI (Nursing)" },
    ];

    const savedMap = {};
    (state.preferences?.preferences || []).forEach((p) => {
      savedMap[p.criterion_id] = p;
    });

    // Fine-tune: every criterion as "what you want" + "how much it matters", no raw weights.
    // Low / Normal / High map to weights 1 / 3 / 6; a saved weight snaps to the nearest step.
    const IMPORTANCE = [
      [1, fr ? "Un peu" : "Low"],
      [3, fr ? "Normal" : "Normal"],
      [6, fr ? "Beaucoup" : "High"],
    ];
    const nearestWeight = (w) => IMPORTANCE.reduce((best, [v]) => (Math.abs(v - w) < Math.abs(best - w) ? v : best), 3);

    // A row of buttons acting as one choice; writes the value into a hidden input.
    function segmentedChoice(options, value, onPick, labelText) {
      const hidden = el("input", { type: "hidden", value });
      const group = el("div", { class: "exp-seg", role: "radiogroup", "aria-label": labelText });
      const paint = () => {
        group.querySelectorAll("button").forEach((b) => {
          const on = b.dataset.value === hidden.value;
          b.classList.toggle("active", on);
          b.setAttribute("aria-checked", String(on));
        });
      };
      options.forEach(([v, label]) => {
        group.appendChild(el("button", {
          type: "button",
          role: "radio",
          "data-value": String(v),
          text: label,
          onClick: () => { hidden.value = String(v); paint(); onPick(String(v)); },
        }));
      });
      paint();
      return { node: el("div", {}, [group, hidden]), input: hidden };
    }

    const critContainer = el("div", { class: "exp-finetune" });
    state.groups.forEach((g) => {
      const details = el("details", { class: "exp-finetune-group" }, [
        el("summary", { text: g.name }),
      ]);
      g.criteria.forEach((c) => {
        const saved = savedMap[c.id];
        const row = el("div", { class: "criterion-item", "data-criterion-id": c.id, "data-value-type": c.value_type });
        row.dataset.weight = String(saved ? nearestWeight(Number(saved.weight)) : 3);
        const importance = segmentedChoice(IMPORTANCE, row.dataset.weight, (v) => {
          row.dataset.weight = v;
          scheduleSearch(150);
        }, fr ? `Importance : ${c.name}` : `Importance: ${c.name}`);
        const importanceRow = el("div", { class: "criterion-importance" }, [
          el("span", { class: "criterion-importance-label", text: fr ? "Importance" : "How much it matters" }),
          importance.node,
        ]);
        const syncImportance = (target) => { importanceRow.hidden = !target; };

        let control;
        let targetInput;
        if (c.value_type === "boolean") {
          const start = saved && saved.target_bool !== null && saved.target_bool !== undefined ? (saved.target_bool ? "true" : "false") : "";
          const choice = segmentedChoice([
            ["", fr ? "Peu importe" : "Any"],
            ["true", fr ? "Oui" : "Yes"],
            ["false", fr ? "Non" : "No"],
          ], start, (v) => { syncImportance(v); scheduleSearch(0); }, c.name);
          control = choice.node;
          targetInput = choice.input;
        } else if (c.value_type === "enum") {
          targetInput = el("select", { "aria-label": c.name }, [
            el("option", { value: "", text: fr ? "Peu importe" : "Any" }),
            ...(c.enum_options || []).map((o) => el("option", { value: o, text: o })),
          ]);
          if (saved && saved.target_text) targetInput.value = saved.target_text;
          targetInput.addEventListener("change", () => { syncImportance(targetInput.value); scheduleSearch(0); });
          control = targetInput;
        } else {
          targetInput = el("input", {
            type: "number",
            step: "any",
            inputmode: "decimal",
            "aria-label": c.unit ? `${c.name} (${c.unit})` : c.name,
            placeholder: fr ? "Peu importe" : "Any",
            value: saved && saved.target_num !== null && saved.target_num !== undefined ? saved.target_num : "",
          });
          targetInput.addEventListener("input", () => syncImportance(targetInput.value.trim()));
          targetInput.addEventListener("change", () => scheduleSearch(0));
          control = el("div", { class: "criterion-num" }, [
            targetInput,
            c.unit ? el("span", { class: "criterion-unit", text: c.unit }) : null,
          ].filter(Boolean));
        }
        targetInput.classList.add("crit-target");
        syncImportance(targetInput.value);

        row.appendChild(el("div", { class: "criterion-name", text: c.name }));
        row.appendChild(control);
        row.appendChild(importanceRow);
        details.appendChild(row);
      });
      critContainer.appendChild(details);
    });

    function collectPrefs() {
      const prefs = [];
      critContainer.querySelectorAll(".criterion-item").forEach((row) => {
        const target = row.querySelector(".crit-target").value.trim();
        const weight = Number(row.dataset.weight || 3);
        if (!target) return;
        const item = { criterion_id: Number(row.dataset.criterionId), weight };
        if (row.dataset.valueType === "boolean") item.target_bool = target === "true";
        else if (row.dataset.valueType === "enum") item.target_text = target;
        else item.target_num = Number(target);
        prefs.push(item);
      });
      return prefs;
    }

    function mergePrefs(basePrefs, extraPrefs) {
      const merged = new Map();
      (basePrefs || []).forEach((p) => merged.set(p.criterion_id, Object.assign({}, p)));
      (extraPrefs || []).forEach((p) => merged.set(p.criterion_id, Object.assign({}, p)));
      return Array.from(merged.values());
    }

    const filterGroupsHost = el("div", { class: "exp-filter-groups" });
    // Plain names for each preference group (the onboarding kickers repeat and read like headers).
    const GROUP_LABELS = {
      distance_pref: ["How far from home", "Distance de chez vous"],
      fields: ["Field of study", "Domaine d'études"],
      study_duration: ["How many years", "Durée des études"],
      diplomas: ["Type of degree", "Type de diplôme"],
      sector: ["Public or private", "Public ou privé"],
      category_codes: ["Type of school", "Type d'école"],
      housing_prefs: ["Housing", "Logement"],
      transport_modes: ["Getting around", "Transports"],
      total_budget: ["Living costs per year", "Coût de la vie par an"],
      aid_options: ["Grants and work-study", "Bourses et alternance"],
      teaching_style: ["Teaching style", "Pédagogie"],
      academic_extras: ["Language and courses", "Langues et cursus"],
      intl_mobility: ["Study abroad", "Partir à l'étranger"],
      career_support: ["Career help", "Aide à l'emploi"],
      salary_range: ["Starting salary", "Salaire de départ"],
      entry_style: ["How you get in", "Mode d'admission"],
      class_env: ["Class size", "Taille des classes"],
      loc_vibe: ["Campus and city", "Campus et ville"],
    };
    // The few groups most students care about; the rest sit under "More preferences".
    const MAIN_GROUPS = ["distance_pref", "fields", "study_duration", "diplomas", "sector"];
    // Grade and tuition already have their own boxes under "About you".
    const SKIP_GROUPS = new Set(["grade_range", "tuition_range"]);
    // The French programs list only understands these two.
    const PARCOURSUP_GROUPS = new Set(["diplomas", "sector"]);
    const openGroups = new Set();
    let moreOpen = false;

    function groupLabel(key) {
      const pair = GROUP_LABELS[key];
      return pair ? (fr ? pair[1] : pair[0]) : key;
    }

    function choiceSummary(q) {
      const cur = expAnswers[q.key];
      const picked = q.multi ? (Array.isArray(cur) ? cur : []) : (cur ? [cur] : []);
      if (picked.length === 0) return fr ? "Peu importe" : "Any";
      const first = (q.options.find((o) => o.value === picked[0]) || {}).label || picked[0];
      const short = String(first).replace(/\s*\(.*\)\s*$/, "");
      return picked.length > 1 ? `${short} +${picked.length - 1}` : short;
    }

    function renderFilterGroups() {
      filterGroupsHost.innerHTML = "";
      const obQuestions = getOnboardingQuestions({ includeAll: true, answersOverride: expAnswers });
      const optionQuestions = [];
      obQuestions.forEach((q) => {
        if (!Array.isArray(q.options) || q.options.length === 0) return;
        if (SKIP_GROUPS.has(q.key)) return;
        optionQuestions.push(q);
        if (q.key === "study_duration") {
          optionQuestions.push({ key: "diplomas", multi: true, options: diplomaOptions });
        }
      });

      const tab = state.exploreTab;
      const usable = optionQuestions.filter((q) => (tab === "parcoursup" ? PARCOURSUP_GROUPS.has(q.key) : true));
      const mainHost = el("div", { class: "exp-filter-list" });
      const moreHost = el("div", { class: "exp-filter-list" });
      filterGroupsHost.appendChild(mainHost);
      const moreQs = usable.filter((q) => !MAIN_GROUPS.includes(q.key));
      if (moreQs.length) {
        const changedInMore = moreQs.filter((q) => {
          const v = expAnswers[q.key];
          return Array.isArray(v) ? v.length > 0 : Boolean(v);
        }).length;
        const moreDetails = el("details", { class: "exp-more" }, [
          el("summary", { class: "exp-more-summary" }, [
            el("span", { text: fr ? "Plus de préférences" : "More preferences" }),
            changedInMore ? el("span", { class: "exp-more-count", text: fr ? `${changedInMore} choisies` : `${changedInMore} set` }) : null,
          ].filter(Boolean)),
          moreHost,
        ]);
        moreDetails.open = moreOpen;
        moreDetails.addEventListener("toggle", () => { moreOpen = moreDetails.open; });
        filterGroupsHost.appendChild(moreDetails);
      }

      usable.forEach((q) => {
        const isOverridden = overriddenKeys.has(q.key);
        const curVal = expAnswers[q.key];

        const details = el("details", { class: "exp-filter-group" }, [
          el("summary", { class: "exp-filter-summary" }, [
            el("span", { class: "exp-group-title", text: groupLabel(q.key) }),
            el("span", { class: `exp-group-value${isOverridden ? " is-changed" : ""}`, text: choiceSummary(q) }),
          ]),
        ]);
        details.open = openGroups.has(q.key);
        details.addEventListener("toggle", () => {
          if (details.open) openGroups.add(q.key);
          else openGroups.delete(q.key);
        });

        const list = el("div", { class: "exp-check-list" });
        q.options.forEach((opt) => {
          const checked = q.multi ? (Array.isArray(curVal) && curVal.includes(opt.value)) : curVal === opt.value;
          const inp = el("input", {
            type: "checkbox",
            class: "exp-check-input",
            checked,
            "data-exp-key": q.key,
            "data-exp-value": opt.value,
          });
          inp.addEventListener("change", () => {
            if (q.multi) {
              const arr = Array.isArray(expAnswers[q.key]) ? expAnswers[q.key].slice() : [];
              if (inp.checked && !arr.includes(opt.value)) arr.push(opt.value);
              else if (!inp.checked) {
                const idx = arr.indexOf(opt.value);
                if (idx >= 0) arr.splice(idx, 1);
              }
              expAnswers[q.key] = arr;
            } else {
              expAnswers[q.key] = inp.checked ? opt.value : "";
            }
            overriddenKeys.add(q.key);
            if (q.key === "tuition_range") {
              budgetInp.value = expAnswers.tuition_range && expAnswers.tuition_range !== "any" ? expAnswers.tuition_range : "";
            }
            psPage = 1;
            euPage = 1;
            renderFilterGroups();
            scheduleSearch(0);
          });

          list.appendChild(
            el("label", { class: `exp-check-row ${checked ? "is-checked" : ""}` }, [
              inp,
              el("span", { class: "exp-check-label", text: opt.label }),
            ])
          );
        });
        details.appendChild(list);
        (MAIN_GROUPS.includes(q.key) ? mainHost : moreHost).appendChild(details);
      });
    }

    function scheduleSearch(delay = 220) {
      clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        runSearch().catch(logAsyncError);
      }, delay);
    }

    function buildActiveChips() {
      const chips = [];
      const addChip = (label, onRemove) => {
        chips.push(
          el("button", {
            type: "button",
            class: "exp-chip",
            onClick: () => {
              onRemove();
              renderFilterGroups();
              scheduleSearch(0);
            },
            "aria-label": fr ? `Retirer le filtre : ${label}` : `Remove filter: ${label}`,
          }, [
            el("span", { text: label }),
            el("span", { class: "exp-chip-x", "aria-hidden": "true", text: "×" }),
          ])
        );
      };

      if (qInp.value.trim()) {
        addChip(`“${qInp.value.trim()}”`, () => { qInp.value = ""; });
      }
      if (countryInp.value) {
        addChip(countryNames(countryInp.value), () => {
          countryInp.value = "";
          expAnswers.countries = [];
          overriddenKeys.add("countries");
        });
      }
      if (expAnswers.distance_pref) {
        const distLabels = {
          "35": fr ? "À moins de 35 km" : "Within 35 km",
          "150": fr ? "À moins de 150 km" : "Within 150 km",
          national: fr ? "Dans mon pays" : "In my country",
          europe: fr ? "Partout en Europe" : "Anywhere in Europe",
        };
        addChip(distLabels[expAnswers.distance_pref] || expAnswers.distance_pref, () => {
          expAnswers.distance_pref = "";
          overriddenKeys.add("distance_pref");
        });
      }
      (expAnswers.diplomas || []).forEach((d) => {
        const opt = diplomaOptions.find((o) => o.value === d);
        addChip(opt ? opt.label : d, () => {
          expAnswers.diplomas = expAnswers.diplomas.filter((x) => x !== d);
          overriddenKeys.add("diplomas");
        });
      });
      if (expAnswers.tuition_range && expAnswers.tuition_range !== "any") {
        const n = Number(expAnswers.tuition_range).toLocaleString(api.getLang());
        addChip(fr ? `Moins de ${n} € / an` : `Under €${n} / year`, () => {
          expAnswers.tuition_range = "";
          budgetInp.value = "";
          overriddenKeys.add("tuition_range");
        });
      }
      if (expAnswers.sector && expAnswers.sector !== "any") {
        addChip(expAnswers.sector === "public" ? "Public" : (fr ? "Privé" : "Private"), () => {
          expAnswers.sector = "";
          overriddenKeys.add("sector");
        });
      }
      return chips;
    }

    // "48 universities", or "Showing 50 of 340 universities" when the list is cut.
    function countText(shown, total, oneEn, manyEn, oneFr, manyFr) {
      const noun = (n) => (fr ? (n === 1 ? oneFr : manyFr) : (n === 1 ? oneEn : manyEn));
      const fmt = (n) => Number(n).toLocaleString(api.getLang());
      if (total > shown) return fr ? `${fmt(shown)} sur ${fmt(total)} ${noun(total)}` : `Showing ${fmt(shown)} of ${fmt(total)} ${noun(total)}`;
      return `${fmt(shown)} ${noun(shown)}`;
    }

    function renderToolbar({ totalText, note = "", showUnisupControls = false }) {
      const chips = buildActiveChips();
      const sortSelect = showUnisupControls
        ? el("label", { class: "exp-sort" }, [
            el("span", { class: "exp-sort-label", text: fr ? "Trier" : "Sort" }),
            el("select", {
              id: "exp-sort",
              class: "exp-sort-select",
              onChange: (e) => {
                sortMode = e.target.value;
                runSearch().catch(logAsyncError);
              },
            }, [
              el("option", { value: "match", selected: sortMode === "match", text: fr ? "Meilleur choix" : "Best fit" }),
              el("option", { value: "distance", selected: sortMode === "distance", text: fr ? "Plus proche" : "Nearest" }),
              el("option", { value: "tuition", selected: sortMode === "tuition", text: fr ? "Moins cher" : "Cheapest" }),
              el("option", { value: "admission", selected: sortMode === "admission", text: fr ? "Meilleure chance d'admission" : "Best chance of admission" }),
            ]),
          ])
        : null;

      const mapBtn = showUnisupControls
        ? el("button", {
            type: "button",
            id: "exp-map-toggle",
            class: `btn btn-secondary btn-sm ${showUnisupMap ? "is-active" : ""}`,
            onClick: () => {
              showUnisupMap = !showUnisupMap;
              runSearch().catch(logAsyncError);
            },
            "aria-pressed": String(showUnisupMap),
          }, [icon("mapPin", 16), el("span", { text: showUnisupMap ? (fr ? "Masquer la carte" : "Hide map") : (fr ? "Voir la carte" : "Show map") })])
        : null;

      return el("div", { class: "exp-toolbar" }, [
        el("div", { class: "exp-toolbar-top" }, [
          el("p", { class: "exp-count tabular", text: totalText }),
          el("div", { class: "exp-toolbar-actions" }, [mapBtn, sortSelect].filter(Boolean)),
        ]),
        note ? el("p", { class: "exp-note", text: note }) : null,
        chips.length > 0 ? el("div", { class: "exp-chips" }, chips) : null,
      ].filter(Boolean));
    }

    let activeExploreMap = null;

    function clearResultsSlot() {
      if (activeExploreMap) {
        activeExploreMap.destroy();
        activeExploreMap = null;
      }
      resultsSlot.innerHTML = "";
    }

    function mountInteractiveMap(points, onSelectIdx) {
      const mapEl = el("div", { class: "explore-map", "aria-label": "Interactive map" });
      const wrap = el("div", { class: "explore-map-wrap" }, mapEl);
      resultsSlot.appendChild(wrap);
      const markers = [];
      let map = null;
      if (typeof L !== "undefined" && points.some((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon))) {
        map = L.map(mapEl).setView([48.5, 10.0], 5);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
          attribution: "&copy; OpenStreetMap",
          maxZoom: 18,
        }).addTo(map);
        const bounds = [];
        points.forEach((pt, idx) => {
          if (!Number.isFinite(pt.lat) || !Number.isFinite(pt.lon)) return;
          const marker = L.marker([pt.lat, pt.lon]).addTo(map);
          const popupNode = el("div", {}, [
            el("strong", { style: "display:block;", text: pt.title || "—" }),
            pt.subtitle ? el("span", { style: "display:block;font-size:12px;", text: pt.subtitle }) : null,
            pt.href ? el("a", { href: pt.href, target: "_blank", rel: "noopener noreferrer", text: pt.linkText || (fr ? "Voir le site" : "Visit site") }) : null,
          ].filter(Boolean));
          marker.bindPopup(popupNode);
          marker.on("click", () => onSelectIdx(idx, true));
          markers[idx] = marker;
          bounds.push([pt.lat, pt.lon]);
        });
        if (bounds.length > 0) {
          map.fitBounds(bounds, { padding: [30, 30], maxZoom: 11 });
        }
      }
      activeExploreMap = {
        focus(idx) {
          if (map && markers[idx]) {
            map.setView(markers[idx].getLatLng(), Math.max(map.getZoom(), 11));
            markers[idx].openPopup();
          }
        },
        destroy() {
          if (map) {
            map.remove();
            map = null;
          }
        },
      };
      return activeExploreMap;
    }

    function emptyState(hint, action = null) {
      return el("div", { class: "exp-empty" }, [
        el("p", { class: "exp-empty-title", text: fr ? "Aucun résultat avec ces filtres." : "No results with these filters." }),
        el("p", { class: "exp-empty-hint", text: hint }),
        action,
      ].filter(Boolean));
    }

    function renderPagination(page, totalCount, pageSize, onPageChange) {
      const totalPages = Math.max(1, Math.ceil((totalCount || 0) / pageSize));
      if (totalPages <= 1) return null;
      return el("div", { class: "exp-pagination" }, [
        el("button", {
          type: "button",
          class: "btn btn-secondary btn-sm",
          disabled: page <= 1,
          text: fr ? "← Précédent" : "← Previous",
          onClick: () => onPageChange(page - 1),
        }),
        el("span", { class: "brand-sub tabular", text: `${page} / ${totalPages}` }),
        el("button", {
          type: "button",
          class: "btn btn-secondary btn-sm",
          disabled: page >= totalPages,
          text: fr ? "Suivant →" : "Next →",
          onClick: () => onPageChange(page + 1),
        }),
      ]);
    }

    async function runSearch() {
      const mySeq = ++activeSearchSeq;
      clearResultsSlot();
      resultsSlot.appendChild(el("div", { class: "exp-loading", text: fr ? "Mise à jour des résultats..." : "Updating results..." }));

      if (state.exploreTab === "europe") {
        try {
          const limit = 50;
          const euParams = new URLSearchParams({
            limit: String(limit),
            page: String(euPage),
            q: qInp.value.trim(),
            country_code: countryInp.value.trim(),
          });
          const data = await api.request(`/api/eu/institutions?${euParams.toString()}`);
          if (mySeq !== activeSearchSeq) return;
          clearResultsSlot();
          const recs = data.results || [];
          const totalEu = data.total ?? data.total_count ?? recs.length;
          resultsSlot.appendChild(
            renderToolbar({
              totalText: countText(recs.length, totalEu, "university", "universities", "université", "universités"),
            })
          );
          if (recs.length === 0) {
            resultsSlot.appendChild(emptyState(fr ? "Essayez un autre nom ou retirez le pays." : "Try another name, or remove the country."));
            return;
          }

          const rowEls = [];
          const selectRow = (idx, scroll = false) => {
            rowEls.forEach((tr, i) => tr.classList.toggle("selected-row", i === idx));
            if (scroll && rowEls[idx]) rowEls[idx].scrollIntoView({ behavior: "smooth", block: "nearest" });
          };
          const mapCtrl = mountInteractiveMap(
            recs.map((r) => ({
              lat: r.lat,
              lon: r.lon,
              title: r.name,
              subtitle: [r.city, r.country_code ? countryNames(r.country_code) : ""].filter(Boolean).join(", "),
              href: safeHttpUrl(r.website),
            })),
            selectRow
          );

          const table = el("table", { class: "results-table" }, [
            el("thead", {}, el("tr", {}, [
              el("th", { scope: "col", text: fr ? "Université" : "University" }),
              el("th", { scope: "col", text: fr ? "Ville" : "City" }),
              el("th", { scope: "col", text: fr ? "Pays" : "Country" }),
              el("th", { scope: "col", text: fr ? "Site web" : "Website" }),
            ])),
            el("tbody", {}, recs.map((r, idx) => {
              const siteHref = safeHttpUrl(r.website);
              const tr = el("tr", {
                onClick: (e) => {
                  if (e.target.closest("a")) return;
                  selectRow(idx, false);
                  mapCtrl.focus(idx);
                },
              }, [
                el("td", {}, el("strong", { text: r.name || "—" })),
                el("td", { text: r.city || "—" }),
                el("td", { text: r.country_code ? countryNames(r.country_code) : "—" }),
                el("td", {}, siteHref ? el("a", { href: siteHref, target: "_blank", rel: "noopener noreferrer", class: "exp-link", text: fr ? "Voir le site" : "Visit site" }) : el("span", { text: "—" })),
              ]);
              rowEls.push(tr);
              return tr;
            })),
          ]);
          resultsSlot.appendChild(el("div", { class: "results-table-wrap" }, table));
          const pager = renderPagination(euPage, totalEu, limit, (nextPage) => {
            euPage = nextPage;
            runSearch().catch(logAsyncError);
          });
          if (pager) resultsSlot.appendChild(pager);
        } catch (err) {
          if (mySeq !== activeSearchSeq) return;
          clearResultsSlot();
          resultsSlot.appendChild(el("div", { class: "alert alert-error", text: err.message }));
        }
        return;
      }

      if (state.exploreTab === "parcoursup") {
        try {
          const limit = 50;
          const offset = (psPage - 1) * limit;
          const psParams = new URLSearchParams({
            limit: String(limit),
            offset: String(offset),
          });
          if (qInp.value.trim()) psParams.set("q", qInp.value.trim());
          if ((expAnswers.diplomas || []).length > 0) psParams.set("fili", expAnswers.diplomas.join(","));
          if (expAnswers.sector === "public") psParams.set("is_public", "true");
          else if (expAnswers.sector === "private") psParams.set("is_public", "false");

          const data = await api.request(`/api/gov/parcoursup?${psParams.toString()}`);
          if (mySeq !== activeSearchSeq) return;
          clearResultsSlot();
          const recs = data.results || [];
          const totalPs = data.total_count ?? recs.length;

          resultsSlot.appendChild(
            renderToolbar({
              totalText: countText(recs.length, totalPs, "program", "programs", "formation", "formations"),
            })
          );
          if (recs.length === 0) {
            resultsSlot.appendChild(emptyState(fr ? "Essayez un autre mot-clé ou retirez un type de diplôme." : "Try another keyword, or remove a degree type."));
            return;
          }

          const rowEls = [];
          const selectRow = (idx, scroll = false) => {
            rowEls.forEach((tr, i) => tr.classList.toggle("selected-row", i === idx));
            if (scroll && rowEls[idx]) rowEls[idx].scrollIntoView({ behavior: "smooth", block: "nearest" });
          };
          const mapCtrl = mountInteractiveMap(
            recs.map((r) => ({
              lat: r.g_olocalisation_des_formations?.lat,
              lon: r.g_olocalisation_des_formations?.lon,
              title: r.g_ea_lib_vx,
              subtitle: `${r.lib_for_voe_ins || r.fili || ""} (${r.ville_etab || ""})`,
              href: safeHttpUrl(r.lien_form_psup),
              linkText: fr ? "Voir sur Parcoursup" : "See on Parcoursup",
            })),
            selectRow
          );

          const table = el("table", { class: "results-table" }, [
            el("thead", {}, el("tr", {}, [
              el("th", { scope: "col", text: fr ? "École" : "School" }),
              el("th", { scope: "col", text: fr ? "Formation" : "Program" }),
              el("th", { scope: "col", text: fr ? "Ville" : "City" }),
              el("th", {
                scope: "col",
                class: "num",
                title: fr ? "Part des candidats qui ont reçu une proposition l'an dernier." : "Share of applicants who got an offer last year.",
                text: fr ? "Taux d'admission" : "Admission rate",
              }),
            ])),
            el("tbody", {}, recs.map((r, idx) => {
              const psHref = safeHttpUrl(r.lien_form_psup);
              const tr = el("tr", {
                onClick: (e) => {
                  if (e.target.closest("a")) return;
                  selectRow(idx, false);
                  mapCtrl.focus(idx);
                },
              }, [
                el("td", {}, [
                  el("strong", { text: r.g_ea_lib_vx || "—" }),
                  r.contrat_etab ? el("div", { class: "brand-sub", text: r.contrat_etab }) : null,
                ].filter(Boolean)),
                el("td", {}, [
                  el("span", { text: r.lib_for_voe_ins || r.fili || "—" }),
                  psHref ? el("a", { href: psHref, target: "_blank", rel: "noopener noreferrer", class: "exp-link exp-link-block", text: fr ? "Voir sur Parcoursup" : "See on Parcoursup" }) : null,
                ].filter(Boolean)),
                el("td", { text: r.ville_etab || r.dep_lib || "—" }),
                el("td", { class: "tabular num", text: r.taux_acces_ens !== null && r.taux_acces_ens !== undefined ? `${r.taux_acces_ens}%` : "—" }),
              ]);
              rowEls.push(tr);
              return tr;
            })),
          ]);
          resultsSlot.appendChild(el("div", { class: "results-table-wrap" }, table));
          const pager = renderPagination(psPage, totalPs, limit, (nextPage) => {
            psPage = nextPage;
            runSearch().catch(logAsyncError);
          });
          if (pager) resultsSlot.appendChild(pager);
        } catch (err) {
          if (mySeq !== activeSearchSeq) return;
          clearResultsSlot();
          resultsSlot.appendChild(el("div", { class: "alert alert-error", text: err.message }));
        }
        return;
      }

      try {
        const mapped = mapAnswersToQuery(expAnswers);
        const customPrefs = collectPrefs();
        const combinedPrefs = mergePrefs(mapped.preferences, customPrefs);
        const countryCodes = countryInp.value
          ? [countryInp.value]
          : (mapped.country_codes && mapped.country_codes.length > 0 ? mapped.country_codes : []);

        const payload = {
          is_public: mapped.is_public,
          category_ids: mapped.category_ids,
          country_codes: countryCodes,
          target_cities: mapped.target_cities,
          diplomas: mapped.diplomas,
          fields: mapped.fields,
          home_country: mapped.home_country || undefined,
          home_city: mapped.home_city || undefined,
          home_lat: mapped.home_lat ?? undefined,
          home_lon: mapped.home_lon ?? undefined,
          max_distance_km: mapped.max_distance_km,
          distance_importance: mapped.distance_importance,
          student_grade: gradeInp.value !== "" ? Number(gradeInp.value) : mapped.grade_avg,
          max_budget_eur: budgetInp.value !== "" ? Number(budgetInp.value) : mapped.budget_max_eur,
          query: qInp.value.trim(),
          preferences: combinedPrefs.length > 0 ? combinedPrefs : undefined,
          limit: 50,
        };

        let data = await api.request("/api/search", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        let isRelaxed = false;
        if ((data.results || []).length === 0 && overriddenKeys.size === 0 && !qInp.value.trim()) {
          const fallbackOut = await runOnboardingSearch(payload);
          data = { results: fallbackOut.results, total_matched: fallbackOut.total };
          isRelaxed = fallbackOut.relaxed;
        }
        if (mySeq !== activeSearchSeq) return;
        clearResultsSlot();

        const rows = (data.results || []).slice();
        if (sortMode === "distance") {
          rows.sort((a, b) => (a.distance_km ?? 1e9) - (b.distance_km ?? 1e9));
        } else if (sortMode === "tuition") {
          rows.sort((a, b) => (a.tuition_annual_eur ?? 1e9) - (b.tuition_annual_eur ?? 1e9));
        } else if (sortMode === "admission") {
          rows.sort((a, b) => (b.admission_probability ?? -1) - (a.admission_probability ?? -1));
        }

        const totalMatched = data.total_matched ?? rows.length;

        resultsSlot.appendChild(
          renderToolbar({
            totalText: countText(rows.length, totalMatched, "university", "universities", "université", "universités"),
            note: isRelaxed
              ? (fr ? "Rien ne correspondait à tout : nous avons assoupli quelques filtres." : "Nothing matched everything, so we loosened some filters.")
              : "",
            showUnisupControls: true,
          })
        );

        if (rows.length === 0) {
          const nearOnly = expAnswers.distance_pref === "35" || expAnswers.distance_pref === "150";
          resultsSlot.appendChild(emptyState(
            fr ? "Essayez avec moins de filtres." : "Try fewer filters.",
            nearOnly
              ? el("button", {
                  type: "button",
                  class: "btn btn-secondary btn-sm",
                  text: fr ? "Chercher dans tout le pays" : "Search the whole country",
                  onClick: () => {
                    expAnswers.distance_pref = "national";
                    overriddenKeys.add("distance_pref");
                    renderFilterGroups();
                    scheduleSearch(0);
                  },
                })
              : null
          ));
          return;
        }

        if (showUnisupMap) {
          mountInteractiveMap(
            rows.map((u) => ({
              lat: u.lat,
              lon: u.lon,
              title: u.name,
              subtitle: `${u.city || ""} · ${u.match_percentage ?? 0}%`,
            })),
            (idx) => {
              const target = rows[idx];
              if (target) openUniversityModal(target.id).catch(logAsyncError);
            }
          );
        }

        const table = el("table", { class: "results-table" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { scope: "col", text: fr ? "Université" : "University" }),
            el("th", { scope: "col", text: fr ? "Type" : "Type" }),
            el("th", { scope: "col", class: "num", text: fr ? "Par an" : "Per year" }),
            el("th", {
              scope: "col",
              class: "num",
              title: fr ? "À quel point l'école correspond à vos réponses (100 % = parfait)." : "How well the school fits your answers (100% = perfect).",
              text: fr ? "Correspondance" : "Fit",
            }),
            el("th", {
              scope: "col",
              class: "num",
              title: fr ? "Estimation de vos chances d'être admis, d'après votre moyenne." : "Estimate of your chance of getting in, based on your average.",
              text: fr ? "Chance d'admission" : "Chance of admission",
            }),
          ])),
          el("tbody", {}, rows.map((u, idx) => resultRow(u, idx, (row) => openUniversityModal(row.id)))),
        ]);
        resultsSlot.appendChild(el("div", { class: "results-table-wrap" }, table));
      } catch (err) {
        if (mySeq !== activeSearchSeq) return;
        clearResultsSlot();
        resultsSlot.appendChild(el("div", { class: "alert alert-error", text: err.message }));
      }
    }

    qInp.addEventListener("input", () => {
      psPage = 1;
      euPage = 1;
      scheduleSearch(250);
    });
    countryInp.addEventListener("change", () => {
      expAnswers.countries = countryInp.value ? [countryInp.value] : [];
      overriddenKeys.add("countries");
      euPage = 1;
      scheduleSearch(0);
    });
    gradeInp.addEventListener("input", () => scheduleSearch(250));
    budgetInp.addEventListener("input", () => scheduleSearch(250));

    // Three lists, each named for what the student gets, with one line saying what's in it.
    const TABS = [
      ["unisup", "exp_tab_ranked", "exp_tab_ranked_sub"],
      ["parcoursup", "exp_tab_france", "exp_tab_france_sub"],
      ["europe", "exp_tab_europe", "exp_tab_europe_sub"],
    ];
    const activeTab = TABS.find(([k]) => k === state.exploreTab) || TABS[0];
    const tabs = el("div", { class: "exp-tabs" }, [
      el("div", { class: "exp-tab-list", role: "tablist", "aria-label": fr ? "Listes" : "Lists" }, TABS.map(([key, labelKey]) =>
        el("button", {
          type: "button",
          role: "tab",
          "aria-selected": String(key === activeTab[0]),
          class: `exp-tab${key === activeTab[0] ? " active" : ""}`,
          text: t(labelKey),
          onClick: () => {
            if (key === state.exploreTab) return;
            state.exploreTab = key;
            renderRoute();
          },
        })
      )),
      el("p", { class: "exp-tab-sub", text: t(activeTab[2]) }),
    ]);

    renderFilterGroups();

    // Home town, so every onboarding answer (not just the option lists) can be tweaked here.
    const homeObProxy = { get answers() { return expAnswers; } };
    const homeCityField = buildCitySingleAutocomplete(homeObProxy, () => {
      overriddenKeys.add("home_city");
      scheduleSearch(600);
    });
    const homeCityInput = homeCityField.querySelector("input");
    homeCityInput.id = "exp-home-city";

    // Saving writes the tweaked filters back as the onboarding answers, so they come back
    // next time (here, on the suggestions page and when replaying onboarding).
    const saveStatus = el("span", { class: "exp-save-status", role: "status" });
    async function saveAsMyAnswers(btn) {
      const answers = Object.assign({}, state.onboarding.answers, expAnswers);
      answers.countries = countryInp.value ? [countryInp.value] : (expAnswers.countries || []);
      // The grade and budget boxes are numbers; onboarding stores them as ranges.
      if (gradeInp.value !== "") {
        const g = Number(gradeInp.value);
        answers.grade_range = g >= 16 ? "high" : g >= 13 ? "good" : "pass";
      }
      if (budgetInp.value !== "") {
        const b = Number(budgetInp.value);
        answers.tuition_range = b <= 700 ? "700" : b <= 3000 ? "3000" : b <= 10000 ? "10000" : "any";
      }
      const mapped = mapAnswersToQuery(answers);
      btn.disabled = true;
      saveStatus.textContent = fr ? "Enregistrement..." : "Saving...";
      try {
        await api.request("/api/preferences", {
          method: "PUT",
          body: JSON.stringify({
            grade_avg: gradeInp.value !== "" ? Number(gradeInp.value) : mapped.grade_avg,
            budget_max_eur: budgetInp.value !== "" ? Number(budgetInp.value) : mapped.budget_max_eur,
            home_city: answers.home_city || undefined,
            home_country: answers.home_country || undefined,
            onboarding_answers: answers,
            preferences: mergePrefs(mapped.preferences, collectPrefs()),
          }),
        });
        await refreshSession();
        resetOnboarding(); // reloads the saved answers into the onboarding flow
        expAnswers = cloneAnswers(answers);
        overriddenKeys.clear();
        renderFilterGroups();
        saveStatus.textContent = fr ? "Réponses enregistrées" : "Answers saved";
      } catch (err) {
        saveStatus.textContent = err.message;
      } finally {
        btn.disabled = false;
      }
    }
    const isRanked = state.exploreTab === "unisup";
    const sideField = (id, label, control) => el("div", { class: "field" }, [el("label", { for: id, text: label }), control]);
    const sideSection = (title, children) => el("section", { class: "exp-side-section" }, [
      el("h2", { class: "exp-side-title", text: title }),
      ...children,
    ]);

    const resetBtn = el("button", {
      type: "button",
      id: "exp-reset-ob",
      class: "btn btn-secondary btn-sm",
      onClick: () => {
        expAnswers = cloneAnswers(state.onboarding.answers);
        overriddenKeys.clear();
        qInp.value = "";
        countryInp.value = (expAnswers.countries && expAnswers.countries[0]) || "";
        homeCityInput.value = expAnswers.home_city || "";
        gradeInp.value = state.user?.grade_avg ?? "";
        budgetInp.value = state.user?.budget_max_eur ?? "";
        psPage = 1;
        euPage = 1;
        renderFilterGroups();
        scheduleSearch(0);
      },
    }, [icon("rotateCcw", 16), el("span", { text: fr ? "Revenir à mes réponses" : "Reset to my answers" })]);
    const clearBtn = el("button", {
      type: "button",
      id: "exp-clear-all",
      class: "btn btn-secondary btn-sm",
      text: fr ? "Tout effacer" : "Clear all",
      onClick: () => {
        expAnswers = cloneAnswers(null);
        overriddenKeys.clear();
        qInp.value = "";
        countryInp.value = "";
        homeCityInput.value = expAnswers.home_city || "";
        gradeInp.value = "";
        budgetInp.value = "";
        psPage = 1;
        euPage = 1;
        renderFilterGroups();
        scheduleSearch(0);
      },
    });

    const saveBlock = state.user && isRanked
      ? el("div", { class: "exp-save" }, [
          el("button", {
            type: "button",
            class: "btn btn-primary btn-sm",
            title: fr ? "Ces choix remplacent vos réponses d'inscription et reviennent partout sur le site." : "These choices replace your sign-up answers and are used across the site.",
            text: fr ? "Enregistrer comme mes réponses" : "Save these as my answers",
            onClick: (e) => saveAsMyAnswers(e.currentTarget),
          }),
          saveStatus,
        ])
      : null;

    const finetune = el("details", { class: "exp-more exp-finetune-wrap" }, [
      el("summary", { class: "exp-more-summary" }, [el("span", { text: fr ? "Réglages fins (facultatif)" : "Fine-tune (optional)" })]),
      el("p", { class: "exp-hint", text: fr ? "Ne réglez que ce qui compte pour vous ; le reste est ignoré." : "Set only what matters to you; everything else is ignored." }),
      critContainer,
    ]);

    const sidebarBody = el("form", {
      class: "exp-side-form",
      id: "exp-filters",
      onSubmit: (e) => { e.preventDefault(); scheduleSearch(0); },
    }, [
      isRanked ? el("div", { class: "exp-side-actions" }, [state.user ? resetBtn : null, clearBtn].filter(Boolean)) : null,
      sideSection(fr ? "Recherche" : "Search", [
        sideField("exp-q", fr ? "Nom, ville ou formation" : "Name, city or program", qInp),
        sideField("exp-country", fr ? "Pays" : "Country", countryInp),
      ]),
      isRanked ? sideSection(fr ? "Vous" : "About you", [
        sideField("exp-home-city", fr ? "Ville d'origine" : "Home town", homeCityField),
        el("div", { class: "form-row-2" }, [
          sideField("exp-grade", fr ? "Moyenne (/20)" : "Average (/20)", gradeInp),
          sideField("exp-budget", fr ? "Frais max. (€/an)" : "Max tuition (€/yr)", budgetInp),
        ]),
      ]) : null,
      state.exploreTab !== "europe" ? sideSection(fr ? "Vos préférences" : "Your preferences", [
        filterGroupsHost,
        isRanked ? finetune : null,
      ].filter(Boolean)) : null,
      saveBlock,
    ].filter(Boolean));

    const filtersToggle = el("button", {
      type: "button",
      class: "btn btn-secondary exp-filters-toggle",
      "aria-controls": "exp-filters",
      "aria-expanded": "false",
    }, [icon("sliders", 16), el("span", { text: fr ? "Filtres" : "Filters" })]);
    const sidebar = el("aside", { class: "exp-sidebar", "aria-label": fr ? "Filtres" : "Filters" }, [filtersToggle, sidebarBody]);
    filtersToggle.addEventListener("click", () => {
      const open = sidebar.classList.toggle("is-open");
      filtersToggle.setAttribute("aria-expanded", String(open));
    });

    root.appendChild(
      el("section", { class: "page-section container explore-page" }, [
        header,
        tabs,
        el("div", { class: "workspace-grid exp-grid" }, [sidebar, el("div", { class: "exp-main-col" }, resultsSlot)]),
      ])
    );
    runSearch().catch(logAsyncError);
  }

  /* ---------------- WISHLIST PAGE (/wishlist) ---------------- */
  function renderWishlist(root) {
    const fr = api.getLang() === "fr";
    const tr = (en, frText) => (fr ? frText : en);
    const bodySlot = el("div", { "aria-live": "polite" });
    const countLabel = el("span", { class: "wishlist-head-count tabular" });

    function paint() {
      const items = state.wishlistItems.slice();
      countLabel.textContent = items.length === 1
        ? `1 ${tr("saved university", "université enregistrée")}`
        : `${items.length} ${tr("saved universities", "universités enregistrées")}`;
      bodySlot.innerHTML = "";

      if (items.length === 0) {
        bodySlot.appendChild(
          el("div", { class: "panel wishlist-empty" }, [
            el("p", {
              class: "wishlist-empty-title",
              text: tr("Your wishlist is empty.", "Votre liste de souhaits est vide."),
            }),
            el("p", {
              class: "wishlist-empty-hint",
              text: tr(
                "Save universities from Explore or from any school detail sheet to compare them later.",
                "Enregistrez des établissements depuis Explorer ou depuis une fiche école pour les retrouver ici."
              ),
            }),
            el("button", {
              type: "button",
              class: "btn btn-primary",
              text: tr("Explore universities", "Explorer les universités"),
              onClick: () => navigate("/explore"),
            }),
          ])
        );
        return;
      }

      const list = el("ol", { class: "lookup-list wishlist-list" }, items.map((u) => {
        const meta = [u.city, countryNames(u.country_code)].filter(Boolean).join(", ");
        return el("li", { "data-uid": String(u.id), class: "lookup-row" }, [
          el("button", {
            type: "button",
            class: "lookup-item",
            onClick: () => openUniversityModal(u.id),
          }, [
            el("span", { class: "lookup-item-main" }, [
              el("strong", { class: "lookup-item-name", text: u.name }),
              meta ? el("span", { class: "lookup-item-meta", text: meta }) : null,
              u.category_name ? el("span", { class: "lookup-item-kind", text: u.category_name }) : null,
            ].filter(Boolean)),
            el("span", { class: "lookup-item-side" }, [
              el("span", { class: "lookup-item-fee tabular", text: fmtTuition(u) }),
              el("span", { class: "lookup-item-unit", text: tr("per year", "par an") }),
            ]),
          ]),
          el("div", { class: "lookup-row-action" }, wishlistButton(u, { compact: true })),
        ]);
      }));
      bodySlot.appendChild(list);
    }

    activeWishlistPaint = paint;

    root.appendChild(
      el("section", { class: "page-section container wishlist-page" }, [
        el("header", { class: "explore-head wishlist-head" }, [
          el("div", {}, [
            el("div", { class: "kicker", text: tr("Saved shortlist", "Sélection enregistrée") }),
            el("h1", { text: t("nav_wishlist") }),
            el("p", { class: "explore-lead" }, countLabel),
          ]),
          el("a", {
            href: "/explore",
            class: "btn btn-secondary",
            text: tr("Back to Explore", "Retour à Explorer"),
            onClick: (e) => {
              e.preventDefault();
              navigate("/explore");
            },
          }),
        ]),
        bodySlot,
      ])
    );
    paint();
  }

  /* ---------------- AI TUTOR PAGE (/tutor) ---------------- */
  function tutorResultPanel(res, gap) {
    const insight = res.career_salary_insight || {};
    return el("div", { class: "panel", style: `margin-top:${gap}px;` }, [
      res.message ? el("div", { class: "alert alert-info", role: "status", text: res.message }) : null,
      res.answer ? el("p", { class: "tutor-answer-text", text: res.answer }) : null,
      el("ul", { class: "key-value-list" }, [
        el("li", {}, [el("span", { text: "Target Career" }), el("strong", { text: insight.target_career || "—" })]),
        el("li", {}, [el("span", { text: "Expected Start Salary" }), el("strong", { class: "tabular", text: insight.estimated_start_salary_eur ? `€${insight.estimated_start_salary_eur}/yr` : "—" })]),
        el("li", {}, [el("span", { text: "Sample Hiring Companies" }), el("strong", { text: (insight.sample_companies || []).join(" · ") })]),
        el("li", {}, [el("span", { text: "Recommended Criteria" }), el("strong", { text: (res.recommended_criteria_codes || []).join(", ") })]),
      ]),
    ]);
  }

  function renderTutor(root) {
    const out = el("div", { "aria-live": "polite" });
    const promptInp = el("textarea", { id: "tutor-prompt", placeholder: "e.g. I enjoy math and computer science, budget under 2000 EUR/year..." });
    const careerInp = el("input", { id: "tutor-career", type: "text", placeholder: "Software Engineer, Data Scientist..." });

    const form = el("form", {
      class: "form-grid",
      onSubmit: async (e) => {
        e.preventDefault();
        out.innerHTML = "";
        try {
          const res = await api.request("/api/tutor/advice", {
            method: "POST",
            body: JSON.stringify({ prompt: promptInp.value.trim(), target_career: careerInp.value.trim() }),
          });
          out.appendChild(tutorResultPanel(res, 20));
          if (window.UniSupSponsor) {
            // the student's last matches search if there is one, otherwise their home country
            const home = state.user && state.user.home_country;
            const search = state.onboarding.lastSearchBody || (home ? { country_codes: [home] } : {});
            out.appendChild(window.UniSupSponsor.slot("tutor", search));
          }
        } catch (err) {
          out.appendChild(el("div", { class: "alert alert-error", text: err.message }));
        }
      },
    }, [
      el("div", { class: "field" }, [el("label", { for: "tutor-career", text: "Target Profession (optional)" }), careerInp]),
      el("div", { class: "field" }, [el("label", { for: "tutor-prompt", text: "Your question or academic profile" }), promptInp]),
      el("button", { type: "submit", class: "btn btn-primary" }, [
        icon("chat", 16),
        el("span", { text: t("tutor_ask") }),
      ]),
    ]);

    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { style: "max-width:680px; margin:0 auto;" }, [
          el("div", { class: "kicker", text: t("tutor_kicker") }),
          el("h1", { style: "font-size:30px; margin-top:6px;", text: t("tutor_title") }),
          el("p", { class: "measure", style: "margin:8px 0 20px;", text: t("tutor_sub") }),
          el("div", { class: "panel" }, form),
          out,
        ]),
      ])
    );
  }

  // The page-entry fade plays when the page changes, not on every re-render of the same page
  // (a swipe re-renders onboarding: replaying the fade made the screen flash dark).
  let lastPageKey = "";

  function renderRoute() {
    closeOpenLangDropdown();
    if (window.UniSupHeroAtlas) window.UniSupHeroAtlas.destroy();
    if (window.UniSupMotion) window.UniSupMotion.destroy();
    updateHeader();
    const root = document.getElementById("main-content");
    root.innerHTML = "";
    const path = window.location.pathname || "/";
    const pageKey = `${path}|${new URLSearchParams(window.location.search).get("step") || ""}`;
    root.classList.toggle("page-enter", pageKey !== lastPageKey);
    lastPageKey = pageKey;
    if (path === "/login") renderLogin(root);
    else if (path === "/register") renderRegister(root);
    else if (path === "/onboarding") renderOnboarding(root);
    else if (path === "/account") renderAccount(root);
    else if (path === "/admin") renderAdmin(root);
    else if (path === "/explore") renderExplore(root);
    else if (path === "/lookup") {
      window.history.replaceState({}, "", `/explore${window.location.search || "?mode=normal"}`);
      renderExplore(root);
    }
    else if (path === "/wishlist") renderWishlist(root);
    else if (path === "/tutor") renderTutor(root);
    else if (window.UniSupRoutes && window.UniSupRoutes[path]) window.UniSupRoutes[path](root);
    else renderLanding(root);

    if (window.UniSupMotion) window.UniSupMotion.observe(root);
  }

  async function init() {
    document.querySelectorAll("[data-route]").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        closeDrawer();
        const route = a.getAttribute("data-route");
        if (route === "/onboarding") {
          resetOnboarding();
        }
        navigate(route);
      });
    });

    const menuBtn = document.getElementById("menu-toggle-btn");
    const closeBtn = document.getElementById("drawer-close-btn");
    const scrim = document.getElementById("drawer-scrim");
    const drawer = document.getElementById("nav-drawer");
    const drawerLogout = document.getElementById("drawer-logout-btn");
    if (menuBtn) menuBtn.addEventListener("click", openDrawer);
    if (closeBtn) closeBtn.addEventListener("click", closeDrawer);
    if (scrim) scrim.addEventListener("click", closeDrawer);
    if (drawerLogout) drawerLogout.addEventListener("click", performLogout);

    if (drawer) {
      let touchStartX = 0;
      let touchStartY = 0;
      drawer.addEventListener("touchstart", (e) => {
        if (e.touches.length !== 1) return;
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
      }, { passive: true });
      drawer.addEventListener("touchend", (e) => {
        if (e.changedTouches.length !== 1) return;
        const dx = e.changedTouches[0].clientX - touchStartX;
        const dy = Math.abs(e.changedTouches[0].clientY - touchStartY);
        if (dx > 64 && dx > dy * 1.4) closeDrawer();
      }, { passive: true });
    }

    document.addEventListener("pointerdown", (e) => {
      if (!activeLangDropdown) return;
      if (activeLangDropdown.contains(e.target)) return;
      const lbl = e.target.closest && e.target.closest("label[for]");
      if (lbl && lbl.getAttribute("for") === activeLangDropdown.trigger.id) return;
      closeOpenLangDropdown();
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeOpenLangDropdown();
        closeDrawer();
        const modal = document.getElementById("uni-detail-modal");
        if (modal) {
          if (typeof modal._closeModal === "function") modal._closeModal();
          else modal.remove();
        }
        return;
      }
      const onQuestions = window.location.pathname === "/onboarding" || (state.demo && state.demo.step === "onboarding");
      if (onQuestions && !state.onboarding.done) {
        const drawerOpen = document.getElementById("nav-drawer")?.classList.contains("open");
        const modalOpen = Boolean(document.getElementById("uni-detail-modal"));
        if (drawerOpen || modalOpen || activeLangDropdown) return;
        const tag = document.activeElement?.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

        if (e.key === "ArrowLeft" && typeof window._obSwipeLeftHandler === "function") {
          e.preventDefault();
          window._obSwipeLeftHandler();
          return;
        }
        if (e.key === "ArrowRight" && typeof window._obSwipeRightHandler === "function") {
          e.preventDefault();
          window._obSwipeRightHandler();
          return;
        }
        if (e.key === "Enter" && !e.defaultPrevented) {
          if (tag === "BUTTON" || tag === "A") return;
          if (typeof window._obAdvanceHandler === "function") {
            e.preventDefault();
            window._obAdvanceHandler();
          }
        }
      }
    });

    async function handleGlobalLangChange(code) {
      api.setLang(code);
      const drawerLang = document.getElementById("drawer-lang-select");
      if (drawerLang && drawerLang.value !== code) {
        drawerLang.value = code;
      }
      try {
        await loadMetadata();
        if (state.user) await loadWishlist();
      } catch (_) { /* keep UI responsive if offline */ }
      renderRoute();
    }

    const drawerLangSlot = document.getElementById("drawer-lang-slot");
    if (drawerLangSlot) {
      const drawerLangDd = createLangDropdown({
        id: "drawer-lang-select",
        value: api.getLang(),
        compact: false,
        ariaLabel: t("drawer_lang_label"),
        onChange: handleGlobalLangChange,
      });
      drawerLangSlot.innerHTML = "";
      drawerLangSlot.appendChild(drawerLangDd.el);
    }

    document.querySelectorAll("[data-theme-choice]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.getAttribute("data-theme-choice");
        if (window.UniSupTheme) {
          window.UniSupTheme.setTheme(mode);
        } else {
          document.documentElement.setAttribute("data-theme", mode);
        }
        syncThemeControls(mode);
      });
    });
    if (window.UniSupTheme) {
      window.UniSupTheme.onChange(syncThemeControls);
      syncThemeControls(window.UniSupTheme.getTheme());
    }

    window.addEventListener("popstate", renderRoute);
    const phoneMq = window.matchMedia("(max-width: 767px)");
    if (phoneMq.addEventListener) {
      phoneMq.addEventListener("change", () => {
        if (window.location.pathname === "/onboarding" && !state.onboarding.done) {
          renderRoute();
        }
      });
    }
    try {
      await Promise.all([loadMetadata(), refreshSession()]);
      renderRoute();
    } catch (err) {
      showStartupError(err);
    }
    revealApp();
  }

  // index.html keeps the page hidden (class "app-loading") so nothing shows half-styled or
  // animates into place. Show it once the first page is rendered and the display font is in
  // (waiting at most 1.2 s for the font).
  function revealApp() {
    const doc = document.documentElement;
    if (!doc.classList.contains("app-loading")) return;
    const font = document.fonts && document.fonts.load ? document.fonts.load('800 16px "Archivo"').catch(() => null) : null;
    Promise.race([font, new Promise((resolve) => window.setTimeout(resolve, 1200))])
      .then(() => {
        window.requestAnimationFrame(() => doc.classList.remove("app-loading"));
      })
      .catch((err) => {
        console.warn(err);
        window.requestAnimationFrame(() => doc.classList.remove("app-loading"));
      });
  }

  // A blank page tells nobody what failed: say it, and keep the details in the console.
  function showStartupError(err) {
    console.error("UniSup failed to start:", err);
    const root = document.getElementById("main-content");
    if (!root) return;
    root.innerHTML = "";
    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "panel", style: "max-width:640px;" }, [
          el("div", { class: "kicker", text: "UniSup" }),
          el("h1", { style: "font-size:28px; margin:8px 0 12px;", text: "The page could not load" }),
          el("p", { text: String((err && err.message) || err) }),
          el("p", { class: "brand-sub", style: "margin:10px 0 16px;", text: "Check that the server is running (python3 -m project.server) and reload." }),
          el("button", { type: "button", class: "btn btn-primary", text: "Reload", onClick: () => window.location.reload() }),
        ]),
      ])
    );
  }

  window.UniSupApp = {
    api, el, t, state, navigate,
    renderRoute, renderOnboarding, renderExplore, renderTutor, renderAccount,
    openUniversityModal, resetOnboarding, refreshSession, completeOnboarding,
  };
  document.addEventListener("DOMContentLoaded", init);
})();
