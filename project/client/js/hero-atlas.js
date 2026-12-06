(function () {
  const SVG_NS = "http://www.w3.org/2000/svg";

  function project(lon, lat) {
    // Zoomed on Western Europe: Ireland/Iberia to the Alps, east of ~19°E falls off-canvas
    const x = 600 + (lon + 11) * 20;
    const y = 580 - (lat - 35.5) * 23;
    return [Math.round(x * 10) / 10, Math.round(y * 10) / 10];
  }

  function polyPath(coords) {
    return (
      coords
        .map((pt, i) => {
          const [x, y] = project(pt[0], pt[1]);
          return `${i === 0 ? "M" : "L"}${x},${y}`;
        })
        .join(" ") + " Z"
    );
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v !== null && v !== undefined) node.setAttribute(k, String(v));
      });
    }
    return node;
  }

  const LANDMASSES = [
    // Mainland Europe
    [
      [-5.4, 36.0], [-6.3, 36.6], [-9.0, 37.0], [-9.5, 38.7], [-8.9, 41.1],
      [-9.3, 43.0], [-7.0, 43.6], [-2.0, 43.3], [-1.5, 44.5], [-1.2, 46.2],
      [-4.7, 48.4], [-1.9, 48.7], [-1.9, 49.7], [0.1, 49.5], [1.6, 50.9],
      [3.2, 51.4], [4.5, 52.5], [6.9, 53.5], [8.6, 54.0], [8.1, 57.1],
      [10.6, 57.7], [10.3, 55.4], [9.9, 54.4], [11.0, 54.0], [14.2, 53.9],
      [18.6, 54.4], [21.1, 55.7], [24.1, 57.0], [24.7, 59.4], [28.0, 59.9],
      [30.5, 57.5], [30.8, 52.0], [30.2, 46.5], [28.6, 44.2], [28.0, 42.0],
      [29.0, 41.1], [26.2, 40.9], [23.8, 40.5], [22.9, 39.2], [24.0, 38.0],
      [23.1, 36.5], [21.6, 37.0], [21.0, 39.0], [19.4, 41.3], [16.0, 43.5],
      [13.8, 45.6], [12.3, 45.4], [12.6, 44.1], [16.1, 41.9], [18.4, 40.1],
      [16.6, 39.5], [15.7, 38.0], [15.8, 39.8], [13.9, 40.9], [12.2, 41.8],
      [10.3, 43.5], [8.9, 44.4], [7.5, 43.8], [5.3, 43.3], [3.2, 42.4],
      [2.2, 41.4], [0.6, 40.7], [-0.4, 39.4], [-0.7, 37.6], [-2.4, 36.8],
    ],
    // Scandinavia and Finland
    [
      [5.3, 59.0], [5.0, 61.8], [8.5, 63.6], [13.5, 64.5], [22.0, 64.5],
      [29.8, 64.5], [30.5, 61.5], [27.5, 60.5], [22.0, 60.4], [21.3, 63.0],
      [19.0, 64.0], [17.5, 61.5], [18.4, 59.3], [16.2, 56.8], [13.0, 55.4],
      [11.9, 57.7], [10.6, 59.9], [8.2, 58.1],
    ],
    // Great Britain
    [
      [-5.7, 50.1], [-3.0, 51.4], [-5.2, 51.9], [-3.1, 53.4], [-4.9, 55.0],
      [-5.8, 57.5], [-3.1, 58.6], [-2.1, 57.2], [-1.4, 55.0], [0.2, 53.6],
      [1.7, 52.5], [1.4, 51.1], [-1.5, 50.7], [-3.5, 50.4],
    ],
    // Ireland
    [
      [-10.2, 51.8], [-9.8, 53.5], [-8.4, 54.6], [-6.2, 55.2],
      [-5.9, 53.4], [-6.4, 52.2], [-8.5, 51.7],
    ],
    // Sicily, Sardinia, Corsica
    [[12.4, 38.0], [15.6, 38.2], [15.1, 36.7], [13.5, 37.2]],
    [[8.2, 41.1], [9.7, 41.2], [9.6, 39.2], [8.4, 39.0]],
    [[9.4, 43.0], [9.5, 41.4], [8.6, 42.1]],
  ];

  const HUBS = [
    { id: "paris", city: "Paris", code: "FR", count: "420+", lon: 2.35, lat: 48.85, tone: "blue", featured: true },
    { id: "munich", city: "Munich", code: "DE", count: "95+", lon: 11.58, lat: 48.14, tone: "green", featured: true },
    { id: "bologna", city: "Bologna", code: "IT", count: "110+", lon: 11.34, lat: 44.49, tone: "blue" },
    { id: "amsterdam", city: "Amsterdam", code: "NL", count: "84+", lon: 4.9, lat: 52.37, tone: "green", featured: true },
    { id: "stockholm", city: "Stockholm", code: "SE", count: "68+", lon: 18.07, lat: 59.33, tone: "blue" },
    { id: "zurich", city: "Zurich", code: "CH", count: "52+", lon: 8.54, lat: 47.37, tone: "green", featured: true },
    { id: "madrid", city: "Madrid", code: "ES", count: "145+", lon: -3.7, lat: 40.42, tone: "blue", featured: true },
    { id: "vienna", city: "Vienna", code: "AT", count: "76+", lon: 16.37, lat: 48.21, tone: "green" },
    { id: "warsaw", city: "Warsaw", code: "PL", count: "90+", lon: 21.01, lat: 52.23, tone: "blue" },
    { id: "copenhagen", city: "Copenhagen", code: "DK", count: "48+", lon: 12.57, lat: 55.68, tone: "green" },
    { id: "berlin", city: "Berlin", code: "DE", count: "118+", lon: 13.4, lat: 52.52, tone: "blue" },
    { id: "lisbon", city: "Lisbon", code: "PT", count: "62+", lon: -9.14, lat: 38.72, tone: "blue", featured: true },
    { id: "barcelona", city: "Barcelona", code: "ES", count: "88+", lon: 2.17, lat: 41.39, tone: "green", featured: true },
    { id: "dublin", city: "Dublin", code: "IE", count: "44+", lon: -6.26, lat: 53.35, tone: "blue", featured: true },
    { id: "london", city: "London", code: "UK", count: "190+", lon: -0.13, lat: 51.51, tone: "blue", featured: true },
    { id: "edinburgh", city: "Edinburgh", code: "UK", count: "38+", lon: -3.19, lat: 55.95, tone: "green" },
    { id: "lyon", city: "Lyon", code: "FR", count: "105+", lon: 4.83, lat: 45.76, tone: "green", featured: true },
    { id: "toulouse", city: "Toulouse", code: "FR", count: "74+", lon: 1.44, lat: 43.6, tone: "blue" },
    { id: "leuven", city: "Leuven", code: "BE", count: "58+", lon: 4.7, lat: 50.88, tone: "blue", featured: true },
    { id: "milan", city: "Milan", code: "IT", count: "92+", lon: 9.19, lat: 45.46, tone: "blue", featured: true },
    { id: "rome", city: "Rome", code: "IT", count: "104+", lon: 12.5, lat: 41.9, tone: "green" },
    { id: "prague", city: "Prague", code: "CZ", count: "64+", lon: 14.44, lat: 50.08, tone: "green" },
    { id: "helsinki", city: "Helsinki", code: "FI", count: "42+", lon: 24.94, lat: 60.17, tone: "green" },
    { id: "athens", city: "Athens", code: "GR", count: "54+", lon: 23.73, lat: 37.98, tone: "blue" },
  ];

  const ROUTES = [
    ["paris", "london"],
    ["paris", "amsterdam"],
    ["paris", "zurich"],
    ["paris", "madrid"],
    ["paris", "lyon"],
    ["amsterdam", "berlin"],
    ["london", "dublin"],
    ["madrid", "lisbon"],
    ["madrid", "barcelona"],
    ["lyon", "milan"],
    ["zurich", "munich"],
    ["zurich", "milan"],
    ["milan", "bologna"],
    ["bologna", "rome"],
    ["munich", "vienna"],
    ["munich", "berlin"],
    ["berlin", "warsaw"],
    ["berlin", "copenhagen"],
    ["berlin", "prague"],
    ["prague", "vienna"],
    ["copenhagen", "stockholm"],
    ["stockholm", "helsinki"],
    ["vienna", "athens"],
  ];

  let activeCleanup = null;

  function destroy() {
    if (activeCleanup) {
      activeCleanup();
      activeCleanup = null;
    }
  }

  function arcPath(a, b) {
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const dist = Math.hypot(dx, dy);
    const lift = Math.min(48, Math.max(16, dist * 0.22));
    const mx = (a.x + b.x) / 2 - (dy / (dist || 1)) * lift * 0.35;
    const my = (a.y + b.y) / 2 - lift;
    return `M${a.x},${a.y} Q${Math.round(mx * 10) / 10},${Math.round(my * 10) / 10} ${b.x},${b.y}`;
  }

  function mount(heroEl) {
    destroy();
    if (!heroEl) return null;

    const wrap = document.createElement("div");
    wrap.className = "hero-atlas";
    wrap.setAttribute("aria-hidden", "true");

    const svg = svgEl("svg", {
      class: "hero-atlas-svg",
      viewBox: "0 0 1200 600",
      preserveAspectRatio: "xMidYMid slice",
      fill: "none",
    });

    const graticuleG = svgEl("g", { class: "atlas-graticule" });
    [-10, 0, 10, 20, 30].forEach((lon) => {
      const [x1, y1] = project(lon, 34);
      const [x2, y2] = project(lon, 66);
      graticuleG.appendChild(svgEl("line", { x1, y1, x2, y2 }));
    });
    [40, 45, 50, 55, 60].forEach((lat) => {
      const [x1, y1] = project(-12, lat);
      const [x2, y2] = project(32, lat);
      graticuleG.appendChild(svgEl("line", { x1, y1, x2, y2 }));
      const label = svgEl("text", { x: 1178, y: y1 - 5, class: "atlas-coord-label", "text-anchor": "end" });
      label.textContent = `${lat}°N`;
      graticuleG.appendChild(label);
    });

    const landG = svgEl("g", { class: "atlas-land" });
    LANDMASSES.forEach((poly) => {
      landG.appendChild(svgEl("path", { d: polyPath(poly), class: "atlas-land-shape" }));
    });

    const hubById = {};
    HUBS.forEach((h, i) => {
      const [x, y] = project(h.lon, h.lat);
      hubById[h.id] = { ...h, x, y, idx: i };
    });

    const routesG = svgEl("g", { class: "atlas-routes" });
    const routeNodes = [];
    ROUTES.forEach(([fromId, toId], i) => {
      const a = hubById[fromId];
      const b = hubById[toId];
      if (!a || !b) return;
      const d = arcPath(a, b);
      const path = svgEl("path", {
        d,
        class: "atlas-route",
        "data-from": fromId,
        "data-to": toId,
        style: `--route-delay: ${140 + i * 38}ms`,
      });
      routesG.appendChild(path);
      routeNodes.push({ path, from: fromId, to: toId });
    });

    const pinsG = svgEl("g", { class: "atlas-pins" });
    const pinNodes = {};
    Object.values(hubById).forEach((hub) => {
      const g = svgEl("g", {
        class: `atlas-pin atlas-pin-${hub.tone}`,
        transform: `translate(${hub.x}, ${hub.y})`,
        "data-hub": hub.id,
        style: `--pin-delay: ${80 + hub.idx * 36}ms`,
      });

      const body = svgEl("g", { class: "atlas-pin-body" });
      body.appendChild(svgEl("path", { d: "M -4.5,0 H 4.5 M 0,-2.5 V 2.5", class: "atlas-pin-cross" }));
      body.appendChild(
        svgEl("rect", {
          x: -9,
          y: -9,
          width: 18,
          height: 18,
          transform: "rotate(45)",
          class: "atlas-pin-reticle",
        })
      );
      body.appendChild(
        svgEl("path", {
          d: "M 0,-1 C -3.8,-6.5 -7.5,-10.5 -7.5,-14.8 A 7.5,7.5 0 1 1 7.5,-14.8 C 7.5,-10.5 3.8,-6.5 0,-1 Z",
          class: "atlas-pin-drop",
        })
      );
      body.appendChild(
        svgEl("rect", {
          x: -2.2,
          y: -17,
          width: 4.4,
          height: 4.4,
          transform: "rotate(45 0 -14.8)",
          class: "atlas-pin-aperture",
        })
      );

      g.appendChild(body);
      pinsG.appendChild(g);
      pinNodes[hub.id] = g;
    });

    svg.append(graticuleG, landG, routesG, pinsG);

    const hud = document.createElement("div");
    hud.className = "hero-atlas-hud";
    hud.setAttribute("aria-hidden", "true");

    const callout = document.createElement("div");
    callout.className = "atlas-callout";
    const calloutCity = document.createElement("strong");
    calloutCity.className = "atlas-callout-city";
    const calloutMeta = document.createElement("span");
    calloutMeta.className = "atlas-callout-meta tabular";
    callout.append(calloutCity, calloutMeta);
    hud.appendChild(callout);

    wrap.append(svg);
    heroEl.insertBefore(wrap, heroEl.firstChild);
    const vignette = heroEl.querySelector(".hero-vignette");
    if (vignette && vignette.nextSibling) {
      heroEl.insertBefore(hud, vignette.nextSibling);
    } else {
      heroEl.appendChild(hud);
    }

    const featured = HUBS.filter((h) => h.featured).map((h) => hubById[h.id]);
    let focusIdx = 0;
    let timerId = null;
    const reduceMotion = globalThis.matchMedia && globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function positionCallout(hub) {
      const w = heroEl.clientWidth || 1200;
      const h = heroEl.clientHeight || 520;
      const scale = Math.max(w / 1200, h / 600);
      const ox = (w - 1200 * scale) / 2;
      const oy = (h - 600 * scale) / 2;
      const px = ox + hub.x * scale;
      const py = oy + hub.y * scale;
      const flipLeft = px > w - 190;
      const flipDown = py < 56;

      callout.style.left = `${px.toFixed(1)}px`;
      callout.style.top = `${py.toFixed(1)}px`;
      callout.classList.toggle("is-left", flipLeft);
      callout.classList.toggle("is-down", flipDown);
    }

    function setActiveHub(idx) {
      const hub = featured[idx % featured.length];
      if (!hub) return;

      Object.entries(pinNodes).forEach(([id, node]) => {
        node.classList.toggle("is-active", id === hub.id);
      });
      routeNodes.forEach(({ path, from, to }) => {
        path.classList.toggle("is-active", from === hub.id || to === hub.id);
      });

      callout.classList.remove("is-visible");
      requestAnimationFrame(() => {
        const ew = hub.lon >= 0 ? "E" : "W";
        calloutCity.textContent = `${hub.city} · ${hub.code}`;
        calloutMeta.textContent = `${hub.count} · ${hub.lat.toFixed(1)}°N ${Math.abs(hub.lon).toFixed(1)}°${ew}`;
        callout.classList.toggle("is-green", hub.tone === "green");
        positionCallout(hub);
        requestAnimationFrame(() => {
          callout.classList.add("is-visible");
        });
      });
    }

    function onResize() {
      const hub = featured[focusIdx % featured.length];
      if (hub) positionCallout(hub);
    }
    globalThis.addEventListener("resize", onResize, { passive: true });

    setActiveHub(0);

    if (!reduceMotion) {
      timerId = globalThis.setInterval(() => {
        if (document.hidden) return;
        focusIdx = (focusIdx + 1) % featured.length;
        setActiveHub(focusIdx);
      }, 2800);
    }

    activeCleanup = function cleanup() {
      if (timerId) globalThis.clearInterval(timerId);
      globalThis.removeEventListener("resize", onResize);
    };

    return activeCleanup;
  }

  globalThis.UniSupHeroAtlas = { mount, destroy };
})();
