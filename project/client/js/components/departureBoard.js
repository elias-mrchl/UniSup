// "Departures board": schools as destinations, with admission chances from the C engine.
import { api } from "../core/api.js";
import { h, replace } from "../core/dom.js";
import { chanceTier, grade as formatGrade, percent } from "../core/format.js";
import { getLang, t } from "../core/i18n.js";

const ROWS = 7;

// One school per country, in directory order, so the board mixes easy and selective picks.
function pickDestinations(results) {
  const seen = new Set();
  return [...results]
    .sort((a, b) => a.id - b.id)
    .filter((school) => {
      if (seen.has(school.country_code)) return false;
      seen.add(school.country_code);
      return true;
    })
    .slice(0, ROWS)
    .sort((a, b) => a.city.localeCompare(b.city, getLang()));
}

function row(school, index) {
  const pct = school.admission_probability;
  return h(
    "li.board-row",
    { style: { "--i": index } },
    h(
      "a.board-link",
      { href: `/school/${school.id}`, "data-link": "" },
      h("span.board-city", {}, school.city, h("span.board-cc", { text: school.country_code })),
      h("span.board-school", { text: school.name }),
      h("span.board-chance", { class: `tier-${chanceTier(pct)}`, text: percent(pct) }),
    ),
  );
}

function placeholderRows() {
  return Array.from({ length: ROWS }, (_, i) =>
    h("li.board-row.board-row-empty", { style: { "--i": i }, "aria-hidden": "true" }, h("span", { text: "" })),
  );
}

function formatClock() {
  return new Intl.DateTimeFormat(getLang() === "fr" ? "fr-FR" : "en-GB", {
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date());
}

/** Returns { element, destroy }. */
export function departureBoard({ grade }) {
  const clock = h("time.board-clock", { "aria-label": t("board.clockLabel"), text: formatClock() });
  const list = h("ol.board-rows", {}, placeholderRows());
  const status = h("p.board-status", { role: "status" });

  const element = h(
    "section.board",
    { "aria-labelledby": "board-title" },
    h(
      "header.board-head",
      {},
      h("div", {}, h("h2.board-title", { id: "board-title", text: t("board.title") }),
        h("p.board-sub", { text: t("board.subtitle", { grade: formatGrade(grade) }) })),
      clock,
    ),
    h(
      "div.board-cols",
      { "aria-hidden": "true" },
      h("span", { text: t("board.colDestination") }),
      h("span", { text: t("board.colSchool") }),
      h("span", { text: t("board.colChances") }),
    ),
    list,
    status,
    h("a.board-more", { href: "/explore", "data-link": "", text: t("board.more") }),
  );

  const timer = setInterval(() => {
    clock.textContent = formatClock();
  }, 15000);

  api
    .post("/api/search", { student_grade: grade, max_budget_eur: null, limit: 100 })
    .then((data) => {
      const destinations = pickDestinations(data.results || []);
      if (!destinations.length) {
        replace(list);
        status.textContent = t("board.empty");
        return;
      }
      replace(list, destinations.map((dest) => row(dest)));
      element.classList.add("is-ready");
    })
    .catch((err) => {
      replace(list);
      status.textContent = err.message;
    });

  return { element, destroy: () => clearInterval(timer) };
}
