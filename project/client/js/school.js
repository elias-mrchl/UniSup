// School space (/school), messaging (/messages) and the apply / contact actions of the university
// dialog. Loaded after app.js, which exposes what it shares through window.UniSupApp.
(function () {
  const app = globalThis.UniSupApp;
  if (!app) return;
  const { api, el, state, t } = app;

  const STATUSES = ["applied", "accepted", "rejected"];
  const PAGE_SIZE = 25;
  const POLL_MS = 8000;
  const UNREAD_POLL_MS = 30000;

  const isSchool = () => Boolean(state.user?.role === "school");
  const isStudent = () => Boolean(state.user?.role === "student");

  function logAsyncError(err) {
    console.error(err);
  }

  function when(raw) {
    if (!raw) return "";
    const date = new Date(String(raw).replace(" ", "T") + "Z");
    return Number.isNaN(date.getTime())
      ? raw
      : date.toLocaleString(api.getLang(), { dateStyle: "medium", timeStyle: "short" });
  }

  function day(raw) {
    const date = new Date(String(raw || "").replace(" ", "T") + "Z");
    return Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString(api.getLang(), { dateStyle: "medium" });
  }

  function countryName(code) {
    if (!code) return "";
    try {
      return new Intl.DisplayNames([api.getLang()], { type: "region" }).of(code) || code;
    } catch (_) {
      return code;
    }
  }

  function fieldLabel(code) {
    const key = `field_${code}`;
    const label = t(key);
    return label === key ? code : label;
  }

  function sectorLabel(value) {
    const key = `sector_${value}`;
    const label = t(key);
    return label === key ? "" : label;
  }

  function statusLabel(status) {
    return t(`status_${status}`);
  }

  function place(city, country) {
    return [city, countryName(country)].filter(Boolean).join(", ");
  }

  function query(params) {
    const search = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== "" && v !== null && v !== undefined) search.set(k, v);
    });
    const text = search.toString();
    return text ? `?${text}` : "";
  }

  function notice(text, kind = "info") {
    return el("div", { class: `alert alert-${kind}`, text });
  }

  function requireRole(root, allowed) {
    if (!state.user) {
      app.navigate("/login");
      return false;
    }
    if (!allowed()) {
      root.appendChild(el("section", { class: "page-section container" }, notice(t("school_forbidden"))));
      return false;
    }
    return true;
  }

  // ---- navigation and unread counter --------------------------------------------------------

  let unreadTimer = null;

  function setBadge(count) {
    ["nav-messages-badge", "drawer-messages-badge"].forEach((id) => {
      const badge = document.getElementById(id);
      if (!badge) return;
      badge.hidden = count <= 0;
      badge.textContent = count > 99 ? "99+" : String(count);
    });
  }

  async function refreshUnread() {
    if (!(isSchool() || isStudent())) {
      setBadge(0);
      return;
    }
    try {
      const res = await api.request("/api/messages/unread");
      setBadge(res.unread || 0);
    } catch (err) {
      console.warn("Unable to read unread count:", err);
      setBadge(0);
    }
  }

  function syncNav() {
    const showMessages = isSchool() || isStudent();
    [
      ["nav-school-link", isSchool()],
      ["drawer-school-link", isSchool()],
      ["nav-messages-link", showMessages],
      ["drawer-messages-link", showMessages],
    ].forEach(([id, visible]) => {
      const node = document.getElementById(id);
      if (node) node.hidden = !visible;
    });
    if (showMessages && !unreadTimer) {
      refreshUnread().catch(logAsyncError);
      unreadTimer = setInterval(() => {
        refreshUnread().catch(logAsyncError);
      }, UNREAD_POLL_MS);
    } else if (!showMessages && unreadTimer) {
      clearInterval(unreadTimer);
      unreadTimer = null;
      setBadge(0);
    }
  }

  // ---- school space -------------------------------------------------------------------------

  function statBlock(label, value) {
    return el("div", { class: "school-stat" }, [
      el("span", { class: "school-stat-value tabular", text: String(value) }),
      el("span", { class: "school-stat-label", text: label }),
    ]);
  }

  function statusText(status) {
    return el("span", { class: `status-text status-${status}`, text: statusLabel(status) });
  }

  function studentRow(s, onOpen) {
    const openBtn = el("button", {
      type: "button",
      class: "school-student-btn",
      style: "all:unset; cursor:pointer; display:block; width:100%; font:inherit; color:inherit;",
      onClick: (e) => {
        e.stopPropagation();
        onOpen(s);
      },
    }, [
      el("strong", { text: s.name }),
      el("span", { class: "brand-sub", style: "display:block;", text: place(s.home_city, s.home_country) }),
      s.unread_messages > 0
        ? el("span", { class: "count-badge", text: `${s.unread_messages} ${t("school_unread")}` })
        : null,
    ].filter(Boolean));
    const name = el("td", {}, openBtn);
    return el("tr", { onClick: () => onOpen(s) }, [
      name,
      el("td", { text: s.program || "—" }),
      el("td", { class: "tabular", text: s.grade_avg === null ? "—" : String(s.grade_avg) }),
      el("td", { class: "tabular", text: s.budget_max_eur === null ? "—" : `€${Math.round(s.budget_max_eur).toLocaleString(api.getLang())}` }),
      el("td", { text: s.fields.map(fieldLabel).join(", ") || "—" }),
      el("td", {}, statusText(s.status)),
      el("td", { text: day(s.applied_at) }),
    ]);
  }

  async function renderSchool(root) {
    if (!requireRole(root, isSchool)) return;

    const stats = el("div", { class: "school-stats" });
    const head = el("div", { class: "school-head" });
    const listSlot = el("div", { "aria-live": "polite" });
    const moreSlot = el("div", { class: "school-more" });
    const view = { status: "", q: "", rows: [], total: 0, seq: 0 };

    const search = el("input", {
      type: "search",
      class: "school-search",
      placeholder: t("school_search"),
      "aria-label": t("school_search"),
      autocomplete: "off",
      autocapitalize: "none",
      spellcheck: "false",
    });
    const tabs = el("div", { class: "segmented-tabs" });

    function renderTabs() {
      tabs.innerHTML = "";
      [["", t("status_all")], ...STATUSES.map((s) => [s, statusLabel(s)])].forEach(([value, label]) => {
        tabs.appendChild(
          el("button", {
            type: "button",
            class: `segmented-btn ${view.status === value ? "active" : ""}`,
            text: label,
            onClick: () => {
              view.status = value;
              renderTabs();
              load(true).catch(logAsyncError);
            },
          })
        );
      });
    }

    function renderList() {
      listSlot.innerHTML = "";
      if (view.rows.length === 0) {
        listSlot.appendChild(notice(t("school_empty")));
      } else {
        const heads = ["col_student", "col_program", "col_grade", "col_budget", "col_fields", "col_status", "col_applied"];
        listSlot.appendChild(
          el("div", { class: "results-table-wrap" }, [
            el("table", { class: "results-table school-table" }, [
              el("thead", {}, el("tr", {}, heads.map((key) => el("th", { text: t(key) })))),
              el("tbody", {}, view.rows.map((s) => studentRow(s, (row) => openProfile(row, reload)))),
            ]),
          ])
        );
      }
      moreSlot.innerHTML = "";
      if (view.rows.length < view.total) {
        moreSlot.appendChild(
          el("button", { type: "button", class: "btn btn-secondary", text: t("school_load_more"), onClick: () => load(false) })
        );
      }
    }

    async function load(reset) {
      if (reset) view.rows = [];
      const mySeq = ++view.seq;
      try {
        const res = await api.request(
          `/api/school/students${query({ status: view.status, q: view.q, limit: PAGE_SIZE, offset: view.rows.length })}`
        );
        if (mySeq !== view.seq) return;
        view.rows = view.rows.concat(res.students);
        view.total = res.total_count;
        renderList();
      } catch (err) {
        if (mySeq !== view.seq) return;
        listSlot.innerHTML = "";
        listSlot.appendChild(notice(err.message, "error"));
      }
    }

    async function loadOverview() {
      try {
        const res = await api.request("/api/school/overview");
        head.innerHTML = "";
        head.append(
          el("div", { class: "kicker", text: t("school_kicker") }),
          el("h1", { class: "school-title", text: res.university.name }),
          el("p", { class: "brand-sub", text: place(res.university.city, res.university.country_code) })
        );
        stats.innerHTML = "";
        stats.append(
          statBlock(t("school_total"), res.total_applicants),
          ...STATUSES.map((s) => statBlock(statusLabel(s), res.counts[s] || 0)),
          statBlock(t("school_unread_messages"), res.unread_messages)
        );
      } catch (err) {
        head.appendChild(notice(err.message, "error"));
      }
    }

    function reload() {
      loadOverview().catch(logAsyncError);
      load(true).catch(logAsyncError);
    }

    let timer = null;
    search.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        view.q = search.value.trim();
        load(true).catch(logAsyncError);
      }, 250);
    });

    renderTabs();
    root.appendChild(
      el("section", { class: "page-section container" }, [
        head,
        stats,
        globalThis.UniSupSponsor ? globalThis.UniSupSponsor.schoolPanel() : null,
        el("div", { class: "school-toolbar" }, [tabs, search]),
        listSlot,
        moreSlot,
      ])
    );
    reload();
  }

  function setBackgroundInert(isInert) {
    ["header.site-header", "#main-content", "footer.site-footer"].forEach((sel) => {
      const node = document.querySelector(sel);
      if (node) node.inert = isInert;
    });
  }

  function closeProfile() {
    const open = document.getElementById("student-profile-modal");
    if (open) {
      const opener = open._opener;
      open.remove();
      setBackgroundInert(false);
      if (opener && typeof opener.focus === "function" && document.contains(opener)) opener.focus();
    }
  }

  function infoRow(label, value) {
    return el("li", {}, [el("span", { text: label }), el("strong", { text: value || t("profile_none") })]);
  }

  function preferenceTarget(p) {
    if (p.target === null || p.target === undefined) return "";
    if (typeof p.target === "boolean" || p.target === 0 || p.target === 1) return p.target ? "✓" : "✗";
    return p.unit ? `${p.target} ${p.unit}` : String(p.target);
  }

  async function openProfile(summary, onChange) {
    closeProfile();
    const opener = document.activeElement;
    const box = el("div", { class: "modal-box" }, el("div", { class: "modal-body", text: "…" }));
    const scrim = el("div", {
      id: "student-profile-modal",
      class: "modal-scrim",
      role: "dialog",
      "aria-modal": "true",
      "aria-labelledby": "student-profile-title",
    }, box);
    scrim._opener = opener;
    function onKey(e) {
      if (!document.contains(scrim)) {
        document.removeEventListener("keydown", onKey);
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        closeProfile();
      }
    }
    document.addEventListener("keydown", onKey);
    scrim.addEventListener("click", (e) => {
      if (e.target === scrim) closeProfile();
    });
    document.body.appendChild(scrim);
    setBackgroundInert(true);

    async function setStatus(status) {
      try {
        await api.request(`/api/school/students/${summary.application_id}`, {
          method: "PUT",
          body: JSON.stringify({ status }),
        });
        closeProfile();
        onChange();
      } catch (err) {
        box.querySelector(".profile-feedback").replaceChildren(notice(err.message, "error"));
      }
    }

    try {
      const { student: s } = await api.request(`/api/school/students/${summary.application_id}`);
      if (!document.contains(scrim)) return;
      const fit = s.fit;
      const answers = s.answers || {};
      const toLabels = (list, mapper) => (Array.isArray(list) ? list.map((item) => mapper(item)).join(", ") : "");
      const feedback = el("div", { class: "profile-feedback", "aria-live": "polite" });

      const actions = [];
      if (s.status !== "accepted") actions.push(el("button", { type: "button", class: "btn btn-green", text: t("action_accept"), onClick: () => setStatus("accepted") }));
      if (s.status !== "rejected") actions.push(el("button", { type: "button", class: "btn btn-secondary", text: t("action_reject"), onClick: () => setStatus("rejected") }));
      if (s.status !== "applied") actions.push(el("button", { type: "button", class: "btn btn-ghost", text: t("action_reopen"), onClick: () => setStatus("applied") }));
      actions.push(
        el("button", {
          type: "button",
          class: "btn btn-primary",
          text: t("action_message"),
          onClick: () => {
            closeProfile();
            app.navigate(
              s.thread_id
                ? `/messages?thread=${s.thread_id}`
                : `/messages?student=${s.student_id}&name=${encodeURIComponent(s.name)}`
            );
          },
        })
      );

      const closeBtn = el("button", { type: "button", class: "drawer-close-btn", "aria-label": t("sug_close") || "Close", text: "×", onClick: closeProfile });
      box.innerHTML = "";
      box.append(
        el("div", { class: "modal-head" }, [
          el("div", {}, [
            el("div", { class: "kicker", text: place(s.home_city, s.home_country) || s.program }),
            el("h2", { id: "student-profile-title", style: "font-size:21px; margin-top:4px;", text: s.name }),
          ]),
          closeBtn,
        ]),
        el("div", { class: "modal-body" }, [
          el("ul", { class: "key-value-list" }, [
            el("li", {}, [el("span", { text: t("col_status") }), statusText(s.status)]),
            infoRow(t("col_program"), s.program),
            infoRow(t("col_grade"), s.grade_avg === null ? "" : String(s.grade_avg)),
            infoRow(t("col_budget"), s.budget_max_eur === null ? "" : `€${Math.round(s.budget_max_eur).toLocaleString(api.getLang())}`),
            infoRow(t("profile_applied_on"), day(s.applied_at)),
          ]),
          fit
            ? el("div", { class: "profile-block" }, [
                el("h3", { text: t("profile_fit") }),
                el("ul", { class: "key-value-list" }, [
                  infoRow(t("profile_match"), `${fit.match_score}%`),
                  infoRow(
                    t("profile_admission"),
                    fit.admission_probability === null ? "n/a" : `${fit.admission_probability}%`
                  ),
                ]),
              ])
            : null,
          el("div", { class: "profile-block" }, [
            el("h3", { text: t("profile_wishes") }),
            el("ul", { class: "key-value-list" }, [
              infoRow(t("profile_fields"), toLabels(answers.fields, fieldLabel)),
              infoRow(t("profile_diplomas"), toLabels(answers.diplomas, String)),
              infoRow(t("profile_countries"), toLabels(answers.countries, countryName)),
              infoRow(t("profile_sector"), sectorLabel(answers.sector)),
            ]),
          ]),
          s.preferences.length > 0
            ? el("div", { class: "profile-block" }, [
                el("h3", { text: t("profile_criteria") }),
                el(
                  "ul",
                  { class: "key-value-list" },
                  s.preferences.slice(0, 8).map((p) =>
                    el("li", {}, [el("span", { text: p.name }), el("strong", { class: "tabular", text: preferenceTarget(p) || `×${p.weight}` })])
                  )
                ),
              ])
            : null,
        ].filter(Boolean)),
        el("div", { class: "modal-foot" }, [feedback, el("div", { class: "profile-actions" }, actions)])
      );
      closeBtn.focus();
    } catch (err) {
      box.innerHTML = "";
      box.appendChild(el("div", { class: "modal-body" }, notice(err.message, "error")));
    }
  }

  // ---- messaging ----------------------------------------------------------------------------

  function nearBottom(node) {
    return node.scrollHeight - node.scrollTop - node.clientHeight < 80;
  }

  async function renderMessages(root) {
    if (!requireRole(root, () => isSchool() || isStudent())) return;

    const params = new URLSearchParams(globalThis.location.search);
    const shell = el("div", { class: "msg-shell" });
    const listPane = el("aside", { class: "msg-list", "aria-label": t("msg_title") });
    const pane = el("div", { class: "msg-pane" });
    shell.append(listPane, pane);
    root.appendChild(
      el("section", { class: "page-section container" }, [
        el("div", { class: "kicker", text: t("nav_messages") }),
        el("h1", { style: "font-size:30px; margin:6px 0 18px;", text: t("msg_title") }),
        shell,
      ])
    );

    const chat = { threads: [], openId: null, lastCount: 0, messagesEl: null, seq: 0 };

    function selectThread(id) {
      chat.openId = id;
      globalThis.history.replaceState(null, "", id ? `/messages?thread=${id}` : "/messages");
      shell.classList.toggle("showing-thread", Boolean(id));
      renderThreadList();
    }

    function renderThreadList() {
      listPane.innerHTML = "";
      if (chat.threads.length === 0) {
        listPane.appendChild(el("p", { class: "msg-empty", text: t("msg_none") }));
        return;
      }
      chat.threads.forEach((th) => {
        listPane.appendChild(
          el("button", {
            type: "button",
            class: `msg-thread ${th.id === chat.openId ? "active" : ""}`,
            onClick: () => openThread(th.id),
          }, [
            el("span", { class: "msg-thread-top" }, [
              el("strong", { text: th.with }),
              th.unread > 0 ? el("span", { class: "count-badge", text: String(th.unread) }) : null,
            ].filter(Boolean)),
            el("span", { class: "msg-thread-snippet", text: (th.last_from_me ? `${t("msg_you_sent")} · ` : "") + th.last_message }),
          ])
        );
      });
    }

    async function loadThreads() {
      const res = await api.request("/api/messages/threads");
      chat.threads = res.threads;
      renderThreadList();
    }

    function bubble(m) {
      return el("div", { class: `msg-bubble ${m.mine ? "mine" : "theirs"}` }, [
        el("p", { text: m.body }),
        el("span", { class: "msg-time", text: when(m.created_at) }),
      ]);
    }

    function composer(onSend, disabledText) {
      if (disabledText) return notice(disabledText);
      const input = el("textarea", {
        class: "msg-input",
        rows: "2",
        maxlength: "2000",
        placeholder: t("msg_placeholder"),
        "aria-label": t("msg_placeholder"),
      });
      const feedback = el("div", { "aria-live": "polite" });
      const form = el("form", { class: "msg-composer" }, [
        input,
        el("button", { type: "submit", class: "btn btn-primary", text: t("msg_send") }),
      ]);
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const body = input.value.trim();
        if (!body) return;
        feedback.innerHTML = "";
        try {
          await onSend(body);
          input.value = "";
        } catch (err) {
          feedback.appendChild(notice(err.message, "error"));
        }
      });
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) form.requestSubmit();
      });
      return el("div", {}, [form, feedback]);
    }

    function backButton() {
      return el("button", {
        type: "button",
        class: "btn btn-ghost btn-sm msg-back",
        text: `← ${t("msg_back")}`,
        onClick: () => selectThread(null),
      });
    }

    // quiet = background refresh of the thread already on screen: only the messages change,
    // so a half-written reply and the keyboard focus are left alone.
    async function openThread(id, quiet = false) {
      const mySeq = ++chat.seq;
      try {
        const res = await api.request(`/api/messages/threads/${id}`);
        if (mySeq !== chat.seq) return;
        if (quiet && id === chat.openId && chat.messagesEl) {
          if (res.messages.length !== chat.lastCount) {
            const stick = nearBottom(chat.messagesEl);
            chat.messagesEl.replaceChildren(...res.messages.map(bubble));
            chat.lastCount = res.messages.length;
            if (stick) chat.messagesEl.scrollTop = chat.messagesEl.scrollHeight;
          }
          loadThreads().catch(() => {});
          refreshUnread().catch(() => {});
          return;
        }
        selectThread(id);
        chat.lastCount = res.messages.length;
        chat.messagesEl = el("div", { class: "msg-messages" }, res.messages.map(bubble));
        pane.innerHTML = "";
        pane.append(
          el("div", { class: "msg-pane-head" }, [backButton(), el("h2", { text: res.thread.with })]),
          chat.messagesEl,
          composer(async (body) => {
            await api.request(`/api/messages/threads/${id}/messages`, { method: "POST", body: JSON.stringify({ body }) });
            await openThread(id, true);
          }, res.thread.can_write ? "" : t("msg_cannot_write"))
        );
        chat.messagesEl.scrollTop = chat.messagesEl.scrollHeight;
        loadThreads().catch(() => {});
        refreshUnread().catch(() => {});
      } catch (err) {
        if (mySeq !== chat.seq) return;
        pane.innerHTML = "";
        pane.appendChild(notice(err.message, "error"));
      }
    }

    function openNew(target, name) {
      chat.openId = null;
      shell.classList.add("showing-thread");
      renderThreadList();
      pane.innerHTML = "";
      pane.append(
        el("div", { class: "msg-pane-head" }, [backButton(), el("h2", { text: t("msg_new_to").replace("{name}", name) })]),
        el("div", { class: "msg-messages" }),
        composer(async (body) => {
          const res = await api.request("/api/messages", { method: "POST", body: JSON.stringify({ ...target, body }) });
          await loadThreads();
          await openThread(res.thread_id);
        }, "")
      );
    }

    async function showTarget() {
      const threadId = Number(params.get("thread"));
      const universityId = Number(params.get("university"));
      const studentId = Number(params.get("student"));
      if (threadId) return openThread(threadId);
      if (universityId) {
        const existing = chat.threads.find((th) => th.university_id === universityId);
        if (existing) return openThread(existing.id);
        const res = await api.request(`/api/universities/${universityId}`);
        return openNew({ university_id: universityId }, res.university.name);
      }
      if (studentId) {
        const existing = chat.threads.find((th) => th.student_id === studentId);
        if (existing) return openThread(existing.id);
        return openNew({ student_id: studentId }, params.get("name") || `#${studentId}`);
      }
      pane.appendChild(el("p", { class: "msg-empty", text: t("msg_pick") }));
    }

    try {
      await loadThreads();
      await showTarget();
    } catch (err) {
      pane.appendChild(notice(err.message, "error"));
    }

    const timer = setInterval(() => {
      if (!pane.isConnected) {
        clearInterval(timer);
        return;
      }
      if (document.hidden) return;
      loadThreads().catch(logAsyncError);
      if (chat.openId) openThread(chat.openId, true).catch(logAsyncError);
    }, POLL_MS);
  }

  // ---- apply / contact actions in the university dialog -------------------------------------

  function closeUniversityModal() {
    const modal = document.getElementById("uni-detail-modal");
    if (modal) modal.remove();
  }

  function safeLink(raw) {
    try {
      const u = new URL(String(raw || "").trim());
      return u.protocol === "https:" || u.protocol === "http:" ? u : null;
    } catch {
      return null;
    }
  }

  // "How to apply": UniSup never sends anything to the school. The student applies on the
  // school's own channels, so this only points to them (official site, Parcoursup, admissions contact).
  function decorateUniversityDialog(body, uni) {
    if (!body || !uni) return;
    const link = safeLink(uni.website);
    const host = link ? link.hostname.replace(/^www\./, "") : "";
    // Some French schools only have their Parcoursup program page on file, not their own site.
    const psupPage = /(^|\.)parcoursup\.(gouv\.)?fr$/.test(host) ? link : null;
    const site = psupPage ? null : link;
    const onParcoursup = Boolean(psupPage) || (uni.parcoursup_formations || []).length > 0;
    const external = (href, text) => el("a", { href, target: "_blank", rel: "noopener noreferrer", text });
    const searchQuery = site ? `site:${host} admission contact` : `"${uni.name}" admission contact email`;
    const searchHref = `https://www.google.com/search?q=${encodeURIComponent(searchQuery)}`;

    const rows = [
      site ? el("li", {}, [el("span", { text: t("apply_site") }), el("strong", {}, external(site.href, host))]) : null,
      psupPage ? el("li", {}, [el("span", { text: t("apply_psup_page") }), el("strong", {}, external(psupPage.href, t("apply_psup_open")))]) : null,
      onParcoursup
        ? el("li", {}, [el("span", { text: t("apply_platform") }), el("strong", {}, external("https://www.parcoursup.gouv.fr/", "parcoursup.gouv.fr"))])
        : null,
      el("li", {}, [el("span", { text: t("apply_email") }), el("strong", {}, external(searchHref, site ? t("apply_email_find") : t("apply_email_search")))]),
    ].filter(Boolean);

    const slot = el("section", { class: "apply-box" }, [
      el("h3", { text: t("apply_how") }),
      el("p", { class: "apply-note", text: onParcoursup ? t("apply_note_parcoursup") : t("apply_note") }),
      el("ul", { class: "key-value-list apply-contacts" }, rows),
    ]);

    if (state.user && isStudent() && uni.school_available) {
      slot.appendChild(
        el("a", {
          href: `/messages?university=${uni.id}`,
          class: "btn btn-secondary",
          text: t("apply_contact"),
          onClick: (e) => {
            e.preventDefault();
            closeUniversityModal();
            app.navigate(`/messages?university=${uni.id}`);
          },
        })
      );
    }
    body.appendChild(slot);
  }

  // ---- admin console: the only place where school accounts are created ----------------------

  function randomPassword(length = 16) {
    // No 0/O/1/l/I: the admin reads this out or pastes it to someone else.
    const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
    const bytes = new Uint32Array(length);
    crypto.getRandomValues(bytes);
    return Array.from(bytes, (b) => alphabet[b % alphabet.length]).join("");
  }

  function buildAdminSchoolOptionBtn(u, picked, uniInput, uniList) {
    return el("button", {
      type: "button",
      class: "ob-auto-item",
      role: "option",
      onMouseDown: (e) => {
        e.preventDefault();
        picked.university = u;
        uniInput.value = u.name;
        uniList.hidden = true;
      },
    }, [el("span", { text: u.name }), el("span", { class: "brand-sub", text: place(u.city, u.country_code) })]);
  }

  async function refreshAdminSchoolSuggestions(text, picked, uniInput, uniList) {
    try {
      const res = await api.request(`/api/universities${query({ q: text, limit: 8 })}`);
      uniList.innerHTML = "";
      res.universities.forEach((u) => uniList.appendChild(buildAdminSchoolOptionBtn(u, picked, uniInput, uniList)));
      uniList.hidden = res.universities.length === 0;
    } catch (err) {
      console.warn("University autocomplete failed:", err);
      uniList.hidden = true;
    }
  }

  function renderAdminSchools(body) {
    const picked = { university: null };
    const feedback = el("div", { "aria-live": "polite" });
    const listSlot = el("div", { "aria-live": "polite" });
    const moreSlot = el("div", { class: "school-more" });

    const uniInput = el("input", {
      type: "text",
      id: "adm-school-uni",
      placeholder: t("adm_school_uni_ph"),
      autocomplete: "off",
      autocapitalize: "none",
      spellcheck: "false",
      required: true,
    });
    const uniList = el("div", { class: "ob-auto-list", role: "listbox", hidden: true });
    const emailInput = el("input", { type: "email", id: "adm-school-email", required: true, autocomplete: "off", autocapitalize: "none", spellcheck: "false" });
    const nameInput = el("input", { type: "text", id: "adm-school-name", autocomplete: "off", maxlength: "120" });
    const passwordInput = el("input", {
      type: "text",
      id: "adm-school-password",
      required: true,
      minlength: "10",
      autocomplete: "off",
      autocapitalize: "none",
      spellcheck: "false",
    });

    let uniTimer = null;
    uniInput.addEventListener("input", () => {
      picked.university = null;
      clearTimeout(uniTimer);
      const text = uniInput.value.trim();
      if (!text) {
        uniList.hidden = true;
        return;
      }
      uniTimer = setTimeout(() => {
        refreshAdminSchoolSuggestions(text, picked, uniInput, uniList).catch(logAsyncError);
      }, 200);
    });
    uniInput.addEventListener("blur", () => setTimeout(() => { uniList.hidden = true; }, 120));

    const view = { rows: [], total: 0, q: "", seq: 0 };

    function renderAccounts() {
      listSlot.innerHTML = "";
      if (view.rows.length === 0) {
        listSlot.appendChild(notice(t("adm_school_empty")));
      } else {
        listSlot.appendChild(
          el("div", { class: "results-table-wrap" }, [
            el("table", { class: "results-table" }, [
              el("thead", {}, el("tr", {}, ["col_university", "col_email", "col_contact", "col_created"].map((k) => el("th", { text: t(k) })))),
              el("tbody", {}, view.rows.map((a) =>
                el("tr", {}, [
                  el("td", {}, [
                    el("strong", { text: a.university.name }),
                    el("span", { class: "brand-sub", style: "display:block;", text: place(a.university.city, a.university.country_code) }),
                  ]),
                  el("td", { text: a.email }),
                  el("td", { text: a.full_name || "—" }),
                  el("td", { text: day(a.created_at) }),
                ])
              )),
            ]),
          ])
        );
      }
      moreSlot.innerHTML = "";
      if (view.rows.length < view.total) {
        moreSlot.appendChild(el("button", { type: "button", class: "btn btn-secondary", text: t("school_load_more"), onClick: () => loadAccounts(false) }));
      }
    }

    async function loadAccounts(reset) {
      if (reset) view.rows = [];
      const mySeq = ++view.seq;
      try {
        const res = await api.request(`/api/admin/schools${query({ q: view.q, limit: 25, offset: view.rows.length })}`);
        if (mySeq !== view.seq) return;
        view.rows = view.rows.concat(res.school_accounts);
        view.total = res.total_count;
        renderAccounts();
      } catch (err) {
        if (mySeq !== view.seq) return;
        listSlot.innerHTML = "";
        listSlot.appendChild(notice(err.message, "error"));
      }
    }

    function showCreated(account, password) {
      const login = `${account.email}\n${password}`;
      const copy = el("button", {
        type: "button",
        class: "btn btn-secondary btn-sm",
        text: t("adm_school_copy"),
        onClick: async () => {
          try {
            await navigator.clipboard.writeText(login);
            copy.textContent = t("adm_school_copied");
          } catch (err) {
            console.warn("Clipboard write failed:", err);
            copy.disabled = true;
          }
        },
      });
      feedback.innerHTML = "";
      feedback.appendChild(
        el("div", { class: "alert alert-success school-created" }, [
          el("p", { text: t("adm_school_created").replace("{name}", account.university) }),
          el("ul", { class: "key-value-list" }, [
            infoRow(t("adm_school_email"), account.email),
            infoRow(t("adm_school_password"), password),
          ]),
          copy,
        ])
      );
    }

    const form = el("form", { class: "form-grid", autocomplete: "off" }, [
      el("div", { class: "field ob-auto-wrap", style: "margin-top:0;" }, [
        el("label", { for: "adm-school-uni", text: t("adm_school_uni") }),
        uniInput,
        uniList,
      ]),
      el("div", { class: "form-row-2" }, [
        el("div", { class: "field" }, [el("label", { for: "adm-school-email", text: t("adm_school_email") }), emailInput]),
        el("div", { class: "field" }, [el("label", { for: "adm-school-name", text: t("adm_school_name") }), nameInput]),
      ]),
      el("div", { class: "field" }, [
        el("label", { for: "adm-school-password", text: t("adm_school_password") }),
        el("div", { class: "school-password-row" }, [
          passwordInput,
          el("button", {
            type: "button",
            class: "btn btn-secondary",
            text: t("adm_school_generate"),
            onClick: () => { passwordInput.value = randomPassword(); },
          }),
        ]),
        el("span", { class: "field-hint", text: t("adm_school_password_hint") }),
      ]),
      el("button", { type: "submit", class: "btn btn-primary", text: t("adm_school_create") }),
    ]);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      feedback.innerHTML = "";
      if (!picked.university) {
        feedback.appendChild(notice(t("adm_school_pick"), "error"));
        return;
      }
      const password = passwordInput.value;
      try {
        const res = await api.request("/api/admin/schools", {
          method: "POST",
          body: JSON.stringify({
            email: emailInput.value.trim(),
            password,
            full_name: nameInput.value.trim(),
            university_id: picked.university.id,
          }),
        });
        showCreated(res.school_account, password);
        form.reset();
        picked.university = null;
        await loadAccounts(true);
      } catch (err) {
        feedback.appendChild(notice(err.message, "error"));
      }
    });

    const search = el("input", {
      type: "search",
      class: "school-search",
      placeholder: t("adm_school_search"),
      "aria-label": t("adm_school_search"),
      autocomplete: "off",
      spellcheck: "false",
    });
    let searchTimer = null;
    search.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        view.q = search.value.trim();
        loadAccounts(true).catch(logAsyncError);
      }, 250);
    });

    body.append(
      el("div", { class: "panel" }, [el("h2", { style: "font-size:18px; margin:0 0 14px;", text: t("adm_school_title") }), form, feedback]),
      el("div", { class: "panel", style: "margin-top:20px;" }, [
        el("h2", { style: "font-size:18px; margin:0 0 14px;", text: t("adm_school_list") }),
        search,
        el("div", { style: "margin-top:14px;" }, [listSlot, moreSlot]),
      ])
    );
    loadAccounts(true).catch(logAsyncError);
  }

  globalThis.UniSupSchool = { syncNav, decorateUniversityDialog, renderAdminSchools, redirectAfterLogin: () => (isSchool() ? "/school" : null) };
  globalThis.UniSupRoutes = Object.assign(globalThis.UniSupRoutes || {}, {
    "/school": renderSchool,
    "/messages": renderMessages,
  });
})();
