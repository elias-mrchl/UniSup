// Explore tab: school directory ranked by the C engine, with filters and priorities.
// Second source: live Parcoursup open data (French programmes).
import { api } from "../core/api.js";
import { field, h, notice, replace } from "../core/dom.js";
import { chanceTier, country, euros, percent, tuition } from "../core/format.js";
import { getLang, t } from "../core/i18n.js";
import { referenceGrade, store } from "../core/store.js";
import { preferencesForGroups, savedPriorityGroups } from "../features/priorities.js";

let countryCodes = null;

async function loadCountries() {
  if (countryCodes) return countryCodes;
  const data = await api.get("/api/universities");
  countryCodes = [...new Set((data.universities || []).map((u) => u.country_code))];
  return countryCodes;
}

function readFilters(query) {
  return {
    source: query.get("source") === "parcoursup" ? "parcoursup" : "eu",
    q: query.get("q") || "",
    country: query.get("country") || "",
    category: query.get("category") || "",
    status: query.get("status") || "",
    budget: query.get("budget") || (store.user?.budget_max_eur ? String(store.user.budget_max_eur) : ""),
    grade: query.get("grade") || String(referenceGrade()),
  };
}

function writeFilters(filters) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value && !(key === "source" && value === "eu")) params.set(key, value);
  });
  const search = params.toString();
  globalThis.history.replaceState({}, "", search ? `/explore?${search}` : "/explore");
}

function select(options, value) {
  const node = h(
    "select",
    {},
    options.map(([optValue, label]) => h("option", { value: optValue, text: label })),
  );
  node.value = value;
  return node;
}

function resultRow(school, showMatch) {
  const hasScores = school.match_score !== undefined;
  const chance = school.admission_probability;
  return h(
    "li.result",
    {},
    h(
      "div.result-main",
      {},
      h("a.result-name", { href: `/school/${school.id}`, "data-link": "", text: school.name }),
      h(
        "div.result-meta",
        {},
        h("span", { text: `${school.city}, ${country(school.country_code)}` }),
        h("span.badge", { text: school.category_name }),
        h("span.badge", {
          class: school.is_public ? "badge-public" : "",
          text: school.is_public ? t("common.public") : t("common.private"),
        }),
      ),
    ),
    h(
      "div.result-cell",
      {},
      h("span.result-cell-label", { text: t("explore.tuition") }),
      h("span.result-cell-value", { text: tuition(school.tuition_annual_eur) }),
    ),
    hasScores && showMatch
      ? h(
          "div.result-cell.result-match",
          {},
          h("span.result-cell-label", { text: `${t("common.match")} ${percent(school.match_score)}` }),
          h("div.meter", {}, h("div.meter-fill", { style: { width: `${school.match_score}%` } })),
        )
      : h("div"),
    hasScores
      ? h(
          "div.result-cell.result-chance",
          {},
          h("span.result-cell-label", { text: t("common.chances") }),
          h("span.result-cell-value", { class: `tier-${chanceTier(chance)}`, text: percent(chance) }),
        )
      : h("div"),
  );
}

function buildSearchPayload(filters, groupCodes) {
  const payload = {
    query: filters.q,
    country_code: filters.country || null,
    category_id: filters.category ? Number(filters.category) : null,
    is_public: filters.status === "" ? null : filters.status === "public",
    max_budget_eur: filters.budget ? Number(filters.budget) : null,
    student_grade: filters.grade ? Number(filters.grade) : null,
    limit: 200,
  };
  if (groupCodes.size || !store.user) payload.preferences = preferencesForGroups(groupCodes);
  return payload;
}

async function fallbackSearchUniversities(filters) {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.country) params.set("country_code", filters.country);
  if (filters.category) params.set("category_id", filters.category);
  if (filters.status) params.set("is_public", String(filters.status === "public"));
  const data = await api.get(`/api/universities?${params}`);
  return { schools: data.universities || [], ranked: false };
}

async function searchSchools(filters, groupCodes) {
  try {
    const data = await api.post("/api/search", buildSearchPayload(filters, groupCodes));
    return { schools: data.results || [], ranked: true };
  } catch (err) {
    if (err.status !== 503) throw err;
    return fallbackSearchUniversities(filters);
  }
}

async function renderEuResults(container, filters, groupCodes) {
  replace(container, notice(t("common.loading")));
  try {
    const { schools, ranked } = await searchSchools(filters, groupCodes);
    // Without priorities every school gets the same neutral match score: rank by chances instead.
    const showMatch = ranked && new Set(schools.map((s) => s.match_score)).size > 1;
    if (ranked && !showMatch) schools.sort((a, b) => b.admission_probability - a.admission_probability);
    const count = schools.length === 1 ? t("common.school") : t("common.schools", { n: schools.length });
    replace(
      container,
      h(
        "div.results-head",
        {},
        h("p.results-count", { role: "status", text: count }),
        ranked ? h("p.results-note", { text: t(showMatch ? "explore.sorted" : "explore.sortedByChances") }) : null,
      ),
      ranked ? null : notice(t("explore.engineFallback"), "warn"),
      schools.length
        ? h("ol.result-list", {}, schools.map((s) => resultRow(s, showMatch)))
        : notice(t("explore.empty")),
    );
  } catch (err) {
    replace(container, notice(err.message, "error"));
  }
}

function safeHttpUrl(raw) {
  if (!raw) return null;
  try {
    const parsed = new URL(String(raw).trim());
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.href : null;
  } catch {
    return null;
  }
}

async function renderParcoursupResults(container, filters) {
  replace(container, notice(t("common.loading")));
  const params = new URLSearchParams({ limit: "20" });
  if (filters.q) params.set("q", filters.q);
  try {
    const data = await api.get(`/api/gov/parcoursup?${params}`, { timeout: 12000 });
    const records = data.results || [];
    if (!records.length) {
      replace(container, notice(t("explore.empty")));
      return;
    }
    const rows = records.map((r) => {
      const psHref = safeHttpUrl(r.lien_form_psup);
      return h(
        "tr",
        {},
        h(
          "td",
          {},
          psHref
            ? h("a", { href: psHref, target: "_blank", rel: "noopener noreferrer", text: r.lib_for_voe_ins || r.fili || "—" })
            : r.lib_for_voe_ins || r.fili || "—",
        ),
        h("td", { text: r.g_ea_lib_vx || "—" }),
        h("td", { text: r.ville_etab || r.dep_lib || "—" }),
        h("td.num", { text: r.taux_acces_ens != null ? percent(r.taux_acces_ens) : "—" }),
      );
    });
    replace(
      container,
      h(
        "div.table-wrap",
        {},
        h(
          "table.table",
          {},
          h(
            "thead",
            {},
            h(
              "tr",
              {},
              h("th", { text: t("explore.colProgram") }),
              h("th", { text: t("explore.colInstitution") }),
              h("th", { text: t("explore.colCity") }),
              h("th.num", { text: t("explore.colAccess") }),
            ),
          ),
          h("tbody", {}, rows),
        ),
      ),
    );
  } catch {
    replace(container, notice(t("explore.parcoursupError"), "warn"));
  }
}

function priorityChips(groupCodes, onChange) {
  return h(
    "section.priorities",
    { "aria-labelledby": "priorities-title" },
    h(
      "div.priorities-head",
      {},
      h("h2", { id: "priorities-title", text: t("explore.priorities") }),
      h("p", { text: t("explore.prioritiesHint") }),
    ),
    h(
      "div.chips",
      {},
      store.groups.map((group) => {
        const chip = h("button.chip", {
          type: "button",
          "aria-pressed": String(groupCodes.has(group.code)),
          text: group.name,
          on: {
            click() {
              if (groupCodes.has(group.code)) groupCodes.delete(group.code);
              else groupCodes.add(group.code);
              chip.setAttribute("aria-pressed", String(groupCodes.has(group.code)));
              onChange();
            },
          },
        });
        return chip;
      }),
    ),
  );
}

export default {
  nav: "explore",
  title: () => t("nav.explore"),
  render(root, { query }) {
    const filters = readFilters(query);
    const groupCodes = savedPriorityGroups();
    const results = h("section.results", { "aria-live": "polite" });

    const qInput = h("input", { type: "search", value: filters.q, placeholder: t("explore.queryPlaceholder") });
    const countrySelect = select([["", t("explore.allCountries")]], filters.country);
    const categorySelect = select(
      [["", t("explore.allCategories")], ...store.categories.map((c) => [String(c.id), c.name])],
      filters.category,
    );
    const statusSelect = select(
      [["", t("explore.anyStatus")], ["public", t("common.public")], ["private", t("common.private")]],
      filters.status,
    );
    const budgetInput = h("input", { type: "number", min: "0", step: "500", value: filters.budget, placeholder: euros(5000) });
    const gradeInput = h("input", { type: "number", min: "0", max: "20", step: "0.5", value: filters.grade });

    loadCountries()
      .then((codes) => {
        const names = codes.map((code) => [code, country(code)]).sort((a, b) => a[1].localeCompare(b[1], getLang()));
        names.forEach(([code, name]) => countrySelect.append(h("option", { value: code, text: name })));
        countrySelect.value = filters.country;
      })
      .catch(() => {});

    function run() {
      Object.assign(filters, {
        q: qInput.value.trim(),
        country: countrySelect.value,
        category: categorySelect.value,
        status: statusSelect.value,
        budget: budgetInput.value,
        grade: gradeInput.value,
      });
      writeFilters(filters);
      if (filters.source === "parcoursup") renderParcoursupResults(results, filters).catch((err) => { console.error(err); });
      else renderEuResults(results, filters, groupCodes).catch((err) => { console.error(err); });
    }

    const sourceButtons = [
      ["eu", t("explore.sourceEu")],
      ["parcoursup", t("explore.sourceParcoursup")],
    ].map(([value, label]) =>
      h("button", {
        type: "button",
        "aria-pressed": String(filters.source === value),
        text: label,
        on: {
          click() {
            filters.source = value;
            sourceButtons.forEach((b) => b.setAttribute("aria-pressed", String(b === this)));
            euOnly.forEach((node) => {
              node.hidden = value === "parcoursup";
            });
            sourceLead.textContent = value === "parcoursup" ? t("explore.parcoursupLead") : t("explore.lead");
            run();
          },
        },
      }),
    );

    const euFields = [
      field(t("explore.country"), countrySelect),
      field(t("explore.category"), categorySelect),
      field(t("explore.status"), statusSelect),
      field(t("explore.budget"), budgetInput),
      field(t("explore.grade"), gradeInput),
    ];
    const queryField = field(t("explore.query"), qInput);
    queryField.classList.add("field-query");
    const priorities = priorityChips(groupCodes, run);
    const euOnly = [...euFields, priorities];
    const sourceLead = h("p.page-lead", {
      text: filters.source === "parcoursup" ? t("explore.parcoursupLead") : t("explore.lead"),
    });

    root.append(
      h(
        "div.wrap.page",
        {},
        h("header.page-head", {}, h("h1.page-title", { text: t("explore.title") }), sourceLead),
        h("div.segmented.source-switch", { role: "group", "aria-label": t("explore.title") }, sourceButtons),
        h(
          "form.filters",
          {
            role: "search",
            on: {
              submit(event) {
                event.preventDefault();
                run();
              },
            },
          },
          queryField,
          h("button.btn.btn-primary", { type: "submit", text: t("explore.submit") }),
          euFields,
        ),
        priorities,
        results,
      ),
    );
    euOnly.forEach((node) => {
      node.hidden = filters.source === "parcoursup";
    });
    run();
  },
};
