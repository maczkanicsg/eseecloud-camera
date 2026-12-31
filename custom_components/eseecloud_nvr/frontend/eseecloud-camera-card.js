/*
 * EseeCloud Camera card. Installed together with the "eseecloud_nvr" integration.
 *
 *   type: custom:eseecloud-camera-card
 *   cameras:
 *     - entity: camera.camera_1
 *       name: Garden       # optional
 *   language: de           # optional, else the language of Home Assistant
 *   alerts: false          # optional, hides the row with the mute buttons
 *
 * Shows a small picture at once, then the HD one over it, and renews it while the card is visible.
 * A tap opens the live video, with buttons to turn the camera: a tap turns it a little, holding a
 * button turns it until it is let go. Positions can be saved; hold one to delete it.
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
    close: "Close",
    left: "Turn left",
    right: "Turn right",
    tiltUp: "Turn up",
    tiltDown: "Turn down",
    save: "Save",
    place: "Name of this position",
    remove: "Delete",
    refused: "The camera did not take the command",
    active: "Alerts on",
    muted: "Muted until {t}",
    silent: "Silent, at home: {who}",
    mute1: "Mute 1 hour",
    mute3: "3 hours",
    unmute: "Unmute",
    muteRow: "Show the mute buttons",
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
    close: "Bezárás",
    left: "Balra",
    right: "Jobbra",
    tiltUp: "Felfelé",
    tiltDown: "Lefelé",
    save: "Mentés",
    place: "Az állás neve",
    remove: "Törlés",
    refused: "A kamera nem fogadta el a parancsot",
    active: "Jelez",
    muted: "Némítva {t}-ig",
    silent: "Nem jelez, otthon van: {who}",
    mute1: "Némítás 1 óra",
    mute3: "3 óra",
    unmute: "Feloldás",
    muteRow: "Némítás gombjai a kártyán",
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
    close: "Schließen",
    left: "Nach links drehen",
    right: "Nach rechts drehen",
    tiltUp: "Nach oben drehen",
    tiltDown: "Nach unten drehen",
    save: "Speichern",
    place: "Name dieser Position",
    remove: "Löschen",
    refused: "Die Kamera hat den Befehl nicht angenommen",
    active: "Meldet",
    muted: "Stumm bis {t}",
    silent: "Meldet nicht, zu Hause: {who}",
    mute1: "1 Stunde stumm",
    mute3: "3 Stunden",
    unmute: "Aufheben",
    muteRow: "Stumm-Tasten zeigen",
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
    close: "Fermer",
    left: "Tourner à gauche",
    right: "Tourner à droite",
    tiltUp: "Tourner vers le haut",
    tiltDown: "Tourner vers le bas",
    save: "Enregistrer",
    place: "Nom de cette position",
    remove: "Supprimer",
    refused: "La caméra n'a pas accepté la commande",
    active: "Alertes actives",
    muted: "En silence jusqu'à {t}",
    silent: "En silence, à la maison : {who}",
    mute1: "Silence 1 heure",
    mute3: "3 heures",
    unmute: "Réactiver",
    muteRow: "Afficher les boutons de silence",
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
    close: "Cerrar",
    left: "Girar a la izquierda",
    right: "Girar a la derecha",
    tiltUp: "Girar hacia arriba",
    tiltDown: "Girar hacia abajo",
    save: "Guardar",
    place: "Nombre de esta posición",
    remove: "Eliminar",
    refused: "La cámara no ha aceptado la orden",
    active: "Avisos activos",
    muted: "Silenciado hasta las {t}",
    silent: "No avisa, en casa: {who}",
    mute1: "Silenciar 1 hora",
    mute3: "3 horas",
    unmute: "Reactivar",
    muteRow: "Mostrar los botones de silencio",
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
    close: "Chiudi",
    left: "Ruota a sinistra",
    right: "Ruota a destra",
    tiltUp: "Ruota in alto",
    tiltDown: "Ruota in basso",
    save: "Salva",
    place: "Nome di questa posizione",
    remove: "Elimina",
    refused: "La telecamera non ha accettato il comando",
    active: "Avvisi attivi",
    muted: "Silenziato fino alle {t}",
    silent: "Non avvisa, in casa: {who}",
    mute1: "Silenzia 1 ora",
    mute3: "3 ore",
    unmute: "Riattiva",
    muteRow: "Mostra i pulsanti per silenziare",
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
    close: "Fechar",
    left: "Rodar para a esquerda",
    right: "Rodar para a direita",
    tiltUp: "Rodar para cima",
    tiltDown: "Rodar para baixo",
    save: "Guardar",
    place: "Nome desta posição",
    remove: "Eliminar",
    refused: "A câmara não aceitou o comando",
    active: "Alertas ativos",
    muted: "Silenciado até às {t}",
    silent: "Não alerta, em casa: {who}",
    mute1: "Silenciar 1 hora",
    mute3: "3 horas",
    unmute: "Reativar",
    muteRow: "Mostrar os botões de silêncio",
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
    close: "Sluiten",
    left: "Naar links draaien",
    right: "Naar rechts draaien",
    tiltUp: "Naar boven draaien",
    tiltDown: "Naar beneden draaien",
    save: "Opslaan",
    place: "Naam van deze stand",
    remove: "Verwijderen",
    refused: "De camera heeft de opdracht niet aangenomen",
    active: "Meldt",
    muted: "Gedempt tot {t}",
    silent: "Meldt niet, thuis: {who}",
    mute1: "1 uur dempen",
    mute3: "3 uur",
    unmute: "Opheffen",
    muteRow: "Dempknoppen tonen",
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
    close: "Zamknij",
    left: "Obróć w lewo",
    right: "Obróć w prawo",
    tiltUp: "Obróć w górę",
    tiltDown: "Obróć w dół",
    save: "Zapisz",
    place: "Nazwa tej pozycji",
    remove: "Usuń",
    refused: "Kamera nie przyjęła polecenia",
    active: "Powiadamia",
    muted: "Wyciszone do {t}",
    silent: "Nie powiadamia, w domu: {who}",
    mute1: "Wycisz 1 godz.",
    mute3: "3 godz.",
    unmute: "Wyłącz wyciszenie",
    muteRow: "Pokaż przyciski wyciszenia",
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
    close: "Zavřít",
    left: "Otočit doleva",
    right: "Otočit doprava",
    tiltUp: "Otočit nahoru",
    tiltDown: "Otočit dolů",
    save: "Uložit",
    place: "Název této pozice",
    remove: "Smazat",
    refused: "Kamera příkaz nepřijala",
    active: "Upozorňuje",
    muted: "Ztlumeno do {t}",
    silent: "Neupozorňuje, doma: {who}",
    mute1: "Ztlumit 1 h",
    mute3: "3 h",
    unmute: "Zrušit ztlumení",
    muteRow: "Zobrazit tlačítka ztlumení",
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
    close: "Zavrieť",
    left: "Otočiť doľava",
    right: "Otočiť doprava",
    tiltUp: "Otočiť nahor",
    tiltDown: "Otočiť nadol",
    save: "Uložiť",
    place: "Názov tejto pozície",
    remove: "Odstrániť",
    refused: "Kamera príkaz neprijala",
    active: "Upozorňuje",
    muted: "Stlmené do {t}",
    silent: "Neupozorňuje, doma: {who}",
    mute1: "Stlmiť 1 h",
    mute3: "3 h",
    unmute: "Zrušiť stlmenie",
    muteRow: "Zobraziť tlačidlá stlmenia",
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
    close: "Închide",
    left: "Rotește la stânga",
    right: "Rotește la dreapta",
    tiltUp: "Rotește în sus",
    tiltDown: "Rotește în jos",
    save: "Salvează",
    place: "Numele acestei poziții",
    remove: "Șterge",
    refused: "Camera nu a acceptat comanda",
    active: "Alerte active",
    muted: "Oprit până la {t}",
    silent: "Nu alertează, acasă: {who}",
    mute1: "Oprește 1 oră",
    mute3: "3 ore",
    unmute: "Reactivează",
    muteRow: "Arată butoanele de oprire",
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
// The state of the alerts of the recorders these cameras belong to, if alerts are switched on.
const alertsOf = (hass, cameras) => {
  const recorders = new Set(cameras.map((c) => hass?.devices?.[hass.entities?.[c.entity]?.device_id]?.via_device_id).filter(Boolean));
  return Object.values(hass?.entities || {})
    .filter((e) => e.platform === PLATFORM && e.translation_key === "alerts" && recorders.has(e.device_id)).map((e) => e.entity_id).sort();
};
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
  .alerts { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }
  .alerts > * { display: inline-flex; align-items: center; gap: 6px; box-sizing: border-box; min-height: 40px; padding: 6px 14px; border-radius: 20px; font: inherit; font-size: .92rem;
    color: var(--primary-text-color); background: var(--ha-card-background, var(--card-background-color)); border: 1px solid var(--divider-color); }
  .alerts > .is { border-color: transparent; background: none; padding-left: 4px; font-weight: 600; }
  .alerts > .is.muted { color: var(--warning-color, #ffa600); }
  .alerts button { cursor: pointer; }
  .alerts button:disabled { opacity: .5; cursor: default; }
  .alerts button:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; }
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
    this._withAlerts = config.alerts !== false;
    this._release();
    if (this._hass) this._build();
  }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._live?.isConnected) this._live.hass = hass;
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
      tile.root.addEventListener("click", () => {
        if (this._hass.states[camera.entity]) this._live = openLive(this._hass, camera, this._language);
      });
      grid.append(tile.root);
      const last = LAST.get(camera.entity);
      if (last) this._show(tile, el("img", { alt: "", src: URL.createObjectURL(last) }));
      return tile;
    });
    this._alerts = el("div");
    this._alertsShown = null;
    this.shadowRoot.replaceChildren(style, this._alerts, grid);
    this._update();
  }

  _update() {
    if (!this._hass || !this._tiles.length) return;
    const t = texts(this._hass, this._language);
    this._showAlerts(t);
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

  // Whether the phones are told, why not, and the buttons to mute. Only drawn again if it changed.
  _showAlerts(t) {
    const found = this._withAlerts ? alertsOf(this._hass, this._cameras).map((entity) => [entity, this._hass.states[entity]]).filter(([, s]) => s && ["active", "muted", "home"].includes(s.state)) : [];
    const now = JSON.stringify(found.map(([entity, s]) => [entity, s.state, s.attributes.until, s.attributes.at_home]));
    if (now === this._alertsShown) return;
    this._alertsShown = now;
    this._alerts.replaceChildren(...found.map(([entity, state]) => {
      const row = el("div", { className: "alerts" });
      const button = (text, action, data) => {
        const b = el("button", { type: "button", textContent: text });
        b.addEventListener("click", async () => {
          for (const other of row.querySelectorAll("button")) other.disabled = true;
          try { await this._hass.callService(PLATFORM, action, data, { entity_id: entity }); } catch { /* Home Assistant shows why */ }
          for (const other of row.querySelectorAll("button")) other.disabled = false;
        });
        return b;
      };
      const time = new Date(state.attributes.until).toLocaleTimeString(this._hass.locale?.language, { hour: "2-digit", minute: "2-digit", ...(this._hass.config?.time_zone && this._hass.locale?.time_zone === "server" ? { timeZone: this._hass.config.time_zone } : {}) });
      const text = { active: `🔔 ${t.active}`, muted: `🔕 ${t.muted.replace("{t}", time)}`, home: `🏠 ${t.silent.replace("{who}", (state.attributes.at_home || []).join(", "))}` }[state.state];
      const is = el("span", { className: `is ${state.state}`, textContent: text });
      is.setAttribute("role", "status");
      row.append(is);
      if (state.state === "active") row.append(button(t.mute1, "mute", { minutes: 60 }), button(t.mute3, "mute", { minutes: 180 }));
      if (state.state === "muted") row.append(button(t.unmute, "unmute", {}));
      return row;
    }));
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

const LIVE_CSS = `
  :host { color: var(--primary-text-color); }
  dialog { box-sizing: border-box; width: min(100vw, 1200px, (100dvh - 132px) * 16 / 9); min-width: min(100vw, 340px); max-width: 100vw; max-height: 100dvh; margin: auto;
    padding: 0; border: 0; overflow: hidden auto; color: inherit; background: var(--card-background-color, #1c1f1a); border-radius: var(--ha-card-border-radius, 12px); }
  dialog:focus-visible { outline: none; }
  dialog::backdrop { background: rgba(0, 0, 0, .72); }
  header { display: flex; align-items: center; justify-content: space-between; gap: 12px; height: 56px; padding: 0 8px 0 18px; }
  h2 { margin: 0; font-size: 1.1rem; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  button { font: inherit; color: inherit; border: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
  button:focus-visible, input:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; }
  .close { flex: none; width: 44px; height: 44px; display: grid; place-items: center; background: none; }
  svg { width: 24px; height: 24px; fill: currentColor; display: block; pointer-events: none; }
  .view { position: relative; aspect-ratio: 16 / 9; overflow: hidden; background: #0b0c0b center / cover no-repeat; --ha-card-background: transparent; --ha-card-border-radius: 0px; --ha-card-border-width: 0px; --ha-card-box-shadow: none; }
  .view > .video { position: absolute; inset: 0; }
  .pad { position: absolute; right: 12px; bottom: 12px; display: grid; grid-template: repeat(3, 48px) / repeat(3, 48px); border-radius: 18px; background: rgba(12, 14, 12, .58); color: #fff; touch-action: none; }
  .pad button { display: grid; place-items: center; background: none; border-radius: 14px; touch-action: none; }
  .pad button.on { background: var(--primary-color); color: var(--text-primary-color, #111); }
  .pad .up { grid-area: 1 / 2; } .pad .left { grid-area: 2 / 1; } .pad .right { grid-area: 2 / 3; } .pad .down { grid-area: 3 / 2; }
  .error { position: absolute; left: 12px; top: 12px; max-width: calc(100% - 24px); box-sizing: border-box; padding: 8px 12px; border-radius: 10px; font-size: .9rem; color: #fff; background: #a33327; }
  .error:empty { display: none; }
  .places { display: flex; flex-wrap: wrap; gap: 8px; padding: 12px; }
  .places button, .places input { height: 44px; box-sizing: border-box; padding: 0 16px; border-radius: 12px; font-size: .95rem; }
  .places button { background: var(--secondary-background-color); }
  .places button.on { background: var(--primary-color); color: var(--text-primary-color, #111); font-weight: 600; }
  .places button.gone { background: #a33327; color: #fff; }
  .places .save { margin-left: auto; background: none; border: 1px dashed var(--divider-color); color: var(--primary-color); }
  .places form { display: flex; gap: 8px; flex: 1 1 100%; }
  .places input { flex: 1; min-width: 0; font: inherit; font-size: 16px; color: inherit; background: var(--secondary-background-color); border: 1px solid var(--divider-color); }
  @media (max-width: 500px) { .pad { right: 8px; bottom: 8px; grid-template: repeat(3, 44px) / repeat(3, 44px); } }
  @media (max-height: 500px) { header { height: 44px; } .places { padding: 8px 12px; } dialog { width: min(100vw, (100dvh - 104px) * 16 / 9); } }
`;
const ARROWS = { left: "M15 5 8 12l7 7z", right: "M9 5l7 7-7 7z", up: "M5 15l7-7 7 7z", down: "M5 9l7 7 7-7z" };
const icon = (path) => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.append(document.createElementNS("http://www.w3.org/2000/svg", "path"));
  svg.firstChild.setAttribute("d", path);
  return svg;
};
const HOLD = 5; // seconds; the integration never turns for longer
const LONG = 600; // milliseconds

// The live video in a window of its own, with the buttons to turn the camera.
class EseeCloudCameraLive extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); }

  set hass(hass) {
    this._hass = hass;
    if (this._video) this._video.hass = hass;
    if (this._places) this._showPlaces();
  }

  open(hass, camera, language) {
    this._hass = hass;
    this._entity = camera.entity;
    const t = this._t = texts(hass, language);
    const close = el("button", { className: "close", type: "button" }, icon("M19 6.4 17.6 5 12 10.6 6.4 5 5 6.4l5.6 5.6L5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6z"));
    close.setAttribute("aria-label", t.close);
    close.addEventListener("click", () => this._dialog.close());
    this._view = el("div", { className: "view" });
    this._error = el("div", { className: "error" });
    this._error.setAttribute("role", "status");
    this._view.append(this._error);
    const last = LAST.get(camera.entity);
    if (last) this._view.style.backgroundImage = `url(${this._url = URL.createObjectURL(last)})`;
    this._dialog = el("dialog", {}, el("header", {}, el("h2", { textContent: camera.name || label(hass, camera.entity) }), close), this._view);
    this._dialog.setAttribute("aria-label", `${camera.name || label(hass, camera.entity)}, ${t.live}`);
    // `positions` is only there if the camera can be turned
    if (Array.isArray(hass.states[camera.entity]?.attributes?.positions) && camera.turn !== false) {
      this._view.append(this._makePad());
      this._places = el("div", { className: "places" });
      this._dialog.append(this._places);
      this._showPlaces();
    }
    this._dialog.addEventListener("click", (e) => { if (e.target === this._dialog) this._dialog.close(); });
    this._dialog.addEventListener("close", () => this.remove());
    this._dialog.autofocus = true; // the window itself, not its first button
    this.shadowRoot.append(el("style", { textContent: LIVE_CSS }), this._dialog);
    // inside Home Assistant, because its video player asks its surroundings for the connection
    (document.querySelector("home-assistant")?.shadowRoot || document.body).append(this);
    this._dialog.showModal();
    this._play();
  }

  disconnectedCallback() {
    this._release?.();
    clearTimeout(this._errorTimer);
    if (this._url) URL.revokeObjectURL(this._url);
  }

  async _play() {
    try {
      const helpers = await window.loadCardHelpers();
      if (!this.isConnected) return;
      this._video = helpers.createCardElement({ type: "picture-entity", entity: this._entity, camera_view: "live", show_name: false, show_state: false,
        tap_action: { action: "none" }, hold_action: { action: "none" }, double_tap_action: { action: "none" } });
      this._video.className = "video";
      this._video.hass = this._hass;
      this._view.prepend(this._video);
    } catch { // without the player of Home Assistant: its own window for this camera
      this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: this._entity } }));
      this._dialog.close();
    }
  }

  async _do(action, data) {
    try {
      await this._hass.callService(PLATFORM, action, data, { entity_id: this._entity }, false);
      return true;
    } catch (error) {
      clearTimeout(this._errorTimer);
      this._error.textContent = this._t.refused;
      this._error.title = error?.message || "";
      this._errorTimer = setTimeout(() => { this._error.textContent = ""; }, 5000);
      return false;
    }
  }

  _makePad() {
    const pad = el("div", { className: "pad" });
    const words = { left: this._t.left, right: this._t.right, up: this._t.tiltUp, down: this._t.tiltDown };
    const buttons = {};
    let held = null;
    const press = (direction) => {
      if (held === direction) return;
      if (held) buttons[held].classList.remove("on");
      held = direction;
      buttons[direction].classList.add("on");
      this._here = null;
      this._showPlaces();
      this._do("turn", { direction, seconds: HOLD });
    };
    const release = this._release = () => {
      if (!held) return;
      buttons[held].classList.remove("on");
      held = null;
      this._do("turn", { direction: "stop" });
    };
    for (const direction of Object.keys(ARROWS)) {
      const button = buttons[direction] = el("button", { className: direction, type: "button" }, icon(ARROWS[direction]));
      button.setAttribute("aria-label", words[direction]);
      button.addEventListener("pointerdown", (e) => { if (e.button) return; e.preventDefault(); button.setPointerCapture(e.pointerId); press(direction); });
      for (const over of ["pointerup", "pointercancel", "lostpointercapture"]) button.addEventListener(over, release);
      button.addEventListener("contextmenu", (e) => e.preventDefault());
      button.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && !e.repeat) { e.preventDefault(); press(direction); } });
      button.addEventListener("keyup", (e) => { if (e.key === "Enter" || e.key === " ") release(); });
      button.addEventListener("blur", release);
      pad.append(button);
    }
    const arrow = (e) => (e.target?.tagName === "INPUT" ? null : { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down" }[e.key]);
    this.shadowRoot.addEventListener("keydown", (e) => { const d = arrow(e); if (d) { e.preventDefault(); if (!e.repeat) press(d); } });
    this.shadowRoot.addEventListener("keyup", (e) => { if (arrow(e)) release(); });
    this._hidden = () => { if (document.visibilityState !== "visible") release(); };
    document.addEventListener("visibilitychange", this._hidden);
    this._dialog?.addEventListener("close", () => document.removeEventListener("visibilitychange", this._hidden));
    return pad;
  }

  _showPlaces() {
    if (!this._places) return;
    const names = this._hass.states[this._entity]?.attributes?.positions || [];
    const now = JSON.stringify([names, this._here, this._gone, this._naming]);
    if (now === this._shown) return; // the state changes often: keep the finger and the cursor where they are
    this._shown = now;
    const t = this._t;
    const chips = names.map((name) => {
      const gone = this._gone === name;
      const chip = el("button", { type: "button", className: gone ? "gone" : this._here === name ? "on" : "", textContent: gone ? `${t.remove}: ${name}` : name });
      let timer = null, long = false;
      const ask = () => { long = true; this._gone = name; this._showPlaces(); setTimeout(() => { if (this._gone === name) { this._gone = null; this._showPlaces(); } }, 5000); };
      chip.addEventListener("pointerdown", () => { if (!gone) timer = setTimeout(ask, LONG); });
      for (const over of ["pointerup", "pointerleave", "pointercancel"]) chip.addEventListener(over, () => clearTimeout(timer));
      chip.addEventListener("contextmenu", (e) => { e.preventDefault(); clearTimeout(timer); if (!gone) ask(); });
      chip.addEventListener("click", async () => {
        if (long) return;
        this._gone = null;
        if (gone) { await this._do("delete_position", { name }); if (this._here === name) this._here = null; } else { this._here = name; this._do("go_to_position", { name }).then((good) => { if (!good && this._here === name) { this._here = null; this._showPlaces(); } }); }
        this._showPlaces();
      });
      return chip;
    });
    if (this._naming) {
      const name = el("input", { type: "text", maxLength: 24, placeholder: t.place, required: true, autocomplete: "off" });
      name.setAttribute("aria-label", t.place);
      const form = el("form", {}, name, el("button", { type: "submit", className: "on", textContent: t.save }));
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const value = name.value.trim();
        if (!value) return;
        this._naming = false;
        this._showPlaces();
        if (await this._do("save_position", { name: value })) { this._here = value; this._showPlaces(); }
      });
      name.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); this._naming = false; this._showPlaces(); } });
      this._places.replaceChildren(...chips, form);
      name.focus();
    } else {
      const save = el("button", { type: "button", className: "save", textContent: `+ ${t.save}` });
      save.addEventListener("click", () => { this._naming = true; this._showPlaces(); });
      this._places.replaceChildren(...chips, save);
    }
  }
}
const openLive = (hass, camera, language) => {
  const live = document.createElement(`${TYPE}-live`);
  live.open(hass, camera, language);
  return live;
};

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
    const buttons = [];
    if (alertsOf(this._hass, this._chosen).length) {
      const box = el("input", { type: "checkbox", checked: this._config.alerts !== false });
      box.addEventListener("change", () => {
        const { alerts: _, ...rest } = this._config;
        this._config = box.checked ? rest : { ...rest, alerts: false };
        this._send(false);
      });
      buttons.push(el("label", { className: "pick" }, box, el("span", { textContent: t.muteRow })));
    }
    this.shadowRoot.replaceChildren(el("style", { textContent: EDITOR_CSS }),
      ...(all.length ? [el("p", { textContent: t.which }), ...rows] : [el("div", { className: "empty", textContent: t.empty })]),
      ...buttons,
      el("label", { className: "language" }, el("span", { textContent: t.pick }), language));
  }
}

if (!customElements.get(TYPE)) {
  const define = () => {
    for (const [name, type] of [[TYPE, EseeCloudCameraCard], [`${TYPE}-editor`, EseeCloudCameraCardEditor], [`${TYPE}-live`, EseeCloudCameraLive]])
      if (!customElements.get(name)) customElements.define(name, type);
  };
  define();
  // Home Assistant replaces the list of elements while it starts. If this file was faster, the new list does not know the card yet.
  customElements.whenDefined("home-assistant").then(define);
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
