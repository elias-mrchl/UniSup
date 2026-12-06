// App bootstrap: header (tabs, language, account), routes, reference data.
import { getLang, onLangChange, setLang, t, translateStatic } from "./core/i18n.js";
import { defineRoute, render, startRouter } from "./core/router.js";
import { loadReferenceData, loadSession, onStoreChange, store } from "./core/store.js";

import homeView from "./views/home.js";
import exploreView from "./views/explore.js";
import schoolView from "./views/school.js";
import chancesView from "./views/chances.js";
import orientationView from "./views/orientation.js";
import accountView from "./views/account.js";
import notFoundView from "./views/notFound.js";

defineRoute("/", homeView);
defineRoute("/explore", exploreView);
defineRoute("/school/:id", schoolView);
defineRoute("/chances", chancesView);
defineRoute("/orientation", orientationView);
defineRoute("/account", accountView);
defineRoute("/404", notFoundView);

function initials(name) {
  return (name || "?")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

function updateAccountLink() {
  const label = document.getElementById("account-label");
  const avatar = document.getElementById("account-avatar");
  const user = store.user;
  if (user) {
    label.removeAttribute("data-i18n");
    label.textContent = user.full_name?.split(" ")[0] || t("nav.account");
    avatar.textContent = initials(user.full_name || user.email);
    avatar.hidden = false;
  } else {
    label.dataset.i18n = "nav.login";
    label.textContent = t("nav.login");
    avatar.hidden = true;
  }
}

function updateLangButtons() {
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.setAttribute("aria-pressed", String(btn.dataset.lang === getLang()));
  });
}

function onRender(view, ctx) {
  document.querySelectorAll("[data-nav]").forEach((link) => {
    if (link.dataset.nav === view.nav) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  const title = view.title ? view.title(ctx) : "";
  document.title = title ? `${title} | UniSup` : "UniSup";
}

async function init() {
  translateStatic();
  updateLangButtons();

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => setLang(btn.dataset.lang));
  });

  onLangChange(async () => {
    translateStatic();
    updateLangButtons();
    updateAccountLink();
    await loadReferenceData();
    render();
  });
  onStoreChange(updateAccountLink);

  await Promise.all([loadReferenceData(), loadSession()]);
  updateAccountLink();
  startRouter(document.getElementById("main"), { onRender });
}

init().catch((err) => {
  console.error(err);
});
