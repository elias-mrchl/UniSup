// Home tab: headline + search, student profile entry points, departures board, tools.
import { departureBoard } from "../components/departureBoard.js";
import { h } from "../core/dom.js";
import { t } from "../core/i18n.js";
import { referenceGrade, store } from "../core/store.js";

const PROFILES = ["college", "lycee", "reorientation"];
const TOOLS = [
  { key: "explore", href: "/explore" },
  { key: "chances", href: "/chances" },
  { key: "orientation", href: "/orientation" },
];

function searchForm(navigate) {
  const input = h("input", {
    id: "home-q",
    type: "search",
    name: "q",
    autocomplete: "off",
    placeholder: t("home.searchPlaceholder"),
  });
  return h(
    "form.home-search",
    {
      role: "search",
      on: {
        submit(event) {
          event.preventDefault();
          const q = input.value.trim();
          navigate(q ? `/explore?q=${encodeURIComponent(q)}` : "/explore");
        },
      },
    },
    h("label.home-search-label", { for: "home-q", text: t("home.searchLabel") }),
    h("div.home-search-row", {}, input, h("button.btn.btn-primary", { type: "submit", text: t("home.searchButton") })),
  );
}

function profilePicker() {
  return h(
    "nav.profiles",
    { "aria-labelledby": "profiles-title" },
    h("h2.profiles-title", { id: "profiles-title", text: t("home.profileTitle") }),
    h(
      "ul.profiles-list",
      {},
      PROFILES.map((stage) =>
        h(
          "li",
          {},
          h(
            "a.profile",
            { href: `/orientation?stage=${stage}`, "data-link": "" },
            h("span.profile-name", { text: t(`home.profile.${stage}`) }),
            h("span.profile-hint", { text: t(`home.profile.${stage}Hint`) }),
          ),
        ),
      ),
    ),
  );
}

function tools() {
  const ov = store.overview || {};
  const vars = { criteria: ov.criteria ?? "70", professions: ov.professions ?? "20" };
  return h(
    "section.tools",
    { "aria-labelledby": "tools-title" },
    h(
      "div.wrap",
      {},
      h("h2.tools-title", { id: "tools-title", text: t("home.toolsTitle") }),
      h(
        "div.tools-grid",
        {},
        TOOLS.map(({ key, href }) =>
          h(
            "article.tool",
            {},
            h("h3", { text: t(`home.tool.${key}.title`) }),
            h("p", { text: t(`home.tool.${key}.text`, vars) }),
            h("a.text-link", { href, "data-link": "", text: t(`home.tool.${key}.link`) }),
          ),
        ),
      ),
    ),
  );
}

export default {
  nav: "home",
  title: () => "",
  render(root, { navigate }) {
    const ov = store.overview;
    const lead = ov?.schools
      ? t("home.lead", { schools: ov.schools, countries: ov.countries })
      : t("home.leadFallback");
    const board = departureBoard({ grade: referenceGrade() });

    root.append(
      h(
        "section.hero",
        {},
        h(
          "div.wrap.hero-grid",
          {},
          h(
            "div.hero-copy",
            {},
            h("h1.hero-title", { text: t("home.title") }),
            h("p.hero-lead", { text: lead }),
            searchForm(navigate),
            profilePicker(),
          ),
          board.element,
        ),
      ),
      tools(),
    );
    return board.destroy;
  },
};
