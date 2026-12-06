// Animation switch in the menu: the page stays usable without motion, and the choice is remembered.
(function () {
  const KEY = "unisup_motion";
  const root = document.documentElement;

  function isOff() {
    return root.getAttribute("data-motion") === "off";
  }

  function label() {
    return `Animations · ${isOff() ? "OFF" : "ON"}`;
  }

  function mount() {
    const settings = document.querySelector(".drawer-settings");
    if (!settings || document.getElementById("motion-toggle")) return;
    const button = document.createElement("button");
    button.type = "button";
    button.id = "motion-toggle";
    button.className = "btn btn-secondary btn-sm motion-toggle";
    button.setAttribute("aria-pressed", String(!isOff()));
    button.textContent = label();
    button.addEventListener("click", () => {
      if (isOff()) {
        root.removeAttribute("data-motion");
        try { localStorage.setItem(KEY, "on"); } catch (_) { /* storage blocked */ }
      } else {
        root.setAttribute("data-motion", "off");
        try { localStorage.setItem(KEY, "off"); } catch (_) { /* storage blocked */ }
      }
      button.setAttribute("aria-pressed", String(!isOff()));
      button.textContent = label();
    });
    settings.appendChild(button);
  }

  // Split the hero title into words so they can rise one by one (see brand.css).
  function splitTitle() {
    const title = document.querySelector(".hero h1");
    if (!title || title.dataset.split) return;
    const text = title.textContent.trim();
    title.dataset.split = "1";
    title.setAttribute("aria-label", text);
    title.textContent = "";
    text.split(/\s+/).forEach((word, i) => {
      const outer = document.createElement("span");
      outer.className = "w";
      outer.setAttribute("aria-hidden", "true");
      const inner = document.createElement("span");
      inner.style.setProperty("--i", String(i));
      const at = word.indexOf("UniSup");
      if (at >= 0) {
        // Keep the product name in the brand blue after the split.
        const name = document.createElement("span");
        name.className = "brand-word";
        name.textContent = "UniSup";
        inner.append(word.slice(0, at), name, word.slice(at + 6));
      } else {
        inner.textContent = word;
      }
      outer.appendChild(inner);
      title.appendChild(outer);
      title.appendChild(document.createTextNode(" "));
    });
  }

  function mountAll() {
    mount();
    splitTitle();
  }

  let mountQueued = false;
  function scheduleMountAll() {
    if (mountQueued) return;
    mountQueued = true;
    requestAnimationFrame(() => {
      mountQueued = false;
      mountAll();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    mountAll();
    new MutationObserver(scheduleMountAll).observe(document.body, { childList: true, subtree: true });
  });
  if (document.readyState !== "loading") mountAll();
})();
