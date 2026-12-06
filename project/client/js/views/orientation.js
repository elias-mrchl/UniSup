// Orientation tab: stage (middle school / high school / reorientation) + interests ->
// advice, jobs with salaries by company, schools that lead there, and the AI tutor.
import { api } from "../core/api.js";
import { h, notice, replace } from "../core/dom.js";
import { country, euros } from "../core/format.js";
import { t } from "../core/i18n.js";

const STAGES = ["college", "lycee", "reorientation"];
const SECTORS = ["tech", "engineering", "health", "business", "law", "arts", "science", "education"];

let careersCache = null;

function careersFor(sectors) {
  return careersCache.filter((c) => sectors.has(c.sector));
}

function adviceBlock(stage, sectors) {
  if (!sectors.size) return null;
  const adviceKey = stage === "college" ? "college" : "lycee";
  return h(
    "section.advice",
    { "aria-labelledby": "advice-title" },
    h("h2", { id: "advice-title", text: t(`orientation.adviceTitle.${stage}`) }),
    stage === "reorientation" ? h("p", { text: t("orientation.reorientationIntro") }) : null,
    h(
      "ul",
      {},
      [...sectors].map((sector) =>
        h("li", {}, h("strong", { text: t(`sector.${sector}`) }), h("span", { text: t(`advice.${adviceKey}.${sector}`) })),
      ),
    ),
  );
}

function companiesTable(career) {
  return h(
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
          h("th", { text: t("orientation.colCompany") }),
          h("th", { text: t("orientation.colCountry") }),
          h("th.num", { text: t("orientation.salaryStart") }),
          h("th.num", { text: t("orientation.salary5y") }),
        ),
      ),
      h(
        "tbody",
        {},
        career.companies.map((c) =>
          h(
            "tr",
            {},
            h("td", {}, h("strong", { text: c.name })),
            h("td", { text: country(c.country_code) }),
            h("td.num", { text: euros(c.salary_start_eur) }),
            h("td.num.tier-high", { text: euros(c.salary_5y_eur) }),
          ),
        ),
      ),
    ),
  );
}

function careerItem(career) {
  return h(
    "details.career",
    {},
    h(
      "summary",
      {},
      h(
        "div.career-main",
        {},
        h("p.career-name", { text: career.profession }),
        h(
          "p.career-sub",
          {},
          h("span.badge", { text: t(`sector.${career.sector}`) }),
          career.employment_rate_6m != null ? h("span", { text: t("orientation.employment", { rate: career.employment_rate_6m }) }) : null,
        ),
      ),
      h(
        "div.career-salary",
        {},
        h("span.result-cell-label", { text: t("orientation.salaryStart") }),
        h("span.result-cell-value", { text: euros(career.salary_start_median_eur) }),
      ),
      h(
        "div.career-salary.career-salary-5y",
        {},
        h("span.result-cell-label", { text: t("orientation.salary5y") }),
        h("span.result-cell-value", { text: euros(career.salary_5y_median_eur) }),
      ),
    ),
    h(
      "div.career-body",
      {},
      h("div", {}, h("h3", { text: t("orientation.companies") }), companiesTable(career)),
      h(
        "div",
        {},
        h("h3", { text: t("orientation.schools") }),
        h(
          "ul.school-links",
          {},
          career.schools.map((s) =>
            h("li", {}, h("a", { href: `/school/${s.id}`, "data-link": "", text: s.name }), " ", h("span", { text: `${s.city}, ${country(s.country_code)}` })),
          ),
        ),
      ),
    ),
  );
}

function careersSection(sectors) {
  if (!sectors.size) return notice(t("orientation.pickInterest"));
  const list = careersFor(sectors);
  return h(
    "section.careers",
    { "aria-labelledby": "careers-title" },
    h("h2", { id: "careers-title", text: t("orientation.careersTitle") }),
    list.length ? h("div", {}, list.map(careerItem)) : notice(t("orientation.noCareers")),
  );
}

function tutorBox(getCareerHint) {
  const prompt = h("textarea", { placeholder: t("orientation.tutorPlaceholder"), "aria-labelledby": "tutor-title" });
  const button = h("button.btn.btn-primary", { type: "submit", text: t("orientation.tutorSubmit") });
  const answer = h("div.tutor-answer", { "aria-live": "polite" });

  async function ask(event) {
    event.preventDefault();
    button.disabled = true;
    replace(answer, notice(t("common.loading")));
    try {
      const res = await api.post("/api/tutor/advice", { prompt: prompt.value.trim(), target_career: getCareerHint() });
      const insight = res.career_salary_insight || {};
      replace(
        answer,
        res.status === "stub" ? notice(res.message || t("orientation.tutorDemo"), "warn") : null,
        res.answer ? h("p.tutor-answer-text", { text: res.answer }) : null,
        h(
          "dl",
          {},
          h("div", {}, h("dt", { text: t("orientation.tutorCareer") }), h("dd", { text: insight.target_career || "—" })),
          h("div", {}, h("dt", { text: t("orientation.tutorSalary") }), h("dd", { text: euros(insight.estimated_start_salary_eur) })),
          h("div", {}, h("dt", { text: t("orientation.tutorCompanies") }), h("dd", { text: (insight.sample_companies || []).join(", ") || "—" })),
        ),
      );
    } catch (err) {
      replace(answer, notice(err.message, "error"));
    } finally {
      button.disabled = false;
    }
  }

  return h(
    "section.panel.tutor",
    {},
    h("h2.panel-title", { id: "tutor-title", text: t("orientation.tutorTitle") }),
    h("form.tutor-form", { on: { submit: ask } }, prompt, button),
    answer,
  );
}

function toggleGroup(values, selected, labelKey, onToggle, { multi }) {
  return values.map((value) => {
    const button = h(multi ? "button.chip" : "button", {
      type: "button",
      "aria-pressed": String(multi ? selected.has(value) : selected === value),
      text: t(`${labelKey}.${value}`),
      on: { click: () => onToggle(value) },
    });
    return button;
  });
}

export default {
  nav: "orientation",
  title: () => t("nav.orientation"),
  render(root, { query }) {
    careersCache = null; // profession names are localized: refetch on each render
    let stage = STAGES.includes(query.get("stage")) ? query.get("stage") : "lycee";
    const sectors = new Set((query.get("interests") || "").split(",").filter((s) => SECTORS.includes(s)));
    const stageGroup = h("div.segmented", { role: "group", "aria-labelledby": "stage-title" });
    const interestGroup = h("div.chips", { role: "group", "aria-labelledby": "interests-title" });
    const output = h("div", { "aria-live": "polite" });

    function syncUrl() {
      const params = new URLSearchParams({ stage });
      if (sectors.size) params.set("interests", [...sectors].join(","));
      globalThis.history.replaceState({}, "", `/orientation?${params}`);
    }

    function draw() {
      replace(
        stageGroup,
        toggleGroup(STAGES, stage, "orientation.stage", (value) => {
          stage = value;
          update();
        }, { multi: false }),
      );
      replace(
        interestGroup,
        toggleGroup(SECTORS, sectors, "sector", (value) => {
          if (sectors.has(value)) sectors.delete(value);
          else sectors.add(value);
          update();
        }, { multi: true }),
      );
      if (!careersCache) {
        replace(output, notice(t("common.loading")));
        return;
      }
      replace(output, adviceBlock(stage, sectors), careersSection(sectors));
    }

    function update() {
      syncUrl();
      draw();
    }

    const firstCareer = () => (careersCache && sectors.size ? careersFor(sectors)[0]?.profession || "" : "");

    root.append(
      h(
        "div.wrap.page",
        {},
        h("header.page-head", {}, h("h1.page-title", { text: t("orientation.title") }), h("p.page-lead", { text: t("orientation.lead") })),
        h(
          "div.orientation-controls",
          {},
          h("div.control-block", {}, h("h2", { id: "stage-title", text: t("orientation.stage") }), stageGroup),
          h("div.control-block", {}, h("h2", { id: "interests-title", text: t("orientation.interests") }), interestGroup),
        ),
        output,
        tutorBox(firstCareer),
      ),
    );
    draw();

    api
      .get("/api/careers")
      .then((data) => {
        careersCache = data.careers || [];
        draw();
      })
      .catch((err) => replace(output, notice(err.message, "error")));
  },
};
