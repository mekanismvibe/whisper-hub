/* Whisper Live: an installable web app for live dictation on any device.
 *
 * It signs in with a device key (kept in this browser's storage only), streams the
 * microphone to /v1/realtime as 16-bit PCM and shows committed text plus the grey
 * partial while you speak. When you stop, the hub decodes the session once more,
 * cleans it up and stores it; the final text is copied and kept in a short local list.
 */
(() => {
  "use strict";

  const KEY_STORE = "whub-live-key";
  const DEVICE_STORE = "whub-live-device";
  const SETTINGS_STORE = "whub-live-settings";
  const RECENT_STORE = "whub-live-recent";
  const RECENT_LIMIT = 8;
  const REOPEN_AFTER_MS = 60_000; // back after this long counts as opening the app again
  const FINISH_TIMEOUT_MS = 90_000;
  const DEFAULT_SETTINGS = { autostart: true, autocopy: true, wakelock: true, save: true, profile: "prompt", mode: "default" };

  const $ = (selector) => document.querySelector(selector);
  const els = {
    setup: $("#setup"),
    setupForm: $("#setup-form"),
    setupInput: $("#setup-input"),
    setupSubmit: $("#setup-submit"),
    setupError: $("#setup-error"),
    setupIosNote: $("#setup-ios-note"),
    main: $("#main"),
    insecure: $("#insecure"),
    deviceLabel: $("#device-label"),
    hubDot: $("#hub-dot"),
    openSettings: $("#open-settings"),
    openDictionary: $("#open-dictionary"),
    dictionary: $("#dictionary"),
    dictForm: $("#dict-form"),
    dictWord: $("#dict-word"),
    dictHeard: $("#dict-heard"),
    dictError: $("#dict-error"),
    dictSave: $("#dict-save"),
    dictCancel: $("#dict-cancel"),
    dictCount: $("#dict-count"),
    dictFilter: $("#dict-filter"),
    dictList: $("#dict-list"),
    dictClose: $("#dict-close"),
    transcript: $("#transcript"),
    placeholder: $("#placeholder"),
    committed: $("#committed"),
    partial: $("#partial"),
    resultActions: $("#result-actions"),
    copyBtn: $("#copy-btn"),
    shareBtn: $("#share-btn"),
    originalBtn: $("#original-btn"),
    status: $("#status"),
    modes: $("#modes"),
    record: $("#record"),
    ring: $("#ring"),
    timer: $("#timer"),
    recent: $("#recent"),
    recentList: $("#recent-list"),
    recentClear: $("#recent-clear"),
    settings: $("#settings"),
    optAutostart: $("#opt-autostart"),
    optAutocopy: $("#opt-autocopy"),
    optWakelock: $("#opt-wakelock"),
    optSave: $("#opt-save"),
    optProfile: $("#opt-profile"),
    settingsDevice: $("#settings-device"),
    forget: $("#forget"),
  };

  /* ---------------------------------------------------------------- storage */

  function load(name, fallback) {
    try {
      const raw = localStorage.getItem(name);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (error) {
      return fallback;
    }
  }

  function store(name, value) {
    try {
      if (value === null) localStorage.removeItem(name);
      else localStorage.setItem(name, JSON.stringify(value));
    } catch (error) {
      /* private mode or full storage: the app still works for this visit */
    }
  }

  let apiKey = load(KEY_STORE, null);
  let device = load(DEVICE_STORE, null);
  const settings = { ...DEFAULT_SETTINGS, ...load(SETTINGS_STORE, {}) };

  /* ---------------------------------------------------------------- state */

  let phase = "idle"; // idle | starting | recording | finishing | done | error
  let run = 0; // bumps on every start so late events from an old session are ignored
  let session = null;
  let result = null; // {text, raw}
  let showingOriginal = false;
  let hiddenAt = 0;
  let wakeLock = null;
  let hubTimer = null;

  /* ---------------------------------------------------------------- helpers */

  function api(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (apiKey && !options.noAuth) headers.Authorization = `Bearer ${apiKey}`;
    return fetch(path, { ...options, headers, cache: "no-store" });
  }

  function setStatus(text, kind = "") {
    els.status.textContent = text || "";
    els.status.className = `status${kind ? ` ${kind}` : ""}`;
  }

  function isIos() {
    return /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  }

  function standalone() {
    return window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  }

  function liveSupported() {
    return Boolean(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && "AudioWorkletNode" in window && "WebSocket" in window);
  }

  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  function formatTime(ms) {
    const seconds = Math.floor(ms / 1000);
    return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
  }

  /* ---------------------------------------------------------------- connect */

  function pairingCode(value) {
    const match = value.match(/\/pair\/([^/?#\s]+)/);
    if (match) return decodeURIComponent(match[1]);
    return /^[A-Za-z0-9_-]{6,}$/.test(value) && !value.startsWith("whk_") ? value : null;
  }

  async function connect(value) {
    value = (value || "").trim();
    if (!value) throw new Error("Paste an API key or a pairing link.");
    if (value.startsWith("whk_")) {
      const response = await fetch("/api/device/me", { headers: { Authorization: `Bearer ${value}` }, cache: "no-store" });
      if (response.status === 401) throw new Error("That key is not valid, or the device was revoked.");
      if (!response.ok) throw new Error(`The hub answered ${response.status}.`);
      const me = await response.json();
      return { key: value, device: { name: me.name, kind: me.kind } };
    }
    const code = pairingCode(value);
    if (!code) throw new Error("That does not look like a key (whk_…) or a pairing link.");
    const response = await fetch(`/pair/${encodeURIComponent(code)}?format=json`, { method: "POST", headers: { Accept: "application/json" } });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error((body.error && body.error.message) || "That pairing link could not be used.");
    return { key: body.api_key, device: { name: body.device.display_name || body.device.name, kind: body.device.kind } };
  }

  function saveConnection({ key, device: info }) {
    apiKey = key;
    device = info;
    store(KEY_STORE, key);
    store(DEVICE_STORE, info);
  }

  function forget() {
    apiKey = null;
    device = null;
    store(KEY_STORE, null);
    store(DEVICE_STORE, null);
    els.settings.close();
    showSetup();
  }

  /* ---------------------------------------------------------------- screens */

  function showSetup(error = "") {
    els.main.hidden = true;
    els.openSettings.hidden = true;
    els.openDictionary.hidden = true;
    els.setup.hidden = false;
    els.deviceLabel.textContent = "Not connected";
    els.setupIosNote.hidden = !(isIos() && !standalone());
    els.setupError.hidden = !error;
    els.setupError.textContent = error;
  }

  function showMain() {
    els.setup.hidden = true;
    els.main.hidden = false;
    els.openSettings.hidden = false;
    els.openDictionary.hidden = false;
    els.deviceLabel.textContent = device && device.name ? device.name : "Connected";
    els.insecure.hidden = window.isSecureContext;
    renderModes();
    renderRecent();
    render();
  }

  /* ---------------------------------------------------------------- rendering */

  function render() {
    const recording = phase === "recording";
    const busy = phase === "starting" || phase === "finishing";
    els.record.classList.toggle("recording", recording);
    els.record.classList.toggle("busy", busy);
    els.record.disabled = busy;
    els.record.setAttribute("aria-label", recording ? "Stop recording" : "Start recording");
    if (recording || busy) els.record.classList.remove("hint");
    for (const button of els.modes.querySelectorAll("button")) button.disabled = recording || busy;
    els.resultActions.hidden = !(phase === "done" && result && result.text);
    if (result) {
      const different = result.raw && result.raw !== result.text;
      els.originalBtn.hidden = !different;
      els.originalBtn.textContent = showingOriginal ? "Cleaned" : "Original";
    }
    els.shareBtn.hidden = !navigator.share;
    if (!recording) els.ring.style.setProperty("--level", "0");
  }

  function setTranscript(committed, partial) {
    els.committed.textContent = committed;
    els.partial.textContent = partial;
    els.placeholder.hidden = Boolean(committed || partial);
    els.transcript.scrollTop = els.transcript.scrollHeight;
  }

  function renderModes() {
    for (const button of els.modes.querySelectorAll("button")) {
      button.setAttribute("aria-checked", String(button.dataset.mode === settings.mode));
    }
  }

  function renderRecent() {
    const items = load(RECENT_STORE, []);
    els.recent.hidden = items.length === 0;
    els.recentList.replaceChildren(
      ...items.map((item) => {
        const li = document.createElement("li");
        const text = document.createElement("span");
        const when = document.createElement("time");
        when.textContent = new Date(item.at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
        text.append(when, item.text);
        const copy = document.createElement("button");
        copy.className = "btn small";
        copy.type = "button";
        copy.textContent = "Copy";
        copy.addEventListener("click", () => copyText(item.text));
        li.append(text, copy);
        return li;
      })
    );
  }

  function remember(text) {
    const items = load(RECENT_STORE, []);
    items.unshift({ text, at: Date.now() });
    store(RECENT_STORE, items.slice(0, RECENT_LIMIT));
    renderRecent();
  }

  /* ---------------------------------------------------------------- clipboard */

  async function copyText(text, message = "Copied") {
    try {
      await navigator.clipboard.writeText(text);
      setStatus(message);
      return true;
    } catch (error) {
      setStatus("Copy was blocked. Tap Copy.", "error");
      return false;
    }
  }

  // Safari only lets a page write the clipboard inside the tap itself, but the text
  // arrives later. A ClipboardItem built from a promise during the Stop tap is allowed
  // to resolve afterwards, so the final text still lands on the clipboard.
  function armClipboard() {
    if (!settings.autocopy || !window.ClipboardItem || !navigator.clipboard || !navigator.clipboard.write) return null;
    let resolve;
    let reject;
    const text = new Promise((ok, fail) => {
      resolve = ok;
      reject = fail;
    });
    text.catch(() => {});
    try {
      const written = navigator.clipboard.write([new ClipboardItem({ "text/plain": text.then((value) => new Blob([value], { type: "text/plain" })) })]);
      written.catch(() => {}); // handled in finished(); this only silences the early rejection
      return { resolve, reject, written };
    } catch (error) {
      return null;
    }
  }

  /* ---------------------------------------------------------------- wake lock */

  async function holdScreen() {
    if (!settings.wakelock || !("wakeLock" in navigator) || wakeLock) return;
    try {
      wakeLock = await navigator.wakeLock.request("screen");
      wakeLock.addEventListener("release", () => {
        wakeLock = null;
      });
    } catch (error) {
      wakeLock = null;
    }
  }

  function releaseScreen() {
    if (wakeLock) wakeLock.release().catch(() => {});
    wakeLock = null;
  }

  /* ---------------------------------------------------------------- recording */

  function realtimeUrl(rate) {
    const params = new URLSearchParams({ sample_rate: String(rate) });
    if (settings.mode === "prompt") params.set("cleanup_profile", (settings.profile || "prompt").trim() || "prompt");
    if (settings.mode === "raw") params.set("cleanup", "off");
    if (!settings.save) params.set("save", "false");
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${location.host}/v1/realtime?${params}`;
  }

  async function start({ auto = false } = {}) {
    if (!apiKey || !["idle", "done", "error"].includes(phase)) return;
    if (!liveSupported()) {
      setStatus(window.isSecureContext ? "This browser cannot stream audio." : "The microphone needs the hub’s HTTPS address.", "error");
      return;
    }
    const id = ++run;
    result = null;
    showingOriginal = false;
    phase = "starting";
    setTranscript("", "");
    setStatus(auto ? "Starting…" : "");
    els.timer.textContent = "00:00";
    render();
    const s = { id, committed: [], partial: "", queue: [], stream: null, context: null, node: null, ws: null, timer: null, startedAt: 0, clip: null, done: null, level: 0 };
    session = s;
    try {
      s.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
      if (run !== id) return teardown(s);
      try {
        s.context = new AudioContext({ sampleRate: 16000 });
      } catch (error) {
        s.context = new AudioContext();
      }
      if (s.context.state !== "running") {
        // Without a tap, browsers may keep audio suspended; give it a moment, then ask for the tap.
        await Promise.race([s.context.resume().catch(() => {}), sleep(600)]);
        if (s.context.state !== "running") {
          const blocked = new Error("Tap the button to start.");
          blocked.name = "AutoplayBlocked";
          throw blocked;
        }
      }
      // Open the socket while the audio graph is built; early frames wait in the queue.
      s.ws = new WebSocket(realtimeUrl(Math.round(s.context.sampleRate)), ["realtime", `openai-insecure-api-key.${apiKey}`]);
      s.ws.binaryType = "arraybuffer";
      s.ws.addEventListener("message", (event) => onEvent(s, event));
      s.ws.addEventListener("close", () => onClose(s));
      const opened = new Promise((resolve, reject) => {
        s.ws.addEventListener("open", resolve, { once: true });
        s.ws.addEventListener("error", () => reject(new Error("Could not reach the hub.")), { once: true });
      });
      await s.context.audioWorklet.addModule("/static/pcm-worklet.js");
      const source = s.context.createMediaStreamSource(s.stream);
      s.node = new AudioWorkletNode(s.context, "pcm-capture");
      const sink = s.context.createGain();
      sink.gain.value = 0;
      source.connect(s.node);
      s.node.connect(sink);
      sink.connect(s.context.destination);
      s.node.port.onmessage = (event) => onFrame(s, event.data);
      await opened;
      if (run !== id) return teardown(s);
      while (s.queue.length) s.ws.send(s.queue.shift());
      phase = "recording";
      s.startedAt = Date.now();
      s.timer = setInterval(() => {
        els.timer.textContent = formatTime(Date.now() - s.startedAt);
      }, 250);
      holdScreen();
      setStatus("Listening…");
      render();
    } catch (error) {
      teardown(s);
      if (run !== id) return;
      const permission = error && (error.name === "NotAllowedError" || error.name === "SecurityError");
      if (auto && (permission || error.name === "AutoplayBlocked")) {
        // Auto-start is best effort: fall back to a tap without calling it an error.
        phase = "idle";
        setStatus("Tap the button to start.");
        els.record.classList.add("hint");
      } else {
        phase = "error";
        setStatus(permission ? "Microphone access was denied. Allow it in the browser’s site settings." : error.message || "Could not start.", "error");
      }
      render();
    }
  }

  function onFrame(s, buffer) {
    // Level meter from the same frames that go to the hub.
    const samples = new Int16Array(buffer);
    let sum = 0;
    for (let i = 0; i < samples.length; i += 4) sum += samples[i] * samples[i];
    const rms = Math.sqrt(sum / Math.max(1, samples.length / 4)) / 32768;
    s.level = s.level * 0.6 + Math.min(1, rms * 6) * 0.4;
    els.ring.style.setProperty("--level", s.level.toFixed(3));
    if (s.ws && s.ws.readyState === WebSocket.OPEN) s.ws.send(buffer);
    else if (s.queue.length < 100) s.queue.push(buffer); // ~10 s while connecting
  }

  function stop() {
    const s = session;
    if (!s || phase !== "recording") return;
    s.clip = armClipboard(); // inside the tap, so Safari allows the later write
    if (s.node) s.node.port.onmessage = null;
    stopAudio(s);
    releaseScreen();
    phase = "finishing";
    setStatus("Finishing…");
    render();
    if (s.ws && s.ws.readyState === WebSocket.OPEN) {
      s.ws.send(JSON.stringify({ type: "whub.finish" }));
      s.done = setTimeout(() => {
        if (session === s && phase === "finishing") fail(s, "The hub did not finish in time. Check the history for the note.");
      }, FINISH_TIMEOUT_MS);
    } else {
      fail(s, "The connection was lost.");
    }
  }

  function onEvent(s, event) {
    if (session !== s) return;
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch (error) {
      return;
    }
    if (payload.type === "whub.partial") {
      s.partial = payload.text || "";
    } else if (payload.type === "conversation.item.input_audio_transcription.completed") {
      if (payload.transcript) s.committed.push(payload.transcript);
      s.partial = "";
    } else if (payload.type === "whub.session.done") {
      finished(s, payload);
      return;
    } else if (payload.type === "error") {
      const code = payload.error && payload.error.code;
      const message = (payload.error && payload.error.message) || "Live transcription failed.";
      if (code === "invalid_api_key") {
        teardown(s);
        forget();
        showSetup("This device’s key no longer works. Connect it again.");
        return;
      }
      if (["server_busy", "invalid_sample_rate", "invalid_option", "audio_too_long", "idle_timeout"].includes(code)) fail(s, message);
      else setStatus(message, "error");
      return;
    } else {
      return;
    }
    setTranscript(s.committed.join(" "), s.partial);
  }

  function finished(s, payload) {
    const text = (payload.text || "").trim();
    result = { text, raw: (payload.raw_text || "").trim() || text };
    phase = "done";
    if (s.done) clearTimeout(s.done);
    teardown(s);
    setTranscript(text, "");
    if (!text) {
      if (s.clip) s.clip.reject(new Error("empty"));
      setStatus("No speech detected.");
      render();
      return;
    }
    remember(text);
    if (s.clip) {
      s.clip.resolve(text);
      s.clip.written.then(
        () => setStatus(settings.save ? "Copied · saved to the history" : "Copied"),
        () => copyText(text, settings.save ? "Copied · saved to the history" : "Copied")
      );
    } else if (settings.autocopy) {
      copyText(text, settings.save ? "Copied · saved to the history" : "Copied");
    } else {
      setStatus(settings.save ? "Saved to the history" : "Done");
    }
    render();
  }

  function onClose(s) {
    if (session !== s) return;
    if (phase === "recording" || phase === "finishing") {
      fail(s, settings.save ? "The connection closed. What you said so far is saved in the history." : "The connection closed.");
    }
  }

  function fail(s, message) {
    if (s.clip) s.clip.reject(new Error("failed"));
    teardown(s);
    releaseScreen();
    if (session !== s) return;
    phase = "error";
    const said = [...s.committed, s.partial].join(" ").trim();
    if (said) {
      result = { text: said, raw: said };
      setTranscript(said, "");
    }
    setStatus(message, "error");
    render();
    if (said) els.resultActions.hidden = false;
  }

  function stopAudio(s) {
    if (s.stream) s.stream.getTracks().forEach((track) => track.stop());
    s.stream = null;
    if (s.timer) clearInterval(s.timer);
    s.timer = null;
    if (s.context) s.context.close().catch(() => {});
    s.context = null;
  }

  function teardown(s) {
    if (!s) return;
    if (s.node) {
      s.node.port.onmessage = null;
      try {
        s.node.disconnect();
      } catch (error) {
        /* already disconnected */
      }
      s.node = null;
    }
    stopAudio(s);
    if (s.ws && s.ws.readyState <= WebSocket.OPEN) {
      try {
        s.ws.close();
      } catch (error) {
        /* closing */
      }
    }
    s.ws = null;
  }

  /* ---------------------------------------------------------------- hub status */

  async function checkHub() {
    try {
      const response = await fetch("/healthz", { cache: "no-store" });
      const body = await response.json();
      els.hubDot.className = `hub-dot ${body.ok ? "ok" : "down"}`;
      els.hubDot.title = body.ok ? "Hub is up" : "Hub is not ready";
      return Boolean(body.ok);
    } catch (error) {
      els.hubDot.className = "hub-dot down";
      els.hubDot.title = "Hub unreachable";
      return false;
    }
  }

  function watchHub() {
    clearInterval(hubTimer);
    hubTimer = setInterval(() => {
      if (!document.hidden && phase !== "recording") checkHub();
    }, 30_000);
  }

  /* ---------------------------------------------------------------- settings */

  function openSettings() {
    els.optAutostart.checked = settings.autostart;
    els.optAutocopy.checked = settings.autocopy;
    els.optWakelock.checked = settings.wakelock;
    els.optSave.checked = settings.save;
    els.optProfile.value = settings.profile;
    els.settingsDevice.textContent = device ? `Connected as “${device.name}”. Notes appear under this device in the hub.` : "";
    if (typeof els.settings.showModal === "function") els.settings.showModal();
    else els.settings.setAttribute("open", "");
  }

  function saveSettings() {
    settings.autostart = els.optAutostart.checked;
    settings.autocopy = els.optAutocopy.checked;
    settings.wakelock = els.optWakelock.checked;
    settings.save = els.optSave.checked;
    settings.profile = els.optProfile.value.trim().toLowerCase() || "prompt";
    store(SETTINGS_STORE, settings);
  }

  /* ---------------------------------------------------------------- dictionary */

  let words = [];
  let editingWord = null; // the entry in the form, or null while adding
  let pickedText = ""; // text selected in the transcript when the button was pressed

  async function dictionaryApi(path = "", method = "GET", body) {
    let response;
    try {
      response = await api(`/v1/dictionary${path}`, {
        method,
        headers: body ? { "Content-Type": "application/json" } : {},
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch (error) {
      throw new Error("Could not reach the hub.");
    }
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error((payload.error && payload.error.message) || `The hub answered ${response.status}.`);
    return payload;
  }

  function showDictionaryError(message = "") {
    els.dictError.textContent = message;
    els.dictError.hidden = !message;
  }

  function editWord(entry) {
    editingWord = entry;
    els.dictWord.value = entry ? entry.word : "";
    els.dictHeard.value = entry ? entry.sounds_like.join(", ") : "";
    els.dictSave.textContent = entry ? "Save changes" : "Add word";
    els.dictCancel.hidden = !entry;
    showDictionaryError();
  }

  function renderWords() {
    const filter = els.dictFilter.value.trim().toLowerCase();
    const shown = words.filter((entry) => [entry.word, ...entry.sounds_like].some((term) => term.toLowerCase().includes(filter)));
    els.dictCount.textContent = words.length ? `${words.length} word${words.length === 1 ? "" : "s"}` : "No words yet";
    els.dictFilter.hidden = words.length < 8 && !filter;
    els.dictList.replaceChildren(
      ...shown.map((entry) => {
        const li = document.createElement("li");
        const text = document.createElement("div");
        const word = document.createElement("strong");
        word.textContent = entry.word;
        text.append(word);
        if (entry.sounds_like.length) {
          const heard = document.createElement("small");
          heard.textContent = `misheard as ${entry.sounds_like.join(", ")}`;
          text.append(heard);
        }
        const button = (label, onClick) => {
          const node = document.createElement("button");
          node.className = "btn small quiet";
          node.type = "button";
          node.textContent = label;
          node.setAttribute("aria-label", `${label} ${entry.word}`);
          node.addEventListener("click", onClick);
          return node;
        };
        li.append(
          text,
          button("Edit", () => {
            editWord(entry);
            els.dictWord.focus();
          }),
          button("Delete", () => removeWord(entry))
        );
        return li;
      })
    );
  }

  async function loadWords() {
    words = (await dictionaryApi()).data;
    renderWords();
  }

  async function removeWord(entry) {
    if (!window.confirm(`Delete “${entry.word}” from the dictionary?`)) return;
    try {
      await dictionaryApi(`/${entry.id}`, "DELETE");
      if (editingWord && editingWord.id === entry.id) editWord(null);
      await loadWords();
    } catch (error) {
      showDictionaryError(error.message);
    }
  }

  async function submitWord(event) {
    event.preventDefault();
    showDictionaryError();
    els.dictSave.disabled = true;
    const body = { word: els.dictWord.value, sounds_like: els.dictHeard.value.split(",") };
    try {
      if (editingWord) await dictionaryApi(`/${editingWord.id}`, "PATCH", body);
      else await dictionaryApi("", "POST", body);
      editWord(null);
      els.dictFilter.value = "";
      await loadWords();
    } catch (error) {
      showDictionaryError(error.message);
    } finally {
      els.dictSave.disabled = false;
    }
  }

  function openDictionary() {
    editWord(null);
    els.dictFilter.value = "";
    els.dictCount.textContent = "Loading…";
    els.dictList.replaceChildren();
    els.dictionary.showModal();
    if (pickedText) {
      // Selecting a wrong word before opening fills in what was misheard.
      els.dictHeard.value = pickedText;
      els.dictWord.focus();
    }
    loadWords().catch((error) => {
      els.dictCount.textContent = "";
      showDictionaryError(error.message);
    });
  }

  function rememberSelection() {
    const selection = window.getSelection();
    const inside = selection && selection.rangeCount && els.transcript.contains(selection.getRangeAt(0).commonAncestorContainer);
    const text = inside ? selection.toString().replace(/\s+/g, " ").replace(/^[\s.,;:!?]+|[\s.,;:!?]+$/g, "") : "";
    pickedText = text.length <= 80 ? text : "";
  }

  /* ---------------------------------------------------------------- wiring */

  function wire() {
    els.setupForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      els.setupSubmit.disabled = true;
      els.setupError.hidden = true;
      try {
        saveConnection(await connect(els.setupInput.value));
        els.setupInput.value = "";
        showMain();
        checkHub();
        setStatus("Connected. Tap the button to start.");
      } catch (error) {
        els.setupError.textContent = error.message;
        els.setupError.hidden = false;
      } finally {
        els.setupSubmit.disabled = false;
      }
    });

    els.record.addEventListener("click", () => {
      if (phase === "recording") stop();
      else start();
    });

    // Space starts and stops recording while the app has focus, except when typing in a
    // field or with the settings sheet open. Handling both key events stops Space from
    // also "clicking" whichever button happens to be focused.
    let spaceHandled = false;
    const spaceIsOurs = (event) => {
      if (event.code !== "Space" && event.key !== " ") return false;
      if (event.ctrlKey || event.metaKey || event.altKey) return false;
      if (els.main.hidden || els.settings.open || els.dictionary.open) return false;
      const target = event.target;
      return !(target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)));
    };
    document.addEventListener("keydown", (event) => {
      if (!spaceIsOurs(event)) return;
      event.preventDefault();
      if (event.repeat) return;
      spaceHandled = true;
      if (phase === "recording") stop();
      else if (!els.record.disabled) start();
    });
    document.addEventListener("keyup", (event) => {
      if (spaceHandled && (event.code === "Space" || event.key === " ")) {
        event.preventDefault();
        spaceHandled = false;
      }
    });

    els.modes.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-mode]");
      if (!button || button.disabled) return;
      settings.mode = button.dataset.mode;
      store(SETTINGS_STORE, settings);
      renderModes();
    });

    els.copyBtn.addEventListener("click", () => {
      if (result) copyText(showingOriginal ? result.raw : result.text);
    });
    els.shareBtn.addEventListener("click", () => {
      if (result && navigator.share) navigator.share({ text: showingOriginal ? result.raw : result.text }).catch(() => {});
    });
    els.originalBtn.addEventListener("click", () => {
      if (!result) return;
      showingOriginal = !showingOriginal;
      setTranscript(showingOriginal ? result.raw : result.text, "");
      render();
    });

    els.recentClear.addEventListener("click", () => {
      store(RECENT_STORE, []);
      renderRecent();
    });

    // Before the click: pressing the button can clear the selection.
    els.openDictionary.addEventListener("pointerdown", rememberSelection);
    els.openDictionary.addEventListener("click", () => {
      openDictionary();
      pickedText = "";
    });
    els.dictForm.addEventListener("submit", submitWord);
    els.dictCancel.addEventListener("click", () => editWord(null));
    els.dictFilter.addEventListener("input", renderWords);
    els.dictClose.addEventListener("click", () => els.dictionary.close());

    els.openSettings.addEventListener("click", openSettings);
    els.settings.addEventListener("close", saveSettings);
    els.forget.addEventListener("click", () => {
      if (window.confirm("Disconnect this device? You will need its key or a pairing link to connect again.")) forget();
    });

    // Coming back to the app after a while counts as opening it again.
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        hiddenAt = Date.now();
        return;
      }
      if (phase === "recording") holdScreen();
      if (!apiKey) return;
      checkHub();
      if (settings.autostart && hiddenAt && Date.now() - hiddenAt >= REOPEN_AFTER_MS && ["idle", "done", "error"].includes(phase)) {
        start({ auto: true });
      }
    });
    window.addEventListener("pageshow", (event) => {
      if (event.persisted && apiKey && settings.autostart && ["idle", "done", "error"].includes(phase)) start({ auto: true });
    });
  }

  /* ---------------------------------------------------------------- boot */

  async function boot() {
    wire();
    if ("serviceWorker" in navigator && window.isSecureContext) {
      navigator.serviceWorker.register("/app/sw.js", { scope: "/app/" }).catch(() => {});
    }
    // A link from the pairing page carries the key (or a pairing code) in the fragment,
    // which never reaches the server. Take it and wipe it from the address bar.
    const fragment = new URLSearchParams(location.hash.replace(/^#/, ""));
    const handed = fragment.get("key") || fragment.get("pair");
    if (handed) {
      history.replaceState(null, "", location.pathname);
      try {
        saveConnection(await connect(handed));
      } catch (error) {
        showSetup(error.message);
        return;
      }
    }
    if (!apiKey) {
      showSetup();
      return;
    }
    showMain();
    // Confirm the stored key still works; a network failure is not a reason to sign out.
    try {
      const response = await api("/api/device/me");
      if (response.status === 401) {
        forget();
        showSetup("This device’s key no longer works. Connect it again.");
        return;
      }
      if (response.ok) {
        const me = await response.json();
        saveConnection({ key: apiKey, device: { name: me.name, kind: me.kind } });
        els.deviceLabel.textContent = me.name;
      }
    } catch (error) {
      /* offline or hub down: checkHub reports it */
    }
    const up = await checkHub();
    watchHub();
    if (!up) {
      setStatus("The hub is not reachable right now.", "error");
      return;
    }
    if (settings.autostart) start({ auto: true });
    else setStatus("Tap the button to start.");
  }

  boot();
})();
