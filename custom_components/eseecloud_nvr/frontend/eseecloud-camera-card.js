/*
 * EseeCloud Camera card. Installed together with the "eseecloud_nvr" integration.
 *
 *   type: custom:eseecloud-camera-card
 *   cameras:
 *     - entity: camera.camera_1
 *       name: Garden       # optional
 *   language: de           # optional, else the language of Home Assistant
 *
 * Shows a small picture at once, then the HD one over it, and renews it while the card is visible.
 * A tap opens the live video.
 */
const TYPE = "eseecloud-camera-card";
const PLATFORM = "eseecloud_nvr";
const RENEW_AFTER = 28; // seconds
const QUICK_AFTER = 45; // an older picture is first replaced by a small, quick one
const SMALL = "&width=800&height=448";
const LAST = new Map(); // entity -> last picture, so that a card that is opened again is never empty
const TITLE = "EseeCloud Camera";
const TEXTS = {
  en: {
    language: "English",
    about: "Images of the cameras you choose. Tap for live video.",
    loading: "Loading image…",
    offline: "Camera unavailable",
    none: "Choose which camera to show on this card.",
    missing: "This camera no longer exists",
    which: "Which camera should be on this card?",
    empty: "No cameras yet. Add your recorder: Settings → Devices & services → Add integration → EseeCloud Camera.",
    name: "Name on the card",
    up: "Move up",
    down: "Move down",
    now: "now",
    live: "Live video",
    pick: "Language",
    auto: "Same as Home Assistant",
    sec: "{n} s ago",
    min: "{n} min ago",
    hour: "{n} h ago",
  },
  hu: {
    language: "Magyar",
    about: "A kiválasztott kamerák képe. Koppintásra élőkép.",
    loading: "Kép betöltése…",
    offline: "A kamera nem elérhető",
    none: "Válaszd ki, melyik kamera legyen a kártyán.",
    missing: "Ez a kamera már nincs meg",
    which: "Melyik kamera legyen ezen a kártyán?",
    empty: "Még nincs kamera. Add hozzá a rögzítőt: Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → EseeCloud Camera.",
    name: "Név a kártyán",
    up: "Előrébb",
    down: "Hátrébb",
    now: "most",
    live: "Élőkép",
    pick: "Nyelv",
    auto: "Mint a Home Assistanté",
    sec: "{n} mp-e",
    min: "{n} perce",
    hour: "{n} órája",
  },
  de: {
    language: "Deutsch",
    about: "Bilder der ausgewählten Kameras. Tippen für Live-Video.",
    loading: "Bild wird geladen…",
    offline: "Kamera nicht erreichbar",
    none: "Wähle, welche Kamera auf der Karte sein soll.",
    missing: "Diese Kamera gibt es nicht mehr",
    which: "Welche Kamera soll auf dieser Karte sein?",
    empty: "Noch keine Kameras. Füge deinen Rekorder hinzu: Einstellungen → Geräte & Dienste → Integration hinzufügen → EseeCloud Camera.",
    name: "Name auf der Karte",
    up: "Nach oben",
    down: "Nach unten",
    now: "jetzt",
    live: "Live-Video",
    pick: "Sprache",
    auto: "Wie Home Assistant",
    sec: "vor {n} s",
    min: "vor {n} min",
    hour: "vor {n} h",
  },
  fr: {
    language: "Français",
    about: "Images des caméras choisies. Touchez pour la vidéo en direct.",
    loading: "Chargement de l'image…",
    offline: "Caméra indisponible",
    none: "Choisissez la caméra à afficher sur cette carte.",
    missing: "Cette caméra n'existe plus",
    which: "Quelle caméra afficher sur cette carte ?",
    empty: "Pas encore de caméra. Ajoutez votre enregistreur : Paramètres → Appareils et services → Ajouter une intégration → EseeCloud Camera.",
    name: "Nom sur la carte",
    up: "Monter",
    down: "Descendre",
    now: "maintenant",
    live: "Vidéo en direct",
    pick: "Langue",
    auto: "Comme Home Assistant",
    sec: "il y a {n} s",
    min: "il y a {n} min",
    hour: "il y a {n} h",
  },
  es: {
    language: "Español",
    about: "Imágenes de las cámaras elegidas. Toca para ver el vídeo en directo.",
    loading: "Cargando imagen…",
    offline: "Cámara no disponible",
    none: "Elige qué cámara mostrar en esta tarjeta.",
    missing: "Esta cámara ya no existe",
    which: "¿Qué cámara debe aparecer en esta tarjeta?",
    empty: "Todavía no hay cámaras. Añade tu grabador: Ajustes → Dispositivos y servicios → Añadir integración → EseeCloud Camera.",
    name: "Nombre en la tarjeta",
    up: "Subir",
    down: "Bajar",
    now: "ahora",
    live: "Vídeo en directo",
    pick: "Idioma",
    auto: "Igual que Home Assistant",
    sec: "hace {n} s",
    min: "hace {n} min",
    hour: "hace {n} h",
  },
  it: {
    language: "Italiano",
    about: "Immagini delle telecamere scelte. Tocca per il video dal vivo.",
    loading: "Caricamento immagine…",
    offline: "Telecamera non disponibile",
    none: "Scegli quale telecamera mostrare in questa scheda.",
    missing: "Questa telecamera non esiste più",
    which: "Quale telecamera mostrare in questa scheda?",
    empty: "Ancora nessuna telecamera. Aggiungi il registratore: Impostazioni → Dispositivi e servizi → Aggiungi integrazione → EseeCloud Camera.",
    name: "Nome sulla scheda",
    up: "Sposta su",
    down: "Sposta giù",
    now: "ora",
    live: "Video dal vivo",
    pick: "Lingua",
    auto: "Come Home Assistant",
    sec: "{n} s fa",
    min: "{n} min fa",
    hour: "{n} h fa",
  },
  pt: {
    language: "Português",
    about: "Imagens das câmaras escolhidas. Toque para ver o vídeo em direto.",
    loading: "A carregar a imagem…",
    offline: "Câmara indisponível",
    none: "Escolha a câmara a mostrar neste cartão.",
    missing: "Esta câmara já não existe",
    which: "Que câmara deve aparecer neste cartão?",
    empty: "Ainda não há câmaras. Adicione o gravador: Definições → Dispositivos e serviços → Adicionar integração → EseeCloud Camera.",
    name: "Nome no cartão",
    up: "Mover para cima",
    down: "Mover para baixo",
    now: "agora",
    live: "Vídeo em direto",
    pick: "Idioma",
    auto: "Igual ao Home Assistant",
    sec: "há {n} s",
    min: "há {n} min",
    hour: "há {n} h",
  },
  nl: {
    language: "Nederlands",
    about: "Beelden van de gekozen camera’s. Tik voor livevideo.",
    loading: "Beeld laden…",
    offline: "Camera niet bereikbaar",
    none: "Kies welke camera op deze kaart komt.",
    missing: "Deze camera bestaat niet meer",
    which: "Welke camera moet op deze kaart staan?",
    empty: "Nog geen camera’s. Voeg je recorder toe: Instellingen → Apparaten & diensten → Integratie toevoegen → EseeCloud Camera.",
    name: "Naam op de kaart",
    up: "Omhoog",
    down: "Omlaag",
    now: "nu",
    live: "Livevideo",
    pick: "Taal",
    auto: "Zoals Home Assistant",
    sec: "{n} s geleden",
    min: "{n} min geleden",
    hour: "{n} u geleden",
  },
  pl: {
    language: "Polski",
    about: "Obrazy z wybranych kamer. Dotknij, aby zobaczyć obraz na żywo.",
    loading: "Wczytywanie obrazu…",
    offline: "Kamera niedostępna",
    none: "Wybierz kamerę, która ma być na tej karcie.",
    missing: "Ta kamera już nie istnieje",
    which: "Która kamera ma być na tej karcie?",
    empty: "Nie ma jeszcze kamer. Dodaj rejestrator: Ustawienia → Urządzenia oraz usługi → Dodaj integrację → EseeCloud Camera.",
    name: "Nazwa na karcie",
    up: "W górę",
    down: "W dół",
    now: "teraz",
    live: "Obraz na żywo",
    pick: "Język",
    auto: "Jak w Home Assistant",
    sec: "{n} s temu",
    min: "{n} min temu",
    hour: "{n} godz. temu",
  },
  cs: {
    language: "Čeština",
    about: "Snímky vybraných kamer. Klepnutím zobrazíte živé video.",
    loading: "Načítání snímku…",
    offline: "Kamera není dostupná",
    none: "Vyberte, která kamera má být na této kartě.",
    missing: "Tato kamera už neexistuje",
    which: "Která kamera má být na této kartě?",
    empty: "Zatím žádné kamery. Přidejte rekordér: Nastavení → Zařízení a služby → Přidat integraci → EseeCloud Camera.",
    name: "Název na kartě",
    up: "Nahoru",
    down: "Dolů",
    now: "teď",
    live: "Živé video",
    pick: "Jazyk",
    auto: "Jako v Home Assistantu",
    sec: "před {n} s",
    min: "před {n} min",
    hour: "před {n} h",
  },
  sk: {
    language: "Slovenčina",
    about: "Snímky vybraných kamier. Ťuknutím zobrazíte živé video.",
    loading: "Načítava sa snímka…",
    offline: "Kamera nie je dostupná",
    none: "Vyberte, ktorá kamera má byť na tejto karte.",
    missing: "Táto kamera už neexistuje",
    which: "Ktorá kamera má byť na tejto karte?",
    empty: "Zatiaľ žiadne kamery. Pridajte rekordér: Nastavenia → Zariadenia a služby → Pridať integráciu → EseeCloud Camera.",
    name: "Názov na karte",
    up: "Nahor",
    down: "Nadol",
    now: "teraz",
    live: "Živé video",
    pick: "Jazyk",
    auto: "Ako v Home Assistante",
    sec: "pred {n} s",
    min: "pred {n} min",
    hour: "pred {n} h",
  },
  ro: {
    language: "Română",
    about: "Imagini de la camerele alese. Atinge pentru video în direct.",
    loading: "Se încarcă imaginea…",
    offline: "Cameră indisponibilă",
    none: "Alege camera care apare pe acest card.",
    missing: "Această cameră nu mai există",
    which: "Ce cameră să apară pe acest card?",
    empty: "Încă nu există camere. Adaugă înregistratorul: Setări → Dispozitive și servicii → Adaugă integrare → EseeCloud Camera.",
    name: "Numele de pe card",
    up: "Mai sus",
    down: "Mai jos",
    now: "acum",
    live: "Video în direct",
    pick: "Limbă",
    auto: "Ca în Home Assistant",
    sec: "acum {n} s",
    min: "acum {n} min",
    hour: "acum {n} h",
  },
};
// The language chosen on the card, else that of Home Assistant.
const texts = (hass, chosen) => TEXTS[chosen] || TEXTS[(hass?.locale?.language || hass?.language || "en").slice(0, 2)] || TEXTS.en;
const ago = (text, n) => text.replace("{n}", n);
const ownCameras = (hass) =>
  Object.values(hass?.entities || {})
    .filter((e) => e.platform === PLATFORM && e.entity_id.startsWith("camera.") && !e.hidden)
    .map((e) => e.entity_id)
    .sort((a, b) => label(hass, a).localeCompare(label(hass, b), undefined, { numeric: true }));
const label = (hass, entity) => hass?.states?.[entity]?.attributes?.friendly_name || entity;
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};

const CARD_CSS = `
  :host { display: block; }
  .grid { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(min(100%, max(240px, (100% - (var(--cols) - 1) * 10px) / var(--cols))), 1fr)); }
  .cam { position: relative; display: block; width: 100%; aspect-ratio: 16 / 9; padding: 0; border: 0; overflow: hidden; cursor: pointer;
    font: inherit; text-align: left; color: #fff; background: #15181a; border-radius: var(--ha-card-border-radius, 12px); }
  .cam:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; }
  .cam img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block; }
  .cam.off img { filter: grayscale(1) brightness(.45); }
  .note { position: absolute; inset: 0 0 32px; display: grid; place-items: center; padding: 12px; text-align: center; font-size: .9rem; color: #d3d6d8; }
  .bar { position: absolute; inset: auto 0 0; display: flex; align-items: flex-end; justify-content: space-between; gap: 8px;
    padding: 24px 12px 9px; background: linear-gradient(transparent, rgba(0, 0, 0, .72)); }
  .name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .age { flex: none; font-size: .78rem; padding: 2px 8px; border-radius: 9px; background: rgba(0, 0, 0, .55); }
  .age:empty { display: none; }
  .age.old { background: #a33327; }
  ha-card.msg { padding: 20px; color: var(--secondary-text-color); }
`;

class EseeCloudCameraCard extends HTMLElement {
  static getConfigElement() { return document.createElement(`${TYPE}-editor`); }
  static getStubConfig(hass) { return { cameras: ownCameras(hass).slice(0, 1).map((entity) => ({ entity })) }; }

  constructor() { super(); this.attachShadow({ mode: "open" }); this._tiles = []; }

  setConfig(config) {
    if (config.cameras !== undefined && !Array.isArray(config.cameras)) throw new Error("cameras: list expected");
    this._cameras = (config.cameras || []).map((c) => (typeof c === "string" ? { entity: c } : c)).filter((c) => c?.entity);
    this._language = config.language;
    this._release();
    if (this._hass) this._build();
  }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first && this._cameras) this._build(); else this._update();
  }
  getCardSize() { return Math.max(1, 4 * (this._cameras?.length || 0)); }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  connectedCallback() {
    this._timer = setInterval(() => this._update(), 1000);
    if (this._hass && this._cameras && !this._tiles.length) this._build();
  }
  disconnectedCallback() { clearInterval(this._timer); this._release(); }
  _release() { for (const t of this._tiles) if (t.url) URL.revokeObjectURL(t.url); this._tiles = []; }

  _build() {
    this._release();
    const t = texts(this._hass, this._language);
    const style = el("style", { textContent: CARD_CSS });
    if (!this._cameras.length) {
      this.shadowRoot.replaceChildren(style, el("ha-card", { className: "msg", textContent: ownCameras(this._hass).length ? t.none : t.empty }));
      return;
    }
    const count = this._cameras.length;
    const grid = el("div", { className: "grid" });
    grid.style.setProperty("--cols", count === 4 ? 2 : Math.min(count, 3)); // four cameras: 2 x 2
    this._tiles = this._cameras.map((camera) => {
      const tile = { camera, busy: false, shown: null, next: 0 };
      tile.note = el("div", { className: "note", textContent: t.loading });
      tile.name = el("span", { className: "name" });
      tile.age = el("span", { className: "age" });
      tile.root = el("button", { className: "cam", type: "button" }, tile.note, el("div", { className: "bar" }, tile.name, tile.age));
      tile.root.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-more-info",
        { bubbles: true, composed: true, detail: { entityId: camera.entity } })));
      grid.append(tile.root);
      const last = LAST.get(camera.entity);
      if (last) this._show(tile, el("img", { alt: "", src: URL.createObjectURL(last) }));
      return tile;
    });
    this.shadowRoot.replaceChildren(style, grid);
    this._update();
  }

  _update() {
    if (!this._hass || !this._tiles.length) return;
    const t = texts(this._hass, this._language);
    const visible = document.visibilityState === "visible" && this.isConnected && this.getClientRects().length > 0;
    for (const tile of this._tiles) {
      const state = this._hass.states[tile.camera.entity];
      const name = tile.camera.name || label(this._hass, tile.camera.entity);
      if (tile.name.textContent !== name) { tile.name.textContent = name; tile.root.setAttribute("aria-label", `${name}, ${t.live}`); }
      const online = state && state.state !== "unavailable";
      tile.root.classList.toggle("off", !online);
      tile.note.textContent = !state ? t.missing : !online ? t.offline : tile.img ? "" : t.loading;
      const final = state?.attributes?.image_time;
      const taken = [final, state?.attributes?.preview_time].filter(Boolean).sort().pop();
      const age = taken ? Math.max(0, Math.round((Date.now() - Date.parse(taken)) / 1000)) : null;
      tile.age.textContent = !online || age === null || !tile.img ? "" : age < 5 ? t.now : age < 60 ? ago(t.sec, age) : age < 3600 ? ago(t.min, Math.floor(age / 60)) : ago(t.hour, Math.floor(age / 3600));
      tile.age.classList.toggle("old", age > 600);
      if (visible && online && !tile.busy && Date.now() >= tile.next && (!tile.img || final !== tile.shown || age === null || age > RENEW_AFTER))
        this._renew(tile, !tile.img || age === null || age > QUICK_AFTER);
    }
  }

  async _renew(tile, quick) {
    tile.busy = true;
    if (quick && await this._load(tile, SMALL)) this._update();
    const good = await this._load(tile, "");
    if (good) tile.shown = this._hass.states[tile.camera.entity]?.attributes?.image_time;
    tile.next = Date.now() + (good ? 3000 : 10000);
    tile.busy = false;
    this._update();
  }

  async _load(tile, size) {
    try {
      const response = await this._hass.fetchWithAuth(`/api/camera_proxy/${tile.camera.entity}?t=${Date.now()}${size}`);
      if (!response.ok) return false;
      const blob = await response.blob();
      const img = el("img", { alt: "" });
      const ready = await new Promise((done) => { img.onload = () => done(true); img.onerror = () => done(false); img.src = URL.createObjectURL(blob); });
      if (!ready || !this._tiles.includes(tile)) { URL.revokeObjectURL(img.src); return false; }
      LAST.set(tile.camera.entity, blob);
      this._show(tile, img);
      return true;
    } catch { return false; }
  }

  _show(tile, img) {
    if (tile.img) tile.img.replaceWith(img); else tile.root.prepend(img);
    if (tile.url) URL.revokeObjectURL(tile.url);
    Object.assign(tile, { img, url: img.src });
  }
}

const EDITOR_CSS = `
  :host { display: block; }
  p { margin: 0 0 12px; font-weight: 500; }
  .row { border: 1px solid var(--divider-color); border-radius: 10px; margin-bottom: 8px; padding: 4px 12px; }
  .row.on { border-color: var(--primary-color); }
  label.pick { display: flex; align-items: center; gap: 12px; min-height: 44px; cursor: pointer; }
  input[type=checkbox] { width: 20px; height: 20px; margin: 0; accent-color: var(--primary-color); flex: none; }
  .more { display: flex; gap: 8px; align-items: center; padding: 2px 0 8px; }
  .more input { flex: 1; min-width: 0; box-sizing: border-box; height: 40px; padding: 0 12px; font: inherit; color: var(--primary-text-color);
    background: var(--secondary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; }
  .more button { flex: none; width: 40px; height: 40px; font-size: 1.1rem; color: var(--primary-text-color); background: var(--secondary-background-color);
    border: 1px solid var(--divider-color); border-radius: 8px; cursor: pointer; }
  .more button:disabled { opacity: .35; cursor: default; }
  .empty { color: var(--secondary-text-color); }
  .language { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 16px; }
  .language select { height: 40px; max-width: 65%; padding: 0 10px; font: inherit; color: var(--primary-text-color);
    background: var(--secondary-background-color); border: 1px solid var(--divider-color); border-radius: 8px; }
`;

class EseeCloudCameraCardEditor extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); }
  setConfig(config) {
    const same = JSON.stringify(config) === this._sent;
    this._config = config;
    this._chosen = (config.cameras || []).map((c) => (typeof c === "string" ? { entity: c } : { ...c }));
    if (!same && this._hass) this._render(); // our own change: keep the text field that has the cursor
  }
  set hass(hass) {
    const list = ownCameras(hass).join();
    this._hass = hass;
    if (this._config && list !== this._list) { this._list = list; this._render(); }
  }
  _send(render) {
    this._config = { ...this._config, cameras: this._chosen.map((c) => (c.name ? c : { entity: c.entity })) };
    this._sent = JSON.stringify(this._config);
    this.dispatchEvent(new CustomEvent("config-changed", { bubbles: true, composed: true, detail: { config: this._config } }));
    if (render) this._render();
  }
  _render() {
    const t = texts(this._hass, this._config.language);
    const chosen = this._chosen.map((c) => c.entity);
    const all = [...chosen, ...ownCameras(this._hass).filter((e) => !chosen.includes(e))];
    const rows = all.map((entity) => {
      const at = chosen.indexOf(entity);
      const box = el("input", { type: "checkbox", checked: at >= 0 });
      box.addEventListener("change", () => {
        if (box.checked) this._chosen.push({ entity }); else this._chosen.splice(at, 1);
        this._send(true);
      });
      const row = el("div", { className: at >= 0 ? "row on" : "row" }, el("label", { className: "pick" }, box, el("span", { textContent: label(this._hass, entity) })));
      if (at >= 0) {
        const name = el("input", { type: "text", placeholder: t.name, value: this._chosen[at].name || "" });
        name.setAttribute("aria-label", t.name);
        name.addEventListener("input", () => { this._chosen[at] = { entity, name: name.value.trim() }; this._send(false); });
        const move = (step, sign, text) => {
          const button = el("button", { type: "button", textContent: sign, title: text, disabled: at + step < 0 || at + step >= chosen.length });
          button.setAttribute("aria-label", text);
          button.addEventListener("click", () => { this._chosen.splice(at + step, 0, ...this._chosen.splice(at, 1)); this._send(true); });
          return button;
        };
        const more = el("div", { className: "more" }, name);
        if (chosen.length > 1) more.append(move(-1, "↑", t.up), move(1, "↓", t.down));
        row.append(more);
      }
      return row;
    });
    const language = el("select", {}, new Option(t.auto, ""), ...Object.entries(TEXTS).map(([code, text]) => new Option(text.language, code)));
    language.value = TEXTS[this._config.language] ? this._config.language : "";
    language.addEventListener("change", () => {
      const { language: _, ...rest } = this._config;
      this._config = language.value ? { ...rest, language: language.value } : rest;
      this._send(true);
    });
    this.shadowRoot.replaceChildren(el("style", { textContent: EDITOR_CSS }),
      ...(all.length ? [el("p", { textContent: t.which }), ...rows] : [el("div", { className: "empty", textContent: t.empty })]),
      el("label", { className: "language" }, el("span", { textContent: t.pick }), language));
  }
}

if (!customElements.get(TYPE)) {
  customElements.define(TYPE, EseeCloudCameraCard);
  customElements.define(`${TYPE}-editor`, EseeCloudCameraCardEditor);
  let language = navigator.language;
  try { language = JSON.parse(localStorage.getItem("selectedLanguage")) || language; } catch { /* the language of the browser */ }
  const t = texts({ language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: TYPE, name: TITLE, description: t.about, preview: true,
    // offered in "Add card" as soon as one of our cameras is picked
    getEntitySuggestion: (hass, entity) =>
      ownCameras(hass).includes(entity) ? { config: { type: `custom:${TYPE}`, cameras: [{ entity }] } } : null,
  });
}
