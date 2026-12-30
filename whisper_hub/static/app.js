/* Whisper Hub dashboard — vanilla JS, no build step. */
(() => {
  "use strict";

  /* ---------------------------------------------------------------- icons */

  const SVG = (inner) =>
    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;

  const ICONS = {
    mic: SVG('<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><path d="M12 19v3"/>'),
    stop: SVG('<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" stroke="none"/>'),
    search: SVG('<circle cx="11" cy="11" r="7.5"/><path d="m21 21-4.3-4.3"/>'),
    copy: SVG('<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>'),
    check: SVG('<path d="M20 6 9 17l-5-5"/>'),
    x: SVG('<path d="M18 6 6 18"/><path d="m6 6 12 12"/>'),
    plus: SVG('<path d="M12 5v14"/><path d="M5 12h14"/>'),
    chevron: SVG('<path d="m9 18 6-6-6-6"/>'),
    phone: SVG('<rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/>'),
    tablet: SVG('<rect x="4" y="2" width="16" height="20" rx="2.5"/><path d="M11 18h2"/>'),
    portable: SVG('<path d="M4 16V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v11"/><path d="M2 16h20"/><path d="M2 16v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2"/>'),
    monitor: SVG('<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/>'),
    globe: SVG('<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19"/><path d="M12 2.5a15 15 0 0 1 4 9.5 15 15 0 0 1-4 9.5 15 15 0 0 1-4-9.5 15 15 0 0 1 4-9.5Z"/>'),
    terminal: SVG('<polyline points="4 17 10 11 4 5"/><path d="M12 19h8"/>'),
    key: SVG('<circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/>'),
    qr: SVG('<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3z"/><path d="M21 14v3"/><path d="M14 21h7"/>'),
    edit: SVG('<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>'),
    trash: SVG('<path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M10 11v6"/><path d="M14 11v6"/>'),
    refresh: SVG('<path d="M3 12a9 9 0 0 1 15.3-6.4L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15.3 6.4L3 16"/><path d="M3 21v-5h5"/>'),
    sun: SVG('<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.9 4.9 1.4 1.4"/><path d="m17.7 17.7 1.4 1.4"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m4.9 19.1 1.4-1.4"/><path d="m17.7 6.3 1.4-1.4"/>'),
    moon: SVG('<path d="M21 12.8A8.5 8.5 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/>'),
    auto: SVG('<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 22h8"/><path d="M12 18v4"/>'),
    logout: SVG('<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><path d="M21 12H9"/>'),
    devices: SVG('<rect x="2" y="4" width="14" height="11" rx="2"/><path d="M6 20h6"/><rect x="17" y="9" width="5" height="11" rx="1.5"/>'),
    shield: SVG('<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>'),
    clock: SVG('<circle cx="12" cy="12" r="9.5"/><polyline points="12 7 12 12 15 14"/>'),
    sparkles: SVG('<path d="m12 3 2.1 5.9L20 11l-5.9 2.1L12 19l-2.1-5.9L4 11l5.9-2.1Z"/><path d="M19 3v4"/><path d="M21 5h-4"/>'),
    upload: SVG('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><path d="M12 3v12"/>'),
    alert: SVG('<circle cx="12" cy="12" r="9.5"/><path d="M12 7.5v5"/><path d="M12 16.5h.01"/>'),
    lock: SVG('<rect x="3" y="10" width="18" height="11" rx="2"/><path d="M7 10V7a5 5 0 0 1 10 0v3"/>'),
    arrow: SVG('<path d="M7 17 17 7"/><path d="M7 7h10v10"/>'),
    history: SVG('<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>'),
    inbox: SVG('<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.5 5h13l3.5 7v5a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-5Z"/>'),
    wifi: SVG('<path d="M5 12.5a10 10 0 0 1 14 0"/><path d="M8.5 16a5 5 0 0 1 7 0"/><path d="M12 19.5h.01"/>'),
    waveform: SVG('<path d="M3 12h2M7 8v8M11 4v16M15 7v10M19 10v4M21 12h0"/>'),
    text: SVG('<path d="M4 6h16"/><path d="M4 12h16"/><path d="M4 18h10"/>'),
    gauge: SVG('<path d="m12 14 4-4"/><path d="M3.3 17a10 10 0 1 1 17.4 0"/>'),
    book: SVG('<path d="M4 19.5V5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2Z"/><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H19"/>'),
    headphones: SVG('<path d="M3 14v-2a9 9 0 0 1 18 0v2"/><rect x="2" y="14" width="5" height="7" rx="2"/><rect x="17" y="14" width="5" height="7" rx="2"/>'),
    star: SVG('<path d="m12 2.8 2.8 5.8 6.3.9-4.6 4.4 1.1 6.3L12 17.2l-5.6 3 1.1-6.3L2.9 9.5l6.3-.9Z"/>'),
    "star-filled": SVG('<path fill="currentColor" d="m12 2.8 2.8 5.8 6.3.9-4.6 4.4 1.1 6.3L12 17.2l-5.6 3 1.1-6.3L2.9 9.5l6.3-.9Z"/>'),
    tag: SVG('<path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8Z"/><circle cx="7.5" cy="7.5" r="1.5"/>'),
    download: SVG('<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><path d="M12 15V3"/>'),
    bolt: SVG('<path d="M13 2 4 14h7l-1 8 9-12h-7Z"/>'),
    send: SVG('<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>'),
    file: SVG('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/>'),
    folder: SVG('<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>'),
    bell: SVG('<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>'),
    link: SVG('<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>'),
  };

  function icon(name, extraClass = "") {
    const span = document.createElement("span");
    span.className = "icon" + (extraClass ? " " + extraClass : "");
    span.innerHTML = ICONS[name] || ICONS.sparkles;
    return span;
  }

  function hydrateIcons(root = document) {
    root.querySelectorAll("[data-icon]").forEach((node) => {
      node.innerHTML = ICONS[node.dataset.icon] || "";
    });
  }

  const DEVICE_ICONS = {
    iphone: "phone",
    ipad: "tablet",
    mac: "portable",
    windows: "monitor",
    linux: "terminal",
    android: "phone",
    web: "globe",
    other: "devices",
  };

  const KIND_LABELS = {
    iphone: "iPhone",
    ipad: "iPad",
    mac: "Mac",
    windows: "Windows",
    linux: "Linux",
    android: "Android",
    web: "Web browser",
    other: "Other device",
  };

  /* ---------------------------------------------------------------- dom helpers */

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  function append(parent, ...children) {
    for (const child of children.flat(Infinity)) {
      if (child === null || child === undefined || child === false) continue;
      parent.append(child.nodeType ? child : document.createTextNode(String(child)));
    }
    return parent;
  }

  function h(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key === "html") node.innerHTML = value; // trusted: static icons / server QR SVG
      else if (key === "dataset") Object.assign(node.dataset, value);
      else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2), value);
      else if (value === true) node.setAttribute(key, "");
      else node.setAttribute(key, value);
    }
    append(node, ...children);
    return node;
  }

  function replace(parent, ...children) {
    parent.replaceChildren();
    append(parent, ...children);
  }

  const state = {
    authenticated: false,
    view: "overview",
    devices: [],
    stats: null,
    setup: null,
    recent: [],
    recentFilter: "all",
    history: { items: [], cursor: null, q: "", deviceId: "", tag: "", starred: false, loading: false, loaded: false, seq: 0, rendered: 0, selecting: false, selected: new Set() },
    tags: [],
    jobs: [],
    jobsTimer: null,
    destinations: null,
    pair: null,
    record: null,
    refreshTimer: null,
    pairTimer: null,
    pairClock: null,
    searchTimer: null,
    modalCleanup: null,
    overlays: [],
    modalSticky: false,
    clockSkew: 0,
    settings: null,
    cleanupForm: null,
    modelStatus: null,
    modelTimer: null,
    wizard: null,
  };

  /* ---------------------------------------------------------------- api / toast / copy */

  const API_TIMEOUT_MS = 15000;
  const API_LONG_TIMEOUT_MS = 120000;

  // `timeout` is in milliseconds; uploads and the cleanup test get the long default.
  async function api(path, { method = "GET", body, form, timeout } = {}) {
    const options = { method, credentials: "same-origin", headers: { Accept: "application/json" } };
    if (form) options.body = form;
    else if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    const limit = timeout || (form ? API_LONG_TIMEOUT_MS : API_TIMEOUT_MS);
    const controller = new AbortController();
    options.signal = controller.signal;
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, limit);
    try {
      let response;
      let payload = null;
      try {
        response = await fetch(path, options);
        const type = response.headers.get("content-type") || "";
        if (type.includes("application/json")) {
          payload = await response.json().catch(() => null);
        } else {
          payload = await response.text();
        }
      } catch (error) {
        const failure = new Error(
          timedOut
            ? `The server did not answer within ${Math.round(limit / 1000)} seconds. Check the connection and try again.`
            : "Network error. Is the server still running?"
        );
        failure.timeout = timedOut;
        failure.network = !timedOut;
        throw failure;
      }
      const serverDate = Date.parse(response.headers.get("date") || "");
      if (!Number.isNaN(serverDate)) state.clockSkew = serverDate - Date.now();
      if (!response.ok) {
        if (response.status === 401 && state.authenticated) {
          showLogin("Your session expired. Sign in again.");
        }
        const message =
          (payload && payload.error && payload.error.message) ||
          (typeof payload === "string" && payload) ||
          `Request failed (${response.status}).`;
        const error = new Error(message);
        error.status = response.status;
        error.code = payload && payload.error && payload.error.code;
        error.type = payload && payload.error && payload.error.type;
        throw error;
      }
      return payload;
    } finally {
      clearTimeout(timer);
    }
  }

  // Server time, corrected for the browser clock being off (the Date header of the last response).
  function serverNow() {
    return Date.now() + state.clockSkew;
  }

  // Repeats of the same message extend the visible toast instead of stacking copies.
  const activeToasts = new Map();

  function toast(message, tone = "success") {
    const region = $("#toast-region");
    const key = `${tone}|${message}`;
    const lifetime = tone === "error" ? 6000 : 2800;
    const existing = activeToasts.get(key);
    if (existing && existing.node.isConnected) {
      clearTimeout(existing.timer);
      existing.node.classList.remove("leaving");
      existing.timer = setTimeout(existing.dismiss, lifetime);
      return;
    }
    const node = h(
      "div",
      tone === "error" ? { class: "toast error", role: "alert" } : { class: `toast ${tone}`, role: "status" },
      icon(tone === "error" ? "alert" : "check"),
      h("span", { text: message })
    );
    const entry = { node, timer: null, dismiss: null };
    entry.dismiss = () => {
      activeToasts.delete(key);
      node.classList.add("leaving");
      setTimeout(() => node.remove(), 220);
    };
    entry.timer = setTimeout(entry.dismiss, lifetime);
    activeToasts.set(key, entry);
    region.append(node);
  }

  async function copyText(text, message = "Copied") {
    if (window.isSecureContext && navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        toast(message);
        return;
      } catch (error) {
        /* fall through to the legacy path */
      }
    }
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.setAttribute("aria-hidden", "true");
    area.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0";
    document.body.append(area);
    area.select();
    area.setSelectionRange(0, text.length);
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (error) {
      ok = false;
    }
    area.remove();
    if (ok) toast(message);
    else toast("Copy failed — select the text manually.", "error");
  }

  /* ---------------------------------------------------------------- time / language */

  function parseDate(value) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  // One Intl formatter per shape, built once. Constructing a formatter inside
  // toLocaleString per row is a measurable cost on long histories.
  const ABS_TIME_FORMAT = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
  const CLOCK_FORMAT = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" });
  const SHORT_DATE_FORMAT = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" });
  const SHORT_DATE_YEAR_FORMAT = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" });
  const WEEKDAY_FORMAT = new Intl.DateTimeFormat(undefined, { weekday: "long" });
  const LONG_DATE_FORMAT = new Intl.DateTimeFormat(undefined, { month: "long", day: "numeric", year: "numeric" });

  function absoluteTime(value) {
    const date = parseDate(value);
    if (!date) return value || "—";
    return ABS_TIME_FORMAT.format(date);
  }

  function clockTime(value) {
    const date = parseDate(value);
    if (!date) return "";
    return CLOCK_FORMAT.format(date);
  }

  function relativeTime(value) {
    const date = parseDate(value);
    if (!date) return "never";
    const seconds = Math.round((Date.now() - date.getTime()) / 1000);
    if (seconds < 45) return "just now";
    if (seconds < 90) return "1 min ago";
    const minutes = Math.round(seconds / 60);
    if (minutes < 60) return `${minutes} min ago`;
    const hours = Math.round(minutes / 60);
    if (hours < 24) return `${hours} hr ago`;
    const days = Math.round(hours / 24);
    if (days === 1) return "yesterday";
    if (days < 7) return `${days} days ago`;
    const format = date.getFullYear() === new Date().getFullYear() ? SHORT_DATE_FORMAT : SHORT_DATE_YEAR_FORMAT;
    return format.format(date);
  }

  function dayKey(value) {
    const date = parseDate(value) || new Date();
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
  }

  function dayLabel(value) {
    const date = parseDate(value);
    if (!date) return "Unknown day";
    const today = new Date();
    const startToday = new Date(today.getFullYear(), today.getMonth(), today.getDate());
    const startDay = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    const days = Math.round((startToday - startDay) / 86400000);
    if (days === 0) return "Today";
    if (days === 1) return "Yesterday";
    if (days > 1 && days < 7) return WEEKDAY_FORMAT.format(date);
    return LONG_DATE_FORMAT.format(date);
  }

  let languageNames = null;
  try {
    languageNames = new Intl.DisplayNames(["en"], { type: "language" });
  } catch (error) {
    languageNames = null;
  }

  function languageLabel(code) {
    if (!code) return "Unknown";
    let name = code;
    if (languageNames) {
      try {
        name = languageNames.of(code) || code;
      } catch (error) {
        name = code;
      }
    }
    return name.charAt(0).toUpperCase() + name.slice(1);
  }

  function languageSummary(item) {
    const name = languageLabel(item.detected_language);
    return item.task === "translate" ? `${name} → English` : name;
  }

  function formatDuration(seconds) {
    if (seconds === null || seconds === undefined) return "—";
    return seconds < 10 ? `${seconds.toFixed(1)} s` : `${Math.round(seconds)} s`;
  }

  function formatMs(ms) {
    if (ms === null || ms === undefined || Number.isNaN(Number(ms))) return "—";
    return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`;
  }

  // 48 -> "48 s", 744 -> "12.4 min", 5040 -> "1 h 24 min"
  function formatAudioTime(seconds) {
    const total = Number(seconds);
    if (!Number.isFinite(total) || total <= 0) return "0 s";
    if (Math.round(total) < 60) return `${Math.round(total)} s`;
    if (total < 3570) return `${(total / 60).toFixed(1)} min`;
    const minutes = Math.round(total / 60);
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    return rest ? `${hours} h ${rest} min` : `${hours} h`;
  }

  function formatCount(value) {
    return Number(value || 0).toLocaleString();
  }

  /* ---------------------------------------------------------------- theme */

  const THEMES = ["auto", "light", "dark"];

  function applyTheme() {
    const stored = localStorage.getItem("whub-theme") || "auto";
    const theme = THEMES.includes(stored) ? stored : "auto";
    if (theme === "auto") delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = theme;
    const button = $("#theme-button");
    if (button) {
      button.innerHTML = "";
      button.append(icon(theme === "dark" ? "moon" : theme === "light" ? "sun" : "auto"));
      button.title = `Theme: ${theme}`;
      button.setAttribute("aria-label", `Theme: ${theme}. Switch theme`);
    }
  }

  function cycleTheme() {
    const current = localStorage.getItem("whub-theme") || "auto";
    const next = THEMES[(THEMES.indexOf(current) + 1) % THEMES.length];
    if (next === "auto") localStorage.removeItem("whub-theme");
    else localStorage.setItem("whub-theme", next);
    applyTheme();
  }

  /* ---------------------------------------------------------------- overlays */

  // Overlays stack: the drawer can sit under a confirm dialog. Only the top one is
  // interactive; everything below it (and the page) is inert and hidden from AT.
  const OVERLAY_DIALOGS = { "#entry-overlay": ".drawer", "#modal-root": ".modal" };
  const FOCUSABLE =
    'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])';

  function lockScroll() {
    document.body.style.overflow = state.overlays.length ? "hidden" : "";
  }

  function setInert(node, on) {
    if (!node) return;
    node.inert = on;
    if (on) node.setAttribute("aria-hidden", "true");
    else node.removeAttribute("aria-hidden");
  }

  function syncOverlays() {
    const stack = state.overlays;
    const top = stack.length ? stack[stack.length - 1].selector : null;
    for (const selector of ["#boot-view", "#login-view", "#setup-view", "#app-shell"]) setInert($(selector), stack.length > 0);
    for (const selector of Object.keys(OVERLAY_DIALOGS)) setInert($(selector), Boolean(top) && selector !== top);
    lockScroll();
  }

  function overlayFocusables(dialog) {
    return $$(FOCUSABLE, dialog).filter((node) => !node.closest("[hidden]") && node.getClientRects().length > 0);
  }

  function showOverlay(selector) {
    const overlay = $(selector);
    if (!state.overlays.some((entry) => entry.selector === selector)) {
      const trigger = document.activeElement;
      state.overlays.push({ selector, returnTo: trigger, focusKey: trigger && trigger.dataset ? trigger.dataset.focusKey || "" : "" });
    }
    overlay.hidden = false;
    syncOverlays();
    // Move focus into the dialog; callers may refine it right after.
    setTimeout(() => {
      const dialog = $(OVERLAY_DIALOGS[selector], overlay);
      if (!dialog || overlay.hidden || dialog.contains(document.activeElement)) return;
      const body = dialog.querySelector(".modal-body, .drawer-body");
      const target = (body && overlayFocusables(body)[0]) || overlayFocusables(dialog)[0] || dialog;
      target.focus({ preventScroll: true });
    }, 30);
  }

  function hideOverlay(selector) {
    const overlay = $(selector);
    const index = state.overlays.findIndex((entry) => entry.selector === selector);
    const entry = index >= 0 ? state.overlays.splice(index, 1)[0] : null;
    const wasTop = index >= 0 && index === state.overlays.length;
    overlay.hidden = true;
    syncOverlays();
    if (!entry || !wasTop) return;
    let target = entry.returnTo;
    if ((!target || !target.isConnected) && entry.focusKey) {
      target = document.querySelector(`[data-focus-key="${entry.focusKey.replace(/"/g, '\\"')}"]`);
    }
    if (target && target.isConnected && target.focus && !target.closest("[hidden]")) {
      target.focus({ preventScroll: true });
      return;
    }
    // The trigger is gone (or never took focus): keep focus inside whatever overlay is still open.
    const below = state.overlays[state.overlays.length - 1];
    const dialog = below && $(OVERLAY_DIALOGS[below.selector], $(below.selector));
    if (dialog) dialog.focus({ preventScroll: true });
  }

  function closeTopOverlay() {
    const top = state.overlays[state.overlays.length - 1];
    if (!top) return;
    if (top.selector === "#modal-root") closeModal();
    else closeEntry();
  }

  function trapFocus(event) {
    const top = state.overlays[state.overlays.length - 1];
    if (!top) return;
    const dialog = $(OVERLAY_DIALOGS[top.selector], $(top.selector));
    if (!dialog) return;
    const items = overlayFocusables(dialog);
    if (!items.length) {
      event.preventDefault();
      dialog.focus({ preventScroll: true });
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    const active = document.activeElement;
    if (!dialog.contains(active)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus({ preventScroll: true });
    } else if (event.shiftKey && (active === first || active === dialog)) {
      event.preventDefault();
      last.focus({ preventScroll: true });
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus({ preventScroll: true });
    }
  }

  function setModalContent({ title, body, footer = [], className = "" }) {
    $("#modal-title").textContent = title;
    replace($("#modal-body"), body);
    replace($("#modal-foot"), footer);
    $("#modal-card").className = "modal" + (className ? " " + className : "");
  }

  function openModal(options) {
    // Replacing an open dialog must still run the previous one's cleanup (recorder, pairing poll).
    const previous = state.modalCleanup;
    state.modalCleanup = null;
    if (previous) previous();
    state.modalCleanup = options.onClose || null;
    // A sticky dialog (one-time key) is not closed by a stray click on the backdrop.
    state.modalSticky = Boolean(options.sticky);
    setModalContent(options);
    showOverlay("#modal-root");
  }

  function stopPairTimers() {
    if (state.pairTimer) {
      clearInterval(state.pairTimer);
      state.pairTimer = null;
    }
    if (state.pairClock) {
      clearInterval(state.pairClock);
      state.pairClock = null;
    }
  }

  function closeModal() {
    const overlay = $("#modal-root");
    if (overlay.hidden) return;
    const cleanup = state.modalCleanup;
    state.modalCleanup = null;
    state.modalSticky = false;
    state.pair = null;
    stopPairTimers();
    hideOverlay("#modal-root");
    // One-time secrets (new API keys) must not linger in the hidden dialog.
    replace($("#modal-body"));
    replace($("#modal-foot"));
    if (cleanup) cleanup();
  }

  function closeEntry() {
    const overlay = $("#entry-overlay");
    if (overlay.hidden) return;
    entrySeq += 1;
    hideOverlay("#entry-overlay");
  }

  function closeEverything() {
    closeModal();
    closeEntry();
  }

  /* ---------------------------------------------------------------- boot / auth */

  let staticEventsBound = false;

  async function init() {
    hydrateIcons();
    applyTheme();
    if (!staticEventsBound) {
      staticEventsBound = true;
      bindStaticEvents();
    }
    await boot();
  }

  function hideBoot() {
    $("#boot-view").hidden = true;
  }

  function showBoot() {
    $("#login-view").hidden = true;
    $("#setup-view").hidden = true;
    $("#app-shell").hidden = true;
    $("#boot-view").hidden = false;
    $("#boot-spinner").hidden = false;
    $("#boot-text").textContent = "Loading the dashboard…";
    $("#boot-text").classList.remove("form-error");
    $("#boot-actions").hidden = true;
  }

  function showBootError(message) {
    $("#boot-view").hidden = false;
    $("#boot-spinner").hidden = true;
    const text = $("#boot-text");
    text.textContent = message;
    text.classList.add("form-error");
    $("#boot-actions").hidden = false;
    $("#boot-retry").focus({ preventScroll: true });
  }

  async function boot() {
    showBoot();
    const onSetupPath = location.pathname.replace(/\/+$/, "") === "/setup";
    const token = onSetupPath ? new URLSearchParams(location.search).get("token") || "" : "";
    let setup = null;
    try {
      const query = token ? `?token=${encodeURIComponent(token)}` : "";
      setup = await api(`/api/setup/status${query}`);
    } catch (error) {
      showBootError(
        error.timeout || error.network
          ? `Could not reach the server. ${error.message}`
          : `The server returned an error: ${error.message}`
      );
      return;
    }
    if (!setup || typeof setup !== "object") {
      showBootError("The server sent an unexpected reply. Try again.");
      return;
    }
    if (setup.setup_required) {
      showWizard(token, Boolean(setup.token_valid));
      return;
    }
    if (onSetupPath) history.replaceState(null, "", "/" + location.hash);
    // /api/setup/status already reports the session; asking /api/session again
    // adds a second serial round trip to every dashboard load.
    if (setup.authenticated) {
      state.authenticated = true;
      await enterApp();
    } else {
      showLogin();
    }
  }

  function showLogin(message = "") {
    state.authenticated = false;
    if (state.refreshTimer) {
      clearInterval(state.refreshTimer);
      state.refreshTimer = null;
    }
    clearTimeout(state.jobsTimer);
    state.jobsTimer = null;
    closeEverything();
    hideBoot();
    $("#setup-view").hidden = true;
    $("#app-shell").hidden = true;
    $("#login-view").hidden = false;
    $("#login-error").hidden = !message;
    $("#login-error").textContent = message;
    setTimeout(() => $("#login-password").focus(), 30);
  }

  async function enterApp() {
    state.authenticated = true;
    hideBoot();
    $("#setup-view").hidden = true;
    $("#login-view").hidden = true;
    $("#app-shell").hidden = false;
    state.history.loaded = false;
    const recordRoute = takeRecordRoute();
    await showView(routeName(), { scroll: false });
    if (recordRoute) openRecordRoute(recordRoute);
    // Overview already fetched stats (which include model_status); only ask for
    // the status separately when booting straight into another view.
    syncModelStatusFromStats();
    if (!state.refreshTimer) {
      state.refreshTimer = setInterval(() => {
        if (!document.hidden) refreshLive();
      }, 10000);
    }
  }

  async function login(event) {
    event.preventDefault();
    const input = $("#login-password");
    const submit = $("#login-submit");
    const error = $("#login-error");
    error.hidden = true;
    submit.disabled = true;
    submit.textContent = "Signing in…";
    try {
      await api("/api/login", { method: "POST", body: { password: input.value } });
      input.value = "";
      await enterApp();
    } catch (failure) {
      error.textContent = failure.message;
      error.hidden = false;
      input.select();
    } finally {
      submit.disabled = false;
      submit.textContent = "Sign in";
    }
  }

  async function logout() {
    try {
      await api("/api/logout", { method: "POST" });
    } catch (error) {
      /* the cookie is cleared server-side even if the request races */
    }
    state.devices = [];
    state.stats = null;
    state.recent = [];
    state.settings = null;
    state.modelStatus = null;
    state.history = { items: [], cursor: null, q: "", deviceId: "", loading: false, loaded: false, seq: 0, rendered: 0 };
    if (state.modelTimer) {
      clearTimeout(state.modelTimer);
      state.modelTimer = null;
    }
    showLogin();
  }

  /* ---------------------------------------------------------------- routing */

  const ROUTES = ["overview", "history", "devices", "setup", "settings"];

  function routeName() {
    const name = (location.hash || "").replace(/^#\/?/, "").split("?")[0];
    return ROUTES.includes(name) ? name : "overview";
  }

  // #/live and #/record open the recorder straight away, for links from other apps
  // (an Apple Shortcut's "Live text" button, a home-screen bookmark). The hash is
  // swapped for the overview so a reload does not reopen it.
  function takeRecordRoute() {
    const name = (location.hash || "").replace(/^#\/?/, "").split("?")[0];
    if (name !== "live" && name !== "record") return null;
    history.replaceState(null, "", "#/overview");
    return name;
  }

  function openRecordRoute(mode) {
    if (document.querySelector(".record-wrap")) return; // already open; never cut a recording short
    openRecordModal(mode);
  }

  function navigate(name, options = {}) {
    if (routeName() === name && location.hash) {
      showView(name, options);
      return;
    }
    location.hash = `#/${name}`;
  }

  // Inline, per-view error with a Retry. A failed load must never look like an empty list.
  function clearViewError(name) {
    const node = document.getElementById(`view-error-${name}`);
    if (node) node.remove();
  }

  function setViewError(name, error, retry) {
    if (error && error.status === 401) return;
    const view = $(`#view-${name}`);
    if (!view) return;
    clearViewError(name);
    const retryButton = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, icon("refresh"), "Retry");
    retryButton.addEventListener("click", () => {
      retryButton.disabled = true;
      retry();
    });
    const node = h(
      "div",
      { class: "view-error", id: `view-error-${name}`, role: "alert" },
      icon("alert"),
      h("div", {}, h("strong", { text: "Could not load this page" }), h("span", { text: (error && error.message) || "Something went wrong." })),
      retryButton
    );
    const head = $(".view-head", view);
    if (head) head.after(node);
    else view.prepend(node);
  }

  async function guardView(name, load) {
    try {
      await load();
      clearViewError(name);
      return true;
    } catch (error) {
      setViewError(name, error, () => showView(name, { scroll: false }));
      return false;
    }
  }

  let viewSeq = 0;

  async function showView(name, { scroll = true } = {}) {
    const seq = ++viewSeq;
    state.view = name;
    $$(".view").forEach((view) => {
      view.hidden = view.dataset.view !== name;
    });
    $$(".tabs a").forEach((tab) => {
      const active = tab.dataset.tab === name;
      tab.classList.toggle("active", active);
      if (active) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
    });
    if (scroll) window.scrollTo({ top: 0, behavior: "instant" });
    if (name === "overview") {
      const ok = await guardView(name, loadOverview);
      if (!ok && !state.stats) replace($("#stat-strip"));
    }
    if (name === "devices") {
      await guardView(name, async () => {
        await loadDevices();
        if (seq === viewSeq) renderDeviceCards($("#devices-grid"), "devices");
      });
    }
    if (name === "history") {
      if (!state.devices.length) {
        try {
          await loadDevices();
        } catch (error) {
          /* the list can load without the filter options */
        }
      }
      syncDeviceSelect();
      syncHistoryFilterControls();
      syncExportLinks();
      // The list DOM is kept while another view is shown; rebuilding it here
      // made every return to History re-render the whole loaded list.
      if (!state.history.loaded) await loadHistory(true);
    }
    if (name === "setup") {
      await guardView(name, loadSetup);
    }
    if (name === "settings") {
      await guardView(name, loadSettings);
    }
  }

  /* ---------------------------------------------------------------- data loading */

  async function loadDevices() {
    const payload = await api("/api/admin/devices");
    state.devices = payload.devices;
    syncDeviceSelect();
    return state.devices;
  }

  // Every Recent fetch takes a ticket; only the newest one for the current filter may paint.
  let recentSeq = 0;
  const renderKeys = { recent: "", stats: "", select: null };

  function recentQuery() {
    const query = new URLSearchParams({ limit: "20" });
    if (state.recentFilter !== "all") query.set("device_id", state.recentFilter);
    return query;
  }

  function recentFilterIsStale() {
    // The filtered device was deleted: fall back to "All" instead of an empty list.
    if (state.recentFilter === "all") return false;
    if (state.devices.some((device) => String(device.id) === String(state.recentFilter))) return false;
    state.recentFilter = "all";
    return true;
  }

  function paintOverview({ force = false } = {}) {
    renderStats(force);
    renderFirstDeviceCta();
    // Both are keyed: only devices whose rendered data changed get new nodes.
    renderDeviceCards($("#device-grid"), "overview");
    renderRecentChips();
    const recentKey = state.recentFilter + JSON.stringify(state.recent.map((item) => [item.id, item.text]));
    // Unchanged lists are left alone so the 10 s refresh does not steal focus or selection.
    if (force || recentKey !== renderKeys.recent) {
      renderKeys.recent = recentKey;
      renderRecent();
    }
  }

  // Throws on failure: showView renders the inline error + Retry.
  async function loadOverview() {
    const seq = ++recentSeq;
    const filter = state.recentFilter;
    const [stats, devices, recent] = await Promise.all([
      api("/api/admin/stats"),
      api("/api/admin/devices"),
      api(`/api/admin/transcriptions?${recentQuery()}`),
    ]);
    state.stats = stats;
    state.devices = devices.devices;
    syncDeviceSelect();
    if (recentFilterIsStale()) return loadOverview();
    if (seq === recentSeq && filter === state.recentFilter) state.recent = recent.items;
    paintOverview({ force: true });
    loadJobs();
  }

  async function loadRecent() {
    const seq = ++recentSeq;
    const filter = state.recentFilter;
    try {
      const recent = await api(`/api/admin/transcriptions?${recentQuery()}`);
      if (seq !== recentSeq || filter !== state.recentFilter) return;
      state.recent = recent.items;
      renderKeys.recent = "";
      paintOverview();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function refreshLive() {
    if (!state.authenticated) return;
    const seq = ++recentSeq;
    const filter = state.recentFilter;
    const onOverview = state.view === "overview";
    try {
      // The Recent payload is only rendered on Overview. Fetching it on every
      // other view cost ~11 KB per tick for data that was thrown away.
      const [stats, devices, recent] = await Promise.all([
        api("/api/admin/stats"),
        api("/api/admin/devices"),
        onOverview ? api(`/api/admin/transcriptions?${recentQuery()}`) : Promise.resolve(null),
      ]);
      state.stats = stats;
      state.devices = devices.devices;
      syncDeviceSelect();
      // /api/admin/stats already carries model_status; a second status request
      // on every tick was redundant.
      syncModelStatusFromStats();
      const staleFilter = recentFilterIsStale();
      if (onOverview) {
        if (staleFilter) return loadOverview();
        if (seq === recentSeq && filter === state.recentFilter) state.recent = recent.items;
        paintOverview();
        if (!state.jobsTimer) loadJobs();
      }
      if (state.view === "devices") renderDeviceCards($("#devices-grid"), "devices");
      if (state.pair) {
        syncPairWithDevices();
        updatePairStatus();
        updatePairActions();
      }
    } catch (error) {
      /* live refresh is best effort */
    }
  }

  async function refreshAfterMutation() {
    try {
      const payload = await api("/api/admin/devices");
      state.devices = payload.devices;
      syncDeviceSelect();
    } catch (error) {
      /* ignore */
    }
    try {
      if (state.view === "overview") {
        await loadOverview();
        clearViewError("overview");
      } else if (state.view === "history") {
        await loadHistory(true);
      } else if (state.view === "devices") {
        renderDeviceCards($("#devices-grid"), "devices");
      }
    } catch (error) {
      if (error.status !== 401) toast(error.message, "error");
    }
  }

  /* ---------------------------------------------------------------- overview */

  function statTile({ iconName, value, label, sub, accent = false }) {
    return h(
      "div",
      { class: "stat-tile" + (accent ? " accent" : "") },
      h("span", { class: "stat-icon" }, icon(iconName)),
      h(
        "div",
        { style: "min-width:0" },
        h("div", { class: "stat-value", text: value, title: value }),
        h("div", { class: "stat-label", text: label }),
        h("div", { class: "stat-sub", text: sub, title: sub })
      )
    );
  }

  function renderStats(force = false) {
    const strip = $("#stat-strip");
    const stats = state.stats;
    if (!stats) {
      renderKeys.stats = "";
      replace(
        strip,
        ...Array.from({ length: 9 }, () =>
          h("div", { class: "stat-tile" }, h("div", { class: "skeleton", style: "width:100%;height:42px" }))
        )
      );
      return;
    }
    const modelShort = String((stats.model_status && stats.model_status.english_model) || stats.model || "—").split("/").pop();
    const lastValue = stats.last_transcription_at ? relativeTime(stats.last_transcription_at) : "—";
    const lastSub = stats.last_transcription_at ? absoluteTime(stats.last_transcription_at) : "No transcriptions yet";
    const samples = Number(stats.latency_samples || 0);
    // The 10 s tick usually returns identical numbers; rebuilding the tiles
    // replaced 24 nodes and forced a layout for nothing. The relative label is
    // part of the key so "just now" still ages on its own.
    const statsKey = JSON.stringify([
      stats.transcriptions_total,
      stats.transcriptions_today,
      stats.audio_seconds_total,
      stats.audio_seconds_today,
      stats.words_total,
      stats.words_today,
      stats.time_saved_seconds_total,
      stats.time_saved_seconds_today,
      stats.typing_wpm,
      stats.latency_p50_ms,
      stats.latency_p95_ms,
      samples,
      stats.devices_active,
      stats.devices_pending,
      stats.devices_total,
      modelShort,
      Boolean(stats.models_loaded),
      stats.device,
      lastValue,
      lastSub,
    ]);
    if (!force && statsKey === renderKeys.stats) return;
    renderKeys.stats = statsKey;
    strip.replaceChildren(
      statTile({
        iconName: "headphones",
        value: formatCount(stats.transcriptions_total),
        label: "Transcripts",
        sub: `${formatCount(stats.transcriptions_today)} today`,
        accent: true,
      }),
      statTile({
        iconName: "waveform",
        value: formatAudioTime(stats.audio_seconds_total),
        label: "Audio time",
        sub: `${formatAudioTime(stats.audio_seconds_today)} today`,
      }),
      statTile({
        iconName: "text",
        value: formatCount(stats.words_total),
        label: "Words",
        sub: `${formatCount(stats.words_today)} today`,
      }),
      statTile({
        iconName: "bolt",
        value: formatAudioTime(stats.time_saved_seconds_total),
        label: "Time saved",
        sub: `${formatAudioTime(stats.time_saved_seconds_today)} today · ${stats.typing_wpm} WPM`,
      }),
      statTile({
        iconName: "gauge",
        value: formatMs(stats.latency_p50_ms),
        label: "Latency p50",
        sub: samples ? `Last ${formatCount(samples)} request${samples === 1 ? "" : "s"}` : "No data yet",
      }),
      statTile({
        iconName: "gauge",
        value: formatMs(stats.latency_p95_ms),
        label: "Latency p95",
        sub: samples ? "95% finish faster than this" : "No data yet",
      }),
      statTile({
        iconName: "devices",
        value: `${stats.devices_active ?? 0}`,
        label: "Devices linked",
        sub: stats.devices_pending ? `${stats.devices_pending} waiting to pair` : `${stats.devices_total ?? 0} total`,
      }),
      statTile({
        iconName: "sparkles",
        value: modelShort.length > 16 ? modelShort.slice(0, 15) + "…" : modelShort,
        label: "Model",
        sub: `${stats.models_loaded ? "Loaded" : "Idle"} · ${String(stats.device || "cpu").toUpperCase()}`,
      }),
      statTile({
        iconName: "clock",
        value: lastValue,
        label: "Last activity",
        sub: lastSub,
      })
    );
  }

  function statusLabel(device) {
    if (device.deleted) return "Deleted";
    if (device.status === "active") return "Linked";
    if (device.status === "revoked") return "Revoked";
    return "Not linked";
  }

  function statusClass(device) {
    if (device.deleted) return "deleted";
    return device.status;
  }

  function deviceKindLabel(kind) {
    return KIND_LABELS[kind] || "Device";
  }

  function deviceAction(device, name, node) {
    node.dataset.focus = name;
    node.dataset.focusKey = `device-${device.id}-${name}`;
    return node;
  }

  function createDeviceCard(device, mode) {
    const card = h("article", {
      class: `device-card is-${statusClass(device)}`,
    });
    const metaParts = [deviceKindLabel(device.kind)];
    if (device.builtin) metaParts.push("built in");
    else if (device.deleted) metaParts.push("deleted");
    else if (device.status === "pending") metaParts.push("awaiting pairing");

    const top = h(
      "div",
      { class: "device-top" },
      h("span", { class: "device-icon" }, icon(DEVICE_ICONS[device.kind] || "devices")),
      h(
        "div",
        { class: "device-id" },
        h("h3", { text: device.display_name }),
        h("p", {
          text: metaParts.join(" · "),
          title: device.created_at ? `Added ${absoluteTime(device.created_at)}` : "",
        })
      ),
      h("span", { class: `pill ${statusClass(device)}`, text: statusLabel(device) })
    );
    card.append(top);

    const preview = (device.last_text_preview || "").trim();
    card.append(h("p", { class: "device-preview" + (preview ? "" : " is-empty"), text: preview || "No transcriptions yet." }));

    if ((device.vocabulary || "").trim()) {
      card.append(
        h(
          "div",
          { class: "device-tags" },
          h(
            "span",
            { class: "tag", title: `Custom vocabulary: ${device.vocabulary}` },
            icon("book"),
            "Custom vocabulary"
          )
        )
      );
    }

    const last = device.last_transcription_at
      ? h("span", { text: relativeTime(device.last_transcription_at), title: absoluteTime(device.last_transcription_at) })
      : h("span", { text: "never" });
    const count = device.transcription_count ?? 0;
    const audioSeconds = Number(device.audio_seconds || 0);
    card.append(
      h(
        "div",
        { class: "device-meta" },
        h(
          "span",
          { class: "device-counts" },
          h("strong", { text: String(count) }),
          count === 1 ? " transcript" : " transcripts",
          audioSeconds > 0 ? [" · ", h("strong", { text: formatAudioTime(audioSeconds) }), " audio"] : null
        ),
        last
      )
    );

    const actions = h("div", { class: "device-actions" });
    const historyButton = deviceAction(device, "history", h("button", { class: "btn btn-quiet", type: "button" }, icon("history"), "History"));
    historyButton.addEventListener("click", () => {
      state.history.deviceId = String(device.id);
      state.history.q = "";
      state.history.loaded = false;
      $("#history-search").value = "";
      $("#history-clear").hidden = true;
      syncDeviceSelect();
      navigate("history");
    });
    actions.append(historyButton);

    if (mode === "devices" && !device.builtin && !device.deleted) {
      if (device.status !== "active") {
        actions.append(
          deviceAction(
            device,
            "pair",
            h(
              "button",
              { class: "btn btn-primary btn-sm", type: "button", onclick: () => pairDevice(device) },
              icon("qr"),
              device.status === "revoked" ? "Re-pair" : "Pair"
            )
          )
        );
      } else {
        actions.append(
          deviceAction(
            device,
            "pair",
            h("button", { class: "btn btn-secondary btn-sm", type: "button", onclick: () => pairDevice(device) }, icon("refresh"), "Re-pair")
          ),
          deviceAction(
            device,
            "rotate",
            h(
              "button",
              {
                class: "btn btn-secondary btn-sm",
                type: "button",
                title: "Issue a new key now; the old key stops working immediately",
                onclick: () => rotateDeviceKey(device),
              },
              icon("key"),
              "Rotate key"
            )
          )
        );
      }
      actions.append(
        deviceAction(
          device,
          "edit",
          h("button", { class: "btn btn-secondary btn-sm", type: "button", onclick: () => editDevice(device) }, icon("edit"), "Edit")
        )
      );
      if (device.status === "active") {
        actions.append(
          deviceAction(device, "revoke", h("button", { class: "btn btn-quiet btn-sm", type: "button", onclick: () => revokeDevice(device) }, "Revoke"))
        );
      }
      actions.append(
        deviceAction(
          device,
          "delete",
          h(
            "button",
            { class: "btn btn-quiet btn-sm danger-text", type: "button", onclick: () => deleteDevice(device) },
            icon("trash"),
            "Delete"
          )
        )
      );
    } else if (mode === "overview" && device.status === "pending" && !device.builtin) {
      actions.append(
        deviceAction(device, "pair", h("button", { class: "btn btn-quiet btn-sm", type: "button", onclick: () => pairDevice(device) }, icon("qr"), "Pair"))
      );
    }

    if (device.builtin) {
      card.append(h("div", { class: "device-foot" }, h("span", { class: "device-key", text: "This browser · always available" })));
    } else {
      const keyText = device.key_prefix
        ? device.key_prefix + "…"
        : device.deleted
          ? "key destroyed"
          : "no key yet";
      const seenText = device.last_seen_at
        ? `seen ${relativeTime(device.last_seen_at)}`
        : device.deleted
          ? ""
          : device.status === "pending"
            ? "waiting for pairing"
            : device.status === "revoked"
              ? "key revoked"
              : "no requests yet";
      card.append(
        h(
          "div",
          { class: "device-foot" },
          h("span", { class: "device-key", text: keyText }),
          h("span", { class: "device-key", text: seenText, title: device.last_seen_at ? absoluteTime(device.last_seen_at) : "" })
        )
      );
    }
    card.append(actions);
    return card;
  }

  // Cards are keyed by what they render. An unchanged device keeps its DOM node
  // (and so its hover, focus and scroll), instead of being rebuilt every 10 s tick.
  function deviceCardKey(device, mode) {
    return JSON.stringify([mode, device, relativeTime(device.last_seen_at), relativeTime(device.last_transcription_at)]);
  }

  function renderDeviceCards(container, mode) {
    if (!container) return;
    if (!state.devices.length) {
      container.dataset.cards = "";
      container.replaceChildren(
        emptyState({
          iconName: "devices",
          title: "No devices yet",
          message: "Add a device to get a pairing QR code and a key.",
          action: { label: "Add device", onClick: openAddDevice },
        })
      );
      return;
    }
    if (container.dataset.cards !== mode) {
      container.replaceChildren();
      container.dataset.cards = mode;
    }
    const sorted = [...state.devices].sort((a, b) => Number(a.builtin) - Number(b.builtin) || a.id - b.id);
    const existing = new Map();
    for (const child of Array.from(container.children)) {
      if (child.dataset.deviceId) existing.set(child.dataset.deviceId, child);
      else child.remove();
    }
    const active = document.activeElement;
    let refocus = null;
    const next = sorted.map((device) => {
      const id = String(device.id);
      const key = deviceCardKey(device, mode);
      const old = existing.get(id);
      existing.delete(id);
      if (old && old.dataset.renderKey === key) return old;
      const fresh = createDeviceCard(device, mode);
      fresh.dataset.deviceId = id;
      fresh.dataset.renderKey = key;
      if (old) {
        if (active && old.contains(active) && active.dataset.focus) refocus = { card: fresh, name: active.dataset.focus };
        old.remove();
      }
      return fresh;
    });
    for (const gone of existing.values()) gone.remove();
    next.forEach((node, index) => {
      if (container.children[index] !== node) container.insertBefore(node, container.children[index] || null);
    });
    if (refocus) {
      const target = refocus.card.querySelector(`[data-focus="${refocus.name}"]`);
      if (target) target.focus({ preventScroll: true });
    }
  }

  function renderRecentChips() {
    const chips = $("#recent-chips");
    const total = state.devices.reduce((sum, device) => sum + (device.transcription_count || 0), 0);
    const totalAudio = state.devices.reduce((sum, device) => sum + (device.audio_seconds || 0), 0);
    const options = [
      { id: "all", label: "All", count: total, audio: totalAudio },
      ...state.devices.map((device) => ({
        id: String(device.id),
        label: device.display_name,
        count: device.transcription_count || 0,
        audio: device.audio_seconds || 0,
      })),
    ];
    // Chips are updated in place so a focused or hovered chip survives the live refresh.
    const existing = new Map(Array.from(chips.children).map((node) => [node.dataset.id, node]));
    const next = options.map((option) => {
      let node = existing.get(option.id);
      existing.delete(option.id);
      if (!node) {
        node = h(
          "button",
          { class: "chip", type: "button", role: "tab", dataset: { id: option.id } },
          h("span", { class: "chip-label" }),
          h("span", { class: "chip-count" }),
          h("span", { class: "chip-audio" })
        );
        node.addEventListener("click", () => {
          state.recentFilter = node.dataset.id;
          renderRecentChips();
          loadRecent();
        });
      }
      const selected = String(state.recentFilter) === option.id;
      node.classList.toggle("active", selected);
      node.setAttribute("aria-selected", String(selected));
      const [label, countNode, audioNode] = node.children;
      if (label.textContent !== option.label) label.textContent = option.label;
      if (countNode.textContent !== String(option.count)) countNode.textContent = String(option.count);
      const audioText = option.audio > 0 ? formatAudioTime(option.audio) : "";
      if (audioNode.textContent !== audioText) audioNode.textContent = audioText;
      audioNode.hidden = !audioText;
      node.title = `${option.label}: ${option.count} transcript${option.count === 1 ? "" : "s"}${audioText ? ` · ${audioText} of audio` : ""}`;
      return node;
    });
    for (const gone of existing.values()) gone.remove();
    next.forEach((node, index) => {
      if (chips.children[index] !== node) chips.insertBefore(node, chips.children[index] || null);
    });
  }

  function snippet(text, length = 40) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    return clean.length > length ? clean.slice(0, length - 1) + "…" : clean;
  }

  // The row is a plain container. Opening it is a real <button> that covers the row
  // (stretched via ::after), and Copy is its sibling, never a button inside a button.
  function entryRow(item, { grouped = false } = {}) {
    const selecting = grouped && state.history.selecting;
    const row = h("article", { class: "entry" + (item.starred ? " is-starred" : "") + (selecting ? " selecting" : ""), dataset: { entryId: String(item.id), grouped: grouped ? "1" : "" } });
    const open = h(
      "button",
      {
        class: "entry-open",
        type: "button",
        "aria-label": item.text ? null : "Open transcription (no text)",
        tabindex: selecting ? "-1" : null, // the checkbox is the control while selecting
        dataset: { focusKey: `entry-${item.id}` },
      },
      item.title ? h("span", { class: "entry-title", text: item.title }) : null,
      h("span", { class: "entry-text", text: item.text })
    );
    const tags = [];
    if (item.endpoint === "live") tags.push(h("span", { class: "lang live", text: "Live" }));
    else if (item.endpoint === "job") tags.push(h("span", { class: "lang", text: "File" }));
    if (item.cleanup_status === "applied") tags.push(h("span", { class: "lang", text: "Cleaned" }));
    else if (item.cleanup_status === "failed") tags.push(h("span", { class: "lang warn", text: "Cleanup failed" }));
    if (item.edited_at) tags.push(h("span", { class: "lang", text: "Edited" }));
    for (const tag of item.tags || []) tags.push(h("span", { class: "tag-pill", text: `#${tag}` }));
    row.append(
      h(
        "div",
        { class: "entry-time", title: absoluteTime(item.created_at) },
        h("strong", { text: grouped ? clockTime(item.created_at) : relativeTime(item.created_at) }),
        h("span", { text: grouped ? formatDuration(item.audio_duration_s) : clockTime(item.created_at) })
      ),
      selecting
        ? h("input", { class: "entry-check", type: "checkbox", "aria-label": `Select: ${snippet(item.title || item.text)}` })
        : h("span", { class: "entry-dot" + (item.task === "translate" ? " translate" : ""), "aria-hidden": "true" }),
      h(
        "div",
        { class: "entry-body" },
        open,
        h(
          "div",
          { class: "entry-meta" },
          h("span", { text: item.device_name || "Deleted device" }),
          h("span", { class: "sep", text: "·", "aria-hidden": "true" }),
          h("span", { class: "lang", text: languageSummary(item) }),
          ...tags
        )
      )
    );
    const copy = h(
      "button",
      {
        class: "icon-btn entry-copy",
        type: "button",
        "aria-label": item.text ? `Copy: ${snippet(item.text)}` : "Copy transcription",
        title: "Copy",
      },
      icon("copy")
    );
    copy.addEventListener("click", () => copyText(item.text));
    const star = h(
      "button",
      {
        class: "icon-btn entry-star" + (item.starred ? " on" : ""),
        type: "button",
        "aria-pressed": String(Boolean(item.starred)),
        "aria-label": item.starred ? "Unstar" : "Star",
        title: item.starred ? "Unstar" : "Star",
      },
      icon(item.starred ? "star-filled" : "star")
    );
    star.addEventListener("click", () => updateNote(item, { starred: !item.starred }));
    row.append(h("div", { class: "entry-actions" }, star, copy));
    if (selecting) {
      const check = $(".entry-check", row);
      const paint = () => {
        check.checked = state.history.selected.has(item.id);
        row.classList.toggle("selected", check.checked);
      };
      paint();
      check.addEventListener("change", () => {
        if (check.checked) state.history.selected.add(item.id);
        else state.history.selected.delete(item.id);
        paint();
        renderBulkActions();
      });
      row.addEventListener("click", (event) => {
        if (event.target !== check && !event.target.closest(".entry-actions")) check.click();
      });
      return row;
    }
    open.addEventListener("click", () => openEntry(item.id));
    // Mouse users can click anywhere on the row; keyboard users have the button.
    row.addEventListener("click", (event) => {
      if (event.target.closest("button, a")) return;
      open.focus({ preventScroll: true });
      openEntry(item.id);
    });
    return row;
  }

  function emptyState({ iconName, title, message, action = null }) {
    const node = h(
      "div",
      { class: "empty" },
      h("span", { class: "empty-icon" }, icon(iconName)),
      h("h3", { text: title }),
      h("p", { text: message })
    );
    if (action) {
      node.append(h("button", { class: "btn btn-secondary btn-sm", type: "button", onclick: action.onClick }, action.label));
    }
    return node;
  }

  function renderRecent() {
    const list = $("#recent-list");
    const count = $("#recent-count");
    if (!state.recent.length) {
      count.textContent = "";
      list.replaceChildren(
        emptyState({
          iconName: "inbox",
          title: "Nothing here yet",
          message: "Dictate from a paired device and the text will appear here within seconds.",
          action: { label: "Add a device", onClick: openAddDevice },
        })
      );
      return;
    }
    count.textContent = `${state.recent.length} most recent`;
    list.replaceChildren(...state.recent.map(entryRow));
  }

  /* ---------------------------------------------------------------- history */

  function syncDeviceSelect() {
    const select = $("#history-device");
    if (!select) return;
    const current = state.history.deviceId;
    // Rebuilding the <select> every 10 s closed an open dropdown and replaced
    // its options plus the visible value even when the device list was unchanged.
    const selectKey = current + "|" + state.devices.map((device) => `${device.id}:${device.display_name}`).join("|");
    if (selectKey === renderKeys.select) {
      select.value = current;
      return;
    }
    renderKeys.select = selectKey;
    const options = [new Option("All devices", "")];
    for (const device of state.devices) options.push(new Option(device.display_name, String(device.id)));
    select.replaceChildren(...options);
    select.value = current;
    if (select.value !== current) {
      // The filtered device is gone: show all devices, and reload so the list matches.
      select.value = "";
      state.history.deviceId = "";
      renderKeys.select = null;
      if (state.view === "history") loadHistory(true);
    }
  }

  async function loadHistory(reset = false) {
    const history = state.history;
    if (history.loading && !reset) return;
    if (reset) {
      history.seq += 1;
      history.cursor = null;
      // A selection belongs to the list it was made in: never act on rows a new filter hides.
      history.selecting = false;
      history.selected.clear();
    }
    const seq = history.seq;
    const query = new URLSearchParams({ limit: "50", ...historyFilterParams() });
    if (!reset && history.cursor) query.set("before", history.cursor);
    syncExportLinks();
    if (reset) loadTags();
    history.loading = true;
    $("#history-list").classList.add("is-loading");
    $("#history-list").setAttribute("aria-busy", "true");
    try {
      const payload = await api(`/api/admin/transcriptions?${query}`);
      if (seq !== history.seq) return;
      const beforeCount = history.items.length;
      history.items = reset ? payload.items : history.items.concat(payload.items);
      history.cursor = payload.next_cursor;
      history.loaded = true;
      renderHistory({ append: !reset && beforeCount > 0 });
    } catch (error) {
      if (seq === history.seq && error.status !== 401) {
        if (reset || !history.items.length) {
          // A failed (re)load must not look like an empty history.
          history.items = [];
          history.cursor = null;
          history.loaded = false;
          history.rendered = 0;
          renderBulkActions();
          $("#history-meta").textContent = "";
          $("#load-more").hidden = true;
          $("#history-list").replaceChildren(
            emptyState({
              iconName: "alert",
              title: "Could not load history",
              message: error.message,
              action: { label: "Retry", onClick: () => loadHistory(true) },
            })
          );
        } else {
          toast(error.message, "error");
        }
      }
    } finally {
      if (seq === history.seq) {
        history.loading = false;
        $("#history-list").classList.remove("is-loading");
        $("#history-list").removeAttribute("aria-busy");
      }
    }
  }

  function renderHistory({ append = false } = {}) {
    const list = $("#history-list");
    const meta = $("#history-meta");
    const loadMore = $("#load-more");
    const history = state.history;
    const filters = [];
    if (history.q) filters.push(`“${history.q}”`);
    if (history.deviceId) {
      const device = state.devices.find((item) => String(item.id) === history.deviceId);
      if (device) filters.push(device.display_name);
    }
    if (history.tag) filters.push(`#${history.tag}`);
    if (history.starred) filters.push("starred");
    renderBulkActions();
    if (!history.items.length) {
      const filtered = Boolean(history.q || history.tag || history.starred);
      meta.textContent = filters.length ? `No matches for ${filters.join(" · ")}` : "";
      list.replaceChildren(
        emptyState({
          iconName: history.q ? "search" : history.starred ? "star" : "inbox",
          title: filtered ? "No matching transcripts" : "Your history is empty",
          message: filtered
            ? "Try fewer words, or clear the filters."
            : "Every transcription from every device lands here as text.",
          action: filtered
            ? {
                label: "Clear filters",
                onClick: () => {
                  $("#history-search").value = "";
                  $("#history-clear").hidden = true;
                  history.q = "";
                  history.tag = "";
                  history.starred = false;
                  syncHistoryFilterControls();
                  loadHistory(true);
                },
              }
            : null,
        })
      );
      history.rendered = 0;
      loadMore.hidden = true;
      return;
    }

    meta.textContent = `${history.items.length} transcript${history.items.length === 1 ? "" : "s"}${filters.length ? " · " + filters.join(" · ") : ""}`;
    if (append && history.rendered > 0 && list.childElementCount) {
      appendHistoryItems(list, history.items.slice(history.rendered));
      history.rendered = history.items.length;
      loadMore.hidden = !history.cursor;
      return;
    }
    const groups = new Map();
    for (const item of history.items) {
      const key = dayKey(item.created_at);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    }
    list.replaceChildren(
      ...Array.from(groups.entries()).map(([key, items]) =>
        h(
          "section",
          { class: "day-group", dataset: { day: key, count: String(items.length) } },
          h(
            "h3",
            { class: "day-head" },
            h("span", { text: dayLabel(items[0].created_at) }),
            h("span", { class: "day-count", text: `${items.length} note${items.length === 1 ? "" : "s"}` })
          ),
          ...items.map((item) => entryRow(item, { grouped: true }))
        )
      )
    );
    history.rendered = history.items.length;
    loadMore.hidden = !history.cursor;
  }

  // Load more only ever appends older entries, so keep the existing rows and
  // update the last day group instead of rebuilding the whole list.
  function appendHistoryItems(list, items) {
    let group = list.lastElementChild;
    let pending = [];
    const flush = () => {
      if (!pending.length) return;
      const total = Number(group.dataset.count || 0) + pending.length;
      group.dataset.count = String(total);
      group.append(...pending);
      group.querySelector(".day-count").textContent = `${total} note${total === 1 ? "" : "s"}`;
      pending = [];
    };
    for (const item of items) {
      const key = dayKey(item.created_at);
      if (!group || group.dataset.day !== key) {
        flush();
        group = h(
          "section",
          { class: "day-group", dataset: { day: key, count: "0" } },
          h("h3", { class: "day-head" }, h("span", { text: dayLabel(item.created_at) }), h("span", { class: "day-count" }))
        );
        list.append(group);
      }
      pending.push(entryRow(item, { grouped: true }));
    }
    flush();
  }

  /* ---------------------------------------------------------------- history: selection */

  function setSelecting(on) {
    state.history.selecting = on;
    state.history.selected.clear();
    renderHistory();
  }

  // Selects everything the current filters match, not only the rows loaded so far.
  async function selectAllHistory() {
    const seq = state.history.seq;
    try {
      const payload = await api(`/api/admin/transcriptions/ids?${new URLSearchParams(historyFilterParams())}`);
      if (seq !== state.history.seq) return;
      state.history.selecting = true;
      state.history.selected = new Set(payload.ids);
      renderHistory();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  function bulkRequest(action) {
    const ids = [...state.history.selected];
    return api("/api/admin/transcriptions/bulk", { method: "POST", body: { action, ids }, timeout: API_LONG_TIMEOUT_MS });
  }

  const countNotes = (count) => `${formatCount(count)} transcript${count === 1 ? "" : "s"}`;

  async function bulkDelete() {
    const count = state.history.selected.size;
    const confirmed = await confirmAction({
      title: `Delete ${countNotes(count)}?`,
      message: "They are removed from this hub for every device. This cannot be undone.",
      confirmLabel: `Delete ${formatCount(count)}`,
      danger: true,
    });
    if (!confirmed) return;
    const result = await bulkRequest("delete");
    toast(`${countNotes(result.count)} deleted`);
    refreshAfterMutation();
  }

  async function bulkStar() {
    const result = await bulkRequest("star");
    toast(`${countNotes(result.count)} starred`);
    refreshAfterMutation();
  }

  async function bulkExport() {
    const markdown = await bulkRequest("export");
    const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown" }));
    h("a", { href: url, download: "whisper-hub-notes.md" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }

  function renderBulkActions() {
    const { selecting, selected, items } = state.history;
    const bar = $("#bulk-actions");
    const focused = bar.contains(document.activeElement) ? document.activeElement.textContent : null;
    const button = (label, onClick, { iconName = null, danger = false, disabled = false } = {}) => {
      const node = h(
        "button",
        { class: `btn btn-sm ${danger ? "btn-danger" : "btn-secondary"}`, type: "button", disabled },
        iconName ? icon(iconName) : null,
        label
      );
      node.addEventListener("click", async () => {
        node.disabled = true;
        try {
          await onClick();
        } catch (error) {
          toast(error.message, "error");
        }
        node.disabled = false;
      });
      return node;
    };
    $("#history-status").classList.toggle("selecting", selecting);
    if (!items.length) bar.replaceChildren();
    else if (!selecting) {
      bar.replaceChildren(button("Select", () => setSelecting(true)), button("Select all", selectAllHistory));
    } else {
      const none = !selected.size;
      bar.replaceChildren(
        h("strong", { class: "bulk-count", role: "status", text: `${formatCount(selected.size)} selected` }),
        button("Select all", selectAllHistory),
        button("Star", bulkStar, { iconName: "star", disabled: none }),
        button("Export", bulkExport, { iconName: "download", disabled: none }),
        button("Delete", bulkDelete, { iconName: "trash", danger: true, disabled: none }),
        button("Cancel", () => setSelecting(false))
      );
    }
    if (focused) {
      const next = $$("button", bar).find((node) => node.textContent === focused) || $("button", bar);
      if (next) next.focus({ preventScroll: true });
    }
  }

  /* ---------------------------------------------------------------- notes: filters, tags, edits */

  function historyFilterParams() {
    const history = state.history;
    const params = {};
    if (history.q) params.q = history.q;
    if (history.deviceId) params.device_id = history.deviceId;
    if (history.tag) params.tag = history.tag;
    if (history.starred) params.starred = "1";
    return params;
  }

  // The Export menu downloads exactly what the list shows.
  function syncExportLinks() {
    const params = historyFilterParams();
    $$("#history-export [data-export]").forEach((link) => {
      link.href = `/api/admin/export?${new URLSearchParams({ format: link.dataset.export, ...params })}`;
    });
  }

  async function loadTags() {
    try {
      const payload = await api("/api/admin/tags");
      state.tags = payload.tags || [];
    } catch (error) {
      return;
    }
    syncTagSelect();
  }

  function syncTagSelect() {
    const select = $("#history-tag");
    if (!select) return;
    const current = state.history.tag;
    const names = state.tags.map((tag) => tag.name);
    if (current && !names.some((name) => name.toLowerCase() === current.toLowerCase())) names.unshift(current);
    $("#history-tag-wrap").hidden = !names.length;
    const options = [new Option("All tags", ""), ...names.map((name) => new Option(`#${name}`, name))];
    select.replaceChildren(...options);
    select.value = current;
  }

  function syncHistoryFilterControls() {
    const starred = $("#history-starred");
    starred.classList.toggle("active", state.history.starred);
    starred.setAttribute("aria-pressed", String(state.history.starred));
    starred.replaceChildren(icon(state.history.starred ? "star-filled" : "star"), h("span", { text: "Starred" }));
    syncTagSelect();
  }

  // Replace one note everywhere it is shown (lists, recent, open drawer).
  function applyItemUpdate(item) {
    const swap = (list) => list.map((entry) => (entry.id === item.id ? { ...entry, ...item } : entry));
    state.history.items = swap(state.history.items);
    state.recent = swap(state.recent);
    const merged =
      state.history.items.find((entry) => entry.id === item.id) || state.recent.find((entry) => entry.id === item.id) || item;
    $$(`.entry[data-entry-id="${item.id}"]`).forEach((row) => {
      const fresh = entryRow(merged, { grouped: row.dataset.grouped === "1" });
      row.replaceWith(fresh);
    });
    renderKeys.recent = state.recentFilter + JSON.stringify(state.recent.map((entry) => [entry.id, entry.text]));
    const drawer = $("#entry-overlay");
    if (!drawer.hidden && $("#entry-body").dataset.entryId === String(item.id)) {
      const scroll = $("#entry-body").scrollTop;
      renderEntry(merged);
      $("#entry-body").scrollTop = scroll;
    }
    return merged;
  }

  async function updateNote(item, changes, { quiet = false } = {}) {
    try {
      const updated = await api(`/api/admin/transcriptions/${item.id}`, { method: "PATCH", body: changes });
      Object.assign(item, updated);
      applyItemUpdate(updated);
      if ("tags" in changes) loadTags();
      if (!quiet) {
        if ("starred" in changes) toast(updated.starred ? "Starred" : "Unstarred");
        else toast("Saved");
      }
      return updated;
    } catch (error) {
      toast(error.message, "error");
      return null;
    }
  }

  function noteMarkdown(item) {
    const lines = [];
    if (item.title) lines.push(`## ${item.title}`, "");
    lines.push(item.text || "");
    if (item.tags && item.tags.length) lines.push("", item.tags.map((tag) => `#${tag.replace(/\s+/g, "-")}`).join(" "));
    lines.push("", `_${item.device_name || "Deleted device"} · ${absoluteTime(item.created_at)}_`);
    return lines.join("\n");
  }

  function tagEditor(item) {
    const listId = "tag-suggestions";
    const wrap = h("div", { class: "tag-editor" });
    const input = h("input", {
      type: "text",
      class: "tag-input",
      placeholder: item.tags && item.tags.length ? "Add tag…" : "Add tags, e.g. work, ideas",
      list: listId,
      maxlength: "40",
      "aria-label": "Add a tag",
      autocomplete: "off",
    });
    const datalist = h("datalist", { id: listId }, ...state.tags.map((tag) => h("option", { value: tag.name })));
    const save = (tags) => updateNote(item, { tags }, { quiet: true });
    for (const tag of item.tags || []) {
      const remove = h("button", { type: "button", class: "tag-remove", "aria-label": `Remove tag ${tag}` }, icon("x"));
      remove.addEventListener("click", () => save((item.tags || []).filter((name) => name !== tag)));
      wrap.append(h("span", { class: "tag-chip" }, h("span", { text: `#${tag}` }), remove));
    }
    const commit = () => {
      const added = input.value
        .split(",")
        .map((value) => value.trim().replace(/^#/, ""))
        .filter(Boolean);
      if (!added.length) return;
      input.value = "";
      save([...(item.tags || []), ...added]);
    };
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === ",") {
        event.preventDefault();
        commit();
      } else if (event.key === "Backspace" && !input.value && item.tags && item.tags.length) {
        save(item.tags.slice(0, -1));
      }
    });
    input.addEventListener("change", () => {
      // Picking a suggestion from the datalist.
      if (state.tags.some((tag) => tag.name === input.value.trim())) commit();
    });
    wrap.append(input, datalist);
    return wrap;
  }

  /* ---------------------------------------------------------------- entry detail */

  let entrySeq = 0;

  async function openEntry(id) {
    const seq = ++entrySeq;
    const overlay = $("#entry-overlay");
    showOverlay("#entry-overlay");
    $("#entry-title").textContent = `Entry #${id}`;
    const known =
      state.history.items.find((item) => String(item.id) === String(id)) ||
      state.recent.find((item) => String(item.id) === String(id));
    if (known) {
      // The list already holds every field the drawer shows; opening it should
      // not wait for another round trip.
      renderEntry(known);
      focusEntryClose();
      return;
    }
    replace($("#entry-body"), h("div", { class: "skeleton", style: "height:120px;margin-bottom:18px" }), h("div", { class: "skeleton", style: "height:220px" }));
    focusEntryClose();
    try {
      const item = await api(`/api/admin/transcriptions/${id}`);
      // A later open (or close + reopen) supersedes this response.
      if (overlay.hidden || seq !== entrySeq) return;
      renderEntry(item);
    } catch (error) {
      if (overlay.hidden || seq !== entrySeq) return;
      replace(
        $("#entry-body"),
        emptyState({
          iconName: "alert",
          title: "Could not load this entry",
          message: error.message,
          action: { label: "Retry", onClick: () => openEntry(id) },
        })
      );
    }
  }

  function focusEntryClose() {
    setTimeout(() => {
      const top = state.overlays[state.overlays.length - 1];
      if (top && top.selector === "#entry-overlay") $(".drawer-head .icon-btn").focus({ preventScroll: true });
    }, 40);
  }

  /* Original vs cleaned text — shared by the entry drawer and the web recorder. */

  function cleanupBadgeText(item) {
    if (item.cleanup_status === "applied") return `Cleaned by ${item.cleanup_model || "the cleanup model"}`;
    if (item.cleanup_status === "failed") return "Failed";
    return "Skipped";
  }

  function cleanupBadge({ status, model, ms, error }) {
    if (!status || status === "off") return null;
    let label;
    let tone;
    if (status === "edited") {
      label = "Edited by hand";
      tone = "applied";
    } else if (status === "applied") {
      label = `Cleaned by ${model || "the cleanup model"}${ms !== null && ms !== undefined ? ` · ${formatMs(ms)}` : ""}`;
      tone = "applied";
    } else if (status === "failed") {
      label = "Cleanup failed — showing original";
      tone = "failed";
    } else {
      label = "Cleanup skipped";
      tone = "skipped";
    }
    return h(
      "span",
      { class: `cleanup-badge ${tone}`, title: error || null },
      icon(status === "failed" ? "alert" : status === "edited" ? "edit" : status === "applied" ? "sparkles" : "clock"),
      h("span", { text: label })
    );
  }

  function segmented({ label, options, value, onChange }) {
    const group = h("div", { class: "seg", role: "group", "aria-label": label });
    const buttons = options.map((option) => {
      const button = h("button", { class: "seg-btn", type: "button", disabled: option.disabled ? true : null, title: option.title || null }, option.label);
      button.addEventListener("click", () => {
        set(option.id);
        onChange(option.id);
      });
      group.append(button);
      return button;
    });
    function set(id) {
      buttons.forEach((button, index) => {
        const on = options[index].id === id;
        button.classList.toggle("active", on);
        button.setAttribute("aria-pressed", String(on));
      });
    }
    set(value);
    group.set = set;
    return group;
  }

  // Returns {bar, view(), text()} for an item that carries raw_text, or null.
  function cleanupToggle(source, onChange) {
    if (typeof source.raw_text !== "string") return null;
    const failed = source.cleanup.status === "failed";
    const edited = source.cleanup.status === "edited";
    let view = failed ? "original" : "cleaned";
    const control = segmented({
      label: "Text version",
      value: view,
      options: [
        { id: "cleaned", label: edited ? "Edited" : "Cleaned", disabled: failed, title: failed ? "Cleanup did not produce a result" : null },
        { id: "original", label: "Original" },
      ],
      onChange: (next) => {
        view = next;
        onChange();
      },
    });
    const badge = cleanupBadge(source.cleanup);
    return {
      bar: h("div", { class: "cleanup-bar" }, control, badge),
      view: () => view,
      text: () => (view === "original" ? source.raw_text : source.text),
    };
  }

  function renderEntry(item) {
    $("#entry-title").textContent = `Entry #${item.id}`;
    $("#entry-body").dataset.entryId = String(item.id);
    const meta = [
      ["Device", item.device_name || "Deleted device"],
      ["Captured", absoluteTime(item.created_at)],
      ["Source", item.endpoint === "live" ? "Live dictation" : item.endpoint === "job" ? "Background job" : item.endpoint === "web" ? "Dashboard recorder" : item.endpoint === "note" ? "Saved text (no audio)" : item.endpoint || "—"],
      ["Detected", `${languageLabel(item.detected_language)} (${item.detected_language || "?"})`],
      ["Task", item.task === "translate" ? "Translate to English" : "Transcribe"],
      ["Audio duration", formatDuration(item.audio_duration_s)],
      ["Processing", formatMs(item.processing_ms)],
      ["Model", item.model || "—"],
    ];
    if (item.edited_at) meta.push(["Edited", absoluteTime(item.edited_at)]);
    if (item.language_probability !== null && item.language_probability !== undefined) {
      meta.push(["Language confidence", `${Math.round(item.language_probability * 100)}%`]);
    }

    // Title: saved when the field loses focus or Enter is pressed.
    const titleInput = h("input", {
      type: "text",
      class: "entry-title-input",
      value: item.title || "",
      placeholder: "Add a title",
      maxlength: "200",
      "aria-label": "Title",
    });
    const saveTitle = () => {
      const value = titleInput.value.trim();
      if (value !== (item.title || "")) updateNote(item, { title: value }, { quiet: true });
    };
    titleInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        titleInput.blur();
      }
    });
    titleInput.addEventListener("blur", saveTitle);

    const full = h("p", { class: "entry-full", text: item.text });
    const status = item.cleanup_status || (item.edited_at ? "edited" : null);
    const toggle = cleanupToggle(
      { text: item.text, raw_text: item.raw_text, cleanup: { status, model: item.cleanup_model, ms: item.cleanup_ms } },
      () => {
        full.textContent = toggle.text();
        full.classList.toggle("is-original", toggle.view() === "original");
      }
    );
    if (toggle) {
      full.textContent = toggle.text();
      full.classList.toggle("is-original", toggle.view() === "original");
    } else if (item.cleanup_status) {
      // Status without a stored original (e.g. an older row): still say what happened.
      meta.push(["Cleanup", cleanupBadgeText(item)]);
    }
    const textBlock = h("div", { class: "entry-text-block" }, full);

    const edit = h("button", { class: "btn btn-secondary", type: "button" }, icon("edit"), "Edit text");
    edit.addEventListener("click", () => {
      const area = h("textarea", { class: "entry-edit", rows: String(Math.min(16, Math.max(4, Math.ceil((item.text || "").length / 60)))), "aria-label": "Transcript text" }, item.text || "");
      const save = h("button", { class: "btn btn-primary btn-sm", type: "button" }, icon("check"), "Save");
      const cancel = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, "Cancel");
      cancel.addEventListener("click", () => renderEntry(item));
      save.addEventListener("click", async () => {
        const value = area.value.trim();
        if (!value) {
          toast("The note text cannot be empty.", "error");
          return;
        }
        save.disabled = true;
        if (value === item.text) renderEntry(item);
        else if (!(await updateNote(item, { text: value }))) save.disabled = false;
      });
      area.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) save.click();
      });
      replace(textBlock, area, h("div", { class: "entry-edit-actions" }, h("span", { class: "muted", text: "The original stays available." }), cancel, save));
      if (toggle) toggle.bar.hidden = true;
      area.focus();
    });

    const star = h("button", { class: "btn btn-secondary" + (item.starred ? " is-on" : ""), type: "button", "aria-pressed": String(Boolean(item.starred)) }, icon(item.starred ? "star-filled" : "star"), item.starred ? "Starred" : "Star");
    star.addEventListener("click", () => updateNote(item, { starred: !item.starred }));
    const copy = h("button", { class: "btn btn-primary", type: "button" }, icon("copy"), "Copy text");
    copy.addEventListener("click", () => {
      const original = toggle && toggle.view() === "original";
      copyText(toggle ? toggle.text() : item.text, original ? "Original text copied" : "Copied");
    });
    const copyMd = h("button", { class: "btn btn-secondary", type: "button" }, icon("book"), "Copy as Markdown");
    copyMd.addEventListener("click", () => copyText(noteMarkdown(item), "Markdown copied"));
    const remove = h("button", { class: "btn btn-danger", type: "button" }, icon("trash"), "Delete");
    remove.addEventListener("click", async () => {
      const result = await confirmAction({
        title: "Delete this transcription?",
        message: "The text is removed from the shared history. This cannot be undone.",
        confirmLabel: "Delete",
        danger: true,
      });
      if (!result) return;
      try {
        await api(`/api/admin/transcriptions/${item.id}`, { method: "DELETE" });
        closeEntry();
        toast("Transcription deleted");
        refreshAfterMutation();
      } catch (error) {
        toast(error.message, "error");
      }
    });
    replace(
      $("#entry-body"),
      titleInput,
      toggle ? toggle.bar : null,
      textBlock,
      h("div", { class: "entry-tags" }, icon("tag"), tagEditor(item)),
      h("div", { class: "detail-actions" }, copy, star, edit, copyMd, remove),
      h(
        "dl",
        { class: "detail-meta" },
        ...meta.map(([label, value]) => h("div", {}, h("dt", { text: label }), h("dd", { text: value })))
      )
    );
  }

  /* ---------------------------------------------------------------- devices: actions */

  async function pairDevice(device) {
    try {
      const payload = await api(`/api/admin/devices/${device.id}/pair`, { method: "POST" });
      state.devices = state.devices.map((item) => (item.id === device.id ? { ...item, ...payload.device } : item));
      openPairing(payload.device, payload.pairing);
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function revokeDevice(device) {
    const result = await confirmAction({
      title: `Revoke ${device.display_name}?`,
      message: "Its key stops working immediately. History is kept and the device can be paired again later.",
      confirmLabel: "Revoke key",
      danger: true,
    });
    if (!result) return;
    try {
      await api(`/api/admin/devices/${device.id}/revoke`, { method: "POST" });
      toast("Device revoked");
      refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function deleteDevice(device) {
    const result = await confirmAction({
      title: `Delete ${device.display_name}?`,
      message: "The device disappears from the overview. By default its transcriptions stay in history as “Deleted device”.",
      confirmLabel: "Delete device",
      danger: true,
      checkbox: { label: "Also delete all transcriptions from this device", checked: false },
    });
    if (!result) return;
    try {
      const query = result.checked ? "?delete_history=true" : "?delete_history=false";
      await api(`/api/admin/devices/${device.id}${query}`, { method: "DELETE" });
      toast(result.checked ? "Device and its history deleted" : "Device deleted; history kept");
      refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function rotateDeviceKey(device) {
    const confirmed = await confirmAction({
      title: `Rotate the key for ${device.display_name}?`,
      message:
        "A new key is created and the current one stops working immediately, so the device gets errors until you paste the new key into it. " +
        "The new key is shown once, so have the device ready. Any open pairing link for this device is cancelled.",
      confirmLabel: "Rotate key",
      danger: true,
    });
    if (!confirmed) return;
    try {
      const payload = await api(`/api/admin/devices/${device.id}/rotate`, { method: "POST" });
      state.devices = state.devices.map((item) => (item.id === device.id ? { ...item, ...payload.device } : item));
      const done = h("button", { class: "btn btn-primary", type: "button" }, "Done");
      done.addEventListener("click", closeModal);
      openModal({
        title: `New key for ${payload.device.display_name}`,
        body: [
          h("p", { class: "modal-intro", text: "The previous key no longer works. Paste this key into the device now." }),
          revealPanel(payload, {
            heading: "New API key — shown once",
            note: "Copy it before closing this window. It cannot be shown again; rotate again if it is lost.",
          }),
        ],
        footer: [done],
        sticky: true,
      });
      refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  function openAddDevice() {
    const nameInput = h("input", { id: "device-name", type: "text", maxlength: "80", placeholder: "e.g. Alice’s iPhone", required: "required", autocomplete: "off" });
    const kindOptions = ["iphone", "ipad", "mac", "windows", "linux", "android", "web", "other"];
    const kindGrid = h("div", { class: "kind-grid", role: "radiogroup", "aria-label": "Device kind" });
    kindOptions.forEach((kind, index) => {
      const radio = h("input", { type: "radio", name: "device-kind", value: kind, checked: kind === "iphone" ? true : null });
      kindGrid.append(
        h("label", { class: "kind-option" }, radio, h("span", {}, icon(DEVICE_ICONS[kind]), KIND_LABELS[kind]))
      );
    });
    const form = h(
      "form",
      { id: "add-device-form" },
      h("div", { class: "field" }, h("label", { for: "device-name", text: "Name" }), nameInput),
      h("div", { class: "field" }, h("span", { class: "field-label", text: "Kind" }), kindGrid)
    );
    const cancel = h("button", { class: "btn btn-secondary", type: "button" }, "Cancel");
    cancel.addEventListener("click", closeModal);
    const add = h("button", { class: "btn btn-primary", type: "submit", form: "add-device-form" }, icon("plus"), "Add device");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const kind = (form.querySelector('input[name="device-kind"]:checked') || {}).value || "other";
      const name = nameInput.value.trim();
      if (!name) {
        nameInput.focus();
        return;
      }
      add.disabled = true;
      try {
        const payload = await api("/api/admin/devices", { method: "POST", body: { name, kind } });
        closeModal();
        toast("Device created");
        await loadDevices();
        if (state.view === "overview") renderDeviceCards($("#device-grid"), "overview");
        if (state.view === "devices") renderDeviceCards($("#devices-grid"), "devices");
        openPairing(payload.device, payload.pairing);
      } catch (error) {
        toast(error.message, "error");
      } finally {
        add.disabled = false;
      }
    });
    openModal({ title: "Add a device", body: form, footer: [cancel, add] });
    setTimeout(() => nameInput.focus(), 30);
  }

  const VOCABULARY_MAX = 1000;

  function editDevice(device) {
    const nameInput = h("input", { id: "edit-device-name", type: "text", maxlength: "80", value: device.name, required: "required" });
    const select = h(
      "select",
      { id: "edit-device-kind" },
      ...Object.entries(KIND_LABELS)
        .filter(([kind]) => kind !== "web" || device.kind === "web")
        .map(([kind, label]) => new Option(label, kind, false, device.kind === kind))
    );
    const vocabulary = h(
      "textarea",
      {
        id: "edit-device-vocabulary",
        rows: "4",
        maxlength: String(VOCABULARY_MAX),
        spellcheck: "false",
        placeholder: "e.g. Kubernetes, Priya Raghavan, Whisper Hub",
        "aria-describedby": "edit-device-vocabulary-note",
      },
      device.vocabulary || ""
    );
    const counter = h("span", { class: "field-counter", "aria-hidden": "true" });
    const syncCounter = () => {
      counter.textContent = `${vocabulary.value.length} / ${VOCABULARY_MAX}`;
    };
    vocabulary.addEventListener("input", syncCounter);
    syncCounter();
    const forwardNote = h("p", { class: "field-note forward-note" });
    const error = h("p", { class: "form-error", role: "alert", hidden: true });
    const form = h(
      "form",
      { id: "edit-device-form" },
      h("div", { class: "field" }, h("label", { for: "edit-device-name", text: "Name" }), nameInput),
      h("div", { class: "field" }, h("label", { for: "edit-device-kind", text: "Kind" }), select),
      h(
        "div",
        { class: "field" },
        h("label", { for: "edit-device-vocabulary", text: "Custom vocabulary" }),
        vocabulary,
        h(
          "p",
          { class: "field-note field-note-row", id: "edit-device-vocabulary-note" },
          h("span", { text: "Names, jargon and product terms Whisper should spell correctly. Leave empty to use the hub default." }),
          counter
        )
      ),
      forwardNote,
      error
    );
    api("/api/admin/destinations")
      .then((payload) => {
        const targets = payload.destinations.filter((item) => item.enabled && (!item.device_ids || item.device_ids.includes(device.id)));
        replace(
          forwardNote,
          icon("send"),
          h("span", { text: targets.length ? `Forwarded to ${targets.map((item) => item.name).join(", ")}.` : "Not forwarded anywhere." }),
          h("a", { class: "link", href: "#/settings", onclick: () => closeModal(), text: "Manage forwarding" })
        );
      })
      .catch(() => {});
    const cancel = h("button", { class: "btn btn-secondary", type: "button" }, "Cancel");
    cancel.addEventListener("click", closeModal);
    const save = h("button", { class: "btn btn-primary", type: "submit", form: "edit-device-form" }, "Save changes");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      error.hidden = true;
      save.disabled = true;
      try {
        await api(`/api/admin/devices/${device.id}`, {
          method: "PATCH",
          body: { name: nameInput.value.trim(), kind: select.value, vocabulary: vocabulary.value.trim() },
        });
        closeModal();
        toast("Device updated");
        refreshAfterMutation();
      } catch (failure) {
        error.textContent = failure.message;
        error.hidden = false;
      } finally {
        save.disabled = false;
      }
    });
    openModal({ title: "Edit device", body: form, footer: [cancel, save] });
  }

  function confirmAction({ title, message, confirmLabel = "Confirm", danger = false, checkbox = null }) {
    return new Promise((resolve) => {
      let settled = false;
      const finish = (value) => {
        if (settled) return;
        settled = true;
        resolve(value);
      };
      let checkboxNode = null;
      let checked = false;
      const body = [h("p", { class: "modal-intro", text: message })];
      if (checkbox) {
        const input = h("input", { type: "checkbox", checked: checkbox.checked ? true : null });
        checked = Boolean(checkbox.checked);
        input.addEventListener("change", () => {
          checked = input.checked;
        });
        checkboxNode = h("label", { class: "checkbox" }, input, h("span", { text: checkbox.label }));
        body.push(checkboxNode);
      }
      const cancel = h("button", { class: "btn btn-secondary", type: "button" }, "Cancel");
      cancel.addEventListener("click", () => closeModal());
      const confirm = h("button", { class: `btn ${danger ? "btn-danger" : "btn-primary"}`, type: "button" }, confirmLabel);
      confirm.addEventListener("click", () => {
        finish({ checked });
        closeModal();
      });
      openModal({ title, body, footer: [cancel, confirm], onClose: () => finish(null) });
      setTimeout(() => confirm.focus({ preventScroll: true }), 40);
    });
  }

  /* ---------------------------------------------------------------- pairing modal */

  // The server reports whether the device's latest pairing code is open, claimed or
  // expired, so "linked" never depends on guessing from the device status.
  function syncPairWithDevices() {
    const pair = state.pair;
    if (!pair) return;
    const current = state.devices.find((item) => item.id === pair.deviceId);
    if (!current) return;
    pair.device = current;
    if (current.deleted) pair.deleted = true;
  }

  async function pollPairingState() {
    const pair = state.pair;
    if (!pair) return;
    try {
      const payload = await api(`/api/admin/devices/${pair.deviceId}/pairing`);
      if (state.pair !== pair) return;
      const info = payload.pairing;
      if (!info) {
        // The code was invalidated: the device was revoked, deleted or its key rotated.
        pair.invalidated = true;
      } else if (info.expires_at !== pair.pairing.expires_at) {
        return; // a reply about the previous code, not the one on screen
      } else if (info.claimed) {
        pair.linked = true;
      } else if (info.expired) {
        pair.expired = true;
      }
      updatePairStatus();
      updatePairActions();
      updatePairExpiry();
    } catch (error) {
      /* keep waiting */
    }
  }

  function openPairing(device, pairing) {
    state.pair = {
      deviceId: device.id,
      device,
      pairing,
      revealed: null,
      linked: false,
      expired: false,
      deleted: false,
      busy: false,
      invalidated: false,
    };
    openModal(pairModalContent());
    startPairTimers();
  }

  function startPairTimers() {
    stopPairTimers();
    state.pairTimer = setInterval(pollPairingState, 3000);
    state.pairClock = setInterval(updatePairExpiry, 1000);
  }

  // Loopback addresses and bare hostnames cannot be reached from a phone.
  function unreachablePairHost(urlString) {
    let host = "";
    try {
      host = new URL(urlString).hostname.toLowerCase().replace(/^\[|\]$/g, "");
    } catch (error) {
      return "";
    }
    if (host === "localhost" || host.endsWith(".localhost")) return host;
    if (host === "::1" || host === "::" || host === "0:0:0:0:0:0:0:1" || host === "0.0.0.0" || /^127\./.test(host)) return host;
    if (host.includes(":") || /^\d+\.\d+\.\d+\.\d+$/.test(host)) return "";
    return host.includes(".") ? "" : host;
  }

  function pairModalContent() {
    const pair = state.pair;
    const device = pair.device;
    const qr = h("div", { class: "qr-card", id: "pair-qr", html: pair.pairing.qr_svg });
    // The server's SVG has a fixed width/height and no viewBox, so CSS sizing would only
    // grow the empty canvas around a small code. A viewBox lets it fill the card.
    const qrSvg = qr.querySelector("svg");
    if (qrSvg && !qrSvg.getAttribute("viewBox") && qrSvg.getAttribute("width") && qrSvg.getAttribute("height")) {
      qrSvg.setAttribute("viewBox", `0 0 ${qrSvg.getAttribute("width")} ${qrSvg.getAttribute("height")}`);
    }
    const urlBox = h("div", { class: "copy-box" }, h("code", { text: pair.pairing.url }), h("button", { class: "icon-btn", type: "button", "aria-label": "Copy pairing link", onclick: () => copyText(pair.pairing.url, "Pairing link copied") }, icon("copy")));
    const status = h("div", { class: "pair-status", id: "pair-status", role: "status" });
    const expiry = h("p", { class: "pair-expiry", id: "pair-expiry" });
    const actions = h("div", { class: "pair-actions", id: "pair-actions" });
    const reveal = h("div", { id: "pair-reveal" });
    const badHost = unreachablePairHost(pair.pairing.url);
    let warning = null;
    if (badHost) {
      let shown = badHost;
      try {
        shown = new URL(pair.pairing.url).host;
      } catch (error) {
        /* keep the hostname */
      }
      const settings = h("a", { href: "#/settings", class: "link" }, "Open Settings");
      settings.addEventListener("click", closeModal);
      warning = h(
        "div",
        { class: "insecure-note pair-warning", role: "alert" },
        icon("alert"),
        h(
          "div",
          {},
          h("strong", { text: `This link points at ${shown}` }),
          h("span", { text: "Set the Public URL in Settings → Address so phones can reach it. " }),
          settings
        )
      );
    }
    const body = [
      h("p", { class: "modal-intro", text: `Scan this code with ${device.display_name}, or open the link on the device you are pairing. Codes last 15 minutes and work once.` }),
      warning,
      h("div", { class: "qr-wrap" }, qr),
      urlBox,
      expiry,
      status,
      actions,
      reveal,
    ];
    const close = h("button", { class: "btn btn-secondary", type: "button" }, "Close");
    close.addEventListener("click", closeModal);
    setTimeout(() => {
      updatePairStatus();
      updatePairActions();
      updatePairExpiry();
    }, 0);
    return { title: `Pair ${device.display_name}`, body, footer: [close], className: "modal-qr" };
  }

  const PAIRING_TTL_MS = 15 * 60 * 1000;

  function pairRemainingMs() {
    const expires = Date.parse(state.pair.pairing.expires_at);
    // Capped at the code lifetime: the Date header only has whole-second resolution.
    return Number.isNaN(expires) ? Infinity : Math.min(PAIRING_TTL_MS, expires - serverNow());
  }

  function formatCountdown(ms) {
    const total = Math.max(0, Math.ceil(ms / 1000));
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
  }

  function updatePairExpiry() {
    const node = $("#pair-expiry");
    if (!node || !state.pair) return;
    const pair = state.pair;
    const remaining = pairRemainingMs();
    const finished = pair.linked || Boolean(pair.revealed);
    if (remaining <= 0 && !finished && !pair.expired) {
      pair.expired = true;
      updatePairStatus();
      updatePairActions();
    }
    node.hidden = finished || !Number.isFinite(remaining);
    node.textContent = pair.expired || remaining <= 0 ? "This code has expired." : `Code expires in ${formatCountdown(remaining)}`;
    node.classList.toggle("is-soon", remaining > 0 && remaining < 60000);
    const qr = $("#pair-qr");
    if (qr) qr.classList.toggle("is-expired", pair.expired || finished);
  }

  function updatePairStatus() {
    const status = $("#pair-status");
    if (!status || !state.pair) return;
    const pair = state.pair;
    if (pair.revealed) {
      status.className = "pair-status linked";
      status.replaceChildren(icon("check"), h("span", { text: "Device linked. The key is shown below — copy it now." }));
    } else if (pair.linked) {
      status.className = "pair-status linked";
      status.replaceChildren(icon("check"), h("span", { text: "Device linked — the key was shown on the device. Use New code to pair it again." }));
    } else if (pair.deleted) {
      status.className = "pair-status expired";
      status.replaceChildren(icon("alert"), h("span", { text: "This device was deleted, so the code no longer works." }));
    } else if (pair.invalidated) {
      status.className = "pair-status expired";
      status.replaceChildren(icon("alert"), h("span", { text: "This code is no longer valid: the device was revoked or its key was rotated. Create a new one." }));
    } else if (pair.expired) {
      status.className = "pair-status expired";
      status.replaceChildren(icon("alert"), h("span", { text: "This code expired before anyone used it. Create a new one." }));
    } else {
      status.className = "pair-status";
      status.replaceChildren(h("span", { class: "spinner", "aria-hidden": "true" }), h("span", { text: "Waiting for the device to scan…" }));
    }
  }

  function updatePairActions() {
    const actions = $("#pair-actions");
    if (!actions || !state.pair) return;
    const pair = state.pair;
    const dead = pair.expired || pair.deleted || pair.invalidated;
    const used = Boolean(pair.revealed) || pair.linked;
    const hadFocus = actions.contains(document.activeElement) ? document.activeElement.id : "";
    actions.replaceChildren();
    const claim = h("button", { class: "btn btn-primary", type: "button", id: "pair-claim" }, icon("key"), "I’m on this device — show key here");
    claim.disabled = used || dead || pair.busy;
    claim.addEventListener("click", claimPairing);
    const open = h("a", { class: "btn btn-secondary", href: `/pair/${encodeURIComponent(pair.pairing.code)}`, target: "_blank", rel: "noopener noreferrer" }, icon("arrow"), "Open pairing page");
    if (used || dead) {
      open.setAttribute("aria-disabled", "true");
      open.tabIndex = -1;
      open.classList.add("is-disabled");
      open.removeAttribute("href");
    }
    const fresh = h("button", { class: "btn btn-secondary", type: "button", id: "pair-new-code" }, icon("refresh"), "New code");
    // A new code replaces this dialog's content, which would drop a key that is only shown once.
    fresh.disabled = Boolean(pair.revealed) || pair.busy || pair.deleted;
    fresh.addEventListener("click", newPairingCode);
    actions.append(claim, open, fresh);
    if (hadFocus) {
      const again = document.getElementById(hadFocus);
      if (again && !again.disabled) again.focus({ preventScroll: true });
    }
  }

  async function newPairingCode() {
    const pair = state.pair;
    if (!pair || pair.busy) return;
    pair.busy = true;
    updatePairActions();
    try {
      const payload = await api(`/api/admin/devices/${pair.deviceId}/pair`, { method: "POST" });
      if (state.pair !== pair) return;
      state.devices = state.devices.map((item) => (item.id === pair.deviceId ? { ...item, ...payload.device } : item));
      pair.device = payload.device;
      pair.pairing = payload.pairing;
      pair.linked = false;
      pair.expired = false;
      pair.invalidated = false;
      pair.revealed = null;
      pair.busy = false;
      setModalContent(pairModalContent());
      toast("New pairing code created");
      setTimeout(() => {
        const target = document.getElementById("pair-new-code");
        if (target) target.focus({ preventScroll: true });
      }, 10);
    } catch (error) {
      toast(error.message, "error");
      if (state.pair === pair) {
        pair.busy = false;
        updatePairActions();
      }
    }
  }

  async function claimPairing() {
    const pair = state.pair;
    if (!pair || pair.busy) return;
    pair.busy = true;
    updatePairActions();
    try {
      const payload = await api(`/pair/${encodeURIComponent(pair.pairing.code)}?format=json`, { method: "POST" });
      if (state.pair !== pair) return;
      pair.revealed = payload;
      pair.linked = true;
      pair.busy = false;
      state.modalSticky = true;
      toast("Device linked");
      updatePairStatus();
      updatePairActions();
      updatePairExpiry();
      const reveal = $("#pair-reveal");
      if (reveal) {
        replace(reveal, revealPanel(payload));
        const copyKey = $(".reveal .copy-box button", reveal);
        if (copyKey) copyKey.focus({ preventScroll: true });
      }
      refreshAfterMutation();
    } catch (error) {
      toast(error.message, "error");
      if (state.pair === pair) {
        pair.busy = false;
        if (error.status === 410 || error.status === 404) pair.expired = true;
        updatePairStatus();
        updatePairActions();
        updatePairExpiry();
      }
    }
  }

  function stepList(steps) {
    return h(
      "ol",
      { class: "steps" },
      ...steps.map((step) => h("li", {}, richFragment(step)))
    );
  }

  // Optional extras under a guide's basic steps, one collapsed section each.
  function addonList(addons) {
    if (!addons || !addons.length) return null;
    return h(
      "div",
      { class: "guide-addons" },
      h("h4", { class: "addons-title", text: "Add more (optional)" }),
      h("p", { class: "field-note", text: "The steps above are a complete shortcut. Each extra below is independent: open the ones you want." }),
      ...addons.map((addon) =>
        h(
          "details",
          { class: "details addon" },
          h("summary", {}, richFragment(addon.title)),
          addon.summary ? h("p", { class: "field-note addon-summary" }, richFragment(addon.summary)) : null,
          stepList(addon.steps)
        )
      )
    );
  }

  function richFragment(text) {
    const fragment = document.createDocumentFragment();
    const pattern = /(`[^`]+`|\*\*[^*]+\*\*)/g;
    let lastIndex = 0;
    let match;
    while ((match = pattern.exec(text)) !== null) {
      if (match.index > lastIndex) fragment.append(text.slice(lastIndex, match.index));
      const token = match[0];
      if (token.startsWith("`")) fragment.append(h("code", { text: token.slice(1, -1) }));
      else fragment.append(h("strong", { text: token.slice(2, -2) }));
      lastIndex = match.index + token.length;
    }
    if (lastIndex < text.length) fragment.append(text.slice(lastIndex));
    return fragment;
  }

  function revealPanel(payload, { heading = "API key — shown once", note = "This key will not be shown again. The setup page on the paired device walks through the client steps." } = {}) {
    const setup = payload.setup;
    const keyBox = h(
      "div",
      { class: "copy-box secret" },
      h("code", { text: payload.api_key }),
      h("button", { class: "btn btn-quiet", type: "button", onclick: () => copyText(payload.api_key, "API key copied") }, "Copy")
    );
    const panel = h(
      "div",
      { class: "reveal" },
      h("h3", { text: heading }),
      keyBox,
      h("p", { class: "reveal-note", text: note })
    );
    if (setup && setup.guide) {
      panel.append(
        h("details", { class: "guide", style: "margin-top:12px" }, h("summary", {}, h("h3", { text: setup.guide.title }), h("span", { class: "chev" }, icon("chevron"))), h("div", { class: "guide-body" }, stepList(setup.guide.steps), addonList(setup.guide.addons)))
      );
    }
    return panel;
  }

  /* ---------------------------------------------------------------- background jobs */

  const JOB_ACTIVE = new Set(["queued", "running"]);
  let jobsKey = "";

  async function loadJobs() {
    try {
      const payload = await api("/api/admin/jobs");
      state.jobs = payload.jobs || [];
    } catch (error) {
      return;
    }
    renderJobs();
    scheduleJobPoll();
    if (state.record && state.record.mode === "file" && state.record.jobId) updateRecordUI();
  }

  // While a job runs, refresh every 2 s; otherwise the 10 s live refresh is enough.
  function scheduleJobPoll() {
    clearTimeout(state.jobsTimer);
    state.jobsTimer = null;
    if (!state.authenticated || !state.jobs.some((job) => JOB_ACTIVE.has(job.status))) return;
    state.jobsTimer = setTimeout(async () => {
      const wasActive = new Set(state.jobs.filter((job) => JOB_ACTIVE.has(job.status)).map((job) => job.id));
      await loadJobs();
      if (state.jobs.some((job) => wasActive.has(job.id) && job.status === "done")) {
        toast("Background transcription finished");
        refreshAfterMutation();
      }
    }, 2000);
  }

  function jobStatusText(job) {
    if (job.status === "queued") return job.queue_position ? `Queued · #${job.queue_position}` : "Queued";
    if (job.status === "running") {
      if (job.duration && job.processed_seconds) return `${formatAudioTime(job.processed_seconds)} of ${formatAudioTime(job.duration)}`;
      return "Transcribing…";
    }
    if (job.status === "done") return `Done · ${formatDuration(job.duration)}`;
    if (job.status === "cancelled") return "Cancelled";
    return job.error || "Failed";
  }

  function jobRow(job) {
    const progress = job.status === "done" ? 1 : job.progress || 0;
    const actions = [];
    if (JOB_ACTIVE.has(job.status)) {
      const cancel = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, "Cancel");
      cancel.addEventListener("click", async () => {
        try {
          await api(`/api/admin/jobs/${job.id}`, { method: "DELETE" });
          loadJobs();
        } catch (error) {
          toast(error.message, "error");
        }
      });
      actions.push(cancel);
    } else {
      if (job.status === "done") {
        if (job.transcription_id) {
          const open = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, "Open");
          open.addEventListener("click", () => openEntry(job.transcription_id));
          actions.push(open);
        }
        const menu = h(
          "details",
          { class: "menu" },
          h("summary", { class: "btn btn-secondary btn-sm", "aria-label": "Download" }, icon("download")),
          h(
            "div",
            { class: "menu-list", role: "menu" },
            ...[
              ["text", "Text (.txt)", "txt"],
              ["srt", "Subtitles (.srt)", "srt"],
              ["vtt", "WebVTT (.vtt)", "vtt"],
              ["verbose_json", "Segments (.json)", "json"],
            ].map(([format, label, ext]) =>
              h("a", {
                role: "menuitem",
                href: `/api/admin/jobs/${job.id}/result?response_format=${format}`,
                download: `${(job.filename || "transcript").replace(/\.[^.]+$/, "")}.${ext}`,
                text: label,
              })
            )
          )
        );
        actions.push(menu);
      }
      const remove = h("button", { class: "icon-btn", type: "button", "aria-label": "Remove from list", title: "Remove from list" }, icon("x"));
      remove.addEventListener("click", async () => {
        try {
          await api(`/api/admin/jobs/${job.id}`, { method: "DELETE" });
          loadJobs();
        } catch (error) {
          toast(error.message, "error");
        }
      });
      actions.push(remove);
    }
    return h(
      "div",
      { class: `job-row status-${job.status}` },
      h("span", { class: "job-icon" }, icon(job.status === "failed" ? "alert" : job.status === "done" ? "check" : "file")),
      h(
        "div",
        { class: "job-main" },
        h(
          "div",
          { class: "job-line" },
          h("strong", { class: "job-name", text: job.filename || "Recording" }),
          h("span", { class: "muted", text: `${job.device.name || "Deleted device"} · ${relativeTime(job.created_at)}` })
        ),
        JOB_ACTIVE.has(job.status) || job.status === "done"
          ? h("div", { class: "progress job-progress" }, h("div", { class: "progress-bar", style: `width:${Math.round(progress * 100)}%` }))
          : null,
        h("span", { class: "job-status" + (job.status === "failed" ? " error" : ""), text: jobStatusText(job) })
      ),
      h("div", { class: "job-actions" }, ...actions)
    );
  }

  function renderJobs() {
    const panel = $("#jobs-panel");
    if (!panel) return;
    const jobs = state.jobs.slice(0, 8);
    panel.hidden = !jobs.length;
    const key = JSON.stringify(jobs.map((job) => [job.id, job.status, job.progress, job.queue_position]));
    if (key === jobsKey) return;
    jobsKey = key;
    const active = state.jobs.filter((job) => JOB_ACTIVE.has(job.status)).length;
    $("#jobs-summary").textContent = active ? `${active} in progress · dictation keeps its own lane` : "Long recordings run here without holding up dictation.";
    replace($("#job-list"), ...jobs.map(jobRow));
  }

  async function queueJob(file) {
    const form = new FormData();
    form.append("file", file, file.name || "recording");
    const job = await api("/api/admin/jobs", { method: "POST", form, timeout: API_LONG_TIMEOUT_MS * 5 });
    state.jobs = [job, ...state.jobs.filter((item) => item.id !== job.id)];
    jobsKey = "";
    renderJobs();
    scheduleJobPoll();
    return job;
  }

  /* ---------------------------------------------------------------- record modal */

  function recordSupported() {
    return Boolean(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  }

  function liveSupported() {
    return recordSupported() && "AudioWorkletNode" in window && "WebSocket" in window;
  }

  const RECORD_MODE_KEY = "whub-record-mode";

  function openRecordModal(initialMode) {
    if (window.isSecureContext && !recordSupported()) {
      toast("This browser cannot record audio.", "error");
    }
    const stored = (() => {
      try {
        return localStorage.getItem(RECORD_MODE_KEY);
      } catch (error) {
        return null;
      }
    })();
    let mode = typeof initialMode === "string" ? initialMode : stored || (liveSupported() ? "live" : "record");
    if (mode === "live" && !liveSupported()) mode = recordSupported() ? "record" : "file";
    if (mode === "record" && !recordSupported()) mode = "file";
    const record = {
      mode,
      status: "idle",
      cancelled: false,
      chunks: [],
      stream: null,
      recorder: null,
      timer: null,
      startedAt: 0,
      levelRaf: null,
      audioContext: null,
      result: null,
      pending: null,
      error: "",
      live: null,
      jobId: null,
      refs: {},
    };
    state.record = record;
    const wrapper = h("div", { class: "record-wrap" });
    const supported = recordSupported();
    if (!supported) {
      wrapper.append(
        h(
          "div",
          { class: "insecure-note", style: "margin-bottom:16px" },
          icon("lock"),
          h(
            "div",
            {},
            h("strong", { text: "Recording needs HTTPS or localhost" }),
            h(
              "span",
              {
                text: window.isSecureContext
                  ? "This browser does not expose MediaRecorder. Upload an audio file instead."
                  : "Browsers block the microphone on plain-HTTP LAN addresses. Open the dashboard through its HTTPS URL, or upload an audio file.",
              }
            )
          )
        )
      );
    }
    const modes = segmented({
      label: "Recording mode",
      value: mode,
      options: [
        { id: "live", label: "Live", disabled: !liveSupported(), title: "Text appears while you speak" },
        { id: "record", label: "Record & send", disabled: !supported, title: "Record, then transcribe the whole clip" },
        { id: "file", label: "Upload file", title: "Transcribe a file in the background" },
      ],
      onChange: (next) => setRecordMode(next),
    });
    const button = h("button", { class: "record-button", type: "button", "aria-label": "Start recording", disabled: supported ? null : true }, icon("mic"));
    const timer = h("div", { class: "record-time", text: "00:00" });
    const levels = h("div", { class: "levels", "aria-hidden": "true" }, ...Array.from({ length: 7 }, () => h("i")));
    const hint = h("p", { class: "record-hint" });
    const stage = h("div", { class: "record-stage" }, button, timer, levels, hint);
    const fileInput = h("input", { type: "file", accept: "audio/*,video/*", id: "record-file" });
    const fileStage = h(
      "label",
      { class: "drop-zone", for: "record-file" },
      icon("upload"),
      h("strong", { text: "Choose an audio or video file" }),
      h("span", { class: "muted", text: "It runs as a background job, so long recordings are fine. You can close this window while it works." }),
      fileInput
    );
    fileStage.addEventListener("dragover", (event) => {
      event.preventDefault();
      fileStage.classList.add("dragging");
    });
    fileStage.addEventListener("dragleave", () => fileStage.classList.remove("dragging"));
    fileStage.addEventListener("drop", (event) => {
      event.preventDefault();
      fileStage.classList.remove("dragging");
      const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
      if (file) submitFile(file);
    });
    const result = h("div", { id: "record-result", class: "record-result", "aria-live": "polite" });
    wrapper.append(h("div", { class: "record-modes" }, modes), stage, fileStage, result);
    record.refs = { button, timer, levels, hint, result, stage, fileStage, modes };
    button.addEventListener("click", () => {
      if (record.status === "recording") {
        if (record.mode === "live") stopLive();
        else stopRecording();
      } else if (record.status === "idle" || record.status === "done" || record.status === "error") {
        if (record.mode === "live") beginLive();
        else beginRecording();
      }
    });
    fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (file) submitFile(file);
      fileInput.value = "";
    });
    const close = h("button", { class: "btn btn-secondary", type: "button" }, "Close");
    close.addEventListener("click", closeModal);
    openModal({
      title: "Record a note",
      body: wrapper,
      footer: [close],
      onClose: () => cleanupRecording(true),
    });
    updateRecordUI();
  }

  function setRecordMode(next) {
    const record = state.record;
    if (!record) return;
    if (["starting", "recording", "sending", "finishing"].includes(record.status)) {
      record.refs.modes.set(record.mode);
      return;
    }
    record.mode = next;
    record.status = "idle";
    record.result = null;
    record.pending = null;
    record.error = "";
    record.jobId = null;
    try {
      localStorage.setItem(RECORD_MODE_KEY, next);
    } catch (error) {
      /* private mode */
    }
    updateRecordUI();
  }

  async function submitFile(file) {
    const record = state.record;
    if (!record) return;
    record.status = "sending";
    record.error = "";
    record.result = null;
    updateRecordUI();
    try {
      const job = await queueJob(file);
      if (state.record !== record) return;
      record.jobId = job.id;
      record.status = "idle";
      toast("Queued — transcribing in the background");
    } catch (error) {
      record.status = "error";
      record.error = error.message;
    }
    if (state.record === record) updateRecordUI();
  }

  /* Live: microphone → AudioWorklet (16-bit PCM) → WebSocket → partial + committed text. */

  async function beginLive() {
    const record = state.record;
    if (!record || !liveSupported()) return;
    record.status = "starting";
    record.result = null;
    record.error = "";
    record.cancelled = false;
    record.live = { committed: [], partial: "", ws: null, node: null, source: null, sink: null, done: null };
    updateRecordUI();
    const live = record.live;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
      if (record.cancelled) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      record.stream = stream;
      // Ask the browser to resample to 16 kHz (it filters properly); fall back to the
      // device rate and let the server resample when that is not possible.
      let context;
      let source;
      try {
        context = new AudioContext({ sampleRate: 16000 });
        source = context.createMediaStreamSource(stream);
      } catch (error) {
        if (context) context.close().catch(() => {});
        context = new AudioContext();
        source = context.createMediaStreamSource(stream);
      }
      record.audioContext = context;
      await context.audioWorklet.addModule("/static/pcm-worklet.js");
      const node = new AudioWorkletNode(context, "pcm-capture");
      const sink = context.createGain();
      sink.gain.value = 0;
      source.connect(node);
      node.connect(sink);
      sink.connect(context.destination);
      Object.assign(live, { node, source, sink });
      const protocol = location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(`${protocol}//${location.host}/v1/realtime?sample_rate=${Math.round(context.sampleRate)}`);
      ws.binaryType = "arraybuffer";
      live.ws = ws;
      await new Promise((resolve, reject) => {
        ws.addEventListener("open", resolve, { once: true });
        ws.addEventListener("error", () => reject(new Error("Could not open the live connection.")), { once: true });
      });
      ws.addEventListener("message", (event) => handleLiveEvent(record, event));
      ws.addEventListener("close", () => {
        if (state.record !== record || record.live !== live) return;
        if (record.status === "recording" || record.status === "finishing") {
          stopStream(record);
          record.status = "error";
          record.error = "The live connection closed. Whatever was already said is saved in History.";
          updateRecordUI();
        }
      });
      node.port.onmessage = (event) => {
        if (ws.readyState === WebSocket.OPEN) ws.send(event.data);
      };
      record.status = "recording";
      record.startedAt = Date.now();
      record.timer = setInterval(() => {
        const elapsed = Math.floor((Date.now() - record.startedAt) / 1000);
        record.refs.timer.textContent = `${String(Math.floor(elapsed / 60)).padStart(2, "0")}:${String(elapsed % 60).padStart(2, "0")}`;
      }, 250);
      startLevels(record, stream);
      updateRecordUI();
    } catch (error) {
      teardownLive(record);
      stopStream(record);
      record.status = "error";
      record.error = error && error.name === "NotAllowedError" ? "Microphone permission was denied." : (error && error.message) || "Could not start live transcription.";
      updateRecordUI();
    }
  }

  function handleLiveEvent(record, event) {
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch (error) {
      return;
    }
    const live = record.live;
    if (!live || state.record !== record) return;
    if (payload.type === "whub.partial") {
      live.partial = payload.text || "";
    } else if (payload.type === "conversation.item.input_audio_transcription.completed") {
      if (payload.transcript) live.committed.push(payload.transcript);
      live.partial = "";
    } else if (payload.type === "whub.session.done") {
      record.result = {
        text: payload.text,
        raw_text: payload.raw_text,
        cleanup: payload.cleanup || {},
        duration: payload.duration,
        processing_ms: payload.processing_ms,
        detected_language: "en",
        task: "transcribe",
        live: true,
      };
      record.status = "done";
      teardownLive(record);
      if (payload.text) toast("Live note saved");
      else toast("No speech detected");
      refreshAfterMutation();
    } else if (payload.type === "error") {
      const code = payload.error && payload.error.code;
      if (code === "invalid_api_key" || code === "server_busy" || code === "invalid_sample_rate") {
        record.status = "error";
        record.error = (payload.error && payload.error.message) || "Live transcription is unavailable.";
        teardownLive(record);
        stopStream(record);
      } else if (code !== "unknown_event") {
        toast((payload.error && payload.error.message) || "Live transcription error", "error");
      }
    } else {
      return;
    }
    renderLiveText(record);
    if (payload.type === "whub.session.done" || payload.type === "error") updateRecordUI();
  }

  function stopLive() {
    const record = state.record;
    if (!record || !record.live) return;
    const live = record.live;
    // Stop the microphone first; the server then finalizes the last utterance.
    if (live.node) live.node.port.onmessage = null;
    stopStream(record);
    record.status = "finishing";
    updateRecordUI();
    if (live.ws && live.ws.readyState === WebSocket.OPEN) {
      live.ws.send(JSON.stringify({ type: "whub.finish" }));
      live.done = setTimeout(() => {
        if (state.record === record && record.status === "finishing") {
          record.status = "error";
          record.error = "The server did not finish in time. Check History for the note.";
          teardownLive(record);
          updateRecordUI();
        }
      }, 90000);
    } else {
      record.status = "error";
      record.error = "The live connection was lost.";
      updateRecordUI();
    }
  }

  function teardownLive(record) {
    const live = record && record.live;
    if (!live) return;
    if (live.done) clearTimeout(live.done);
    if (live.node) {
      live.node.port.onmessage = null;
      try {
        live.node.disconnect();
      } catch (error) {
        /* already disconnected */
      }
    }
    if (live.ws && live.ws.readyState <= WebSocket.OPEN) {
      try {
        live.ws.close();
      } catch (error) {
        /* closing */
      }
    }
    live.ws = null;
    live.node = null;
  }

  function renderLiveText(record) {
    const box = record.refs.liveBox;
    if (!box || !record.live) return;
    const committed = record.live.committed.join(" ");
    const partial = record.live.partial;
    if (!committed && !partial) {
      box.replaceChildren(h("span", { class: "muted", text: record.status === "finishing" ? "Finishing…" : "Start speaking — text appears here." }));
      return;
    }
    replace(
      box,
      committed ? h("span", { class: "live-final", text: committed + (partial ? " " : "") }) : null,
      partial ? h("span", { class: "live-partial", text: partial }) : null
    );
    box.scrollTop = box.scrollHeight;
  }

  function pickMimeType() {
    const types = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];
    if (window.MediaRecorder && MediaRecorder.isTypeSupported) {
      return types.find((type) => MediaRecorder.isTypeSupported(type)) || "";
    }
    return "";
  }

  async function beginRecording() {
    const record = state.record;
    if (!record || !recordSupported()) return;
    record.status = "starting";
    record.result = null;
    record.pending = null;
    record.error = "";
    record.cancelled = false;
    updateRecordUI();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      if (record.cancelled) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      record.stream = stream;
      const mime = pickMimeType();
      record.recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
      record.chunks = [];
      record.recorder.addEventListener("dataavailable", (event) => {
        if (event.data && event.data.size) record.chunks.push(event.data);
      });
      record.recorder.addEventListener("stop", () => {
        const type = (record.recorder && record.recorder.mimeType) || mime || "audio/webm";
        const blob = new Blob(record.chunks, { type });
        stopStream(record);
        if (!record.cancelled) sendRecording(blob, type);
      });
      record.recorder.start(250);
      record.status = "recording";
      record.startedAt = Date.now();
      record.timer = setInterval(() => {
        const elapsed = Math.floor((Date.now() - record.startedAt) / 1000);
        record.refs.timer.textContent = `${String(Math.floor(elapsed / 60)).padStart(2, "0")}:${String(elapsed % 60).padStart(2, "0")}`;
      }, 250);
      startLevels(record, stream);
      updateRecordUI();
    } catch (error) {
      record.status = "error";
      record.error = error && error.name === "NotAllowedError" ? "Microphone permission was denied." : "Could not start the microphone.";
      updateRecordUI();
    }
  }

  function startLevels(record, stream) {
    try {
      // Live mode already has a capture context; reuse it instead of opening a second one.
      record.audioContext = record.audioContext || new (window.AudioContext || window.webkitAudioContext)();
      const source = record.audioContext.createMediaStreamSource(stream);
      const analyser = record.audioContext.createAnalyser();
      analyser.fftSize = 128;
      analyser.smoothingTimeConstant = 0.75;
      source.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);
      const bars = Array.from(record.refs.levels.children);
      const tick = () => {
        if (!state.record || state.record !== record || record.status !== "recording") return;
        analyser.getByteFrequencyData(data);
        bars.forEach((bar, index) => {
          const value = data[Math.min(data.length - 1, Math.floor((index / bars.length) * data.length))] / 255;
          bar.style.height = `${5 + value * 20}px`;
          bar.style.opacity = String(0.35 + value * 0.65);
        });
        record.levelRaf = requestAnimationFrame(tick);
      };
      tick();
    } catch (error) {
      /* levels are decorative */
    }
  }

  function stopStream(record) {
    if (record.timer) {
      clearInterval(record.timer);
      record.timer = null;
    }
    if (record.levelRaf) {
      cancelAnimationFrame(record.levelRaf);
      record.levelRaf = null;
    }
    if (record.stream) {
      record.stream.getTracks().forEach((track) => track.stop());
      record.stream = null;
    }
    if (record.audioContext) {
      record.audioContext.close().catch(() => {});
      record.audioContext = null;
    }
    if (record.refs && record.refs.levels) {
      Array.from(record.refs.levels.children).forEach((bar) => {
        bar.style.height = "5px";
        bar.style.opacity = "0.35";
      });
    }
  }

  function stopRecording() {
    const record = state.record;
    if (!record || !record.recorder) return;
    record.status = "sending";
    updateRecordUI();
    try {
      record.recorder.stop();
    } catch (error) {
      record.status = "error";
      record.error = "Could not stop the recording.";
      updateRecordUI();
    }
  }

  function cleanupRecording(cancelled) {
    const record = state.record;
    if (!record) return;
    record.cancelled = Boolean(cancelled);
    // Closing mid-session is fine: the server stores what was already said.
    teardownLive(record);
    if (record.recorder && record.recorder.state !== "inactive") {
      try {
        record.recorder.stop();
      } catch (error) {
        /* already stopped */
      }
    }
    stopStream(record);
    state.record = null;
  }

  async function sendRecording(blob, mime) {
    const record = state.record;
    if (!record || record.cancelled) return;
    record.status = "sending";
    record.result = null;
    // Keep the audio until it is transcribed, so a failed upload can be retried.
    record.pending = { blob, mime };
    updateRecordUI();
    const extension = String(mime).includes("mp4") ? "m4a" : String(mime).includes("ogg") ? "ogg" : String(mime).includes("wav") ? "wav" : "webm";
    const form = new FormData();
    form.append("file", blob, `recording.${extension}`);
    try {
      const payload = await api("/api/admin/web-transcribe", { method: "POST", form, timeout: API_LONG_TIMEOUT_MS });
      record.result = payload;
      record.pending = null;
      record.status = "done";
      toast(payload.text ? "Transcription ready" : "No speech detected");
      refreshAfterMutation();
    } catch (error) {
      record.status = "error";
      record.error = error.message;
    }
    if (state.record === record) updateRecordUI();
  }

  function retryRecording() {
    const record = state.record;
    if (!record || !record.pending) return;
    sendRecording(record.pending.blob, record.pending.mime);
  }

  function discardRecording() {
    const record = state.record;
    if (!record) return;
    record.pending = null;
    record.error = "";
    record.status = "idle";
    updateRecordUI();
  }

  function updateRecordUI() {
    const record = state.record;
    if (!record) return;
    const { button, timer, levels, hint, result, stage, fileStage, modes } = record.refs;
    if (!button) return;
    const live = record.mode === "live";
    const fileMode = record.mode === "file";
    const busy = ["starting", "recording", "sending", "finishing"].includes(record.status);
    modes.set(record.mode);
    modes.querySelectorAll(".seg-btn").forEach((node, index) => {
      const ids = ["live", "record", "file"];
      const unsupported = (ids[index] === "live" && !liveSupported()) || (ids[index] === "record" && !recordSupported());
      node.disabled = unsupported || (busy && ids[index] !== record.mode);
    });
    stage.hidden = fileMode;
    fileStage.hidden = !fileMode || record.status === "sending";
    button.classList.toggle("recording", record.status === "recording");
    button.classList.toggle("live-mode", live);
    const supported = live ? liveSupported() : recordSupported();
    button.disabled = !supported || record.status === "sending" || record.status === "starting" || record.status === "finishing";
    button.replaceChildren(icon(record.status === "recording" ? "stop" : live ? "bolt" : "mic"));
    button.setAttribute("aria-label", record.status === "recording" ? "Stop" : live ? "Start live transcription" : "Start recording");
    levels.style.visibility = record.status === "recording" ? "visible" : "hidden";
    if (record.status === "idle") timer.textContent = "00:00";
    if (record.status === "recording") hint.textContent = live ? "Listening… pause between sentences. Tap to finish." : "Recording… tap to stop.";
    else if (record.status === "starting") hint.textContent = "Opening the microphone…";
    else if (record.status === "sending") hint.textContent = fileMode ? "Uploading…" : "Transcribing…";
    else if (record.status === "finishing") hint.textContent = "Finishing the last sentence…";
    else if (record.status === "done") hint.textContent = live ? "Saved. Tap to start another live note." : "Done. Record again or upload a file.";
    else if (record.status === "error") hint.textContent = record.pending ? "Your recording is kept. Retry it or discard it." : "Something went wrong. Try again.";
    else if (live) hint.textContent = "Tap and speak — the text appears as you talk.";
    else hint.textContent = supported ? "Tap the microphone, speak, then tap again to stop." : "Upload a recording to transcribe it.";

    replace(result);
    record.refs.liveBox = null;
    if (live && (record.status === "recording" || record.status === "finishing" || (record.status === "starting" && record.live))) {
      const box = h("div", { class: "live-transcript", role: "log", "aria-label": "Live transcript" });
      record.refs.liveBox = box;
      result.append(h("p", { class: "eyebrow", text: "Live" }), box);
      renderLiveText(record);
      return;
    }
    if (fileMode && record.jobId) {
      const job = state.jobs.find((item) => item.id === record.jobId);
      if (job) {
        result.append(jobRow(job));
        if (job.status === "done" && job.text) {
          const copy = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, icon("copy"), "Copy");
          copy.addEventListener("click", () => copyText(job.text));
          result.append(
            h("div", { class: "record-result-text", text: job.text }),
            h("div", { class: "record-result-meta" }, h("span", { text: `${formatDuration(job.duration)} of audio` }), copy)
          );
        }
      }
      return;
    }
    if (record.status === "sending") {
      result.append(h("div", { class: "pair-status", style: "margin-top:14px" }, h("span", { class: "spinner" }), h("span", { text: fileMode ? "Uploading the file…" : "Sending audio to Whisper Hub…" })));
    } else if (record.status === "error") {
      const note = h("div", { class: "insecure-note", role: "alert" }, icon("alert"), h("div", {}, h("strong", { text: "Could not transcribe" }), h("span", { text: record.error })));
      result.append(note);
      if (record.pending) {
        const retry = h("button", { class: "btn btn-primary btn-sm", type: "button" }, icon("refresh"), "Retry");
        retry.addEventListener("click", retryRecording);
        const discard = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, "Discard recording");
        discard.addEventListener("click", discardRecording);
        result.append(h("div", { class: "record-retry" }, retry, discard));
      }
    } else if (record.result) {
      const item = record.result;
      const cleanup = item.cleanup || {};
      const noSpeech = "Whisper heard no speech in that recording.";
      const textNode = h("div", { class: "record-result-text", text: item.text || noSpeech });
      const toggle = cleanupToggle({ text: item.text, raw_text: item.raw_text, cleanup }, () => {
        textNode.textContent = toggle.text() || noSpeech;
      });
      if (toggle) textNode.textContent = toggle.text() || noSpeech;
      const copy = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, icon("copy"), "Copy");
      copy.addEventListener("click", () => {
        const original = toggle && toggle.view() === "original";
        copyText(toggle ? toggle.text() : item.text, original ? "Original text copied" : "Copied");
      });
      // replace() (not the native append) so a missing toggle/badge is skipped, not printed.
      replace(
        result,
        h("p", { class: "eyebrow", text: item.text ? "Result" : "No speech" }),
        toggle ? toggle.bar : cleanupBadge(cleanup) ? h("div", { class: "cleanup-bar" }, cleanupBadge(cleanup)) : null,
        textNode,
        h(
          "div",
          { class: "record-result-meta" },
          h("span", { text: `${item.live ? "Live" : languageSummary(item)} · ${formatDuration(item.duration)} · ${formatMs(item.processing_ms)}` }),
          copy
        )
      );
    }
  }

  /* ---------------------------------------------------------------- setup */

  // Throws on failure: showView renders the inline error + Retry.
  async function loadSetup() {
    state.setup = await api("/api/admin/setup");
    renderSetup();
  }

  function renderSetup() {
    const setup = state.setup;
    if (!setup) return;
    $("#setup-api-base").textContent = setup.api_base;
    $("#setup-endpoint").textContent = setup.endpoint;
    $("#setup-model").textContent = setup.model;
    $("#setup-server-model").textContent = setup.server_model || "—";
    $("#setup-url-note").textContent = setup.https_url
      ? `Recommended: ${setup.base_url} (HTTPS). The LAN address ${setup.lan_url} also works for most clients; browser recording needs HTTPS.`
      : `LAN address: ${setup.base_url}. Plain HTTP works for most clients; browser recording needs HTTPS or localhost.`;
    replace(
      $("#setup-endpoints"),
      ...setup.endpoints.map((endpoint) =>
        h(
          "li",
          {},
          h("span", { class: "method", text: endpoint.method }),
          h("div", {}, h("code", { text: endpoint.path }), h("div", { text: endpoint.description }))
        )
      )
    );
    $("#setup-curl").textContent = setup.curl;
    $("#setup-sdk").textContent = setup.sdk_snippet;
    replace(
      $("#guide-list"),
      ...setup.kinds.map((guide, index) => {
        const details = h(
          "details",
          { class: "guide" },
          h(
            "summary",
            {},
            icon(DEVICE_ICONS[guide.kind] || "devices"),
            h("h3", { text: guide.title }),
            h("span", { class: "client", text: guide.client }),
            h("span", { class: "chev" }, icon("chevron"))
          ),
          h(
            "div",
            { class: "guide-body" },
            stepList(guide.steps),
            addonList(guide.addons),
            guide.alternatives.length ? h("h4", { class: "addons-title alternatives-title", text: "Or use another app" }) : null,
            ...guide.alternatives.map((alternative) =>
              h(
                "details",
                { class: "details", style: "margin-top:12px" },
                h("summary", { text: alternative.title }),
                stepList(alternative.steps),
                addonList(alternative.addons)
              )
            )
          )
        );
        if (index === 0) details.open = true;
        return details;
      })
    );
  }

  /* ---------------------------------------------------------------- setup wizard */

  // Measured on the reference GPU at 16 kHz: small + Parakeet, English-only vs hybrid.
  const NON_ENGLISH_NOTE =
    "Measured with small + Parakeet: about 290 MB extra VRAM, 170 MB extra RAM and 0.5 s extra startup. " +
    "An English clip takes about 80 ms longer (135 ms vs 56 ms).";

  const WIZARD_STEPS = ["Password", "Hardware", "Models", "Address", "Finish"];

  function showWizard(token, tokenValid) {
    state.authenticated = false;
    hideBoot();
    $("#app-shell").hidden = true;
    $("#login-view").hidden = true;
    $("#setup-view").hidden = false;
    state.wizard = {
      token,
      tokenValid,
      step: 1,
      hardware: null,
      passwordSet: false,
      model: "base",
      translateModel: "",
      engine: "whisper",
      nonEnglish: false,
      locked: {},
      publicUrl: location.origin,
      httpsUrl: "",
    };
    if (!tokenValid) {
      renderWizardSteps(1);
      replace(
        $("#wizard-body"),
        h(
          "div",
          { class: "wizard-block" },
          h("h2", { text: "Setup token required" }),
          h("p", {
            text: "Open the setup URL printed in the server log. The same one-time token is in the server's data directory as setup_token (or run `docker logs` for the container).",
          }),
          h("p", { class: "muted", text: "If this instance was just started, copy the URL exactly, including ?token=." }),
          h("button", { class: "btn btn-secondary", type: "button", onclick: () => location.reload() }, "Reload this page")
        )
      );
      return;
    }
    renderWizardStep();
  }

  function renderWizardSteps(current) {
    replace(
      $("#wizard-steps"),
      ...WIZARD_STEPS.map((label, index) =>
        h(
          "li",
          { class: index + 1 === current ? "current" : index + 1 < current ? "done" : "" },
          h("span", { class: "wizard-index", text: String(index + 1) }),
          h("span", { text: label })
        )
      )
    );
  }

  function wizardError(message = "") {
    const node = $("#wizard-error");
    node.textContent = message;
    node.hidden = !message;
  }

  function wizardNav(actions) {
    return h("div", { class: "wizard-actions" }, ...actions);
  }

  function wizardButton(label, onClick, { primary = false, back = false } = {}) {
    const button = h(
      "button",
      { class: `btn ${primary ? "btn-primary" : "btn-secondary"}`, type: "button" },
      back ? icon("arrow") : null,
      label
    );
    button.addEventListener("click", onClick);
    return button;
  }

  function renderWizardStep() {
    const wizard = state.wizard;
    if (!wizard) return;
    wizardError();
    renderWizardSteps(wizard.step);
    const body = $("#wizard-body");
    if (wizard.step === 1) renderWizardPassword(body);
    else if (wizard.step === 2) renderWizardHardware(body);
    else if (wizard.step === 3) renderWizardModels(body);
    else if (wizard.step === 4) renderWizardAddress(body);
    else renderWizardFinish(body);
  }

  function renderWizardPassword(body) {
    const password = h("input", { id: "wizard-password", type: "password", autocomplete: "new-password", minlength: "8", required: "required" });
    const confirm = h("input", { id: "wizard-confirm", type: "password", autocomplete: "new-password", minlength: "8", required: "required" });
    const form = h(
      "form",
      { class: "wizard-block", id: "wizard-password-form" },
      h("h2", { text: "Choose the dashboard password" }),
      h("p", { class: "muted", text: "This password protects the dashboard and settings. It is stored as a scrypt hash." }),
      h("div", { class: "field" }, h("label", { for: "wizard-password", text: "Password" }), password),
      h("div", { class: "field" }, h("label", { for: "wizard-confirm", text: "Confirm password" }), confirm)
    );
    const submit = h("button", { class: "btn btn-primary", type: "submit", form: "wizard-password-form" }, "Continue");
    form.append(wizardNav([submit]));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      wizardError();
      if (password.value.length < 8) {
        wizardError("Use at least 8 characters.");
        password.focus();
        return;
      }
      if (password.value !== confirm.value) {
        wizardError("The passwords do not match.");
        confirm.focus();
        return;
      }
      submit.disabled = true;
      submit.textContent = "Saving…";
      try {
        await api("/api/setup/password", {
          method: "POST",
          body: { token: state.wizard.token, password: password.value, confirm: confirm.value },
        });
        state.wizard.passwordSet = true;
        state.wizard.step = 2;
        renderWizardStep();
      } catch (error) {
        wizardError(error.message);
      } finally {
        submit.disabled = false;
        submit.textContent = "Continue";
      }
    });
    replace(body, form);
    setTimeout(() => password.focus(), 30);
  }

  async function renderWizardHardware(body) {
    const wizard = state.wizard;
    if (!wizard.hardware) {
      replace(body, h("div", { class: "wizard-block" }, h("h2", { text: "Checking this machine…" }), h("div", { class: "skeleton", style: "height:120px" })));
      try {
        const payload = await api(`/api/setup/hardware?token=${encodeURIComponent(wizard.token)}`);
        wizard.hardware = payload.hardware;
        wizard.catalog = payload.catalog;
        // Env-pinned values win over the hardware recommendation (the server ignores them anyway).
        const pinned = payload.values || {};
        wizard.locked = payload.locked || {};
        wizard.model = pinned.model || payload.hardware.recommended_model;
        wizard.translateModel = "translate_model" in pinned ? pinned.translate_model || "" : payload.hardware.recommended_translate_model;
        if (pinned.english_engine) wizard.engine = pinned.english_engine;
        if ("non_english" in pinned) wizard.nonEnglish = Boolean(pinned.non_english);
        if (pinned.public_url) wizard.publicUrl = pinned.public_url;
        if (pinned.https_url) wizard.httpsUrl = pinned.https_url;
      } catch (error) {
        replace(
          body,
          h("div", { class: "wizard-block" }, h("h2", { text: "Could not read the hardware" }), h("p", { class: "form-error", text: error.message }), wizardNav([wizardButton("Try again", () => renderWizardStep())]))
        );
        return;
      }
    }
    const hardware = wizard.hardware;
    const gpuLines = hardware.gpus.length
      ? hardware.gpus.map((gpu) => `${gpu.name}${gpu.vram_gb ? ` · ${gpu.vram_gb} GB VRAM` : ""}`)
      : ["No CUDA GPU detected"];
    replace(
      body,
      h(
        "div",
        { class: "wizard-block" },
        h("h2", { text: "What this machine can do" }),
        h(
          "dl",
          { class: "detail-meta wizard-meta" },
          h("div", {}, h("dt", { text: "GPU" }), h("dd", { text: gpuLines.join(", ") })),
          h("div", {}, h("dt", { text: "CPU cores" }), h("dd", { text: String(hardware.cpu_cores) })),
          h("div", {}, h("dt", { text: "RAM" }), h("dd", { text: hardware.ram_gb ? `${hardware.ram_gb} GB` : "Unknown" })),
          h("div", {}, h("dt", { text: "Parakeet engine" }), h("dd", { text: hardware.moondream ? "Available" : "Not installed" }))
        ),
        h(
          "div",
          { class: "callout" },
          h("strong", { text: `Recommended main model: ${hardware.recommended_model}` }),
          h("span", {
            text: hardware.has_cuda
              ? "A GPU is available, so a larger model is practical. You can pick a different one in the next step."
              : "CPU-only machines work best with a small model. You can pick a different one in the next step.",
          })
        ),
        wizardNav([
          wizardButton("Back", () => {
            state.wizard.step = 1;
            renderWizardStep();
          }, { back: true }),
          wizardButton("Continue", () => {
            state.wizard.step = 3;
            renderWizardStep();
          }, { primary: true }),
        ])
      )
    );
  }

  function translatableModels(catalog) {
    return (catalog || []).filter((model) => model.can_translate);
  }

  function renderWizardModels(body) {
    const wizard = state.wizard;
    const hardware = wizard.hardware;
    const catalog = wizard.catalog || [];
    const mainModels = wizard.nonEnglish
      ? catalog
      : [...catalog].sort((a, b) => Number(b.id.endsWith(".en")) - Number(a.id.endsWith(".en")));
    const mainSelect = h(
      "select",
      { id: "wizard-model" },
      ...mainModels.map((model) => new Option(`${model.label} · about ${model.download_mb} MB download`, model.id, false, model.id === wizard.model))
    );
    const translationSelect = h("select", { id: "wizard-translate-model" });
    const nonEnglish = h("input", {
      id: "wizard-non-english",
      type: "checkbox",
      checked: wizard.nonEnglish ? true : null,
    });
    const engineSelect = h(
      "select",
      { id: "wizard-engine" },
      new Option("Whisper (built in)", "whisper", false, wizard.engine === "whisper"),
      ...(hardware.moondream ? [new Option("Parakeet Ultra (optional, faster English)", "parakeet", false, wizard.engine === "parakeet")] : [])
    );
    const modelNote = h("p", { class: "field-note" });
    const translationNote = h("p", { class: "field-note" });
    const parakeetNote = h("p", { class: "field-note disclosure", hidden: wizard.engine !== "parakeet" });

    function syncModels() {
      const main = catalog.find((model) => model.id === mainSelect.value) || {};
      modelNote.textContent = [main.note, main.can_translate ? "" : "This model cannot translate."].filter(Boolean).join(" ");
      const options = [];
      if (main.can_translate) options.push(new Option("Same as the main model", "", false, wizard.translateModel === ""));
      for (const model of translatableModels(catalog)) options.push(new Option(model.label, model.id, false, model.id === wizard.translateModel));
      translationSelect.replaceChildren(...options);
      if (!main.can_translate && (wizard.translateModel === "" || !options.some((option) => option.value === wizard.translateModel))) {
        wizard.translateModel = wizard.hardware.recommended_translate_model || "medium";
      }
      translationSelect.value = wizard.translateModel;
      if (translationSelect.value !== wizard.translateModel) translationSelect.value = options.length ? options[0].value : "";
      translationNote.textContent = main.can_translate
        ? "Optional. Keep “Same as the main model” unless you want a stronger translator."
        : "Required: the main model cannot translate non-English audio.";
    }
    const translateField = h(
      "div",
      { class: "field" },
      h("label", { for: "wizard-translate-model", text: "Translation model" }),
      translationSelect,
      translationNote
    );
    const nonEnglishField = h(
      "div",
      { class: "field" },
      h("label", { for: "wizard-non-english", text: "Non-English speech (detect language and translate to English)" }),
      nonEnglish,
      h("p", { class: "field-note", text: NON_ENGLISH_NOTE }),
      "non_english" in wizard.locked
        ? h("p", { class: "field-note env-lock", text: `set by ${wizard.locked.non_english}` })
        : null
    );
    if ("non_english" in wizard.locked) nonEnglish.disabled = true;

    function syncEnglishOnly() {
      wizard.nonEnglish = nonEnglish.checked;
      translateField.hidden = !nonEnglish.checked;
      if (nonEnglish.checked) syncModels();
    }
    mainSelect.addEventListener("change", () => {
      wizard.model = mainSelect.value;
      syncModels();
    });
    translationSelect.addEventListener("change", () => {
      wizard.translateModel = translationSelect.value;
    });
    nonEnglish.addEventListener("change", syncEnglishOnly);
    engineSelect.addEventListener("change", () => {
      wizard.engine = engineSelect.value;
      parakeetNote.hidden = wizard.engine !== "parakeet";
    });
    syncModels();
    syncEnglishOnly();

    if (!hardware.moondream) {
      parakeetNote.hidden = true;
    }
    parakeetNote.textContent =
      "Parakeet Ultra uses a proprietary runtime (M87 Labs licence) and sends usage telemetry (hostname, GPU, request counts; never audio or transcript text) to api.moondream.ai. Enable it only if that is acceptable.";

    replace(
      body,
      h(
        "div",
        { class: "wizard-block" },
        h("h2", { text: "Pick the models" }),
        h("p", { class: "muted", text: "You can change all of this later in Settings. English-only speech is the default; enabling non-English speech adds language detection and translation." }),
        h("div", { class: "field" }, h("label", { for: "wizard-model", text: "Main model" }), mainSelect, modelNote),
        nonEnglishField,
        translateField,
        h("div", { class: "field" }, h("label", { for: "wizard-engine", text: "English engine" }), engineSelect, parakeetNote),
        wizardNav([
          wizardButton("Back", () => {
            state.wizard.step = 2;
            renderWizardStep();
          }, { back: true }),
          wizardButton("Continue", () => {
            state.wizard.model = mainSelect.value;
            state.wizard.translateModel = translationSelect.value;
            state.wizard.engine = engineSelect.value;
            state.wizard.step = 4;
            renderWizardStep();
          }, { primary: true }),
        ])
      )
    );
  }

  function renderWizardAddress(body) {
    const wizard = state.wizard;
    const publicUrl = h("input", { id: "wizard-public-url", type: "url", value: wizard.publicUrl, placeholder: "http://hub.example.lan:8765", required: "required" });
    const httpsUrl = h("input", { id: "wizard-https-url", type: "url", value: wizard.httpsUrl, placeholder: "https://whisper.example.com" });
    replace(
      body,
      h(
        "form",
        { class: "wizard-block", id: "wizard-address-form" },
        h("h2", { text: "How devices reach this hub" }),
        h("p", { class: "muted", text: "The public URL is put into pairing links and the client guides. The HTTPS URL is optional; use it when a reverse proxy terminates TLS. Browser recording needs HTTPS or localhost." }),
        h("div", { class: "field" }, h("label", { for: "wizard-public-url", text: "Public URL" }), publicUrl),
        h("div", { class: "field" }, h("label", { for: "wizard-https-url", text: "HTTPS URL (optional)" }), httpsUrl),
        wizardNav([
          wizardButton("Back", () => {
            state.wizard.step = 3;
            renderWizardStep();
          }, { back: true }),
          h("button", { class: "btn btn-primary", type: "submit", form: "wizard-address-form" }, "Continue"),
        ])
      )
    );
    $("#wizard-address-form").addEventListener("submit", (event) => {
      event.preventDefault();
      wizardError();
      try {
        const value = new URL(publicUrl.value);
        if (!["http:", "https:"].includes(value.protocol)) throw new Error();
      } catch (error) {
        wizardError("Enter a full http:// or https:// public URL.");
        return;
      }
      if (httpsUrl.value.trim()) {
        try {
          const value = new URL(httpsUrl.value);
          if (!["http:", "https:"].includes(value.protocol)) throw new Error();
        } catch (error) {
          wizardError("Enter a full http:// or https:// HTTPS URL, or leave it empty.");
          return;
        }
      }
      state.wizard.publicUrl = publicUrl.value.trim();
      state.wizard.httpsUrl = httpsUrl.value.trim();
      state.wizard.step = 5;
      renderWizardStep();
    });
  }

  function renderWizardFinish(body) {
    const wizard = state.wizard;
    const main = (wizard.catalog || []).find((model) => model.id === wizard.model);
    const translate = (wizard.catalog || []).find((model) => model.id === wizard.translateModel);
    const finish = h("button", { class: "btn btn-primary", type: "button" }, "Finish setup");
    finish.addEventListener("click", async () => {
      finish.disabled = true;
      finish.textContent = "Starting models…";
      wizardError();
      try {
        await api("/api/setup/finish", {
          method: "POST",
          body: {
            token: wizard.token,
            model: wizard.model,
            translate_model: wizard.translateModel,
            english_engine: wizard.engine,
            non_english: wizard.nonEnglish,
            public_url: wizard.publicUrl,
            https_url: wizard.httpsUrl,
          },
        });
        location.assign("/");
      } catch (error) {
        wizardError(error.message);
        finish.disabled = false;
        finish.textContent = "Finish setup";
      }
    });
    replace(
      body,
      h(
        "div",
        { class: "wizard-block" },
        h("h2", { text: "Ready to start" }),
        h(
          "dl",
          { class: "detail-meta wizard-meta" },
          h("div", {}, h("dt", { text: "Main model" }), h("dd", { text: main ? main.label : wizard.model })),
          h("div", {}, h("dt", { text: "Non-English speech" }), h("dd", { text: wizard.nonEnglish ? "Enabled" : "Off (English-only)" })),
          h("div", {}, h("dt", { text: "Translation model" }), h("dd", { text: wizard.nonEnglish ? (translate ? translate.label : wizard.translateModel || "Same as main") : "Not used" })),
          h("div", {}, h("dt", { text: "English engine" }), h("dd", { text: wizard.engine === "parakeet" ? "Parakeet Ultra" : "Whisper" })),
          h("div", {}, h("dt", { text: "Public URL" }), h("dd", { text: wizard.publicUrl })),
          h("div", {}, h("dt", { text: "HTTPS URL" }), h("dd", { text: wizard.httpsUrl || "Not set" }))
        ),
        h("p", { class: "muted", text: "Finishing signs you in and starts the model download in the background. The dashboard shows its progress." }),
        wizardNav([
          wizardButton("Back", () => {
            state.wizard.step = 4;
            renderWizardStep();
          }, { back: true }),
          finish,
        ])
      )
    );
  }

  /* ---------------------------------------------------------------- settings */

  const SETTING_GROUPS = [
    {
      title: "Models",
      fields: [
        { name: "model", label: "Main model", type: "model", note: "Used for English transcription. English-only .en models are listed first while non-English speech is off." },
        { name: "non_english", label: "Non-English speech (detect language and translate to English)", type: "checkbox", note: NON_ENGLISH_NOTE },
        { name: "translate_model", label: "Translation model", type: "translate", note: "Used for non-English audio. Must be able to translate." },
        { name: "english_engine", label: "English engine", type: "select", options: ["whisper", "parakeet"], note: "Parakeet is optional and needs the parakeet extra." },
        {
          name: "parakeet_model",
          label: "Parakeet model",
          type: "select",
          options: ["moondream/parakeet-ultra", "moondream/parakeet-redux"],
          labels: {
            "moondream/parakeet-ultra": "Ultra (1.2 GB, for GPU)",
            "moondream/parakeet-redux": "Redux (178 MB, for CPU)",
          },
          note: "Redux is made for CPUs: it uses no GPU memory and is slightly less accurate. Ultra is slow on a CPU. Set Device below to match.",
        },
      ],
    },
    {
      title: "Inference",
      fields: [
        { name: "device", label: "Device", type: "select", options: ["auto", "cpu", "cuda"] },
        { name: "compute_type", label: "Compute type", type: "select", options: ["auto", "int8", "int8_float16", "int8_float32", "float16", "float32"] },
        { name: "beam_size", label: "Beam size", type: "number", min: 1, max: 10 },
        { name: "translate_beam_size", label: "Translation beam size", type: "number", min: 1, max: 10, note: "Used only when translating non-English audio." },
        { name: "cpu_threads", label: "CPU threads (0 = auto)", type: "number", min: 0 },
        { name: "max_concurrency", label: "Max concurrent requests", type: "number", min: 1, max: 32 },
        { name: "model_idle_unload_seconds", label: "Idle unload (seconds, 0 = never)", type: "number", min: 0, step: 1 },
        { name: "max_upload_mb", label: "Max upload (MB)", type: "number", min: 1, max: 4096 },
        { name: "max_audio_seconds", label: "Max audio length (minutes)", type: "minutes", min: 0, step: "any", note: "0 = no limit. Recordings longer than this are refused." },
        { name: "lang_confidence", label: "Language confidence threshold", type: "number", min: 0, max: 1, step: 0.05 },
        { name: "honor_client_language", label: "Honor the language sent by clients", type: "checkbox" },
      ],
    },
    {
      title: "Vocabulary",
      fields: [
        {
          name: "default_vocabulary",
          label: "Default vocabulary",
          type: "textarea",
          maxlength: 1000,
          note: "A spelling hint for Whisper models, used for every device that has no vocabulary of its own. Parakeet ignores it: use the dictionary in the Whisper Live app, which works with every model.",
        },
      ],
    },
    {
      title: "Time saved",
      fields: [
        {
          name: "typing_wpm",
          label: "Your typing speed (words per minute)",
          type: "number",
          min: 1,
          max: 300,
          note: "The overview compares how long typing your transcripts would take at this speed with how long you spoke. Most people type around 40.",
        },
      ],
    },
    {
      title: "Address",
      fields: [
        { name: "public_url", label: "Public URL", type: "url", note: "Used in pairing links and guides. Leave empty to use the request host." },
        { name: "https_url", label: "HTTPS URL", type: "url", note: "Optional reverse-proxy URL recommended to clients." },
      ],
    },
  ];

  // Throws on failure: showView renders the inline error + Retry.
  async function loadSettings() {
    state.settings = await api("/api/admin/settings");
    renderSettings();
    loadDestinations();
  }

  /* ---------------------------------------------------------------- forwarding */

  const DESTINATION_KINDS = {
    webhook: { label: "Webhook", icon: "link", blurb: "POST a JSON event to any URL (n8n, Home Assistant, Zapier, a script)." },
    ntfy: { label: "ntfy push", icon: "bell", blurb: "A push notification on your phone through ntfy.sh or your own ntfy server." },
    markdown: { label: "Markdown folder", icon: "folder", blurb: "Append to a daily note or write one file per note, e.g. in an Obsidian vault." },
  };

  async function loadDestinations() {
    try {
      const [payload, devices] = await Promise.all([api("/api/admin/destinations"), state.devices.length ? null : api("/api/admin/devices")]);
      if (devices) state.devices = devices.devices;
      state.destinations = payload.destinations;
    } catch (error) {
      if (error.status !== 401) toast(error.message, "error");
      return;
    }
    renderDestinations();
  }

  function destinationSummary(item) {
    const config = item.config || {};
    if (item.kind === "webhook") {
      try {
        return `${new URL(config.url).host}${config.secret ? " · signed" : ""}`;
      } catch (error) {
        return config.url || "";
      }
    }
    if (item.kind === "ntfy") return `${(config.server || "").replace(/^https?:\/\//, "")} / ${config.topic}`;
    return `${config.folder} · ${config.layout === "note" ? "one file per note" : "daily note"}${config.per_device ? " · folder per device" : ""}`;
  }

  function destinationScope(item) {
    if (!item.device_ids) return "All devices";
    const names = item.device_ids.map((id) => {
      const device = state.devices.find((entry) => entry.id === id);
      return device ? device.display_name : `#${id}`;
    });
    return names.join(", ");
  }

  function destinationStatus(item) {
    if (!item.enabled) return h("span", { class: "dest-status muted", text: "Paused" });
    if (item.last_status === "error") {
      return h("span", { class: "dest-status error", title: item.last_error || "" }, icon("alert"), `Failed ${relativeTime(item.last_attempt_at)}: ${item.last_error || "error"}`);
    }
    if (item.last_status === "ok") return h("span", { class: "dest-status ok" }, icon("check"), `Delivered ${relativeTime(item.last_success_at)}`);
    return h("span", { class: "dest-status muted", text: "Nothing sent yet" });
  }

  function renderDestinations() {
    const list = $("#destination-list");
    if (!list || !state.destinations) return;
    if (!state.destinations.length) {
      replace(
        list,
        emptyState({
          iconName: "send",
          title: "Nothing is forwarded",
          message: "Transcripts stay on this server. Add a destination to push them to a webhook, your phone or a notes folder.",
          action: { label: "Add destination", onClick: () => openDestinationForm(null) },
        })
      );
      return;
    }
    replace(
      list,
      ...state.destinations.map((item) => {
        const kind = DESTINATION_KINDS[item.kind] || { label: item.kind, icon: "send" };
        const toggle = h("input", { type: "checkbox", checked: item.enabled ? true : null, "aria-label": `Enable ${item.name}` });
        toggle.addEventListener("change", async () => {
          try {
            await api(`/api/admin/destinations/${item.id}`, { method: "PATCH", body: { enabled: toggle.checked } });
            toast(toggle.checked ? "Forwarding resumed" : "Forwarding paused");
            loadDestinations();
          } catch (error) {
            toggle.checked = !toggle.checked;
            toast(error.message, "error");
          }
        });
        const test = h("button", { class: "btn btn-secondary btn-sm", type: "button" }, icon("send"), "Test");
        test.addEventListener("click", async () => {
          test.disabled = true;
          try {
            const result = await api(`/api/admin/destinations/${item.id}/test`, { method: "POST", timeout: 30000 });
            toast(result.ok ? "Test delivered" : `Test failed: ${result.error}`, result.ok ? "success" : "error");
            loadDestinations();
          } catch (error) {
            toast(error.message, "error");
          } finally {
            test.disabled = false;
          }
        });
        const edit = h("button", { class: "icon-btn", type: "button", "aria-label": `Edit ${item.name}`, title: "Edit" }, icon("edit"));
        edit.addEventListener("click", () => openDestinationForm(item));
        const remove = h("button", { class: "icon-btn", type: "button", "aria-label": `Delete ${item.name}`, title: "Delete" }, icon("trash"));
        remove.addEventListener("click", async () => {
          const ok = await confirmAction({ title: `Delete “${item.name}”?`, message: "Transcripts will no longer be forwarded there.", confirmLabel: "Delete", danger: true });
          if (!ok) return;
          try {
            await api(`/api/admin/destinations/${item.id}`, { method: "DELETE" });
            toast("Destination deleted");
            loadDestinations();
          } catch (error) {
            toast(error.message, "error");
          }
        });
        return h(
          "div",
          { class: "destination" + (item.enabled ? "" : " paused") },
          h("span", { class: "dest-icon" }, icon(kind.icon)),
          h(
            "div",
            { class: "dest-main" },
            h("div", { class: "dest-line" }, h("strong", { text: item.name }), h("span", { class: "lang", text: kind.label })),
            h("span", { class: "dest-summary", text: destinationSummary(item) }),
            h("span", { class: "dest-scope muted" }, icon("devices"), destinationScope(item)),
            destinationStatus(item)
          ),
          h("div", { class: "dest-actions" }, h("label", { class: "switch", title: item.enabled ? "Pause" : "Resume" }, toggle, h("span", { class: "switch-track", "aria-hidden": "true" })), test, edit, remove)
        );
      })
    );
  }

  function openDestinationForm(existing) {
    const item = existing || { name: "", kind: "webhook", enabled: true, config: {}, device_ids: null };
    const config = { ...item.config };
    const nameInput = h("input", { id: "dest-name", type: "text", maxlength: "80", value: item.name, placeholder: "e.g. Obsidian inbox", required: "required" });
    const kindSelect = h("select", { id: "dest-kind" }, ...Object.entries(DESTINATION_KINDS).map(([kind, info]) => new Option(info.label, kind, false, kind === item.kind)));
    const kindNote = h("p", { class: "field-note" });
    const fields = h("div", { class: "dest-fields" });
    const inputs = {};
    const field = (id, label, control, note) =>
      h("div", { class: "field" }, h("label", { for: id, text: label }), control, note ? h("p", { class: "field-note", text: note }) : null);

    function renderKindFields() {
      const kind = kindSelect.value;
      kindNote.textContent = DESTINATION_KINDS[kind].blurb;
      const same = kind === item.kind;
      const value = (key, fallback = "") => (same && config[key] !== undefined ? config[key] : fallback);
      for (const key of Object.keys(inputs)) delete inputs[key];
      if (kind === "webhook") {
        inputs.url = h("input", { id: "dest-url", type: "url", value: value("url"), placeholder: "https://n8n.lan/webhook/whisper", required: "required" });
        inputs.secret = h("input", { id: "dest-secret", type: "password", value: value("secret"), placeholder: "optional", autocomplete: "new-password" });
        replace(
          fields,
          field("dest-url", "URL", inputs.url, "Receives a POST with a JSON body: {event, transcription: {text, device, …}}."),
          field("dest-secret", "Signing secret", inputs.secret, "Optional. Adds X-Whub-Signature: sha256=HMAC(secret, body) so the receiver can verify the sender.")
        );
      } else if (kind === "ntfy") {
        inputs.server = h("input", { id: "dest-server", type: "url", value: value("server", "https://ntfy.sh"), placeholder: "https://ntfy.sh" });
        inputs.topic = h("input", { id: "dest-topic", type: "text", value: value("topic"), placeholder: "my-voice-notes-7f3k", required: "required", maxlength: "64" });
        inputs.token = h("input", { id: "dest-token", type: "password", value: value("token"), placeholder: "optional", autocomplete: "new-password" });
        inputs.priority = h("select", { id: "dest-priority" }, ...[["1", "Min"], ["2", "Low"], ["3", "Default"], ["4", "High"], ["5", "Urgent"]].map(([v, l]) => new Option(l, v, false, String(value("priority", 3)) === v)));
        replace(
          fields,
          field("dest-server", "Server", inputs.server),
          field("dest-topic", "Topic", inputs.topic, "On ntfy.sh anyone who knows the topic can read it, so pick something hard to guess."),
          field("dest-token", "Access token", inputs.token, "Only for protected topics."),
          field("dest-priority", "Priority", inputs.priority)
        );
      } else {
        inputs.folder = h("input", { id: "dest-folder", type: "text", value: value("folder"), placeholder: "/home/me/Obsidian/Inbox", required: "required", spellcheck: "false" });
        inputs.layout = h("select", { id: "dest-layout" }, new Option("Daily note (append)", "daily", false, value("layout", "daily") === "daily"), new Option("One file per note", "note", false, value("layout") === "note"));
        inputs.per_device = h("input", { id: "dest-per-device", type: "checkbox", checked: value("per_device", false) ? true : null });
        replace(
          fields,
          field("dest-folder", "Folder on this server", inputs.folder, "An absolute path the hub can write to. In Docker, mount the folder into the container first."),
          field("dest-layout", "Layout", inputs.layout),
          h("label", { class: "checkbox" }, inputs.per_device, h("span", { text: "A subfolder per device" }))
        );
      }
    }
    kindSelect.addEventListener("change", renderKindFields);
    renderKindFields();

    const allRadio = h("input", { type: "radio", name: "dest-scope", value: "all", checked: item.device_ids ? null : true });
    const someRadio = h("input", { type: "radio", name: "dest-scope", value: "some", checked: item.device_ids ? true : null });
    const chosen = new Set(item.device_ids || []);
    const deviceBoxes = state.devices
      .filter((device) => !device.deleted)
      .map((device) => {
        const box = h("input", { type: "checkbox", value: String(device.id), checked: chosen.has(device.id) ? true : null });
        return { device, box, label: h("label", { class: "checkbox device-check" }, box, icon(DEVICE_ICONS[device.kind] || "devices"), h("span", { text: device.display_name })) };
      });
    const deviceList = h("div", { class: "device-checks" }, ...deviceBoxes.map((entry) => entry.label));
    const syncScope = () => {
      deviceList.hidden = !someRadio.checked;
    };
    allRadio.addEventListener("change", syncScope);
    someRadio.addEventListener("change", syncScope);
    syncScope();
    const error = h("p", { class: "form-error", role: "alert", hidden: true });
    const form = h(
      "form",
      { id: "destination-form", class: "destination-form" },
      field("dest-name", "Name", nameInput),
      h("div", { class: "field" }, h("label", { for: "dest-kind", text: "Type" }), kindSelect, kindNote),
      fields,
      h(
        "fieldset",
        { class: "field scope-field" },
        h("legend", { class: "field-label", text: "Devices" }),
        h("label", { class: "checkbox" }, allRadio, h("span", { text: "Every device" })),
        h("label", { class: "checkbox" }, someRadio, h("span", { text: "Only these devices" })),
        deviceList
      ),
      error
    );
    const cancel = h("button", { class: "btn btn-secondary", type: "button" }, "Cancel");
    cancel.addEventListener("click", closeModal);
    const save = h("button", { class: "btn btn-primary", type: "submit", form: "destination-form" }, existing ? "Save changes" : "Add destination");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      error.hidden = true;
      const kind = kindSelect.value;
      const configBody = {};
      for (const [key, input] of Object.entries(inputs)) {
        configBody[key] = input.type === "checkbox" ? input.checked : input.value.trim();
      }
      const body = {
        name: nameInput.value.trim(),
        kind,
        config: configBody,
        device_ids: someRadio.checked ? deviceBoxes.filter((entry) => entry.box.checked).map((entry) => entry.device.id) : null,
      };
      save.disabled = true;
      try {
        if (existing) await api(`/api/admin/destinations/${existing.id}`, { method: "PATCH", body });
        else await api("/api/admin/destinations", { method: "POST", body });
        closeModal();
        toast(existing ? "Destination saved" : "Destination added");
        loadDestinations();
      } catch (failure) {
        error.textContent = failure.message;
        error.hidden = false;
      } finally {
        save.disabled = false;
      }
    });
    openModal({ title: existing ? "Edit destination" : "Add a destination", body: form, footer: [cancel, save], className: "modal-wide" });
    setTimeout(() => nameInput.focus(), 30);
  }

  function renderSettings() {
    const settings = state.settings;
    if (!settings) return;
    const values = settings.values;
    const locked = settings.locked || {};
    const catalog = settings.catalog || [];
    const refs = new Map();
    const containers = [];
    for (const group of SETTING_GROUPS) {
      const fields = h("div", { class: "settings-fields" });
      for (const field of group.fields) {
        const id = `setting-${field.name}`;
        const isLocked = Boolean(locked[field.name]);
        let input;
        if (field.type === "model") {
          input = h("select", { id });
          // English-only checkpoints are the better default when nothing is translated;
          // multilingual models stay selectable.
          const models = values.non_english
            ? catalog
            : [...catalog].sort((a, b) => Number(b.id.endsWith(".en")) - Number(a.id.endsWith(".en")));
          const options = models.map((model) => new Option(`${model.label} (${model.download_mb} MB)`, model.id));
          if (!catalog.some((model) => model.id === values[field.name])) options.unshift(new Option(String(values[field.name]), values[field.name]));
          input.append(...options);
          input.value = values[field.name];
        } else if (field.type === "translate") {
          input = h("select", { id });
        } else if (field.type === "select") {
          let options = [...field.options];
          if (field.name === "english_engine" && !settings.parakeet_available && values[field.name] !== "parakeet") {
            options = options.filter((option) => option !== "parakeet");
          }
          if (!options.includes(values[field.name])) options.push(String(values[field.name]));
          input = h("select", { id }, ...options.map((option) => new Option((field.labels && field.labels[option]) || option, option)));
          input.value = values[field.name];
        } else if (field.type === "checkbox") {
          input = h("input", { id, type: "checkbox", checked: Boolean(values[field.name]) ? true : null });
        } else if (field.type === "textarea") {
          input = h("textarea", { id, rows: "3", maxlength: field.maxlength ? String(field.maxlength) : null, spellcheck: "false" }, String(values[field.name] ?? ""));
        } else {
          // The server stores seconds; the form shows minutes. Four decimals round-trips
          // every whole second exactly through Math.round(minutes * 60).
          const shown = field.type === "minutes" ? String(Number((Number(values[field.name] || 0) / 60).toFixed(4))) : values[field.name] === "" ? "" : String(values[field.name]);
          input = h("input", {
            id,
            type: field.type === "number" || field.type === "minutes" ? "number" : "url",
            value: shown,
            min: field.min,
            max: field.max,
            step: field.step,
            placeholder: field.type === "url" ? "https://…" : "",
          });
        }
        input.dataset.setting = field.name;
        input.dataset.kind = field.type;
        if (isLocked) {
          input.disabled = true;
          input.setAttribute("aria-describedby", `${id}-locked`);
        }
        const wrap = h(
          "div",
          { class: "field" },
          h("label", { for: id, text: field.label }),
          input,
          field.note ? h("p", { class: "field-note", text: field.note }) : null,
          isLocked ? h("p", { class: "field-note env-lock", id: `${id}-locked`, text: `set by ${locked[field.name]}` }) : null
        );
        fields.append(wrap);
        refs.set(field.name, { input, type: field.type, field, wrap });
      }
      const panel = h(
        "section",
        { class: "settings-group" },
        h("h3", { text: group.title }),
        fields
      );
      containers.push(panel);
    }

    function syncTranslation() {
      const mainValue = refs.get("model").input.value;
      const main = catalog.find((model) => model.id === mainValue);
      const translateInput = refs.get("translate_model").input;
      if (translateInput.disabled) {
        const lockedValue = values.translate_model || "";
        translateInput.replaceChildren(
          new Option(lockedValue || "Same as the main model", lockedValue)
        );
        translateInput.value = lockedValue;
        return;
      }
      const current = values.translate_model;
      const options = [];
      if (!main || main.can_translate) options.push(new Option("Same as the main model", ""));
      for (const model of catalog.filter((entry) => entry.can_translate)) {
        options.push(new Option(model.label, model.id));
      }
      translateInput.replaceChildren(...options);
      let desired = translateInput.dataset.chosen ?? current ?? "";
      if (main && !main.can_translate && !desired) desired = "medium";
      if (!options.some((option) => option.value === desired)) desired = options.length ? options[0].value : "";
      translateInput.value = desired;
      translateInput.dataset.chosen = desired;
    }
    const modelInput = refs.get("model").input;
    modelInput.addEventListener("change", () => {
      refs.get("translate_model").input.dataset.chosen = "";
      syncTranslation();
    });
    refs.get("translate_model").input.addEventListener("change", (event) => {
      event.target.dataset.chosen = event.target.value;
    });
    syncTranslation();

    const nonEnglishOnlyFields = [
      "translate_model",
      "translate_beam_size",
      "lang_confidence",
      "honor_client_language",
    ];
    function syncNonEnglish() {
      const enabled = refs.get("non_english").input.checked;
      for (const name of nonEnglishOnlyFields) {
        const ref = refs.get(name);
        if (ref) ref.wrap.hidden = !enabled;
      }
      if (enabled) syncTranslation();
    }
    refs.get("non_english").input.addEventListener("change", syncNonEnglish);
    syncNonEnglish();

    // The Whisper main model is not loaded at all for English-only Parakeet.
    function syncEngine() {
      const parakeet = refs.get("english_engine").input.value === "parakeet";
      refs.get("parakeet_model").wrap.hidden = !parakeet;
      refs.get("model").wrap.hidden = parakeet && !refs.get("non_english").input.checked;
    }
    refs.get("english_engine").input.addEventListener("change", syncEngine);
    refs.get("non_english").input.addEventListener("change", syncEngine);
    syncEngine();

    replace($("#settings-fields"), ...containers);
    $("#settings-save-note").textContent = "";
    $("#settings-save").disabled = false;
    $("#settings-error").hidden = true;
    renderCleanupSection(settings);

    const envPassword = settings.password_from_env;
    $("#password-env-note").hidden = !envPassword;
    for (const id of ["#current-password", "#new-password", "#confirm-password", "#password-save"]) {
      $(id).disabled = Boolean(envPassword);
    }
    $("#server-meta").replaceChildren(
      h("div", {}, h("dt", { text: "Version" }), h("dd", { text: settings.server.version })),
      h("div", {}, h("dt", { text: "Listen" }), h("dd", { text: `${settings.server.host}:${settings.server.port}` })),
      h("div", {}, h("dt", { text: "Data directory" }), h("dd", { text: settings.server.data_dir })),
      h("div", {}, h("dt", { text: "Config source" }), h("dd", { text: Object.keys(locked).length ? `Environment overrides ${Object.values(locked).join(", ")}` : "Web UI" }))
    );
    renderModelStatus(settings.model_status);
  }

  /* ---------------------------------------------------------------- settings: text cleanup */

  // Same masks and rules as the server (settings.py): secrets come back as the mask and
  // re-posting the mask keeps the stored value.
  const SECRET_MASK = "••••••";
  const SENSITIVE_HEADER = /(authorization|api[-_]?key|token|secret|password|cookie)/i;
  const MAX_CLEANUP_HEADERS = 20;
  const MAX_CLEANUP_PROFILES = 10;
  const CLEANUP_SAMPLE = "um so like the meeting is at three and uh we should probably move it";
  let cleanupSample = CLEANUP_SAMPLE;

  function cleanupField({ id, label, control, notes = [], wide = false }) {
    return h("div", { class: "field" + (wide ? " field-wide" : "") }, h("label", { for: id, text: label }), control, ...notes);
  }

  function renderCleanupSection(settings) {
    const values = settings.values;
    const locked = settings.locked || {};
    const defaults = settings.cleanup_defaults || {};
    const baseUrls = defaults.base_urls || {};
    const models = defaults.models || {};
    const lockNote = (name) =>
      locked[name] ? h("p", { class: "field-note env-lock", id: `setting-${name}-locked`, text: `set by ${locked[name]}` }) : null;
    const lockProps = (name) => (locked[name] ? { disabled: true, "aria-describedby": `setting-${name}-locked` } : {});

    const enabled = h("input", { id: "setting-cleanup_enabled", type: "checkbox", checked: values.cleanup_enabled ? true : null, ...lockProps("cleanup_enabled") });
    const provider = h(
      "select",
      { id: "setting-cleanup_provider", ...lockProps("cleanup_provider") },
      new Option("Local server (Ollama, llama.cpp, LM Studio)", "local"),
      new Option("API provider (OpenAI-compatible)", "api")
    );
    provider.value = values.cleanup_provider === "api" ? "api" : "local";
    const baseUrl = h("input", { id: "setting-cleanup_base_url", type: "url", value: values.cleanup_base_url || "", autocomplete: "off", spellcheck: "false", ...lockProps("cleanup_base_url") });
    const model = h("input", { id: "setting-cleanup_model", type: "text", value: values.cleanup_model || "", maxlength: "200", autocomplete: "off", spellcheck: "false", ...lockProps("cleanup_model") });
    const apiKey = h("input", { id: "setting-cleanup_api_key", type: "password", value: values.cleanup_api_key || "", maxlength: "500", autocomplete: "new-password", spellcheck: "false", ...lockProps("cleanup_api_key") });
    const keyNote = h("p", { class: "field-note" });
    const timeout = h("input", { id: "setting-cleanup_timeout_seconds", type: "number", min: "1", max: "120", step: "any", value: String(values.cleanup_timeout_seconds ?? 15), ...lockProps("cleanup_timeout_seconds") });
    const thinking = h(
      "select",
      { id: "setting-cleanup_reasoning_effort", ...lockProps("cleanup_reasoning_effort") },
      new Option("Off — answer straight away", "off"),
      new Option("Model default — send nothing", "default"),
      new Option("Low", "low"),
      new Option("Medium", "medium"),
      new Option("High — think harder", "high")
    );
    thinking.value = ["off", "default", "low", "medium", "high"].includes(values.cleanup_reasoning_effort) ? values.cleanup_reasoning_effort : "off";
    const thinkingNote = h("p", { class: "field-note", text: "Sent as reasoning_effort. Reasoning models think unless told not to, which can add several seconds to every dictation, so Off asks them to answer straight away; filler removal rarely needs more. Model default sends nothing. If the endpoint rejects the field, the hub sends requests without it from then on." });
    const prompt = h("textarea", { id: "setting-cleanup_prompt", rows: "6", maxlength: "4000", spellcheck: "true", ...lockProps("cleanup_prompt") }, values.cleanup_prompt || "");
    const resetPrompt = h("button", { class: "btn btn-quiet btn-sm", type: "button", disabled: locked.cleanup_prompt ? true : null }, icon("refresh"), "Reset to default");
    resetPrompt.addEventListener("click", () => {
      if (defaults.prompt) prompt.value = defaults.prompt;
      prompt.focus();
    });
    const badge = $("#cleanup-badge");

    function syncKeyNote() {
      keyNote.textContent =
        apiKey.value === SECRET_MASK
          ? "Saved — leave unchanged to keep it. Empty the field to remove it."
          : "Sent as a Bearer token. Local servers usually need none.";
      keyNote.classList.toggle("is-saved", apiKey.value === SECRET_MASK);
    }
    apiKey.addEventListener("input", syncKeyNote);
    apiKey.addEventListener("focus", () => {
      if (apiKey.value === SECRET_MASK) apiKey.select();
    });
    syncKeyNote();

    function syncProviderPlaceholders() {
      baseUrl.placeholder = baseUrls[provider.value] || "https://…";
      model.placeholder = models[provider.value] || "model name";
    }
    // Switching provider only touches a field that is empty or still holds the other
    // provider's default; anything the user typed stays.
    function swapDefault(input, map, previous, next) {
      if (input.disabled) return;
      const current = input.value.trim().replace(/\/+$/, "");
      if (current && current === String(map[previous] || "").replace(/\/+$/, "")) input.value = map[next] || "";
    }
    let lastProvider = provider.value;
    provider.addEventListener("change", () => {
      swapDefault(baseUrl, baseUrls, lastProvider, provider.value);
      swapDefault(model, models, lastProvider, provider.value);
      lastProvider = provider.value;
      syncProviderPlaceholders();
    });
    syncProviderPlaceholders();

    function syncBadge() {
      if (!badge) return;
      badge.textContent = enabled.checked ? "On" : "Off";
      badge.className = "model-badge" + (enabled.checked ? " ready" : "");
    }
    enabled.addEventListener("change", syncBadge);
    syncBadge();

    /* custom headers */
    const headerList = h("div", { class: "header-list" });
    const headerEmpty = h("p", { class: "field-note", text: "No custom headers." });
    const addHeader = h("button", { class: "btn btn-secondary btn-sm", type: "button", disabled: locked.cleanup_headers ? true : null }, icon("plus"), "Add header");
    const headerRows = [];

    function syncHeaderList() {
      headerEmpty.hidden = headerRows.length > 0;
      addHeader.disabled = Boolean(locked.cleanup_headers) || headerRows.length >= MAX_CLEANUP_HEADERS;
    }

    function addHeaderRow(item = { name: "", value: "" }, { focus = false } = {}) {
      const originalName = item.name || "";
      const nameInput = h("input", { type: "text", maxlength: "100", placeholder: "Header name", autocomplete: "off", spellcheck: "false", "aria-label": "Header name", disabled: locked.cleanup_headers ? true : null });
      nameInput.value = originalName;
      const valueInput = h("input", { type: "password", maxlength: "1024", placeholder: "Value", autocomplete: "new-password", spellcheck: "false", "aria-label": "Header value", disabled: locked.cleanup_headers ? true : null });
      valueInput.value = item.value || "";
      const hint = h("p", { class: "field-note header-hint" });
      const remove = h("button", { class: "icon-btn danger", type: "button", disabled: locked.cleanup_headers ? true : null }, icon("trash"));
      const row = h("div", { class: "header-row" }, h("div", { class: "header-inputs" }, nameInput, valueInput, remove), hint);
      const record = { row, nameInput, valueInput };

      function sync() {
        const secret = SENSITIVE_HEADER.test(nameInput.value);
        valueInput.type = secret ? "password" : "text";
        valueInput.autocomplete = secret ? "new-password" : "off";
        hint.textContent =
          valueInput.value === SECRET_MASK
            ? "Saved — leave unchanged to keep it."
            : secret
              ? "Looks like a secret: stored on the server and shown masked afterwards."
              : "";
        hint.hidden = !hint.textContent;
        remove.setAttribute("aria-label", `Remove header ${nameInput.value.trim() || "row"}`);
      }
      nameInput.addEventListener("input", () => {
        // A saved secret can only be kept under its own name; after a rename it must be re-entered.
        if (valueInput.value === SECRET_MASK && nameInput.value.trim().toLowerCase() !== originalName.trim().toLowerCase()) {
          valueInput.value = "";
          valueInput.placeholder = "Enter the value again";
        }
        sync();
      });
      valueInput.addEventListener("input", sync);
      valueInput.addEventListener("focus", () => {
        if (valueInput.value === SECRET_MASK) valueInput.select();
      });
      remove.addEventListener("click", () => {
        const index = headerRows.indexOf(record);
        headerRows.splice(index, 1);
        row.remove();
        syncHeaderList();
        const next = headerRows[Math.min(index, headerRows.length - 1)];
        (next ? next.nameInput : addHeader).focus({ preventScroll: true });
      });
      headerRows.push(record);
      headerList.append(row);
      sync();
      syncHeaderList();
      if (focus) nameInput.focus();
    }
    for (const item of values.cleanup_headers || []) addHeaderRow(item);
    addHeader.addEventListener("click", () => addHeaderRow({ name: "", value: "" }, { focus: true }));
    syncHeaderList();

    /* cleanup profiles: named prompts a request picks with cleanup_profile=<name> */
    const profilesLocked = Boolean(locked.cleanup_profiles);
    const profileList = h("div", { class: "profile-list" });
    const profileEmpty = h("p", { class: "field-note", text: "No profiles. Every request uses the system prompt above." });
    const addProfile = h("button", { class: "btn btn-secondary btn-sm", type: "button", disabled: profilesLocked ? true : null }, icon("plus"), "Add profile");
    const restoreProfiles = h("button", { class: "btn btn-quiet btn-sm", type: "button", disabled: profilesLocked ? true : null }, icon("refresh"), "Restore built-in");
    const profileRows = [];
    const testProfile = h("select", { id: "cleanup-test-profile" });

    function syncTestProfiles() {
      const current = testProfile.value;
      const names = profileRows.map((row) => row.nameInput.value.trim().toLowerCase()).filter(Boolean);
      testProfile.replaceChildren(new Option("System prompt (default)", ""), ...names.map((name) => new Option(`Profile: ${name}`, name)));
      testProfile.value = names.includes(current) ? current : "";
    }

    function syncProfileList() {
      profileEmpty.hidden = profileRows.length > 0;
      addProfile.disabled = profilesLocked || profileRows.length >= MAX_CLEANUP_PROFILES;
      syncTestProfiles();
    }

    function addProfileRow(item = { name: "", prompt: "" }, { focus = false } = {}) {
      const nameInput = h("input", { type: "text", maxlength: "32", placeholder: "Name, e.g. prompt", autocomplete: "off", spellcheck: "false", autocapitalize: "none", "aria-label": "Profile name", disabled: profilesLocked ? true : null });
      nameInput.value = item.name || "";
      const promptInput = h("textarea", { rows: "4", maxlength: "4000", spellcheck: "true", placeholder: "System prompt for this profile", "aria-label": "Profile prompt", disabled: profilesLocked ? true : null }, item.prompt || "");
      const remove = h("button", { class: "icon-btn danger", type: "button", disabled: profilesLocked ? true : null }, icon("trash"));
      const usage = h("p", { class: "field-note profile-usage" });
      const row = h("div", { class: "profile-row" }, h("div", { class: "header-inputs" }, nameInput, remove), promptInput, usage);
      const record = { row, nameInput, promptInput };

      function sync() {
        const name = nameInput.value.trim().toLowerCase();
        usage.replaceChildren(...(name ? ["Use it with ", h("code", { text: `cleanup_profile=${name}` })] : []));
        usage.hidden = !name;
        remove.setAttribute("aria-label", `Remove profile ${name || "row"}`);
      }
      nameInput.addEventListener("input", () => {
        sync();
        syncTestProfiles();
      });
      remove.addEventListener("click", () => {
        const index = profileRows.indexOf(record);
        profileRows.splice(index, 1);
        row.remove();
        syncProfileList();
        const next = profileRows[Math.min(index, profileRows.length - 1)];
        (next ? next.nameInput : addProfile).focus({ preventScroll: true });
      });
      profileRows.push(record);
      profileList.append(row);
      sync();
      syncProfileList();
      if (focus) nameInput.focus();
    }
    for (const item of values.cleanup_profiles || []) addProfileRow(item);
    addProfile.addEventListener("click", () => addProfileRow({ name: "", prompt: "" }, { focus: true }));
    restoreProfiles.addEventListener("click", () => {
      // Puts the built-in profiles back (replacing one of the same name), keeping the rest.
      for (const builtin of defaults.profiles || []) {
        const existing = profileRows.find((row) => row.nameInput.value.trim().toLowerCase() === builtin.name);
        if (existing) {
          existing.promptInput.value = builtin.prompt;
        } else if (profileRows.length < MAX_CLEANUP_PROFILES) {
          addProfileRow(builtin);
        }
      }
      syncProfileList();
    });
    syncProfileList();

    function collect({ skipLocked = false } = {}) {
      const all = {
        cleanup_enabled: enabled.checked,
        cleanup_provider: provider.value,
        cleanup_base_url: baseUrl.value.trim(),
        cleanup_model: model.value.trim(),
        // The mask means "keep what is saved"; an emptied field removes the key.
        cleanup_api_key: apiKey.value === SECRET_MASK ? SECRET_MASK : apiKey.value.trim(),
        cleanup_headers: headerRows
          .map(({ nameInput, valueInput }) => ({ name: nameInput.value.trim(), value: valueInput.value }))
          .filter((header) => header.name || header.value),
        cleanup_reasoning_effort: thinking.value,
        cleanup_prompt: prompt.value.trim(),
        cleanup_profiles: profileRows
          .map(({ nameInput, promptInput }) => ({ name: nameInput.value.trim().toLowerCase(), prompt: promptInput.value.trim() }))
          .filter((profile) => profile.name || profile.prompt),
      };
      // An emptied timeout means "leave unchanged".
      if (timeout.value.trim() !== "") all.cleanup_timeout_seconds = Number(timeout.value);
      if (skipLocked) for (const name of Object.keys(all)) if (locked[name]) delete all[name];
      return all;
    }

    /* test cleanup */
    const sample = h("textarea", { id: "cleanup-test-text", rows: "3", maxlength: "2000", spellcheck: "false" }, cleanupSample);
    sample.addEventListener("input", () => {
      cleanupSample = sample.value;
    });
    const testButton = h("button", { class: "btn btn-secondary", type: "button" }, icon("sparkles"), "Test cleanup");
    const testResult = h("div", { class: "cleanup-result", id: "cleanup-test-result", "aria-live": "polite" });

    function renderTestError(message) {
      testResult.replaceChildren(h("p", { class: "form-error", role: "alert", text: message }));
    }

    // Word-level diff (longest common subsequence) between the sample and the result:
    // [{type: "same" | "added" | "removed", text}]. Whitespace is its own token so the
    // pieces join back into the exact original strings.
    function wordDiff(before, after) {
      const tokenize = (value) => String(value || "").match(/\s+|[^\s]+/g) || [];
      const a = tokenize(before);
      const b = tokenize(after);
      let start = 0;
      while (start < a.length && start < b.length && a[start] === b[start]) start += 1;
      let endA = a.length;
      let endB = b.length;
      while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
        endA -= 1;
        endB -= 1;
      }
      const midA = a.slice(start, endA);
      const midB = b.slice(start, endB);
      const width = midB.length + 1;
      const table = new Uint32Array((midA.length + 1) * width);
      for (let i = midA.length - 1; i >= 0; i -= 1) {
        for (let j = midB.length - 1; j >= 0; j -= 1) {
          table[i * width + j] = midA[i] === midB[j] ? table[(i + 1) * width + j + 1] + 1 : Math.max(table[(i + 1) * width + j], table[i * width + j + 1]);
        }
      }
      const out = a.slice(0, start).map((text) => ({ type: "same", text }));
      let i = 0;
      let j = 0;
      while (i < midA.length && j < midB.length) {
        if (midA[i] === midB[j]) {
          out.push({ type: "same", text: midA[i] });
          i += 1;
          j += 1;
        } else if (table[(i + 1) * width + j] >= table[i * width + j + 1]) {
          out.push({ type: "removed", text: midA[i] });
          i += 1;
        } else {
          out.push({ type: "added", text: midB[j] });
          j += 1;
        }
      }
      while (i < midA.length) out.push({ type: "removed", text: midA[i++] });
      while (j < midB.length) out.push({ type: "added", text: midB[j++] });
      return out.concat(a.slice(endA).map((text) => ({ type: "same", text })));
    }

    // Consecutive added (or removed) words become one highlighted run, so a cleaned-up
    // phrase reads as a phrase instead of a row of single struck-through words.
    function diffNode(before, after) {
      const pieces = wordDiff(before, after);
      const node = h("div", { class: "cleanup-diff" });
      let changes = 0;
      for (let i = 0; i < pieces.length; i += 1) {
        const piece = pieces[i];
        if (piece.type === "same") {
          node.append(document.createTextNode(piece.text));
          continue;
        }
        const type = piece.type;
        const words = [];
        while (i < pieces.length && pieces[i].type === type) {
          if (pieces[i].text.trim()) words.push(pieces[i].text);
          i += 1;
        }
        i -= 1;
        if (!words.length) continue; // only spacing changed; the words around it show it
        changes += 1;
        node.append(h(type === "added" ? "ins" : "del", { text: words.join(" ") }));
        const next = pieces[i + 1];
        if (next && next.text.trim()) node.append(document.createTextNode(" "));
      }
      return changes ? node : h("span", { class: "muted", text: "No changes." });
    }

    function thinkingLabel(result) {
      if (result.reasoning === "unsupported") return `${thinking.value} — this endpoint has no thinking setting, sent without it`;
      if (result.reasoning === "sent") return thinking.value;
      return "model default (nothing sent)";
    }

    function renderTestResult(result, original) {
      // No timing here on purpose: what the model changed is what a test is for.
      const parts = [cleanupBadge({ status: result.status, model: result.model, error: result.error })];
      if (result.status === "failed") {
        parts.push(h("p", { class: "field-note", text: "The original text is kept." }));
        if (result.error) parts.push(h("p", { class: "form-error", text: `Error: ${result.error}` }));
      } else if (result.status === "skipped" && result.error) {
        parts.push(h("p", { class: "field-note", text: String(result.error) }));
      }
      const applied = result.status === "applied";
      const changed = applied && typeof original === "string" && original.trim() && original !== result.text;
      parts.push(
        h("p", { class: "field-label", text: applied ? "Cleaned text" : "Original text" }),
        h("div", { class: "record-result-text", text: result.text || "(empty)" }),
        h(
          "dl",
          { class: "detail-meta compact cleanup-meta" },
          h("div", { class: "diff-row" }, h("dt", { text: "Changed text" }), h("dd", {}, changed ? diffNode(original, result.text) : h("span", { class: "muted", text: applied ? "No changes." : "—" }))),
          h("div", {}, h("dt", { text: "Status" }), h("dd", { text: result.status })),
          h("div", {}, h("dt", { text: "Thinking" }), h("dd", { text: thinkingLabel(result) })),
          h("div", {}, h("dt", { text: "Model" }), h("dd", { text: result.model || "—" })),
          h("div", {}, h("dt", { text: "Endpoint" }), h("dd", { text: result.endpoint || "—" }))
        )
      );
      replace(testResult, ...parts);
    }

    testButton.addEventListener("click", async () => {
      const text = sample.value.trim();
      if (!text) {
        renderTestError("Enter some sample text to test with.");
        sample.focus();
        return;
      }
      testButton.disabled = true;
      testResult.classList.add("is-loading");
      testResult.replaceChildren(h("div", { class: "pair-status" }, h("span", { class: "spinner", "aria-hidden": "true" }), h("span", { text: "Asking the cleanup model…" })));
      try {
        const body = { text, ...collect() };
        if (testProfile.value) {
          const chosen = profileRows.find((row) => row.nameInput.value.trim().toLowerCase() === testProfile.value);
          if (chosen) body.cleanup_prompt = chosen.promptInput.value.trim();
        }
        const limit = Math.max(API_LONG_TIMEOUT_MS, (Number(timeout.value) || 0) * 1000 + 15000);
        renderTestResult(await api("/api/admin/cleanup/test", { method: "POST", body, timeout: limit }), text);
      } catch (error) {
        // Transport and validation problems. A failed cleanup is a normal result, shown above.
        renderTestError(error.message);
      } finally {
        testButton.disabled = false;
        testResult.classList.remove("is-loading");
      }
    });

    const fields = h(
      "div",
      { class: "settings-fields" },
      cleanupField({
        id: "setting-cleanup_enabled",
        label: "Clean up transcripts",
        control: enabled,
        notes: [h("p", { class: "field-note", text: "Off by default. The test below works either way." }), lockNote("cleanup_enabled")],
        wide: true,
      }),
      cleanupField({ id: "setting-cleanup_provider", label: "Provider", control: provider, notes: [lockNote("cleanup_provider")] }),
      cleanupField({
        id: "setting-cleanup_model",
        label: "Model",
        control: model,
        notes: [h("p", { class: "field-note", text: "Required when cleanup is on." }), lockNote("cleanup_model")],
      }),
      cleanupField({
        id: "setting-cleanup_base_url",
        label: "Base URL",
        control: baseUrl,
        notes: [h("p", { class: "field-note", text: "An OpenAI-compatible /v1 endpoint. Leave empty to use the provider default shown." }), lockNote("cleanup_base_url")],
        wide: true,
      }),
      cleanupField({ id: "setting-cleanup_api_key", label: "API key", control: apiKey, notes: [keyNote, lockNote("cleanup_api_key")] }),
      cleanupField({
        id: "setting-cleanup_reasoning_effort",
        label: "Thinking",
        control: thinking,
        notes: [thinkingNote, lockNote("cleanup_reasoning_effort")],
      }),
      cleanupField({
        id: "setting-cleanup_timeout_seconds",
        label: "Timeout (seconds)",
        control: timeout,
        notes: [h("p", { class: "field-note", text: "1–120. After this the original text is used." }), lockNote("cleanup_timeout_seconds")],
      }),
      h(
        "div",
        { class: "field field-wide" },
        h("span", { class: "field-label", id: "cleanup-headers-label", text: "Custom headers" }),
        h("div", { role: "group", "aria-labelledby": "cleanup-headers-label" }, headerList, headerEmpty),
        h("div", { class: "header-add" }, addHeader),
        h("p", { class: "field-note", text: "Extra headers sent with each request, for gateways and proxies." }),
        lockNote("cleanup_headers")
      ),
      h(
        "div",
        { class: "field field-wide" },
        h("div", { class: "field-label-row" }, h("label", { for: "setting-cleanup_prompt", text: "System prompt" }), resetPrompt),
        prompt,
        lockNote("cleanup_prompt")
      ),
      h(
        "div",
        { class: "field field-wide" },
        h("div", { class: "field-label-row" }, h("span", { class: "field-label", id: "cleanup-profiles-label", text: "Profiles" }), restoreProfiles),
        h("p", { class: "field-note", text: "Other prompts a client can choose per request, such as a Shortcut that cleans up prompts for an AI. A request that names a profile is cleaned up even when cleanup is switched off above (a model must be set)." }),
        h("div", { role: "group", "aria-labelledby": "cleanup-profiles-label" }, profileList, profileEmpty),
        h("div", { class: "header-add" }, addProfile),
        lockNote("cleanup_profiles")
      )
    );

    const test = h(
      "section",
      { class: "cleanup-test", "aria-labelledby": "cleanup-test-title" },
      h("h3", { id: "cleanup-test-title", text: "Test cleanup" }),
      h("p", { class: "field-note", text: "Runs the form values above, saved or not, on a sample. Nothing is stored." }),
      h("div", { class: "field" }, h("label", { for: "cleanup-test-profile", text: "Prompt" }), testProfile),
      h("div", { class: "field" }, h("label", { for: "cleanup-test-text", text: "Sample text" }), sample),
      h("div", { class: "cleanup-test-actions" }, testButton),
      testResult
    );

    state.cleanupForm = { collect };
    replace($("#cleanup-fields"), fields, test);
    $("#cleanup-error").hidden = true;
    $("#cleanup-save-note").textContent = "";
    $("#cleanup-save").disabled = false;
  }

  async function saveSettings(event) {
    event.preventDefault();
    const settings = state.settings;
    if (!settings) return;
    const fromCleanup = Boolean(event.submitter && event.submitter.id === "cleanup-save");
    const buttons = [$("#settings-save"), $("#cleanup-save")];
    const note = $(fromCleanup ? "#cleanup-save-note" : "#settings-save-note");
    const errorNode = $(fromCleanup ? "#cleanup-error" : "#settings-error");
    const payload = {};
    $$("#settings-fields [data-setting]").forEach((input) => {
      if (input.disabled) return;
      const field = input.dataset.setting;
      const kind = input.dataset.kind;
      if (input.type === "checkbox") payload[field] = input.checked;
      else if (kind === "number") {
        // An emptied number box means "leave unchanged", not 0 (0 disables some features).
        if (input.value.trim() !== "") payload[field] = Number(input.value);
      } else if (kind === "minutes") {
        if (input.value.trim() !== "") payload[field] = Math.round(Number(input.value) * 60);
      } else payload[field] = input.value.trim();
    });
    if (state.cleanupForm) Object.assign(payload, state.cleanupForm.collect({ skipLocked: true }));
    errorNode.hidden = true;
    $("#settings-error").hidden = true;
    $("#cleanup-error").hidden = true;
    buttons.forEach((button) => (button.disabled = true));
    note.textContent = "Saving…";
    try {
      const response = await api("/api/admin/settings", { method: "POST", body: payload, timeout: 60000 });
      state.settings = response;
      renderSettings();
      const savedNote = $(fromCleanup ? "#cleanup-save-note" : "#settings-save-note");
      savedNote.textContent = response.reload_requested ? "Saved. The new model is loading in the background." : "Saved.";
      toast(response.reload_requested ? "Settings saved; model loading" : "Settings saved");
      if (response.reload_requested) pollModelStatus();
      refreshAfterMutation();
    } catch (error) {
      note.textContent = "";
      // Validation errors (400) are explained next to the Save button; other failures also toast.
      errorNode.textContent = error.message;
      errorNode.hidden = false;
      if (error.status !== 400) toast(error.message, "error");
      buttons.forEach((button) => (button.disabled = false));
    }
  }

  function statusLabelFor(stateName) {
    return { ready: "Ready", idle: "Idle", downloading: "Downloading", loading: "Loading", error: "Error" }[stateName] || "Unknown";
  }

  function renderModelStatus(status) {
    if (!status) return;
    state.modelStatus = status;
    const chip = $("#model-status");
    if (chip) {
      chip.className = `model-chip ${status.state || "idle"}`;
      const text = chip.querySelector(".model-status-text");
      if (text) {
        const model = String(status.english_model || status.model || "Model").split("/").pop();
        text.textContent = status.state === "error" ? "Model error" : status.state === "ready" ? `${model} · ${String(status.device || "cpu").toUpperCase()}` : `${statusLabelFor(status.state)} ${model}…`;
      }
      // On narrow screens only the short label shows; the dot alone would be colour-only.
      const short = chip.querySelector(".model-status-short");
      if (short) short.textContent = statusLabelFor(status.state);
      chip.title = status.message || `Model: ${status.state}`;
      chip.setAttribute("aria-label", `Model status: ${statusLabelFor(status.state)}${status.english_model || status.model ? `, ${status.english_model || status.model}` : ""}`);
    }
    const badge = $("#settings-model-badge");
    if (badge) {
      badge.className = `model-badge ${status.state || "idle"}`;
      badge.textContent = `${statusLabelFor(status.state)}${status.device ? ` · ${String(status.device).toUpperCase()}` : ""}`;
    }
    const title = $("#status-title");
    if (title) {
      title.textContent = statusLabelFor(status.state);
      $("#status-message").textContent = status.message || "";
      $("#status-led").className = `status-led ${status.state || "idle"}`;
      const wrap = $("#status-progress-wrap");
      const bar = $("#status-progress");
      if (status.progress !== null && status.progress !== undefined && status.state !== "ready") {
        wrap.hidden = false;
        bar.style.width = `${Math.max(0, Math.min(100, status.progress))}%`;
      } else {
        wrap.hidden = true;
      }
      replace(
        $("#status-meta"),
        h("div", {}, h("dt", { text: "English model" }), h("dd", { text: status.english_model || status.model || "—" })),
        h("div", {}, h("dt", { text: "Translation" }), h("dd", { text: status.non_english === false ? "Off (English-only)" : status.translate_model || status.model || "—" })),
        h("div", {}, h("dt", { text: "Device" }), h("dd", { text: status.device || "—" })),
        h("div", {}, h("dt", { text: "Compute" }), h("dd", { text: status.compute_type || "—" })),
        h("div", {}, h("dt", { text: "Loaded" }), h("dd", { text: (status.loaded_models || []).join(", ") || "None" }))
      );
    }
  }

  function renderModelStatusFromStats() {
    if (state.stats && state.stats.model_status) renderModelStatus(state.stats.model_status);
  }

  function syncModelStatusFromStats() {
    // The stats payload carries model_status; only older backends need the
    // dedicated endpoint.
    if (state.stats && state.stats.model_status) renderModelStatusFromStats();
    else refreshModelStatus();
  }

  async function refreshModelStatus() {
    if (!state.authenticated) return;
    try {
      const status = await api("/api/admin/model-status");
      renderModelStatus(status);
    } catch (error) {
      /* status is best effort */
    }
  }

  function pollModelStatus() {
    if (state.modelTimer) clearTimeout(state.modelTimer);
    const tick = async () => {
      if (!state.authenticated) return;
      await refreshModelStatus();
      const current = state.modelStatus && state.modelStatus.state;
      if (current === "downloading" || current === "loading") {
        state.modelTimer = setTimeout(tick, 2000);
      } else {
        state.modelTimer = null;
      }
    };
    state.modelTimer = setTimeout(tick, 500);
  }

  function renderFirstDeviceCta() {
    const cta = $("#first-device-cta");
    if (!cta) return;
    const realDevices = state.devices.filter((device) => !device.builtin && !device.deleted);
    cta.hidden = realDevices.length > 0;
  }

  async function changePassword(event) {
    event.preventDefault();
    const error = $("#password-error");
    error.hidden = true;
    const current = $("#current-password").value;
    const next = $("#new-password").value;
    const confirm = $("#confirm-password").value;
    if (next.length < 8) {
      error.textContent = "Use at least 8 characters.";
      error.hidden = false;
      return;
    }
    if (next !== confirm) {
      error.textContent = "The passwords do not match.";
      error.hidden = false;
      return;
    }
    try {
      await api("/api/admin/password", {
        method: "POST",
        body: { current_password: current, new_password: next, confirm },
      });
      $("#password-form").reset();
      toast("Password changed");
    } catch (failure) {
      error.textContent = failure.message;
      error.hidden = false;
    }
  }

  async function signOutAll() {
    const confirmed = await confirmAction({
      title: "Sign out all sessions?",
      message: "The session secret is rotated. Every dashboard session, including this one, must sign in again.",
      confirmLabel: "Sign out all",
      danger: true,
    });
    if (!confirmed) return;
    try {
      await api("/api/admin/logout-all", { method: "POST" });
    } catch (error) {
      /* the current cookie is already invalid when rotation succeeds */
    }
    showLogin("All sessions were signed out. Sign in again.");
  }

  function deleteAllHistory() {
    const input = h("input", { id: "delete-confirm", type: "text", autocomplete: "off", placeholder: "DELETE" });
    const confirmButton = h("button", { class: "btn btn-danger", type: "button", disabled: true }, "Delete all history");
    input.addEventListener("input", () => {
      confirmButton.disabled = input.value !== "DELETE";
    });
    confirmButton.addEventListener("click", async () => {
      if (input.value !== "DELETE") return;
      confirmButton.disabled = true;
      try {
        const response = await api("/api/admin/history?confirm=DELETE", { method: "DELETE" });
        closeModal();
        toast(`${response.deleted} transcript${response.deleted === 1 ? "" : "s"} deleted`);
        state.history.loaded = false;
        refreshAfterMutation();
      } catch (error) {
        toast(error.message, "error");
        confirmButton.disabled = false;
      }
    });
    const cancel = h("button", { class: "btn btn-secondary", type: "button" }, "Cancel");
    cancel.addEventListener("click", closeModal);
    openModal({
      title: "Delete all history",
      body: h(
        "div",
        {},
        h("p", { text: "This removes every transcript from every device. Devices and keys stay linked. This cannot be undone." }),
        h("div", { class: "field" }, h("label", { for: "delete-confirm", text: "Type DELETE to confirm" }), input)
      ),
      footer: [cancel, confirmButton],
    });
    setTimeout(() => input.focus(), 30);
  }

  /* ---------------------------------------------------------------- static events */

  function bindStaticEvents() {
    $("#login-form").addEventListener("submit", login);
    $("#boot-retry").addEventListener("click", () => boot());
    $("#logout-button").addEventListener("click", logout);
    $("#theme-button").addEventListener("click", cycleTheme);
    $("#record-button").addEventListener("click", openRecordModal);
    $("#model-status").addEventListener("click", () => {
      if (state.authenticated) navigate("settings");
    });
    $("#settings-form").addEventListener("submit", saveSettings);
    $("#password-form").addEventListener("submit", changePassword);
    $("#logout-all").addEventListener("click", signOutAll);
    $("#delete-history").addEventListener("click", deleteAllHistory);
    $("#load-more").addEventListener("click", () => loadHistory(false));
    $("#copy-curl").addEventListener("click", () => state.setup && copyText(state.setup.curl, "curl command copied"));
    $("#copy-sdk").addEventListener("click", () => state.setup && copyText(state.setup.sdk_snippet, "SDK example copied"));

    $("#history-search").addEventListener("input", (event) => {
      const value = event.target.value.trim();
      state.history.q = value;
      $("#history-clear").hidden = !event.target.value;
      clearTimeout(state.searchTimer);
      state.searchTimer = setTimeout(() => loadHistory(true), 200);
    });
    $("#history-clear").addEventListener("click", () => {
      $("#history-search").value = "";
      $("#history-clear").hidden = true;
      state.history.q = "";
      loadHistory(true);
      $("#history-search").focus();
    });
    $("#history-device").addEventListener("change", (event) => {
      state.history.deviceId = event.target.value;
      loadHistory(true);
    });
    $("#history-tag").addEventListener("change", (event) => {
      state.history.tag = event.target.value;
      loadHistory(true);
    });
    $("#history-starred").addEventListener("click", () => {
      state.history.starred = !state.history.starred;
      syncHistoryFilterControls();
      loadHistory(true);
    });
    $$("#history-export [data-export]").forEach((link) => {
      link.addEventListener("click", () => {
        syncExportLinks();
        setTimeout(() => $("#history-export").removeAttribute("open"), 0);
      });
    });
    document.addEventListener("click", (event) => {
      $$("details.menu[open]").forEach((menu) => {
        if (!menu.contains(event.target)) menu.removeAttribute("open");
      });
    });
    $("#jobs-upload").addEventListener("click", () => openRecordModal("file"));
    $("#add-destination").addEventListener("click", () => openDestinationForm(null));

    document.addEventListener("click", (event) => {
      const copy = event.target.closest("[data-copy], [data-copy-target]");
      if (copy) {
        event.preventDefault();
        const value = copy.dataset.copy !== undefined ? copy.dataset.copy : (document.getElementById(copy.dataset.copyTarget) || {}).textContent || "";
        if (value) copyText(value);
        return;
      }
      const target = event.target.closest("[data-close]");
      if (target) {
        if (target.dataset.close === "modal-root") closeModal();
        else if (target.dataset.close === "entry-overlay") closeEntry();
        return;
      }
      if (event.target.id === "modal-root" && !state.modalSticky) closeModal();
      if (event.target.id === "entry-overlay") closeEntry();
      const action = event.target.closest('[data-action="add-device"]');
      if (action) openAddDevice();
    });

    // Escape closes only the top-most overlay; Tab stays inside it.
    document.addEventListener("keydown", (event) => {
      if (!state.overlays.length || event.defaultPrevented) return;
      if (event.key === "Escape") {
        event.preventDefault();
        closeTopOverlay();
      } else if (event.key === "Tab") {
        trapFocus(event);
      }
    });

    // Safety net: an async handler that forgot its try/catch still tells the user.
    window.addEventListener("unhandledrejection", (event) => {
      const reason = event.reason;
      event.preventDefault();
      if (reason && reason.status === 401) return;
      toast((reason && reason.message) || "Something went wrong.", "error");
    });

    window.addEventListener("hashchange", () => {
      if (!state.authenticated) return;
      const recordRoute = takeRecordRoute();
      showView(routeName(), { scroll: !recordRoute });
      if (recordRoute) openRecordRoute(recordRoute);
    });

    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && state.authenticated) refreshLive();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    init().catch((error) => showBootError(`Could not start the dashboard: ${(error && error.message) || error}`));
  });
})();
