// Paid placement. Students see up to two "Sponsored" schools above their matches, the Explore list
// and the tutor's answer, only when those schools fit the search they just ran. The organic ranking
// is never changed. Schools buy a plan in the school space; checkout is simulated (no card data).
// Loaded after app.js, which exposes what it shares through window.UniSupApp.
(function () {
  const app = globalThis.UniSupApp;
  if (!app) return;
  const { api, el } = app;
  const tr = (en, fr) => (api.getLang() === "fr" ? fr : en);

  const money = (n) => `${Math.round(n).toLocaleString(api.getLang())} €`;

  function countryName(code) {
    try {
      return new Intl.DisplayNames([api.getLang()], { type: "region" }).of(code) || code;
    } catch {
      return code;
    }
  }

  // Light, shiny aquamarine star marking anything sponsored (decorative: the text says "Sponsored")
  let starSeq = 0;
  function star() {
    const id = `sponsor-star-${++starSeq}`;
    const node = document.createElement("span");
    node.className = "sponsor-star";
    node.setAttribute("aria-hidden", "true");
    node.innerHTML =
      `<svg width="14" height="14" viewBox="0 0 24 24" focusable="false">` +
      `<defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1">` +
      `<stop offset="0" stop-color="#e6fff8"/><stop offset="0.45" stop-color="#8ef3da"/><stop offset="1" stop-color="#3fcfae"/>` +
      `</linearGradient></defs>` +
      `<path d="M12 2.4l2.95 6.1 6.65.85-4.9 4.6 1.3 6.6L12 17.25l-6 3.3 1.3-6.6-4.9-4.6 6.65-.85z" fill="url(#${id})" stroke="#3fcfae" stroke-width="0.9" stroke-linejoin="round"/>` +
      `<path d="M8.9 9.1l1.6-.25" stroke="#ffffff" stroke-width="1.3" stroke-linecap="round" opacity="0.9"/>` +
      `</svg>`;
    return node;
  }

  function fee(u) {
    if (u.tuition_annual_eur === null || u.tuition_annual_eur === undefined) return "";
    return `${u.tuition_is_estimate ? "~" : ""}${money(u.tuition_annual_eur)}`;
  }

  // ---- students ------------------------------------------------------------------------------

  function card(u, context) {
    const meta = [[u.city, u.country_code ? countryName(u.country_code) : ""].filter(Boolean).join(", "), u.category_name]
      .filter(Boolean)
      .join(" · ");
    const price = fee(u);
    return el("li", {}, [
      el("button", {
        type: "button",
        class: "sponsor-card",
        onClick: () => {
          if (!u.preview) api.request("/api/sponsored/click", { method: "POST", body: JSON.stringify({ university_id: u.id, context }) }).catch(() => {});
          app.openUniversityModal(u.id);
        },
      }, [
        el("span", { class: "sponsor-card-main" }, [
          el("span", { class: "sponsor-card-name" }, [star(), el("span", { text: u.name })]),
          meta ? el("span", { class: "sponsor-card-meta", text: meta }) : null,
        ].filter(Boolean)),
        price
          ? el("span", { class: "sponsor-card-side" }, [
              el("strong", { class: "tabular", text: price }),
              el("span", { text: tr("per year", "par an") }),
            ])
          : null,
      ].filter(Boolean)),
    ]);
  }

  // Returns an empty placeholder right away and fills it once the server answers; it stays
  // invisible when no paying school fits the search.
  function slot(context, search) {
    const box = el("section", { class: "sponsor-slot", hidden: true, "aria-label": tr("Sponsored", "Sponsorisé") });
    api
      // inside /dev/demo, ask for an example slot when no school is paying yet
      .request("/api/sponsored", { method: "POST", body: JSON.stringify({ context, search: search || {}, preview: Boolean(app.state.demo) }) })
      .then((res) => {
        const rows = res.results || [];
        if (!rows.length || !box.isConnected) return;
        // a preview slot (only in /dev/demo) is not paid for, so it does not claim to be
        const preview = rows.some((u) => u.preview);
        box.append(
          el("div", { class: "sponsor-head" }, [
            el("span", { class: "sponsor-label" }, [star(), el("span", { text: tr("Sponsored", "Sponsorisé") })]),
            el("span", {
              class: "sponsor-why",
              text: preview
                ? tr(
                    "Shown because it fits your search. It does not change the ranking.",
                    "Affiché car il correspond à votre recherche. N'influence pas le classement."
                  )
                : tr(
                    "Paid for by the school. Shown because it fits your search. It does not change the ranking.",
                    "Payé par l'établissement. Affiché car il correspond à votre recherche. N'influence pas le classement."
                  ),
            }),
          ]),
          el("ul", { class: "sponsor-list" }, rows.map((u) => card(u, context)))
        );
        box.hidden = false;
      })
      .catch(() => {});
    return box;
  }

  // ---- schools: the "Featured placement" panel in /school -----------------------------------

  function fmtDate(raw) {
    const d = new Date(String(raw).replace(" ", "T") + "Z");
    return Number.isNaN(d.getTime()) ? String(raw) : d.toLocaleDateString(api.getLang(), { day: "numeric", month: "long", year: "numeric" });
  }

  const PLAN_NAMES = {
    month: () => tr("30 days", "30 jours"),
    quarter: () => tr("90 days", "90 jours"),
  };

  const PREVIEW_PLANS = [{ code: "month", days: 30, price_eur: 490 }, { code: "quarter", days: 90, price_eur: 1290 }];

  // { preview: true } (used by /dev/demo): same panel, but nothing is sent to the server and the
  // purchase only lives in the page.
  function statBlock(label, value) {
    return el("div", { class: "sponsor-stat" }, [
      el("dt", { text: label }),
      el("dd", { class: "tabular", text: value }),
    ]);
  }

  function perksList() {
    return el("ul", { class: "sponsor-perks" }, [
      tr("Up to 2 “Sponsored” slots above students' matches and the Explore list", "Jusqu'à 2 emplacements «\u00a0Sponsorisé\u00a0» au-dessus des résultats des élèves et de l'explorateur"),
      tr("Only shown to students whose search you fit (country, distance, field, budget)", "Affiché seulement aux élèves dont vous correspondez à la recherche (pays, distance, domaine, budget)"),
      tr("Also below the AI tutor's answers", "Aussi sous les réponses du tuteur IA"),
      tr("Display and click statistics", "Statistiques d'affichages et de clics"),
    ].map((text) => el("li", { text })));
  }

  function panelHeader(d) {
    return el("div", { class: "sponsor-panel-head" }, [
      el("div", {}, [
        el("h2", { class: "sponsor-panel-title" }, [star(), el("span", { text: tr("Featured placement", "Mise en avant") })]),
        el("p", {
          class: "sponsor-panel-sub",
          text: tr(
            "Appear in “Sponsored” slots when your school fits what a student is looking for. The normal ranking never changes.",
            "Apparaissez dans les emplacements «\u00a0Sponsorisé\u00a0» quand votre établissement correspond à ce que cherche un élève. Le classement normal ne change jamais."
          ),
        }),
      ]),
      d && d.active ? el("span", { class: "sponsor-state is-on", text: tr("Active", "Active") }) : null,
    ].filter(Boolean));
  }

  function panelStats(d) {
    const decSep = api.getLang() === "fr" ? "," : ".";
    const ctr = d.stats.impressions
      ? `${((d.stats.clicks / d.stats.impressions) * 100).toFixed(1).replace(".", decSep)} %`
      : "—";
    const statusText = d.active
      ? tr(`Until ${fmtDate(d.active.until)}`, `Jusqu'au ${fmtDate(d.active.until)}`)
      : tr("Not featured", "Non mise en avant");
    return el("dl", { class: "sponsor-stats" }, [
      statBlock(tr(`Displays · ${d.stats.days} d`, `Affichages · ${d.stats.days} j`), d.stats.impressions.toLocaleString(api.getLang())),
      statBlock(tr("Clicks", "Clics"), d.stats.clicks.toLocaleString(api.getLang())),
      statBlock(tr("Click rate", "Taux de clic"), ctr),
      statBlock(tr("Status", "Statut"), statusText),
    ]);
  }

  function checkoutView(d, view, opts, onConfirm, onBack) {
    const plan = d.plans.find((p) => p.code === view.picked);
    const startsText = d.active
      ? tr(`After the current one (${fmtDate(d.active.until)})`, `Après l'actuelle (${fmtDate(d.active.until)})`)
      : tr("Now", "Maintenant");
    const payLabel = opts.preview
      ? tr(`Pay ${money(plan.price_eur)}`, `Payer ${money(plan.price_eur)}`)
      : tr(`Pay ${money(plan.price_eur)} (simulated)`, `Payer ${money(plan.price_eur)} (simulé)`);
    return el("div", { class: "sponsor-checkout" }, [
      el("h3", { text: tr("Summary", "Récapitulatif") }),
      el("ul", { class: "key-value-list" }, [
        el("li", {}, [el("span", { text: tr("Placement", "Mise en avant") }), el("strong", { text: `${d.university.name} · ${PLAN_NAMES[plan.code]()}` })]),
        el("li", {}, [el("span", { text: tr("Starts", "Début") }), el("strong", { text: startsText })]),
        el("li", {}, [el("span", { text: tr("Price (excl. VAT)", "Prix HT") }), el("strong", { class: "tabular", text: money(plan.price_eur) })]),
      ]),
      opts.preview
        ? null
        : el("p", {
            class: "sponsor-simulated",
            text: tr(
              "Demo checkout: no card is asked for and nothing is charged.",
              "Paiement simulé pour la démo : aucune carte n'est demandée et rien n'est débité."
            ),
          }),
      el("div", { class: "sponsor-actions" }, [
        el("button", { type: "button", class: "btn btn-primary", disabled: view.busy, text: payLabel, onClick: () => onConfirm(plan.code) }),
        el("button", { type: "button", class: "btn btn-ghost", text: tr("Back", "Retour"), onClick: onBack }),
      ]),
    ].filter(Boolean));
  }

  function plansGrid(d, onPick) {
    return el("div", { class: "sponsor-plans" }, d.plans.map((p) =>
      el("div", { class: "sponsor-plan" }, [
        el("p", { class: "sponsor-plan-name", text: PLAN_NAMES[p.code] ? PLAN_NAMES[p.code]() : p.code }),
        el("p", { class: "sponsor-plan-price" }, [
          el("strong", { class: "tabular", text: money(p.price_eur) }),
          el("span", { text: tr(" excl. VAT", " HT") }),
        ]),
        el("button", {
          type: "button",
          class: "btn btn-secondary",
          text: d.active ? tr("Extend", "Prolonger") : tr("Choose", "Choisir"),
          onClick: () => onPick(p.code),
        }),
      ])
    ));
  }

  function previewData(active) {
    return {
      university: { id: 0, name: tr("Your school", "Votre établissement") },
      plans: PREVIEW_PLANS,
      active,
      stats: { days: 30, impressions: 0, clicks: 0 },
      history: [],
      payment_simulated: true,
    };
  }

  function previewPost(view, path, body) {
    let active = null;
    if (path.endsWith("/sponsorship")) {
      const plan = PREVIEW_PLANS.find((p) => p.code === body.plan);
      const from = view.data.active ? new Date(view.data.active.until.replace(" ", "T") + "Z") : new Date();
      const until = new Date(from.getTime() + plan.days * 864e5).toISOString().slice(0, 19).replace("T", " ");
      const since = view.data.active ? view.data.active.since : new Date().toISOString().slice(0, 19).replace("T", " ");
      active = { since, until };
    }
    view.data = previewData(active);
    view.picked = null;
  }

  function schoolPanel(opts = {}) {
    const panel = el("section", { class: "panel sponsor-panel", "aria-live": "polite" });
    const view = { data: null, picked: null, busy: false, error: "" };

    async function load() {
      if (opts.preview) {
        view.data = previewData(null);
        render();
        return;
      }
      try {
        view.data = await api.request("/api/school/sponsorship");
        view.error = "";
      } catch (err) {
        view.error = err.message;
      }
      render();
    }

    async function post(path, body) {
      if (opts.preview) {
        previewPost(view, path, body);
        render();
        return;
      }
      view.busy = true;
      render();
      try {
        view.data = await api.request(path, { method: "POST", body: JSON.stringify(body || {}) });
        view.picked = null;
        view.error = "";
      } catch (err) {
        view.error = err.message;
      }
      view.busy = false;
      render();
    }

    function render() {
      panel.innerHTML = "";
      const d = view.data;
      panel.appendChild(panelHeader(d));
      if (view.error) panel.appendChild(el("div", { class: "alert alert-error", text: view.error }));
      if (!d) return;
      panel.appendChild(panelStats(d));

      if (view.picked) {
        panel.appendChild(checkoutView(
          d,
          view,
          opts,
          (code) => { post("/api/school/sponsorship", { plan: code }).catch((err) => { console.error(err); }); },
          () => { view.picked = null; render(); }
        ));
        return;
      }

      panel.appendChild(plansGrid(d, (code) => { view.picked = code; render(); }));
      panel.appendChild(perksList());
      if (d.active) {
        panel.appendChild(
          el("button", {
            type: "button",
            class: "btn btn-ghost sponsor-stop",
            disabled: view.busy,
            text: tr("Stop the placement now", "Arrêter la mise en avant maintenant"),
            onClick: () => {
              if (globalThis.confirm(tr("Stop the featured placement now?", "Arrêter la mise en avant maintenant ?"))) {
                post("/api/school/sponsorship/cancel").catch((err) => {
                  console.error(err);
                });
              }
            },
          })
        );
      }
    }

    render();
    load().catch((err) => {
      console.error(err);
    });
    return panel;
  }

  globalThis.UniSupSponsor = { slot, schoolPanel };
})();
