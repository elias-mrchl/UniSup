// Account tab: sign in / sign up (token auth), then profile and ranking priorities.
import { api } from "../core/api.js";
import { field, h, notice, replace } from "../core/dom.js";
import { getLang, t } from "../core/i18n.js";
import { loadSession, signIn, signOut, store } from "../core/store.js";
import { WEIGHTS, preferencesForGroups, savedGroupLevels } from "../features/priorities.js";

function numberOrNull(value) {
  return value === "" || value === null || value === undefined ? null : Number(value);
}

function submitButton(label) {
  return h("button.btn.btn-primary", { type: "submit", text: label });
}

async function withBusy(form, feedback, action) {
  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  replace(feedback);
  try {
    await action();
  } catch (err) {
    replace(feedback, notice(err.message, "error"));
  } finally {
    button.disabled = false;
  }
}

function loginForm(feedback, done) {
  const email = h("input", { type: "email", autocomplete: "email", required: true });
  const password = h("input", { type: "password", autocomplete: "current-password", required: true });
  const form = h(
    "form.form-grid",
    {
      on: {
        submit(event) {
          event.preventDefault();
          withBusy(form, feedback, async () => {
            const res = await api.post("/api/auth/login", { email: email.value.trim(), password: password.value });
            await signIn(res.token);
            done();
          }).catch((err) => {
            console.error(err);
          });
        },
      },
    },
    field(t("account.email"), email),
    field(t("account.password"), password),
    submitButton(t("account.loginSubmit")),
  );
  return form;
}

function registerForm(feedback, done) {
  const name = h("input", { type: "text", autocomplete: "name", required: true });
  const email = h("input", { type: "email", autocomplete: "email", required: true });
  const password = h("input", { type: "password", autocomplete: "new-password", minLength: 6, required: true });
  const grade = h("input", { type: "number", min: "0", max: "20", step: "0.5" });
  const budget = h("input", { type: "number", min: "0", step: "500" });
  const city = h("input", { type: "text", autocomplete: "address-level2" });
  const form = h(
    "form.form-grid",
    {
      on: {
        submit(event) {
          event.preventDefault();
          withBusy(form, feedback, async () => {
            const res = await api.post("/api/auth/register", {
              full_name: name.value.trim(),
              email: email.value.trim(),
              password: password.value,
              grade_avg: numberOrNull(grade.value),
              budget_max_eur: numberOrNull(budget.value),
              home_city: city.value.trim(),
              preferred_lang: getLang(),
            });
            await signIn(res.token);
            done();
          }).catch((err) => {
            console.error(err);
          });
        },
      },
    },
    field(t("account.fullName"), name),
    field(t("account.email"), email),
    field(t("account.password"), password, t("account.passwordHint")),
    h("div.form-row", {}, field(t("account.grade"), grade), field(t("account.budget"), budget)),
    field(t("account.city"), city),
    submitButton(t("account.registerSubmit")),
  );
  return form;
}

function authPanel(rerender) {
  const feedback = h("div", { "aria-live": "polite" });
  const slot = h("div");
  let mode = "login";
  const buttons = [
    ["login", t("account.tabLogin")],
    ["register", t("account.tabRegister")],
  ].map(([value, label]) =>
    h("button", {
      type: "button",
      "aria-pressed": String(mode === value),
      text: label,
      on: {
        click() {
          mode = value;
          buttons.forEach((b) => b.setAttribute("aria-pressed", String(b === this)));
          show();
        },
      },
    }),
  );
  function show() {
    replace(feedback);
    replace(slot, mode === "login" ? loginForm(feedback, rerender) : registerForm(feedback, rerender));
  }
  show();
  return h("section.panel.auth-panel", {}, h("div.segmented", { role: "group" }, buttons), slot, feedback);
}

function profilePanel() {
  const user = store.user;
  const feedback = h("div", { "aria-live": "polite" });
  const grade = h("input", { type: "number", min: "0", max: "20", step: "0.5", value: user.grade_avg ?? "" });
  const budget = h("input", { type: "number", min: "0", step: "500", value: user.budget_max_eur ?? "" });
  const form = h(
    "form.form-grid",
    {
      on: {
        submit(event) {
          event.preventDefault();
          withBusy(form, feedback, async () => {
            await api.put("/api/preferences", {
              grade_avg: numberOrNull(grade.value),
              budget_max_eur: numberOrNull(budget.value),
            });
            await loadSession();
            replace(feedback, notice(t("account.saved"), "success"));
          }).catch((err) => {
            console.error(err);
          });
        },
      },
    },
    h("div.form-row", {}, field(t("account.grade"), grade), field(t("account.budget"), budget)),
    h("div", {}, submitButton(t("account.save"))),
  );
  return h(
    "section.panel",
    {},
    h("h2.panel-title", { text: t("account.profile") }),
    h("p.field-hint", { text: user.email }),
    h("div", { style: { marginTop: "var(--s-4)" } }, form),
    feedback,
  );
}

function prioritiesPanel() {
  const levels = savedGroupLevels();
  const feedback = h("div", { "aria-live": "polite" });
  const rows = store.groups.map((group) => {
    const buttons = ["low", "normal", "high"].map((level) =>
      h("button", {
        type: "button",
        "aria-pressed": String(levels.get(group.code) === level),
        text: t(`account.weight.${level}`),
        on: {
          click() {
            levels.set(group.code, level);
            buttons.forEach((b) => b.setAttribute("aria-pressed", String(b === this)));
          },
        },
      }),
    );
    return h(
      "div.priority-row",
      {},
      h("span", { id: `prio-${group.code}`, text: group.name }),
      h("div.segmented", { role: "group", "aria-labelledby": `prio-${group.code}` }, buttons),
    );
  });
  const form = h(
    "form",
    {
      on: {
        submit(event) {
          event.preventDefault();
          withBusy(form, feedback, async () => {
            const weights = new Map();
            levels.forEach((level, code) => {
              if (level !== "normal") weights.set(code, WEIGHTS[level]);
            });
            await api.put("/api/preferences", { preferences: preferencesForGroups(weights) });
            await loadSession();
            replace(feedback, notice(t("account.prioritiesSaved"), "success"));
          }).catch((err) => {
            console.error(err);
          });
        },
      },
    },
    h("div.priority-rows", {}, rows),
    h("div.account-actions", {}, submitButton(t("account.savePriorities"))),
  );
  return h(
    "section.panel",
    {},
    h("h2.panel-title", { text: t("account.priorities") }),
    h("p.field-hint", { style: { marginBottom: "var(--s-4)" }, text: t("account.prioritiesHint") }),
    form,
    feedback,
  );
}

export default {
  nav: "account",
  title: () => t("nav.account"),
  render(root, { navigate }) {
    const rerender = () => navigate("/account", { replace: true });
    const page = h("div.wrap.page");
    root.append(page);

    if (!store.user) {
      page.append(
        h("header.page-head", {}, h("h1.page-title", { text: t("account.title") }), h("p.page-lead", { text: t("account.why") })),
        authPanel(rerender),
      );
      return;
    }

    const firstName = store.user.full_name?.split(" ")[0] || store.user.email;
    page.append(
      h("header.page-head", {}, h("h1.page-title", { text: t("account.hello", { name: firstName }) }), h("p.page-lead", { text: t("account.why") })),
      h("div.account-grid", {}, profilePanel(), prioritiesPanel()),
      h(
        "div.account-actions",
        {},
        h("button.btn.btn-secondary", {
          type: "button",
          text: t("account.logout"),
          on: {
            async click() {
              await signOut();
              navigate("/");
            },
          },
        }),
      ),
    );
  },
};
