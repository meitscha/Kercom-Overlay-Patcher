// Ersetzt in der Vorschau die Tauri-Schnittstelle: liefert Testdaten statt echter KerCom-Daten.
(() => {
  const callbacks = new Map();
  let nextId = 1;
  const listeners = [];

  const base = () => ({
    shown: true,
    arranging: false,
    writing: false,
    opacity: 85,
    textSize: "normal",
    places: {
      speakers: { x: 0.01, y: 0.45 },
      group: { x: 0.01, y: 0.96 },
      chat: { x: 0.99, y: 0.96 },
    },
    speakers: [
      { room: "r1", shortName: "ALPHA", people: [{ id: "p1", name: "Meitscha" }, { id: "p2", name: "Rook" }] },
      { room: "r2", shortName: "CMD", people: [{ id: "p3", name: "Hawk" }] },
    ],
    lifeSource: true,
    group: {
      radioName: "Alpha – Bodentrupp",
      people: [
        { name: "Meitscha", life: "alive", lifeSecs: null, hp: 100 },
        { name: "Rook", life: "alive", lifeSecs: null, hp: 45 },
        { name: "Hawk", life: "alive", lifeSecs: null, hp: 18 },
        { name: "Vex", life: "down", lifeSecs: 74, hp: null },
        { name: "Nyx", life: "dead", lifeSecs: null, hp: null },
        { name: "Kilo", life: "unknown", lifeSecs: null, hp: null },
      ],
    },
    chatBox: true,
    chat: [
      { id: "c1", name: "Hawk", text: "Sammeln am Hangar 03." },
      { id: "c2", name: "Rook", text: "Bin unterwegs, 2 Minuten." },
    ],
    situation: "Feindkontakt Nord, 3 Ziele",
    call: null,
  });

  const scenarios = {
    normal: () => base(),
    countdown: () => ({ ...base(), call: { countdown: { id: "cd1", remainingMs: 10000, by: "Hawk" }, question: null, answered: false, lead: null } }),
    readycheck: () => ({
      ...base(),
      call: {
        countdown: null,
        question: { id: "q1", remainingMs: 25000, totalMs: 30000, keys: ["STRG-L", "Maus 4"], by: "Hawk" },
        answered: false,
        lead: null,
      },
    }),
    bereit: () => ({ ...base(), call: { countdown: null, question: null, answered: true, lead: null } }),
    leitung: () => ({
      ...base(),
      call: { countdown: null, question: null, answered: true, lead: { ready: 4, asked: 6, running: false, missed: ["Vex", "Nyx"], more: 0 } },
    }),
    schreiben: () => ({ ...base(), writing: true }),
    anordnen: () => ({ ...base(), arranging: true }),
    leer: () => ({ ...base(), speakers: [], chat: [], situation: null, lifeSource: false }),
  };

  // Plätze der Kacheln gelten für alle Szenarien (wie in KerCom) – Szenario-Wechsel setzt sie nicht zurück.
  let places = base().places;
  const withPlaces = (st) => ({ ...st, places: structuredClone(places) });
  let current = "normal";
  let state = withPlaces(scenarios.normal());
  const view = () => ({ overlay: structuredClone(state) });
  const emit = () => {
    for (const id of listeners) callbacks.get(id)?.({ event: "view", id: 0, payload: view() });
  };

  window.__preview = {
    scenarios: Object.keys(scenarios),
    set(name) {
      current = name;
      state = withPlaces(scenarios[name]());
      emit();
    },
    patch(p) {
      Object.assign(state, p);
      emit();
    },
    setPlaces(p) {
      places = structuredClone(p);
      state.places = structuredClone(p);
      emit();
    },
    onPlaces: null,
    get state() {
      return state;
    },
    get current() {
      return current;
    },
  };

  window.__TAURI_EVENT_PLUGIN_INTERNALS__ = { unregisterListener() {} };
  window.__TAURI_INTERNALS__ = {
    transformCallback(fn) {
      const id = nextId++;
      callbacks.set(id, fn);
      return id;
    },
    async invoke(cmd, args = {}) {
      console.log("[Vorschau] invoke", cmd, args);
      switch (cmd) {
        case "get_view":
          return view();
        case "plugin:event|listen":
          if (args.event === "view") listeners.push(args.handler);
          return args.handler;
        case "set_overlay_place":
          places[args.part] = { x: args.x, y: args.y };
          state.places = structuredClone(places);
          emit();
          window.__preview.onPlaces?.(structuredClone(places));
          return null;
        case "arrange_overlay":
          state.arranging = args.on;
          emit();
          return null;
        case "overlay_chat_line":
          if (args.text) state.chat.push({ id: "c" + Date.now(), name: "Du", text: args.text });
          state.writing = false;
          emit();
          return null;
        default:
          return null;
      }
    },
  };
})();
