// School profile: key facts, the student's chances, dynamic criteria, careers, partners.
import { api } from "../core/api.js";
import { h, notice, replace } from "../core/dom.js";
import { chanceTier, country, euros, grade as formatGrade, percent, tuition } from "../core/format.js";
import { t } from "../core/i18n.js";
import { referenceGrade } from "../core/store.js";
import { formatCriterionValue } from "../features/criteria.js";

let lastTitle = "";

function facts(school) {
  const employment = school.criteria_values.find((c) => c.code === "graduate_employment_rate_pct");
  const items = [
    [t("school.tuition"), tuition(school.tuition_annual_eur)],
    [t("school.acceptance"), percent(school.acceptance_rate)],
    [t("school.minGrade"), `${formatGrade(school.min_grade)}/20`],
  ];
  if (employment) items.push([employment.name, formatCriterionValue(employment)]);
  return h(
    "dl.facts.school-facts",
    {},
    items.map(([label, value]) => h("div.fact", {}, h("dt", { text: label }), h("dd", { text: value }))),
  );
}

function chancePanel(school, gradeValue) {
  const value = h("p.chance-big", { text: "…" });
  const fill = h("div.meter-fill", { style: { width: "0%" } });
  const panel = h(
    "section.panel.chance-panel",
    { "aria-labelledby": "chance-title" },
    h("h2.panel-title", { id: "chance-title", text: t("school.yourChances") }),
    value,
    h("div.meter", {}, fill),
    h("p", { text: t("school.chancesWith", { grade: formatGrade(gradeValue) }) }),
    h("p", {}, h("a.text-link", { href: `/chances?school=${school.id}`, "data-link": "", text: t("school.chancesLink") })),
  );
  api
    .post("/api/search", { student_grade: gradeValue, max_budget_eur: null, limit: 500 })
    .then((data) => {
      const match = (data.results || []).find((r) => r.id === school.id);
      if (!match) return;
      const pct = match.admission_probability;
      value.textContent = percent(pct);
      value.className = `chance-big tier-${chanceTier(pct)}`;
      fill.className = `meter-fill tier-${chanceTier(pct)}`;
      fill.style.width = `${pct}%`;
    })
    .catch(() => {
      value.textContent = "—";
    });
  return panel;
}

function criteriaSection(school) {
  if (!school.criteria_values.length) return null;
  return h(
    "section.school-section",
    {},
    h("h2", { text: t("school.details") }),
    h(
      "dl.criteria-list",
      {},
      school.criteria_values.map((c) =>
        h("div", {}, h("dt", { text: c.name }), h("dd", { text: formatCriterionValue(c) })),
      ),
    ),
  );
}

function careersSection(school) {
  return h(
    "section.school-section",
    {},
    h("h2", { text: t("school.careers") }),
    school.career_outcomes.length
      ? h(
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
                h("th", { text: t("school.colJob") }),
                h("th", { text: t("school.colEmployer") }),
                h("th.num", { text: t("school.colStart") }),
                h("th.num", { text: t("school.col5y") }),
              ),
            ),
            h(
              "tbody",
              {},
              school.career_outcomes.map((c) =>
                h(
                  "tr",
                  {},
                  h("td", {}, h("strong", { text: c.profession })),
                  h("td", { text: c.company_name || "—" }),
                  h("td.num", { text: euros(c.salary_start_eur) }),
                  h("td.num.tier-high", { text: euros(c.salary_5y_eur) }),
                ),
              ),
            ),
          ),
        )
      : notice(t("school.noData")),
  );
}

function partnersSection(school) {
  return h(
    "section.panel.school-section",
    {},
    h("h2.panel-title", { text: t("school.partners") }),
    school.exchange_agreements.length
      ? h(
          "ul.partners",
          {},
          school.exchange_agreements.map((p) =>
            h("li", {}, h("span", { text: p.partner_name }), h("span", { text: `${country(p.partner_country)}, ${p.program_type}` })),
          ),
        )
      : notice(t("school.noData")),
  );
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

function renderSchool(container, school) {
  lastTitle = school.name;
  document.title = `${school.name} | UniSup`;
  const gradeValue = referenceGrade();
  const websiteHref = safeHttpUrl(school.website);
  replace(
    container,
    h("a.back-link", { href: "/explore", "data-link": "", text: t("school.back") }),
    h("h1.page-title", { text: school.name }),
    h(
      "div.school-meta",
      {},
      h("span", { text: `${school.city}, ${country(school.country_code)}` }),
      h("span.badge", { text: school.category_name }),
      h("span.badge", {
        class: school.is_public ? "badge-public" : "",
        text: school.is_public ? t("common.public") : t("common.private"),
      }),
      websiteHref
        ? h("a.text-link", { href: websiteHref, target: "_blank", rel: "noopener noreferrer", text: t("school.website") })
        : null,
    ),
    school.summary ? h("p.school-summary", { text: school.summary }) : null,
    facts(school),
    h(
      "div.school-grid",
      {},
      h("div", {}, criteriaSection(school), careersSection(school)),
      h("aside", {}, chancePanel(school, gradeValue), partnersSection(school)),
    ),
  );
}

export default {
  nav: "explore",
  title: () => lastTitle,
  render(root, { params }) {
    lastTitle = t("nav.explore");
    const container = h("div.wrap.page", {}, notice(t("common.loading")));
    root.append(container);
    if (!/^\d+$/.test(params.id)) {
      replace(container, notice(t("school.notFound"), "error"));
      return;
    }
    api
      .get(`/api/universities/${params.id}`)
      .then((data) => renderSchool(container, data.university))
      .catch((err) => {
        replace(
          container,
          h("a.back-link", { href: "/explore", "data-link": "", text: t("school.back") }),
          notice(err.status === 404 ? t("school.notFound") : err.message, "error"),
        );
      });
  },
};
