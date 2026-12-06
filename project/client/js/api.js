window.UniSupApi = (function () {
  const TOKEN_KEY = "unisup_token";
  const LANG_KEY = "unisup_lang";
  const EU_LANGS = new Set([
    "bg", "cs", "da", "de", "el", "en", "es", "et",
    "fi", "fr", "ga", "hr", "hu", "it", "lt", "lv",
    "mt", "nl", "pl", "pt", "ro", "sk", "sl", "sv",
  ]);

  function readStorage(key) {
    try {
      return localStorage.getItem(key) || "";
    } catch (_) {
      return "";
    }
  }

  function writeStorage(key, value) {
    try {
      if (value) localStorage.setItem(key, value);
      else localStorage.removeItem(key);
    } catch (_) { /* storage blocked */ }
  }

  function getToken() {
    return readStorage(TOKEN_KEY);
  }

  function setToken(token) {
    writeStorage(TOKEN_KEY, token);
  }

  function getLang() {
    const saved = readStorage(LANG_KEY) || "en";
    return EU_LANGS.has(saved) ? saved : "en";
  }

  function setLang(lang) {
    const code = String(lang || "en").toLowerCase().slice(0, 2);
    const safe = EU_LANGS.has(code) ? code : "en";
    writeStorage(LANG_KEY, safe);
    if (typeof document !== "undefined") {
      document.documentElement.lang = safe;
    }
  }

  async function request(path, options = {}) {
    const headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    const token = getToken();
    if (token) {
      headers.Authorization = "Bearer " + token;
    }
    const sep = path.includes("?") ? "&" : "?";
    const url = path + sep + "lang=" + encodeURIComponent(getLang());
    const resp = await fetch(url, Object.assign({}, options, { headers }));
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const err = new Error(data.error || ("HTTP " + resp.status));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  return { getToken, setToken, getLang, setLang, request };
})();
