// Result tables are laid out as cards on phones (see css/mobile.css). The cards need to know each
// cell's column title, which only the table header holds, so copy it onto the cells once per table.
(function () {
  function prepareTable(table) {
    const heads = Array.from(table.querySelectorAll("thead th")).map((th) => th.textContent.trim());
    if (heads.length === 0) return;
    const rankCol = heads[0] === "#" ? 0 : -1;
    table.classList.toggle("has-rank", rankCol === 0);
    table.querySelectorAll("tbody tr").forEach((row) => {
      let hasPrimary = false;
      row.querySelectorAll("td").forEach((cell, i) => {
        if (i === rankCol) {
          cell.classList.add("cell-rank");
        } else if (!hasPrimary && cell.querySelector("strong")) {
          cell.classList.add("cell-primary");
          hasPrimary = true;
        } else {
          cell.dataset.label = heads[i] || "";
          if (cell.classList.contains("tabular") || cell.querySelector("a")) cell.classList.add("cell-metric");
        }
      });
    });
    table.dataset.cards = "1";
  }

  function prepareAll() {
    document.querySelectorAll("table.results-table:not([data-cards])").forEach(prepareTable);
  }

  // On a phone the explorer's filters fill the first screens: after the student runs a search or
  // switches tab, bring the results into view.
  const isPhone = () => globalThis.matchMedia("(max-width: 767px)").matches;
  let wantResults = false;

  function flagResultsScroll(event) {
    const trigger = event.target.closest && event.target.closest(".workspace-grid form, .segmented-btn");
    if (trigger && isPhone()) wantResults = true;
  }
  document.addEventListener("submit", flagResultsScroll, true);
  document.addEventListener("click", function (event) {
    if (event.target.closest && event.target.closest(".segmented-btn")) flagResultsScroll(event);
  }, true);

  function revealResults() {
    if (!wantResults) return;
    const slot = document.querySelector(".workspace-grid [aria-live]");
    if (!slot || slot.children.length === 0) return;
    wantResults = false;
    const reduce = globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches;
    slot.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  }

  let queued = false;
  new MutationObserver(function () {
    if (queued) return;
    queued = true;
    requestAnimationFrame(function () {
      queued = false;
      prepareAll();
      revealResults();
    });
  }).observe(document.body, { childList: true, subtree: true });

  prepareAll();
})();
