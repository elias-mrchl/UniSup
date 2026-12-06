window.UniSupTheme = (function () {
  const THEME_KEY = "unisup_theme";
  const listeners = new Set();
  let currentTheme = "dark";

  function normalize(mode) {
    return mode === "light" ? "light" : "dark";
  }

  function getTheme() {
    try {
      return localStorage.getItem(THEME_KEY) === "light" ? "light" : "dark";
    } catch {
      return currentTheme;
    }
  }

  function applyTheme(mode) {
    const safe = normalize(mode);
    currentTheme = safe;
    if (typeof document !== "undefined" && document.documentElement) {
      document.documentElement.setAttribute("data-theme", safe);
      document.documentElement.style.colorScheme = safe;
    }
    return safe;
  }

  function setTheme(mode) {
    const safe = normalize(mode);
    try {
      localStorage.setItem(THEME_KEY, safe);
    } catch {
      // Storage may be blocked in restricted browsing contexts.
    }
    applyTheme(safe);
    Array.from(listeners).forEach((fn) => {
      try {
        fn(safe);
      } catch {
        // Ignore subscriber errors so remaining listeners still run.
      }
    });
    return safe;
  }

  function toggleTheme() {
    const next = getTheme() === "dark" ? "light" : "dark";
    setTheme(next);
    return next;
  }

  function onChange(fn) {
    if (typeof fn !== "function") {
      return function () {};
    }
    listeners.add(fn);
    return function () {
      listeners.delete(fn);
    };
  }

  applyTheme(getTheme());

  return {
    THEME_KEY,
    getTheme,
    applyTheme,
    setTheme,
    toggleTheme,
    onChange,
  };
})();
