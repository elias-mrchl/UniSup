// "My chances" tab: admission probability for one school (C engine) and best alternatives.
import { api } from "../core/api.js";
import { field, h, notice, replace } from "../core/dom.js";
import { chanceTier, country, euros, grade as formatGrade, percent, tuition } from "../core/format.js";
import { getLang, t } from "../core/i18n.js";
import { referenceGrade, store } from "../core/store.js";

const ALTERNATIVES = 5;

function gradeControl(initial, onChange) {
  const range = h("input", { type: "range", min: "0", max: "20", step: "0.5", value: String(initial) });
  const box = h("input", { type: "number", min: "0", max: "20", step: "0.5", value: String(initial) });
  range.addEventListener("input", () => {
    box.value = range.value;
    onChange();
  });
  box.addEventListener("input", () => {
    if (box.value !== "") range.value = box.value;
    onChange();
  });
  range.setAttribute("aria-label", t("chances.grade"));
  box.setAttribute("aria-label", t("chances.grade"));
  return { element: h("div.grade-control", {}, range, box), input: box };
}

function verdictFor(pct) {
  return t(`chances.verdict.${chanceTier(pct)}`);
}

function resultPanel(school, gradeValue, budget) {
  const pct = school.admission_probability;
  const tier = chanceTier(pct);
  const factors = [
    h("li", {
      class: gradeValue >= school.min_grade ? "is-ok" : "is-ko",
      text: t("chances.factorGrade", { grade: formatGrade(gradeValue), min: formatGrade(school.min_grade) }),
    }),
    h("li", { text: t("chances.factorRate", { rate: Math.round(school.acceptance_rate) }) }),
  ];
  if (budget > 0) {
    const ok = school.tuition_annual_eur <= budget;
    factors.push(
      h("li", {
        class: ok ? "is-ok" : "is-ko",
        text: t(ok ? "chances.factorBudgetOk" : "chances.factorBudgetKo", { fee: euros(school.tuition_annual_eur) }),
      }),
    );
  }
  return [
    h("p.result-pct", { class: `tier-${tier}`, text: percent(pct) }),
    h(
      "p.result-caption",
      {},
      `${t("chances.result")} `,
      h("a", { href: `/school/${school.id}`, "data-link": "", text: school.name }),
    ),
    h("div.meter", {}, h("div.meter-fill", { class: `tier-${tier}`, style: { width: `${pct}%` } })),
    h("p.verdict", { text: verdictFor(pct) }),
    h("ul.factors", {}, factors),
    h("p.method-note", { text: t("chances.method") }),
  ];
}

function alternativeRow(school) {
  const pct = school.admission_probability;
  return h(
    "li.result",
    {},
    h(
      "div.result-main",
      {},
      h("a.result-name", { href: `/school/${school.id}`, "data-link": "", text: school.name }),
      h("div.result-meta", {}, h("span", { text: `${school.city}, ${country(school.country_code)}` }), h("span.badge", { text: school.category_name })),
    ),
    h("div.result-cell", {}, h("span.result-cell-label", { text: t("explore.tuition") }), h("span.result-cell-value", { text: tuition(school.tuition_annual_eur) })),
    h("div.result-cell.result-match", {}, h("div.meter", {}, h("div.meter-fill", { class: `tier-${chanceTier(pct)}`, style: { width: `${pct}%` } }))),
    h("div.result-cell.result-chance", {}, h("span.result-cell-label", { text: t("common.chances") }), h("span.result-cell-value", { class: `tier-${chanceTier(pct)}`, text: percent(pct) })),
  );
}

export default {
  nav: "chances",
  title: () => t("nav.chances"),
  render(root, { query }) {
    const schoolSelect = h("select", { required: true }, h("option", { value: "", text: t("chances.pickSchool") }));
    const budgetInput = h("input", {
      type: "number",
      min: "0",
      step: "500",
      value: store.user?.budget_max_eur ?? "",
      placeholder: euros(5000),
    });
    const result = h("section.panel.chance-result", { "aria-live": "polite" }, notice(t("chances.placeholder")));
    const alternatives = h("section.alternatives", { "aria-live": "polite" });
    let timer = null;
    let requestId = 0;

    async function compute() {
      const id = Number(schoolSelect.value);
      const gradeValue = Number(grade.input.value);
      const budget = Number(budgetInput.value) || 0;
      const params = new URLSearchParams();
      if (id) params.set("school", String(id));
      const qs = params.toString();
      globalThis.history.replaceState({}, "", qs ? `/chances?${qs}` : "/chances");
      const current = ++requestId;
      try {
        // max_budget_eur: null keeps over-budget schools: the budget only filters the alternatives.
        const data = await api.post("/api/search", { student_grade: gradeValue, max_budget_eur: null, limit: 500 });
        if (current !== requestId) return;
        const all = data.results || [];
        const target = all.find((s) => s.id === id);
        if (target) replace(result, resultPanel(target, gradeValue, budget));
        else replace(result, notice(t("chances.placeholder")));

        // Same type of school first (an engineering hopeful wants engineering schools), then the rest.
        const sameType = (s) => (target && s.category_id === target.category_id ? 1 : 0);
        const best = all
          .filter((s) => s.id !== id && (!budget || s.tuition_annual_eur <= budget))
          .filter((s) => !target || s.admission_probability > target.admission_probability)
          .sort((a, b) => sameType(b) - sameType(a) || b.admission_probability - a.admission_probability)
          .slice(0, ALTERNATIVES);
        replace(
          alternatives,
          best.length ? [h("h2", { text: t("chances.alternatives") }), h("ol.result-list", {}, best.map(alternativeRow))] : null,
        );
      } catch (err) {
        if (current === requestId) replace(result, notice(err.message, "error"));
      }
    }

    function schedule() {
      clearTimeout(timer);
      timer = setTimeout(compute, 180);
    }

    const grade = gradeControl(referenceGrade(), schedule);
    schoolSelect.addEventListener("change", compute);
    budgetInput.addEventListener("input", schedule);

    api
      .get("/api/universities")
      .then((data) => {
        const schools = (data.universities || []).sort((a, b) => a.name.localeCompare(b.name, getLang()));
        schools.forEach((s) => schoolSelect.append(h("option", { value: String(s.id), text: `${s.name} (${s.city})` })));
        const preset = query.get("school");
        if (preset && schools.some((s) => String(s.id) === preset)) schoolSelect.value = preset;
        compute().catch((err) => { console.error(err); });
      })
      .catch((err) => replace(result, notice(err.message, "error")));

    root.append(
      h(
        "div.wrap.page",
        {},
        h("header.page-head", {}, h("h1.page-title", { text: t("chances.title") }), h("p.page-lead", { text: t("chances.lead") })),
        h(
          "div.chances-layout",
          {},
          h(
            "form.panel.form-grid",
            { on: { submit: (event) => { event.preventDefault(); compute().catch((err) => { console.error(err); }); } } },
            field(t("chances.school"), schoolSelect),
            h("div.field", {}, h("span.field-label", { text: `${t("chances.grade")} (/20)` }), grade.element),
            field(t("chances.budget"), budgetInput),
            h("button.btn.btn-primary", { type: "submit", text: t("chances.submit") }),
          ),
          result,
        ),
        alternatives,
      ),
    );
    return () => clearTimeout(timer);
  },
};
