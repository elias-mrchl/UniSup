(function () {
  let scrollRaf = 0;
  let tracked = [];
  let heroEl = null;
  let heroContent = null;
  let lastHeroValue = "";
  let cleanupFns = [];

  function prefersReducedMotion() {
    if (document.documentElement.dataset.motion === "off") return true;
    return Boolean(globalThis.matchMedia && globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function destroy() {
    if (scrollRaf) {
      cancelAnimationFrame(scrollRaf);
      scrollRaf = 0;
    }
    cleanupFns.forEach((fn) => fn());
    cleanupFns = [];
    tracked = [];
    heroEl = null;
    heroContent = null;
  }

  function tagSubpageElements(root) {
    if (!root || root.querySelector(".hero")) return;
    const vh = globalThis.innerHeight || 800;

    const candidates = root.querySelectorAll(
      ".page-section .kicker, .page-section h1, .page-section .measure, .panel, .auth-shell, .school-card, .band"
    );

    let idx = 0;
    candidates.forEach((el) => {
      if (el.dataset.reveal !== undefined) return;
      if (el.closest(".ob-card, .explore-map-wrap, .tutor-float, .modal-box")) return;
      if (el.querySelector("#explore-map, .explore-map, table.results-table")) return;
      if (el.offsetHeight > vh * 0.88) return;

      const rect = el.getBoundingClientRect();
      // Keep initial top-of-page heading stable; animate panels and lower sections noticeably
      if (rect.top < vh * 0.35 && (el.tagName === "H1" || el.classList.contains("kicker") || el.classList.contains("measure"))) {
        return;
      }

      const sideDir = idx % 2 === 0 ? "left" : "right";
      const dir = el.classList.contains("panel") || el.classList.contains("school-card")
        ? sideDir
        : "up";
      el.dataset.reveal = dir;
      el.dataset.revealDelay = String(idx % 3);
      idx += 1;
    });
  }

  // Layout position ignoring CSS transforms: the reveal offsets (48-64px) must not
  // feed back into the in-view test, or elements pop late and flicker at the edges.
  function layoutTop(el) {
    let y = 0;
    let node = el;
    while (node) {
      y += node.offsetTop;
      node = node.offsetParent;
    }
    return y;
  }

  // Read every position first, then write classes: interleaving the two forces a
  // layout per element on each scroll frame.
  function nextState(el, vh, scrollY) {
    const top = layoutTop(el) - scrollY;
    const bottom = top + el.offsetHeight;
    const wasIn = el.classList.contains("is-in-view");
    // Hysteresis: enter a bit inside the viewport, leave only once fully out
    const inView = wasIn ? top < vh && bottom > 0 : top < vh - 40 && bottom > 40;
    if (inView) return "is-in-view";
    return bottom <= 40 ? "is-above" : "is-below";
  }

  function applyState(el, next) {
    if (el.classList.contains(next)) return;
    el.classList.remove("is-in-view", "is-above", "is-below");
    el.classList.add(next);
  }

  function classify(el, vh, scrollY) {
    applyState(el, nextState(el, vh, scrollY));
  }

  function setInitialState(el, vh) {
    classify(el, vh, globalThis.scrollY);
  }

  function updateHeroScroll() {
    if (!heroEl) return;
    const h = heroEl.offsetHeight || 520;
    const value = Math.max(0, Math.min(1, globalThis.scrollY / (h * 0.92))).toFixed(3);
    if (value === lastHeroValue) return;
    lastHeroValue = value;
    // Set it on the content only: on .hero it restyles the whole atlas every frame
    (heroContent || heroEl).style.setProperty("--hero-scroll", value);
  }

  function syncScrollEdges() {
    const vh = globalThis.innerHeight || 800;
    const scrollY = globalThis.scrollY;
    const states = tracked.map((el) => nextState(el, vh, scrollY));
    updateHeroScroll();
    tracked.forEach((el, i) => applyState(el, states[i]));
  }

  function onScroll() {
    if (scrollRaf) return;
    scrollRaf = requestAnimationFrame(() => {
      scrollRaf = 0;
      syncScrollEdges();
    });
  }

  function observe(root) {
    destroy();
    const docEl = document.documentElement;
    if (prefersReducedMotion()) {
      docEl.classList.remove("has-scroll-motion");
      return;
    }

    docEl.classList.add("has-scroll-motion");
    const scope = root || document.getElementById("main-content");
    if (!scope) return;

    tagSubpageElements(scope);

    const footerInner = document.querySelector(".site-footer .footer-inner");
    if (footerInner && footerInner.dataset.reveal === undefined) {
      footerInner.dataset.reveal = "up";
    }

    heroEl = scope.querySelector(".hero");
    heroContent = heroEl ? heroEl.querySelector(".hero-content") : null;
    lastHeroValue = "";
    if (heroEl) updateHeroScroll();

    tracked = Array.from(document.querySelectorAll("[data-reveal]"));
    if (tracked.length === 0 && !heroEl) return;

    const vh = globalThis.innerHeight || 800;
    tracked.forEach((el) => setInitialState(el, vh));

    globalThis.addEventListener("scroll", onScroll, { passive: true });
    globalThis.addEventListener("resize", onScroll, { passive: true });
    cleanupFns.push(() => {
      globalThis.removeEventListener("scroll", onScroll);
      globalThis.removeEventListener("resize", onScroll);
    });
  }

  globalThis.UniSupMotion = { observe, destroy };
})();

