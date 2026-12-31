/*
 * EseeCloud Camera card. Installed together with the "eseecloud_nvr" integration.
 *
 *   type: custom:eseecloud-camera-card
 *   cameras:
 *     - entity: camera.camera_1
 *       name: Garden       # optional
 *   language: de           # optional, else the language of Home Assistant
 *   alerts: false          # optional, hides the row with the mute buttons
 *   live: true             # optional, live video at once, as on custom:eseecloud-live-card
 *
 * Shows a small picture at once, then the HD one over it, and renews it while the card is visible.
 * A tap opens the live video. A tap on that shows the buttons to turn the camera: a tap turns it a
 * little, holding a button turns it until it is let go. The middle one moves the buttons to another
 * corner. Positions can be saved; hold one to delete it.
 *
 *   type: custom:eseecloud-motion-card     # the pictures of the alerts
 *   cameras: [camera.camera_1]             # optional, else all
 */
const TYPE = "eseecloud-camera-card";
const LIVE_TYPE = "eseecloud-live-card";
const MOTION_TYPE = "eseecloud-motion-card";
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
// More texts, in the order of the names.
const MORE = "motions aboutMotions liveCard aboutLive today all person vehicle animal unknown nothing calm notKept more what whatNote noted prev next move large everyCamera allOfThem startLive every told calmAll".split(" ");
for (const [code, list] of Object.entries({
  en: ["motions", "The pictures of what moved, by day.", "live", "Live video at once, while the card is on the screen.", "Today", "All", "Person", "Vehicle", "Animal", "Not sure", "Nothing", "No alerts on this day.", "The pictures are not kept. You can change this in the settings of the integration, under the alerts.", "Show more", "What was it?", "It learns from this, only here and only for this camera. You do not have to answer.", "Thank you, noted.", "Previous", "Next", "Move the buttons", "Large", "Which cameras?", "If none is ticked: all of them.", "Live video at once", "All motions", "Alerted", "Nothing moved on this day."],
  hu: ["mozgások", "A mozgások képei, napok szerint.", "élő", "Egyből élőkép, amíg a kártya a képernyőn van.", "Ma", "Mind", "Ember", "Jármű", "Állat", "Nem tudom", "Semmi", "Ezen a napon nem volt értesítés.", "A képeket nem őrzi meg. Az integráció beállításainál, az értesítéseknél változtathatod meg.", "Továbbiak", "Mi volt ez?", "Tanul belőle, csak itt, és csak ennél a kameránál. Nem kötelező válaszolni.", "Köszönöm, megjegyeztem.", "Előző", "Következő", "A gombok áthelyezése", "Nagyban", "Melyik kamerák?", "Ha egyik sincs bejelölve: mind.", "Egyből élőkép", "Minden mozgás", "Értesített", "Ezen a napon nem volt mozgás."],
  de: ["Bewegungen", "Die Bilder der Bewegungen, nach Tagen.", "live", "Sofort Live-Video, solange die Karte zu sehen ist.", "Heute", "Alle", "Person", "Fahrzeug", "Tier", "Unsicher", "Nichts", "An diesem Tag gab es keine Meldungen.", "Die Bilder werden nicht aufbewahrt. Das kannst du in den Einstellungen der Integration bei den Meldungen ändern.", "Mehr anzeigen", "Was war das?", "Daraus wird gelernt, nur hier und nur für diese Kamera. Du musst nicht antworten.", "Danke, gemerkt.", "Zurück", "Weiter", "Tasten verschieben", "Groß", "Welche Kameras?", "Ist keine angekreuzt: alle.", "Sofort Live-Video", "Alle Bewegungen", "Gemeldet", "An diesem Tag hat sich nichts bewegt."],
  fr: ["mouvements", "Les images des mouvements, par jour.", "en direct", "La vidéo en direct tout de suite, tant que la carte est à l'écran.", "Aujourd'hui", "Tout", "Personne", "Véhicule", "Animal", "Incertain", "Rien", "Aucune alerte ce jour-là.", "Les images ne sont pas gardées. Vous pouvez le changer dans les réglages de l'intégration, avec les alertes.", "Afficher plus", "Qu'est-ce que c'était ?", "Il en tire une leçon, ici seulement et pour cette caméra seulement. La réponse est facultative.", "Merci, c'est noté.", "Précédent", "Suivant", "Déplacer les boutons", "En grand", "Quelles caméras ?", "Si aucune n'est cochée : toutes.", "Vidéo en direct tout de suite", "Tous les mouvements", "Signalés", "Rien n'a bougé ce jour-là."],
  es: ["movimientos", "Las imágenes de los movimientos, por días.", "en directo", "Vídeo en directo enseguida, mientras la tarjeta esté en pantalla.", "Hoy", "Todo", "Persona", "Vehículo", "Animal", "No lo sé", "Nada", "Ese día no hubo avisos.", "Las imágenes no se guardan. Puedes cambiarlo en los ajustes de la integración, en los avisos.", "Mostrar más", "¿Qué era?", "Aprende de ello, solo aquí y solo para esta cámara. No es obligatorio responder.", "Gracias, anotado.", "Anterior", "Siguiente", "Mover los botones", "En grande", "¿Qué cámaras?", "Si no marcas ninguna: todas.", "Vídeo en directo enseguida", "Todos los movimientos", "Avisados", "Ese día no se movió nada."],
  it: ["movimenti", "Le immagini dei movimenti, giorno per giorno.", "dal vivo", "Subito il video dal vivo, finché la scheda è sullo schermo.", "Oggi", "Tutto", "Persona", "Veicolo", "Animale", "Non so", "Niente", "Nessun avviso in questo giorno.", "Le immagini non vengono conservate. Puoi cambiarlo nelle impostazioni dell'integrazione, tra gli avvisi.", "Mostra altro", "Che cos'era?", "Impara da questo, solo qui e solo per questa telecamera. Non è obbligatorio rispondere.", "Grazie, annotato.", "Precedente", "Successivo", "Sposta i pulsanti", "In grande", "Quali telecamere?", "Se nessuna è selezionata: tutte.", "Subito il video dal vivo", "Tutti i movimenti", "Avvisati", "Quel giorno non si è mosso nulla."],
  pt: ["movimentos", "As imagens dos movimentos, por dia.", "em direto", "Vídeo em direto de imediato, enquanto o cartão estiver no ecrã.", "Hoje", "Tudo", "Pessoa", "Veículo", "Animal", "Não sei", "Nada", "Nesse dia não houve alertas.", "As imagens não são guardadas. Podes mudar isso nas definições da integração, nos alertas.", "Mostrar mais", "O que era?", "Aprende com isto, só aqui e só para esta câmara. Não é obrigatório responder.", "Obrigado, anotado.", "Anterior", "Seguinte", "Mover os botões", "Em grande", "Que câmaras?", "Se nenhuma estiver marcada: todas.", "Vídeo em direto de imediato", "Todos os movimentos", "Alertados", "Nesse dia nada se mexeu."],
  nl: ["bewegingen", "De foto's van de bewegingen, per dag.", "live", "Meteen live video, zolang de kaart in beeld is.", "Vandaag", "Alles", "Persoon", "Voertuig", "Dier", "Onzeker", "Niets", "Op deze dag waren er geen meldingen.", "De foto's worden niet bewaard. Dat kun je wijzigen in de instellingen van de integratie, bij de meldingen.", "Meer tonen", "Wat was het?", "Het leert ervan, alleen hier en alleen voor deze camera. Antwoorden hoeft niet.", "Bedankt, onthouden.", "Vorige", "Volgende", "Knoppen verplaatsen", "Groot", "Welke camera's?", "Als er geen is aangevinkt: allemaal.", "Meteen live video", "Alle bewegingen", "Gemeld", "Op deze dag bewoog er niets."],
  pl: ["ruch", "Zdjęcia ruchów, według dni.", "na żywo", "Od razu obraz na żywo, dopóki karta jest na ekranie.", "Dzisiaj", "Wszystko", "Osoba", "Pojazd", "Zwierzę", "Nie wiem", "Nic", "Tego dnia nie było powiadomień.", "Zdjęcia nie są przechowywane. Możesz to zmienić w ustawieniach integracji, przy powiadomieniach.", "Pokaż więcej", "Co to było?", "Uczy się na tym, tylko tutaj i tylko dla tej kamery. Odpowiedź nie jest konieczna.", "Dziękuję, zapamiętane.", "Poprzednie", "Następne", "Przesuń przyciski", "Duży obraz", "Które kamery?", "Jeśli żadna nie jest zaznaczona: wszystkie.", "Od razu obraz na żywo", "Wszystkie ruchy", "Zgłoszone", "Tego dnia nic się nie poruszyło."],
  cs: ["pohyby", "Obrázky pohybů podle dnů.", "živě", "Hned živý obraz, dokud je karta na obrazovce.", "Dnes", "Vše", "Osoba", "Vozidlo", "Zvíře", "Nevím", "Nic", "V tento den nebyla žádná upozornění.", "Obrázky se neuchovávají. Můžete to změnit v nastavení integrace u upozornění.", "Zobrazit další", "Co to bylo?", "Učí se z toho, jen tady a jen pro tuto kameru. Odpovídat nemusíte.", "Děkuji, zapamatováno.", "Předchozí", "Další", "Přesunout tlačítka", "Velký obraz", "Které kamery?", "Když není zaškrtnutá žádná: všechny.", "Hned živý obraz", "Všechny pohyby", "Oznámené", "V tento den se nic nepohnulo."],
  sk: ["pohyby", "Obrázky pohybov podľa dní.", "naživo", "Hneď živý obraz, kým je karta na obrazovke.", "Dnes", "Všetko", "Osoba", "Vozidlo", "Zviera", "Neviem", "Nič", "V tento deň neboli žiadne upozornenia.", "Obrázky sa neuchovávajú. Môžete to zmeniť v nastaveniach integrácie pri upozorneniach.", "Zobraziť ďalšie", "Čo to bolo?", "Učí sa z toho, len tu a len pre túto kameru. Odpovedať nemusíte.", "Ďakujem, zapamätané.", "Predchádzajúce", "Ďalšie", "Presunúť tlačidlá", "Veľký obraz", "Ktoré kamery?", "Ak nie je začiarknutá žiadna: všetky.", "Hneď živý obraz", "Všetky pohyby", "Oznámené", "V tento deň sa nič nepohlo."],
  ro: ["mișcări", "Imaginile mișcărilor, pe zile.", "în direct", "Imagine în direct imediat, cât timp cardul este pe ecran.", "Azi", "Toate", "Persoană", "Vehicul", "Animal", "Nu știu", "Nimic", "În această zi nu au fost alerte.", "Imaginile nu se păstrează. Poți schimba asta în setările integrării, la alerte.", "Arată mai multe", "Ce a fost?", "Învață din asta, doar aici și doar pentru această cameră. Nu ești obligat să răspunzi.", "Mulțumesc, am notat.", "Înapoi", "Înainte", "Mută butoanele", "Mare", "Ce camere?", "Dacă nu este bifată niciuna: toate.", "Imagine în direct imediat", "Toate mișcările", "Anunțate", "În această zi nu s-a mișcat nimic."],
})) list.forEach((text, n) => { TEXTS[code][MORE[n]] = text; });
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
  div.cam { cursor: default; container-type: inline-size; --ha-card-background: transparent; --ha-card-border-radius: 0px; --ha-card-border-width: 0px; --ha-card-box-shadow: none; }
  .video { position: absolute; inset: 0; }
  .large { position: absolute; right: 8px; top: 8px; width: 40px; height: 40px; display: grid; place-items: center; padding: 0; border: 0; border-radius: 12px; color: #fff; background: rgba(12, 14, 12, .5); cursor: pointer; }
  .large svg { width: 22px; height: 22px; fill: currentColor; }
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

const ARROWS = { left: "M15 5 8 12l7 7z", right: "M9 5l7 7-7 7z", up: "M5 15l7-7 7 7z", down: "M5 9l7 7 7-7z" };
const CROSS = "M19 6.4 17.6 5 12 10.6 6.4 5 5 6.4l5.6 5.6L5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6z";
const MOVE = "M12 2 8.5 5.5h2.5V11H5.500V8.500L2 12l3.500 3.500V13H11v5.500H8.500L12 22l3.500-3.500H13V13h5.500v2.500L22 12l-3.500-3.500V11H13V5.500h2.500z";
const LARGE = "M5 5h6v2H8.400l4 4-1.400 1.400-4-4V11H5zM19 19h-6v-2h2.600l-4-4 1.400-1.400 4 4V13h2z";
const icon = (path) => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.append(document.createElementNS("http://www.w3.org/2000/svg", "path"));
  svg.firstChild.setAttribute("d", path);
  return svg;
};
const HOLD = 5; // seconds; the integration never turns for longer
const LONG = 600; // milliseconds
const NARROW = 280; // pixels
const CORNERS = ["br", "bl", "tl", "tr"];
const CORNER = "eseecloud-camera-corner"; // where the buttons are, remembered on this device
const corner = () => { try { const c = localStorage.getItem(CORNER); return CORNERS.includes(c) ? c : "br"; } catch { return "br"; } };
const canTurn = (hass, camera) => Array.isArray(hass.states[camera.entity]?.attributes?.positions) && camera.turn !== false;

const PAD_CSS = `
  .tap { position: absolute; inset: 0; width: 100%; height: 100%; padding: 0; border: 0; background: none; cursor: pointer; touch-action: manipulation; -webkit-tap-highlight-color: transparent; }
  .tap:focus-visible { outline: 3px solid var(--primary-color); outline-offset: -4px; }
  .hint { position: absolute; width: 36px; height: 36px; display: grid; place-items: center; border-radius: 12px; color: #fff; background: rgba(12, 14, 12, .5); pointer-events: none; }
  .hint svg, .pad svg { width: 24px; height: 24px; fill: currentColor; display: block; pointer-events: none; }
  .hint svg { width: 20px; height: 20px; }
  .pad { position: absolute; display: grid; grid-template: repeat(3, 48px) / repeat(3, 48px); border-radius: 18px; background: rgba(12, 14, 12, .58); color: #fff; touch-action: none; }
  .pad[hidden], .hint[hidden] { display: none; }
  @container (max-width: 279px) { .hint { display: none; } }
  .br { right: 12px; bottom: 12px; } .bl { left: 12px; bottom: 12px; } .tl { left: 12px; top: 12px; } .tr { right: 12px; top: 12px; }
  .cam .br, .cam .bl { bottom: 40px; } .cam .tr { top: 54px; } .cam .hint.tr { top: 10px; right: 56px; }
  .pad button { display: grid; place-items: center; padding: 0; border: 0; color: inherit; background: none; border-radius: 14px; cursor: pointer; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; -webkit-tap-highlight-color: transparent; }
  .pad button.on { background: var(--primary-color); color: var(--text-primary-color, #111); }
  .pad .up { grid-area: 1 / 2; } .pad .left { grid-area: 2 / 1; } .pad .right { grid-area: 2 / 3; } .pad .down { grid-area: 3 / 2; }
  .pad .grip { grid-area: 2 / 2; cursor: grab; opacity: .75; } .pad.moved .grip { cursor: grabbing; opacity: 1; }
  .pad.moved { box-shadow: 0 6px 22px rgba(0, 0, 0, .6); }
  @media (max-width: 500px) { .pad { grid-template: repeat(3, 44px) / repeat(3, 44px); } .br, .tr { right: 8px; } .bl, .tl { left: 8px; } }
`;

// The buttons to turn a camera, over its live video. A tap on the video shows and hides them.
const makePad = (t, send, { onPress = () => {}, small = null } = {}) => {
  const tap = el("button", { className: "tap", type: "button" });
  tap.setAttribute("aria-label", `${t.left}, ${t.right}`);
  const hint = el("div", { className: "hint" }, icon(MOVE));
  const pad = el("div", { className: "pad", hidden: true });
  const words = { left: t.left, right: t.right, up: t.tiltUp, down: t.tiltDown };
  const buttons = {};
  let held = null;
  const press = (direction) => {
    if (held === direction) return;
    if (held) buttons[held].classList.remove("on");
    held = direction;
    buttons[direction].classList.add("on");
    onPress();
    send("turn", { direction, seconds: HOLD });
  };
  const release = () => {
    if (!held) return;
    buttons[held].classList.remove("on");
    held = null;
    send("turn", { direction: "stop" });
  };
  const show = (on) => { if (!on) release(); pad.hidden = !on; hint.hidden = on; tap.setAttribute("aria-expanded", on); };
  const place = (where) => { for (const node of [pad, hint]) { node.classList.remove(...CORNERS); node.classList.add(where); } };
  const settle = (where) => { place(where); try { localStorage.setItem(CORNER, where); } catch { /* only for now, then */ } };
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
  // The middle: drag it to another corner, or tap it for the next one.
  const grip = el("button", { className: "grip", type: "button" }, icon(MOVE));
  grip.setAttribute("aria-label", t.move);
  let from = null;
  const next = () => settle(CORNERS[(CORNERS.indexOf(corner()) + 1) % CORNERS.length]);
  grip.addEventListener("pointerdown", (e) => {
    if (e.button) return;
    e.preventDefault();
    grip.setPointerCapture(e.pointerId);
    from = { x: e.clientX, y: e.clientY, pad: pad.getBoundingClientRect(), view: pad.parentNode.getBoundingClientRect(), far: false };
  });
  grip.addEventListener("pointermove", (e) => {
    if (!from) return;
    const x = e.clientX - from.x, y = e.clientY - from.y;
    if (!from.far && Math.hypot(x, y) < 8) return;
    from.far = true;
    pad.classList.add("moved");
    const within = (value, least, most) => Math.max(least, Math.min(most, value));
    pad.style.transform = `translate(${within(x, from.view.left - from.pad.left, from.view.right - from.pad.right)}px, ${within(y, from.view.top - from.pad.top, from.view.bottom - from.pad.bottom)}px)`;
  });
  const drop = (e) => {
    if (!from) return;
    const { far, view } = from;
    from = null;
    const at = pad.getBoundingClientRect();
    pad.style.transform = "";
    pad.classList.remove("moved");
    if (!far) { if (e.type === "pointerup") next(); return; }
    settle((at.top + at.bottom < view.top + view.bottom ? "t" : "b") + (at.left + at.right < view.left + view.right ? "l" : "r"));
  };
  for (const over of ["pointerup", "pointercancel", "lostpointercapture"]) grip.addEventListener(over, drop);
  grip.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && !e.repeat) { e.preventDefault(); next(); } });
  pad.append(grip);
  place(corner());
  show(false);
  // on a very small picture there is no room for them: then the large one opens
  tap.addEventListener("click", () => { if (small && tap.clientWidth < NARROW) small(); else show(pad.hidden); });
  const away = () => { if (document.visibilityState !== "visible") release(); };
  document.addEventListener("visibilitychange", away);
  return { nodes: [tap, hint, pad], press, release, place, show, end: () => { release(); document.removeEventListener("visibilitychange", away); } };
};

// The live video player of Home Assistant, without anything around it.
const livePlayer = async (hass, entity) => {
  const helpers = await window.loadCardHelpers();
  const video = helpers.createCardElement({ type: "picture-entity", entity, camera_view: "live", show_name: false, show_state: false,
    tap_action: { action: "none" }, hold_action: { action: "none" }, double_tap_action: { action: "none" } });
  video.className = "video";
  video.hass = hass;
  return video;
};

class EseeCloudCameraCard extends HTMLElement {
  static getConfigElement() { return document.createElement(`${TYPE}-editor`); }
  static getStubConfig(hass) { return { cameras: ownCameras(hass).slice(0, 1).map((entity) => ({ entity })) }; }

  constructor() { super(); this.attachShadow({ mode: "open" }); this._tiles = []; }

  setConfig(config) {
    if (config.cameras !== undefined && !Array.isArray(config.cameras)) throw new Error("cameras: list expected");
    this._cameras = (config.cameras || []).map((c) => (typeof c === "string" ? { entity: c } : c)).filter((c) => c?.entity);
    this._language = config.language;
    this._withAlerts = config.alerts !== false;
    this._startsLive = this._alwaysLive || config.live === true;
    this._release();
    if (this._hass) this._build();
  }
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._live?.isConnected) this._live.hass = hass;
    for (const tile of this._tiles) if (tile.video) tile.video.hass = hass;
    if (first && this._cameras) this._build(); else this._update();
  }
  getCardSize() { return Math.max(1, 4 * (this._cameras?.length || 0)); }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }

  connectedCallback() {
    this._timer = setInterval(() => this._update(), 1000);
    this._seen = () => this._update();
    document.addEventListener("visibilitychange", this._seen);
    if (this._hass && this._cameras && !this._tiles.length) this._build();
  }
  disconnectedCallback() { clearInterval(this._timer); document.removeEventListener("visibilitychange", this._seen); this._release(); }
  _release() {
    this._eyes?.disconnect();
    for (const t of this._tiles) { this._stopLive(t); t.pad?.end(); if (t.url) URL.revokeObjectURL(t.url); }
    this._tiles = [];
  }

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
    // a live video only runs while it can be seen
    this._eyes = this._startsLive ? new IntersectionObserver((all) => { for (const one of all) { const tile = this._tiles.find((x) => x.root === one.target); if (tile) tile.near = one.isIntersecting; } this._update(); }) : null;
    this._tiles = this._cameras.map((camera) => {
      const tile = { camera, busy: false, shown: null, next: 0 };
      tile.note = el("div", { className: "note", textContent: t.loading });
      tile.name = el("span", { className: "name" });
      tile.age = el("span", { className: "age" });
      const bar = el("div", { className: "bar" }, tile.name, tile.age);
      const open = () => { if (this._hass.states[camera.entity]) { this._live = openLive(this._hass, camera, this._language, (blob) => this._take(tile, blob)); this._update(); } };
      if (this._startsLive) {
        const large = el("button", { className: "large", type: "button" }, icon(LARGE));
        large.setAttribute("aria-label", t.large);
        large.addEventListener("click", open);
        tile.root = el("div", { className: "cam" }, tile.note, bar);
        if (canTurn(this._hass, camera)) {
          tile.pad = makePad(t, (action, data) => this._hass.callService(PLATFORM, action, data, { entity_id: camera.entity }).catch(() => {}), { small: open });
          tile.root.append(...tile.pad.nodes);
        } else {
          const tap = el("button", { className: "tap", type: "button" });
          tap.setAttribute("aria-label", t.large);
          tap.addEventListener("click", open);
          tile.root.append(tap);
        }
        tile.root.append(large);
        this._eyes.observe(tile.root);
      } else {
        tile.root = el("button", { className: "cam", type: "button" }, tile.note, bar);
        tile.root.addEventListener("click", open);
      }
      grid.append(tile.root);
      const last = LAST.get(camera.entity);
      if (last) this._show(tile, el("img", { alt: "", src: URL.createObjectURL(last) }));
      return tile;
    });
    this._alerts = el("div");
    this._alertsShown = null;
    style.textContent += PAD_CSS;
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
      if (tile.name.textContent !== name) { tile.name.textContent = name; if (!this._startsLive) tile.root.setAttribute("aria-label", `${name}, ${t.live}`); }
      const online = state && state.state !== "unavailable";
      tile.root.classList.toggle("off", !online);
      tile.note.textContent = !state ? t.missing : !online ? t.offline : tile.img ? "" : t.loading;
      if (this._startsLive) {
        const wanted = visible && online && tile.near && !this._live?.isConnected;
        if (!wanted) { this._stopLive(tile); continue; }
        tile.age.textContent = "";
        if (!tile.live) this._startLive(tile);
        continue;
      }
      const final = state?.attributes?.image_time, small = state?.attributes?.preview_time;
      const newest = [final, small].filter(Boolean).sort().pop();
      const taken = tile.own && (!newest || tile.own > Date.parse(newest)) ? tile.own : newest && Date.parse(newest);
      const age = taken ? Math.max(0, Math.round((Date.now() - taken) / 1000)) : null;
      tile.age.textContent = !online || age === null || !tile.img ? "" : age < 5 ? t.now : age < 60 ? ago(t.sec, age) : age < 3600 ? ago(t.min, Math.floor(age / 60)) : ago(t.hour, Math.floor(age / 3600));
      tile.age.classList.toggle("old", age > 600);
      if (this._live?.isConnected) continue; // it is hidden behind the live video
      const news = newest && newest !== tile.shown && taken !== tile.own;
      if (visible && online && !tile.busy && Date.now() >= tile.next && (!tile.img || news || age === null || age > RENEW_AFTER))
        this._renew(tile, !tile.img || age === null || age > QUICK_AFTER, news && newest !== final && age <= QUICK_AFTER);
    }
  }

  async _startLive(tile) {
    const live = tile.live = {};
    this._load(tile, SMALL).then(() => this._update()); // until the video begins
    try {
      const video = await livePlayer(this._hass, tile.camera.entity);
      if (tile.live !== live) return;
      video.hass = this._hass;
      tile.video = video;
      tile.note.after(video);
    } catch { /* the still picture stays */ }
  }
  _stopLive(tile) {
    tile.live = null;
    tile.video?.remove();
    tile.video = null;
    tile.pad?.show(false);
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

  async _renew(tile, quick, only) {
    tile.busy = true;
    if (quick && await this._load(tile, SMALL)) this._update();
    const good = await this._load(tile, only ? SMALL : ""); // only the small one is new after a turn
    const { image_time: final, preview_time: small } = this._hass.states[tile.camera.entity]?.attributes || {};
    if (good) tile.shown = [final, small].filter(Boolean).sort().pop();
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

  // The camera was turned in the live window: its last picture is the newest there is.
  _take(tile, blob) {
    if (!blob || !this._tiles.includes(tile) || tile.root.tagName !== "BUTTON") return;
    const img = el("img", { alt: "" });
    img.onload = () => { if (this._tiles.includes(tile)) { LAST.set(tile.camera.entity, blob); tile.own = Date.now(); this._show(tile, img); this._update(); } };
    img.src = URL.createObjectURL(blob);
  }

  _show(tile, img) {
    if (tile.img) tile.img.replaceWith(img); else tile.root.prepend(img);
    if (tile.url) URL.revokeObjectURL(tile.url);
    Object.assign(tile, { img, url: img.src });
  }
}

class EseeCloudLiveCard extends EseeCloudCameraCard {
  _alwaysLive = true;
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
  .hd { flex: none; min-width: 44px; height: 32px; margin-left: auto; padding: 0 10px; border: 1px solid var(--divider-color, #555); border-radius: 10px; font: inherit; font-size: .85rem; font-weight: 700; color: var(--secondary-text-color); background: none; cursor: pointer; }
  .hd[hidden] { display: none; }
  .hd[aria-pressed=true] { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #111); }
  .hd:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; }
  .hd.wait { animation: wait 1s ease-in-out infinite alternate; } @keyframes wait { to { opacity: .35; } }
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
  @media (max-height: 500px) { header { height: 44px; } .places { padding: 8px 12px; } dialog { width: min(100vw, (100dvh - 104px) * 16 / 9); } }
`;
// The video element inside a player, once it has a picture.
const playing = (node) => {
  for (const inner of node?.shadowRoot?.querySelectorAll("*") || []) {
    if (inner.localName === "video" && inner.videoWidth) return inner;
    const deeper = playing(inner);
    if (deeper) return deeper;
  }
  return null;
};
// The live video in a window of its own, with the buttons to turn the camera.
class EseeCloudCameraLive extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); }

  set hass(hass) {
    this._hass = hass;
    if (this._video) this._video.hass = hass;
    if (this._places) this._showPlaces();
    this._showQuality();
  }

  open(hass, camera, language, last) {
    this._hass = hass;
    this._last = last; // called with the last picture if the camera was turned
    this._entity = camera.entity;
    const t = this._t = texts(hass, language);
    const close = el("button", { className: "close", type: "button" }, icon(CROSS));
    close.setAttribute("aria-label", t.close);
    close.addEventListener("click", () => this._dialog.close());
    this._view = el("div", { className: "view" });
    this._error = el("div", { className: "error" });
    this._error.setAttribute("role", "status");
    this._view.append(this._error);
    const before = LAST.get(camera.entity);
    if (before) this._view.style.backgroundImage = `url(${this._url = URL.createObjectURL(before)})`;
    this._hd = el("button", { className: "hd", type: "button", textContent: "HD" });
    this._hd.addEventListener("click", () => this._switch());
    this._dialog = el("dialog", {}, el("header", {}, el("h2", { textContent: camera.name || label(hass, camera.entity) }), this._hd, close), this._view);
    this._showQuality();
    this._dialog.setAttribute("aria-label", `${camera.name || label(hass, camera.entity)}, ${t.live}`);
    // `positions` is only there if the camera can be turned
    if (canTurn(hass, camera)) {
      this._makePad();
      this._places = el("div", { className: "places" });
      this._dialog.append(this._places);
      this._showPlaces();
    }
    this._dialog.addEventListener("click", (e) => { if (e.target === this._dialog) this._dialog.close(); });
    this._dialog.addEventListener("close", () => { if (this._turned) this._frame().then(this._last); this.remove(); });
    this._dialog.autofocus = true; // the window itself, not its first button
    this.shadowRoot.append(el("style", { textContent: LIVE_CSS + PAD_CSS }), this._dialog);
    // inside Home Assistant, because its video player asks its surroundings for the connection
    (document.querySelector("home-assistant")?.shadowRoot || document.body).append(this);
    this._dialog.showModal();
    this._play();
  }

  disconnectedCallback() {
    this._pad?.end();
    clearTimeout(this._errorTimer);
    if (this._url) URL.revokeObjectURL(this._url);
  }

  async _play() {
    try {
      const video = await livePlayer(this._hass, this._entity);
      if (!this.isConnected) return;
      this._video = video;
      this._video.hass = this._hass;
      this._view.prepend(this._video);
    } catch { // without the player of Home Assistant: its own window for this camera
      this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: this._entity } }));
      this._dialog.close();
    }
  }

  _showQuality() {
    const quality = this._hass.states[this._entity]?.attributes?.live_quality;
    this._hd.hidden = !quality;
    if (!this._switching) this._hd.setAttribute("aria-pressed", quality === "hd");
  }
  // Sharp or usual: the old video goes on until the new one runs.
  async _switch() {
    if (this._switching || !this._video) return;
    const old = this._video, before = this._hd.getAttribute("aria-pressed") === "true";
    this._switching = true;
    this._hd.classList.add("wait");
    this._hd.setAttribute("aria-pressed", !before);
    let video = null;
    if (await this._do("live_quality", { quality: before ? "sd" : "hd" }) && !playing(old)?.srcObject) {
      try { // this kind of video cannot change while it runs
        video = await livePlayer(this._hass, this._entity);
        this._view.prepend(video); // under the old one
        const end = Date.now() + 30000;
        while (this.isConnected && Date.now() < end && !(playing(video)?.currentTime > 0)) await new Promise((done) => setTimeout(done, 200));
        if (!this.isConnected) return;
        if (!playing(video)) throw new Error("no video");
        this._video = video;
        old.remove();
      } catch {
        video?.remove();
        await this._do("live_quality", { quality: before ? "hd" : "sd" });
        this._say(this._t.refused);
      }
    }
    this._switching = false;
    this._hd.classList.remove("wait");
    this._showQuality();
  }

  // What the live video shows right now, or null.
  async _frame() {
    try {
      const video = playing(this._video);
      if (!video) return null;
      const canvas = el("canvas", { width: video.videoWidth, height: video.videoHeight }), pen = canvas.getContext("2d");
      pen.drawImage(video, 0, 0);
      const { data } = pen.getImageData(0, canvas.height >> 1, canvas.width, 1); // some browsers only give black
      if (!data.some((value, i) => i % 4 < 3 && value > 24)) return null;
      return await new Promise((done) => canvas.toBlob(done, "image/jpeg", .85));
    } catch { return null; }
  }

  async _do(action, data) {
    if (action === "turn" || action === "go_to_position") this._turned = true;
    try {
      await this._hass.callService(PLATFORM, action, data, { entity_id: this._entity }, false);
      return true;
    } catch (error) {
      this._say(this._t.refused, error?.message);
      return false;
    }
  }
  _say(text, more = "") {
    clearTimeout(this._errorTimer);
    this._error.textContent = text;
    this._error.title = more;
    this._errorTimer = setTimeout(() => { this._error.textContent = ""; }, 5000);
  }

  _makePad() {
    this._pad = makePad(this._t, (action, data) => this._do(action, data), { onPress: () => { this._here = null; this._showPlaces(); } });
    this._view.append(...this._pad.nodes, this._error);
    const arrow = (e) => (e.target?.tagName === "INPUT" ? null : { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down" }[e.key]);
    this.shadowRoot.addEventListener("keydown", (e) => { const d = arrow(e); if (d) { e.preventDefault(); this._pad.show(true); if (!e.repeat) this._pad.press(d); } });
    this.shadowRoot.addEventListener("keyup", (e) => { if (arrow(e)) this._pad.release(); });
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
const openLive = (hass, camera, language, last) => {
  const live = document.createElement(`${TYPE}-live`);
  live.open(hass, camera, language, last);
  return live;
};

const MOTION_CSS = `
  :host { display: block; }
  ha-card { padding: 14px; }
  .head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 0 2px 10px; }
  h2 { margin: 0; font-size: 1.2rem; font-weight: 600; } h2::first-letter { text-transform: uppercase; }
  .count, .say { color: var(--secondary-text-color); font-size: .9rem; }
  .say { padding: 14px 4px 6px; }
  .chips { display: flex; gap: 8px; overflow-x: auto; scrollbar-width: none; margin: 0 -14px 10px; padding: 2px 14px; }
  .chips::-webkit-scrollbar { display: none; }
  button { font: inherit; color: inherit; border: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  button:focus-visible { outline: 3px solid var(--primary-color); outline-offset: 2px; }
  .chips button { flex: none; min-height: 38px; padding: 0 14px; border-radius: 19px; font-size: .9rem; background: var(--secondary-background-color); }
  .chips button::first-letter { text-transform: uppercase; }
  .chips.kinds button { min-height: 34px; padding: 0 12px; font-size: .84rem; }
  .chips button[aria-pressed=true] { background: var(--primary-color); color: var(--text-primary-color, #111); font-weight: 600; }
  .chips small { opacity: .7; font-size: .8em; margin-left: 5px; }
  .shots { display: grid; gap: 12px 10px; grid-template-columns: repeat(auto-fill, minmax(min(150px, 45%), 1fr)); }
  .shot { display: block; min-width: 0; padding: 0; text-align: left; background: none; border-radius: 10px; }
  .shot > span { display: block; aspect-ratio: 16 / 9; border-radius: 10px; overflow: hidden; background: #15181a; }
  .shot img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .shot > div { display: flex; align-items: center; gap: 6px; margin-top: 5px; font-size: .84rem; }
  .shot i { flex: 1; min-width: 0; font-style: normal; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--secondary-text-color); }
  .tag { flex: none; max-width: 60%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: .75rem; padding: 2px 7px; border-radius: 7px; --tone: #8a938e; background: color-mix(in srgb, var(--tone) 24%, transparent); }
  .tag.person { --tone: #a3c13a; } .tag.vehicle { --tone: #4a97dc; } .tag.animal { --tone: #dc9a35; }
  .more { display: block; margin: 14px auto 2px; min-height: 40px; padding: 0 20px; border-radius: 20px; background: var(--secondary-background-color); }
`;
const WINDOW_CSS = `
  .view { touch-action: pan-y pinch-zoom; } .view img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
  h2 small { font-weight: 400; color: var(--secondary-text-color); margin-left: 8px; }
  section { padding: 14px 18px 16px; }
  section p { margin: 0 0 10px; font-weight: 600; } section .note { margin: 10px 0 0; font-weight: 400; font-size: .85rem; color: var(--secondary-text-color); }
  .answers { display: grid; gap: 8px; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); }
  .answers button, .steps button { min-height: 44px; padding: 0 14px; border-radius: 12px; background: var(--secondary-background-color); }
  .answers button[aria-pressed=true] { background: var(--primary-color); color: var(--text-primary-color, #111); font-weight: 600; }
  .steps { display: flex; justify-content: space-between; gap: 8px; margin-top: 14px; }
  button:disabled { opacity: .35; cursor: default; }
`;
const SIGNS = { person: "🧍", vehicle: "🚗", animal: "🐾", nothing: "✕" };
const shotUrl = (shot, small) => `/api/${PLATFORM}/album/${shot.entry}/${shot.id}${small ? "?small" : ""}`;
const fetchShot = async (hass, shot, small) => {
  const response = await hass.fetchWithAuth(shotUrl(shot, small));
  if (!response.ok) throw new Error(response.status);
  return URL.createObjectURL(await response.blob());
};
const locale = (hass, language) => (TEXTS[language] ? language : hass.locale?.language || hass.language || "en");
const shotTime = (hass, language, shot) => new Date(`${shot.at.slice(0, 19)}Z`).toLocaleTimeString(locale(hass, language), { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
const dayName = (hass, language, day, today) => {
  if (day === today) return texts(hass, language).today;
  const date = new Date(`${day}T12:00:00Z`), week = Date.parse(`${today}T12:00:00Z`) - date < 6.5 * 86400e3;
  return date.toLocaleDateString(locale(hass, language), { timeZone: "UTC", ...(week ? { weekday: "long" } : { month: "short", day: "numeric" }) });
};
const groupOf = (shot) => shot.what || (shot.kind === "nothing" ? "unknown" : shot.kind);

// The pictures of the alerts, day by day.
class EseeCloudMotionCard extends HTMLElement {
  static getConfigElement() { return document.createElement(`${MOTION_TYPE}-editor`); }
  static getStubConfig() { return {}; }
  constructor() { super(); this.attachShadow({ mode: "open" }); this._urls = new Map(); this._day = null; this._kind = null; this._told = false; this._most = 12; }

  setConfig(config) {
    if (config.cameras !== undefined && !Array.isArray(config.cameras)) throw new Error("cameras: list expected");
    this._cameras = (config.cameras || []).map((c) => (typeof c === "string" ? { entity: c } : c)).filter((c) => c?.entity);
    this._language = config.language;
    this._data = null;
    if (this._hass && this.isConnected) this._fetch();
  }
  set hass(hass) {
    this._hass = hass;
    // a new picture of a motion: perhaps there was an alert
    const news = Object.values(hass.entities || {}).filter((e) => e.platform === PLATFORM && e.translation_key === "last_motion").map((e) => hass.states[e.entity_id]?.state).join();
    if (news !== this._news) { const first = this._news === undefined; this._news = news; if (!first) this._soon(3000); }
    if (this._window?.isConnected) this._window.hass = hass;
  }
  getCardSize() { return 6; }
  getGridOptions() { return { columns: "full", min_columns: 6 }; }

  connectedCallback() {
    this._eyes = new IntersectionObserver((all) => { this._near = all.at(-1).isIntersecting; if (this._near && (this._old || !this._data)) this._fetch(); }, { rootMargin: "200px" });
    this._eyes.observe(this);
    this._lazy = new IntersectionObserver((all) => { for (const one of all) if (one.isIntersecting) { this._lazy.unobserve(one.target); this._fill(one.target); } }, { rootMargin: "300px" });
    this._seen = () => { if (document.visibilityState === "visible") this._soon(0); };
    document.addEventListener("visibilitychange", this._seen);
    if (this._data) this._draw();
  }
  disconnectedCallback() {
    this._eyes.disconnect();
    this._lazy.disconnect();
    clearTimeout(this._timer);
    document.removeEventListener("visibilitychange", this._seen);
    for (const url of this._urls.values()) URL.revokeObjectURL(url);
    this._urls.clear();
    this._old = true;
  }
  _soon(wait) {
    this._old = true;
    clearTimeout(this._timer);
    this._timer = setTimeout(() => { if (this._near && document.visibilityState === "visible") this._fetch(); }, wait);
  }

  async _fetch() {
    if (!this._hass) return;
    this._old = false;
    const asked = this._asked = {};
    try {
      const data = await this._hass.callWS({ type: `${PLATFORM}/album`, ...(this._day && { day: this._day }), ...(this._cameras.length && { cameras: this._cameras.map((c) => c.entity) }) });
      if (this._asked !== asked) return;
      if (this._day && !data.days.some(([day]) => day === this._day)) { this._day = null; this._fetch(); return; }
      if (JSON.stringify(data) === JSON.stringify(this._data)) return;
      this._data = data;
      this._draw();
    } catch { this._old = true; }
  }

  _name(shot) { return this._cameras.find((c) => c.entity === shot.camera)?.name || label(this._hass, shot.camera); }

  _draw() {
    const { today, day, days, keeps, everything } = this._data, all = this._data.pictures, t = texts(this._hass, this._language);
    const chip = (text, count, on, act) => {
      const button = el("button", { type: "button", textContent: text });
      if (count) button.append(el("small", { textContent: count }));
      button.setAttribute("aria-pressed", on);
      button.addEventListener("click", act);
      return button;
    };
    const mixed = all.some((shot) => !shot.told);
    const pictures = mixed && this._told ? all.filter((shot) => shot.told) : all;
    const groups = ["person", "vehicle", "animal", "unknown", "nothing"].filter((g) => pictures.some((shot) => groupOf(shot) === g));
    if (!groups.includes(this._kind)) this._kind = null;
    const shots = this._shots = pictures.filter((shot) => !this._kind || groupOf(shot) === this._kind);
    const parts = [el("div", { className: "head" }, el("h2", { textContent: t.motions }), el("span", { className: "count", textContent: pictures.length || "" }))];
    if (days.length > 1) parts.push(el("div", { className: "chips days" }, ...days.map(([d, count]) => chip(dayName(this._hass, this._language, d, today), count, d === day, () => { this._day = d === today ? null : d; this._most = 12; this._kind = null; this._fetch(); }))));
    if (mixed) parts.push(el("div", { className: "chips told" }, ...[false, true].map((told) => chip(told ? `🔔 ${t.told}` : t.every, told ? all.filter((shot) => shot.told).length || "0" : all.length, told === this._told, () => { this._told = told; this._most = 12; this._draw(); }))));
    if (groups.length > 1) parts.push(el("div", { className: "chips kinds" }, ...[null, ...groups].map((g) => chip(g ? t[g] : t.all, 0, g === this._kind, () => { this._kind = g; this._most = 12; this._draw(); }))));
    if (shots.length) parts.push(el("div", { className: "shots" }, ...shots.slice(0, this._most).map((shot, n) => this._shot(t, shot, n, mixed))));
    else parts.push(el("div", { className: "say", textContent: !keeps ? t.notKept : everything && !(mixed && this._told) ? t.calmAll : t.calm }));
    if (shots.length > this._most) { const more = el("button", { className: "more", type: "button", textContent: t.more }); more.addEventListener("click", () => { this._most += 24; this._draw(); }); parts.push(more); }
    const at = this.shadowRoot.querySelector(".days")?.scrollLeft || 0;
    this.shadowRoot.replaceChildren(el("style", { textContent: MOTION_CSS }), el("ha-card", {}, ...parts));
    const row = this.shadowRoot.querySelector(".days");
    if (row) row.scrollLeft = at;
    for (const picture of this.shadowRoot.querySelectorAll(".shot > span")) this._lazy?.observe(picture);
  }

  _shot(t, shot, n, mixed) {
    const group = groupOf(shot), time = shotTime(this._hass, this._language, shot), picture = el("span");
    picture.shot = shot;
    const button = el("button", { className: "shot", type: "button" }, picture,
      el("div", {}, el("b", { textContent: time }), el("i", { textContent: `${mixed && shot.told ? "🔔 " : ""}${this._name(shot)}` }), el("span", { className: `tag ${group}`, textContent: `${shot.what ? "✓ " : ""}${t[group]}` })));
    button.setAttribute("aria-label", `${time}, ${this._name(shot)}, ${t[group]}`);
    button.addEventListener("click", () => {
      this._window = document.createElement(`${MOTION_TYPE}-window`);
      this._window.open(this._hass, this._language, this._shots, n, (s) => this._name(s), this._data.today, () => this._draw());
    });
    return button;
  }
  async _fill(picture) {
    const { shot } = picture;
    try {
      if (!this._urls.has(shot.id)) this._urls.set(shot.id, await fetchShot(this._hass, shot, true));
      picture.replaceChildren(el("img", { alt: "", src: this._urls.get(shot.id) }));
    } catch { /* gone since then */ }
  }
}

// One picture in a window of its own, and the question what it was.
class EseeCloudMotionWindow extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); }
  set hass(hass) { this._hass = hass; }
  open(hass, language, shots, n, name, today, changed) {
    Object.assign(this, { _hass: hass, _language: language, _shots: shots, _name: name, _today: today, _changed: changed });
    const t = this._t = texts(hass, language);
    const close = el("button", { className: "close", type: "button" }, icon(CROSS));
    close.setAttribute("aria-label", t.close);
    close.addEventListener("click", () => this._dialog.close());
    this._title = el("h2");
    this._view = el("div", { className: "view" });
    this._answers = el("div", { className: "answers" });
    this._note = el("div", { className: "note" });
    this._note.setAttribute("role", "status");
    this._back = el("button", { type: "button", textContent: `‹ ${t.prev}` });
    this._on = el("button", { type: "button", textContent: `${t.next} ›` });
    this._back.addEventListener("click", () => this._show(this._n - 1));
    this._on.addEventListener("click", () => this._show(this._n + 1));
    this._dialog = el("dialog", {}, el("header", {}, this._title, close), this._view,
      el("section", {}, el("p", { textContent: t.what }), this._answers, this._note, el("div", { className: "steps" }, this._back, this._on)));
    this._dialog.addEventListener("click", (e) => { if (e.target === this._dialog) this._dialog.close(); });
    this._dialog.addEventListener("close", () => this.remove());
    this._dialog.addEventListener("keydown", (e) => { const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (step) { e.preventDefault(); this._show(this._n + step); } });
    let from = null; // a swipe
    this._view.addEventListener("touchstart", (e) => { from = e.touches.length === 1 ? e.touches[0] : null; }, { passive: true });
    this._view.addEventListener("touchend", (e) => { const to = e.changedTouches[0]; if (from && Math.abs(to.clientX - from.clientX) > 50 && Math.abs(to.clientX - from.clientX) > 2 * Math.abs(to.clientY - from.clientY)) this._show(this._n + (to.clientX < from.clientX ? 1 : -1)); from = null; });
    this._dialog.tabIndex = -1;
    this.shadowRoot.append(el("style", { textContent: LIVE_CSS + WINDOW_CSS }), this._dialog);
    (document.querySelector("home-assistant")?.shadowRoot || document.body).append(this);
    this._dialog.showModal();
    this._dialog.focus(); // the window itself, not its first button
    this._show(n);
  }
  disconnectedCallback() { if (this._url) URL.revokeObjectURL(this._url); this._url = null; }

  async _show(n) {
    const shot = this._shots[n];
    if (!shot) return;
    this._n = n;
    this._back.disabled = n === 0;
    this._on.disabled = n === this._shots.length - 1;
    const day = shot.at.slice(0, 10), when = `${day === this._today ? "" : `${dayName(this._hass, this._language, day, this._today)} `}${shotTime(this._hass, this._language, shot)}`;
    this._title.replaceChildren(this._name(shot), el("small", { textContent: when }));
    this._note.textContent = this._t.whatNote;
    this._ask(shot);
    this._view.replaceChildren();
    try {
      const url = await fetchShot(this._hass, shot, false);
      if (this._shots[this._n] !== shot || !this.isConnected) { URL.revokeObjectURL(url); return; }
      if (this._url) URL.revokeObjectURL(this._url);
      this._url = url;
      this._view.replaceChildren(el("img", { alt: "", src: url }));
    } catch { this._view.replaceChildren(el("div", { className: "error", textContent: this._t.offline })); }
  }
  _ask(shot) {
    this._answers.replaceChildren(...Object.entries(SIGNS).map(([what, sign]) => {
      const button = el("button", { type: "button", textContent: `${sign} ${this._t[what]}` });
      button.setAttribute("aria-pressed", shot.what === what);
      button.addEventListener("click", async () => {
        const said = shot.what === what ? null : what;
        for (const other of this._answers.children) other.disabled = true;
        try {
          await this._hass.callWS({ type: `${PLATFORM}/album/what`, entry: shot.entry, picture: shot.id, what: said });
          shot.what = said;
          if (this._shots[this._n] === shot) this._note.textContent = said ? this._t.noted : this._t.whatNote;
          this._changed();
        } catch (error) { this._note.textContent = error?.message || this._t.offline; }
        if (this._shots[this._n] === shot) this._ask(shot);
      });
      return button;
    }));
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
    if (this._plain && !this._chosen.length) delete this._config.cameras; // all of them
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
      if (at >= 0 && !this._plain) {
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
    if (this._config.type === `custom:${TYPE}`) {
      const box = el("input", { type: "checkbox", checked: this._config.live === true });
      box.addEventListener("change", () => {
        const { live: _, ...rest } = this._config;
        this._config = box.checked ? { ...rest, live: true } : rest;
        this._send(false);
      });
      buttons.push(el("label", { className: "pick" }, box, el("span", { textContent: t.startLive })));
    }
    if (!this._plain && alertsOf(this._hass, this._chosen).length) {
      const box = el("input", { type: "checkbox", checked: this._config.alerts !== false });
      box.addEventListener("change", () => {
        const { alerts: _, ...rest } = this._config;
        this._config = box.checked ? rest : { ...rest, alerts: false };
        this._send(false);
      });
      buttons.push(el("label", { className: "pick" }, box, el("span", { textContent: t.muteRow })));
    }
    this.shadowRoot.replaceChildren(el("style", { textContent: EDITOR_CSS }),
      ...(all.length ? [el("p", { textContent: this._plain ? `${t.everyCamera} ${t.allOfThem}` : t.which }), ...rows] : [el("div", { className: "empty", textContent: t.empty })]),
      ...buttons,
      el("label", { className: "language" }, el("span", { textContent: t.pick }), language));
  }
}

class EseeCloudMotionCardEditor extends EseeCloudCameraCardEditor {
  _plain = true;
}

if (!customElements.get(TYPE)) {
  const define = () => {
    for (const [name, type] of [[TYPE, EseeCloudCameraCard], [`${TYPE}-editor`, EseeCloudCameraCardEditor], [`${TYPE}-live`, EseeCloudCameraLive],
      [LIVE_TYPE, EseeCloudLiveCard], [MOTION_TYPE, EseeCloudMotionCard], [`${MOTION_TYPE}-editor`, EseeCloudMotionCardEditor], [`${MOTION_TYPE}-window`, EseeCloudMotionWindow]])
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
  window.customCards.push({ type: LIVE_TYPE, name: `${TITLE}, ${t.liveCard}`, description: t.aboutLive, preview: false,
    getEntitySuggestion: (hass, entity) => ownCameras(hass).includes(entity) ? { config: { type: `custom:${LIVE_TYPE}`, cameras: [{ entity }] } } : null });
  window.customCards.push({ type: MOTION_TYPE, name: `${TITLE}, ${t.motions}`, description: t.aboutMotions, preview: false });
}
