// Fallback view for unknown URLs.
import { h } from "../core/dom.js";
import { t } from "../core/i18n.js";

export default {
  nav: null,
  title: () => t("notFound.title"),
  render(root) {
    root.append(
      h(
        "div.wrap.not-found",
        {},
        h("h1.page-title", { text: t("notFound.title") }),
        h("p", { style: { marginTop: "var(--s-4)" } }, h("a.text-link", { href: "/", "data-link": "", text: t("notFound.link") })),
      ),
    );
  },
};
