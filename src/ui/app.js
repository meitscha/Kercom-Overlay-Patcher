"use strict";
// KerCom Patcher – Oberfläche
const TOKEN = document.querySelector('meta[name="kp-token"]').content;
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  for (const k of kids) if (k != null) e.append(k);
  return e;
};

const S = {
  settings: [], defaults: {}, builtins: [], profiles: [],
  name: "Original", values: {}, saved: {}, status: null, desktop: false,
  ovReady: false, scenario: "normal",
};

async function api(name, body = {}) {
  const r = await fetch(`/api/${name}`, {
    method: "POST", headers: { "Content-Type": "application/json", "X-Token": TOKEN }, body: JSON.stringify(body),
  });
  const j = await r.json();
  if (!j.ok) throw new Error(j.error || "Unbekannter Fehler");
  return j.data;
}

// ---------------- Dialoge ----------------
function modal(title, body, buttons) {
  return new Promise((resolve) => {
    $("modal-title").textContent = title;
    const b = $("modal-body");
    b.replaceChildren(...(Array.isArray(body) ? body : [body]).map((x) => (typeof x === "string" ? el("p", { textContent: x }) : x)));
    const acts = $("modal-actions");
    acts.replaceChildren();
    for (const [label, value, cls] of buttons) {
      const btn = el("button", { className: `btn ${cls || ""}`, textContent: label });
      btn.onclick = () => { close(); resolve(value); };
      acts.append(btn);
    }
    const close = () => { $("modal").hidden = true; document.removeEventListener("keydown", onKey); };
    const onKey = (e) => {
      if (e.key === "Escape") { close(); resolve(null); }
      if (e.key === "Enter" && !(e.target instanceof HTMLButtonElement)) {
        const primary = acts.querySelector(".btn-primary");
        if (primary) { e.preventDefault(); primary.click(); }
      }
    };
    document.addEventListener("keydown", onKey);
    $("modal").hidden = false;
    (b.querySelector("input") || acts.querySelector(".btn-primary") || acts.lastChild)?.focus();
  });
}
const info = (title, ...lines) => modal(title, lines, [["OK", true, "btn-primary"]]);
const fail = (e) => info("Das hat nicht geklappt", String(e.message || e));
function busy(title, text) {
  $("modal-title").textContent = title;
  $("modal-body").replaceChildren(el("p", { className: "busy", textContent: text }));
  $("modal-actions").replaceChildren();
  $("modal").hidden = false;
}
const unbusy = () => { $("modal").hidden = true; };

async function askName(title, start) {
  const input = el("input", { type: "text", value: start || "", maxLength: 60 });
  const ok = await modal(title, [el("label", {}, "Name des Profils", input)], [["Abbrechen", null], ["Speichern", "ok", "btn-primary"]]);
  if (ok !== "ok") return null;
  const name = input.value.trim();
  if (!name) { await info("Kein Name", "Bitte einen Namen angeben."); return null; }
  return name;
}

// ---------------- Einstellungen links ----------------
const isDirty = () => JSON.stringify(S.values) !== JSON.stringify(S.saved);
const fmt = (s, v) => `${String(v).replace(".", ",")} ${s.unit || ""}`.trim();

function buildSettings() {
  const groups = new Map();
  for (const s of S.settings) {
    if (!groups.has(s.group)) groups.set(s.group, []);
    groups.get(s.group).push(s);
  }
  const root = $("groups");
  root.replaceChildren();
  let first = true;
  for (const [name, items] of groups) {
    const det = el("details", { className: "group", open: first || name === "HP-Balken" });
    first = false;
    det.append(el("summary", {}, el("span", { textContent: name }), el("span", { className: "changed-count" })));
    const rows = el("div", { className: "rows" });
    for (const s of items) rows.append(buildRow(s));
    det.append(rows);
    root.append(det);
  }
}

function buildRow(s) {
  const row = el("div", { className: `row ${s.type}` });
  row.dataset.id = s.id;
  const lbl = el("div", { className: "lbl" });
  const reset = el("button", { className: "reset", title: "Auf Original zurücksetzen", textContent: "↺" });
  reset.onclick = () => setValue(s.id, S.defaults[s.id]);

  if (s.type === "color") {
    lbl.append(el("span", { textContent: s.label }));
    if (s.hint) lbl.append(el("small", { textContent: s.hint }));
    const pick = el("input", { type: "color" });
    const hex = el("input", { type: "text", maxLength: 7, spellcheck: false });
    pick.oninput = () => setValue(s.id, pick.value);
    hex.oninput = () => {
      let v = hex.value.trim();
      if (!v.startsWith("#")) v = "#" + v;
      const ok = /^#[0-9a-fA-F]{6}$/.test(v);
      hex.classList.toggle("bad", !ok);
      if (ok) setValue(s.id, v.toLowerCase(), { keepText: true });
    };
    hex.onblur = () => { hex.value = S.values[s.id]; hex.classList.remove("bad"); };
    row.append(lbl, el("div", { className: "color-ctl" }, pick, hex), reset);
    row._update = (v, opt) => { pick.value = v; if (!opt?.keepText) hex.value = v; };
  } else if (s.type === "range") {
    const val = el("span", { className: "val" });
    lbl.append(el("span", { textContent: s.label }), val);
    const slider = el("input", { type: "range", min: s.min, max: s.max, step: s.step });
    slider.oninput = () => setValue(s.id, Number(slider.value));
    const wrap = el("div", {}, lbl, slider);
    if (s.hint) wrap.append(el("small", { textContent: s.hint, style: "color:var(--muted);font-size:11.5px" }));
    row.append(wrap, reset);
    row._update = (v) => { slider.value = v; val.textContent = fmt(s, v); };
  } else {
    lbl.append(el("span", { textContent: s.label }));
    const cb = el("input", { type: "checkbox" });
    cb.onchange = () => setValue(s.id, cb.checked);
    row.append(lbl, el("label", { className: "switch" }, cb, el("span")), reset);
    row._update = (v) => { cb.checked = v; };
  }
  return row;
}

function refreshRows(opt) {
  for (const row of document.querySelectorAll(".row")) {
    const id = row.dataset.id;
    row._update(S.values[id], opt?.id === id ? opt : undefined);
    row.classList.toggle("changed", S.values[id] !== S.defaults[id]);
  }
  for (const g of document.querySelectorAll(".group")) {
    const n = g.querySelectorAll(".row.changed").length;
    g.querySelector(".changed-count").textContent = n ? `${n} geändert` : "";
  }
  $("dirty").hidden = !isDirty();
  const builtin = S.builtins.includes(S.name);
  $("btn-save").disabled = builtin;
  $("btn-save").title = builtin ? "Mitgelieferte Profile bitte mit „Speichern unter …“ als eigenes Profil sichern" : "";
  $("btn-delete").disabled = builtin;
}

function setValue(id, v, opt = {}) {
  S.values[id] = v;
  refreshRows({ id, ...opt });
  queueCss();
}

function setValues(values) {
  S.values = { ...S.defaults, ...values };
  refreshRows();
  queueCss();
}

// ---------------- Profile ----------------
function fillProfiles() {
  const sel = $("profile");
  sel.replaceChildren();
  const own = S.profiles.filter((p) => !S.builtins.includes(p));
  const g1 = el("optgroup", { label: "Mitgeliefert" });
  for (const p of S.builtins) g1.append(el("option", { value: p, textContent: p }));
  sel.append(g1);
  if (own.length) {
    const g2 = el("optgroup", { label: "Eigene" });
    for (const p of own) g2.append(el("option", { value: p, textContent: p }));
    sel.append(g2);
  }
  sel.value = S.name;
}

async function confirmDiscard() {
  if (!isDirty()) return true;
  const r = await modal("Nicht gespeicherte Änderungen",
    `Die Änderungen an „${S.name}“ sind nicht gespeichert. Trotzdem wechseln?`,
    [["Abbrechen", false], ["Verwerfen", true, "btn-danger"]]);
  return r === true;
}

$("profile").onchange = async (e) => {
  const name = e.target.value;
  if (!(await confirmDiscard())) { e.target.value = S.name; return; }
  try {
    const d = await api("profile/load", { name });
    S.name = d.name; S.saved = { ...d.values };
    setValues(d.values);
  } catch (err) { fail(err); e.target.value = S.name; }
};

async function saveAs(start) {
  const name = await askName("Profil speichern", start);
  if (!name) return;
  if (S.profiles.includes(name) && !S.builtins.includes(name)) {
    const r = await modal("Profil überschreiben?", `Ein Profil „${name}“ gibt es schon. Überschreiben?`,
      [["Abbrechen", false], ["Überschreiben", true, "btn-primary"]]);
    if (!r) return;
  }
  try {
    const d = await api("profile/save", { name, values: S.values });
    S.name = d.name; S.profiles = d.profiles; S.saved = { ...S.values };
    fillProfiles(); refreshRows();
  } catch (err) { fail(err); }
}

$("btn-save").onclick = async () => {
  if (S.builtins.includes(S.name)) return saveAs("");
  try {
    await api("profile/save", { name: S.name, values: S.values });
    S.saved = { ...S.values }; refreshRows();
  } catch (err) { fail(err); }
};
$("btn-save-as").onclick = () => saveAs(S.builtins.includes(S.name) ? "" : S.name);
$("btn-delete").onclick = async () => {
  const r = await modal("Profil löschen?", `„${S.name}“ wirklich löschen? Das lässt sich nicht rückgängig machen.`,
    [["Abbrechen", false], ["Löschen", true, "btn-danger"]]);
  if (!r) return;
  try {
    const d = await api("profile/delete", { name: S.name });
    S.profiles = d.profiles; S.name = "Original";
    const p = await api("profile/load", { name: "Original" });
    S.saved = { ...p.values }; fillProfiles(); setValues(p.values);
  } catch (err) { fail(err); }
};
$("btn-import").onclick = async () => {
  if (!S.desktop) return info("Nur im Programm", "Importieren geht nur im KerCom-Patcher-Fenster.");
  if (!(await confirmDiscard())) return;
  try {
    const d = await api("profile/import");
    if (d.cancelled) return;
    S.profiles = d.profiles; S.name = d.name; S.saved = { ...d.values };
    fillProfiles(); setValues(d.values);
    info("Profil importiert", `„${d.name}“ wurde importiert.`);
  } catch (err) { fail(err); }
};
$("btn-export").onclick = async () => {
  if (!S.desktop) return info("Nur im Programm", "Exportieren geht nur im KerCom-Patcher-Fenster.");
  try {
    const d = await api("profile/export", { name: S.name, values: S.values });
    if (!d.cancelled) info("Profil exportiert", "Gespeichert unter:", el("code", { textContent: d.path }), "Diese Datei kannst du an andere aus der Orga weitergeben.");
  } catch (err) { fail(err); }
};
$("btn-reset-all").onclick = () => setValues({ ...S.defaults });

// ---------------- Vorschau ----------------
const SCENARIOS = [
  ["normal", "Normal"], ["countdown", "Countdown"], ["readycheck", "Ready Check"], ["bereit", "Bereit"],
  ["leitung", "Leitung"], ["anordnen", "Anordnen"], ["leer", "Leer"],
];
const ov = $("ov");
const ovWin = () => ov.contentWindow;

function buildScenarios() {
  const seg = $("scenarios");
  for (const [id, label] of SCENARIOS) {
    const b = el("button", { textContent: label });
    b.dataset.id = id;
    b.onclick = () => setScenario(id);
    seg.append(b);
  }
}
function setScenario(id) {
  S.scenario = id;
  for (const b of $("scenarios").children) b.classList.toggle("on", b.dataset.id === id);
  if (S.ovReady && ovWin().__preview) {
    ovWin().__preview.set(id);
    ovWin().__preview.patch({ textSize: $("kc-size").value });
  }
}
$("kc-size").onchange = () => S.ovReady && ovWin().__preview?.patch({ textSize: $("kc-size").value });

// Countdown & Ready Check: KerCom blendet den Block beim Anordnen aus. In der Vorschau zeigen wir
// dort einen Platzhalter, den man ziehen kann – der Platz landet in den Einstellungen (call_x / call_y).
function addCallPlaceholder() {
  const d = ov.contentDocument;
  if (!d || d.getElementById("kp-call-ph")) return;
  const st = d.createElement("style");
  st.textContent = `
    #kp-call-ph { display: none; }
    body.arranging #kp-call-ph { display: flex; outline: 2px dashed var(--ov-text); background: #0000008c;
      padding: 6px 14px; min-width: 16em; cursor: grab; pointer-events: auto; user-select: none; }
    body.arranging #kp-call-ph.dragging { cursor: grabbing; outline-color: var(--ov-accent); }
    #kp-call-ph .kp-sub { color: var(--ov-muted); font-size: .8em; margin: 0; }`;
  d.head.append(st);
  const ph = d.createElement("div");
  ph.id = "kp-call-ph";
  ph.className = "ov-call";
  ph.innerHTML = '<p class="ov-label">Countdown / Ready Check</p><p class="kp-sub">Platz nur über den Patcher</p>';
  d.body.append(ph);
  const w = ovWin();
  let drag = null;
  ph.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    const r = ph.getBoundingClientRect();
    drag = { dx: e.clientX - (r.left + r.width / 2), dy: e.clientY - r.top, w: r.width, h: r.height };
    ph.setPointerCapture(e.pointerId);
    ph.classList.add("dragging");
  });
  ph.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const cx = Math.min(Math.max(e.clientX - drag.dx, drag.w / 2), w.innerWidth - drag.w / 2);
    const top = Math.min(Math.max(e.clientY - drag.dy, 0), w.innerHeight - drag.h);
    ph.style.left = `${cx}px`;
    ph.style.top = `${top}px`;
  });
  const end = (e) => {
    if (!drag) return;
    drag = null;
    ph.classList.remove("dragging");
    if (ph.hasPointerCapture(e.pointerId)) ph.releasePointerCapture(e.pointerId);
    const r = ph.getBoundingClientRect();
    const round = (v, s) => Math.round(v / s.step) * s.step;
    const sx = S.settings.find((s) => s.id === "call_x"), sy = S.settings.find((s) => s.id === "call_y");
    const x = Math.min(Math.max(round(((r.left + r.width / 2) / w.innerWidth) * 100, sx), sx.min), sx.max);
    const y = Math.min(Math.max(round((r.top / w.innerHeight) * 100, sy), sy.min), sy.max);
    ph.style.left = ph.style.top = "";
    S.values.call_x = x;
    setValue("call_y", y);
  };
  ph.addEventListener("pointerup", end);
  ph.addEventListener("pointercancel", end);
}

function renderPlacesHint() {
  const h = $("places-hint");
  if (h) h.hidden = !S.placesMoved;
}

let cssTimer = 0, cssSeq = 0;
function queueCss() {
  clearTimeout(cssTimer);
  cssTimer = setTimeout(applyCss, 40);
}
async function applyCss() {
  const seq = ++cssSeq;
  try {
    const { css } = await api("css", { values: S.values });
    if (seq !== cssSeq || !S.ovReady) return;
    const st = ov.contentDocument?.getElementById("kp-theme");
    if (st) st.textContent = css;
  } catch (err) { console.error(err); }
}

ov.addEventListener("load", () => {
  S.ovReady = !!ovWin().__preview;
  if (!S.ovReady) return;
  // Anordnung: kommt aus KerCom, bleibt über Szenario-Wechsel und Neuladen erhalten
  if (S.places) ovWin().__preview.setPlaces(S.places);
  ovWin().__preview.onPlaces = (p) => { S.places = p; S.placesMoved = true; renderPlacesHint(); };
  addCallPlaceholder();
  setScenario(S.scenario);
  applyCss();
});

function fitStage() {
  const wrap = $("stage-wrap");
  const fit = Math.min((wrap.clientWidth - 4) / 1920, (wrap.clientHeight - 4) / 1080);
  const sc = fit * Number($("zoom").value);
  $("stage").style.transform = `scale(${sc})`;
  $("sizer").style.width = `${1920 * sc}px`;
  $("sizer").style.height = `${1080 * sc}px`;
}
new ResizeObserver(fitStage).observe($("stage-wrap"));
$("zoom").onchange = () => {
  fitStage();
  const w = $("stage-wrap");
  w.scrollLeft = 0; w.scrollTop = w.scrollHeight;  // Kacheln sitzen meist unten links
};

let bgUrl = null;
$("bg").onchange = () => {
  const v = $("bg").value;
  if (v === "image") return $("bg-file").click();
  $("stage").className = `stage bg-${v}`;
  $("stage").style.backgroundImage = "";
};
$("bg-file").onchange = () => {
  const f = $("bg-file").files[0];
  if (!f) { $("bg").value = "sc"; $("bg").onchange(); return; }
  if (bgUrl) URL.revokeObjectURL(bgUrl);
  bgUrl = URL.createObjectURL(f);
  $("stage").className = "stage";
  $("stage").style.backgroundImage = `url("${bgUrl}")`;
  $("bg-file").value = "";
};

// ---------------- Status & Installieren ----------------
function renderStatus(st) {
  S.status = st;
  const box = $("status");
  box.replaceChildren();
  if (!st.found) {
    box.append(el("span", { className: "pill warn", textContent: "KerCom nicht gefunden" }), el("span", { textContent: st.dir }));
  } else if (st.error) {
    box.append(el("span", { className: "pill warn", textContent: "Fehler" }), el("span", { textContent: st.error }));
  } else {
    box.append(el("span", {}, "KerCom ", el("b", { textContent: st.version })));
    box.append(st.patched
      ? el("span", { className: "pill mod", textContent: "Overlay angepasst" })
      : el("span", { className: "pill ok", textContent: "Original" }));
    box.append(el("span", { className: `pill ${st.running ? "warn" : ""}`, textContent: st.running ? "läuft" : "beendet" }));
    box.append(el("span", { textContent: `${st.backups.length} Sicherung${st.backups.length === 1 ? "" : "en"}` }));
  }
  $("btn-apply").disabled = !st.found || !!st.error;
  $("btn-restore").disabled = !st.found || !st.patched;
  $("btn-open-dir").disabled = !st.found;
  renderNotice(st);
  // Vorschau
  const can = st.found && !st.error;
  $("sizer").hidden = !can;
  $("stage-empty").hidden = can;
  if (!can) {
    $("stage-empty").replaceChildren(
      el("p", {}, el("b", { textContent: "Keine Vorschau möglich." })),
      el("p", { textContent: st.found ? st.error : "KerCom wurde im üblichen Ordner nicht gefunden. Ist es installiert?" }),
    );
  } else if (!ov.src) {
    ov.src = "/kc/overlay.html";
  }
}

function renderNotice(st) {
  const n = $("notice");
  n.replaceChildren();
  n.className = "notice";
  if (!st.found) {
    n.classList.add("error");
    const b = el("button", { className: "btn", textContent: "KerCom-Ordner wählen …" });
    b.onclick = chooseDir;
    n.append(el("p", { textContent: `KerCom wurde nicht gefunden in ${st.dir}.` }), b);
    n.hidden = false;
    return;
  }
  if (!st.error && st.patched && !st.original) {
    n.classList.add("error");
    const pick = el("button", { className: "btn", textContent: "Original-EXE auswählen …" });
    pick.onclick = async () => {
      if (!S.desktop) return info("Nur im Programm", "Die Dateiauswahl geht nur im KerCom-Patcher-Fenster.");
      try {
        const d = await api("choose_original");
        if (d.cancelled) return;
        ov.removeAttribute("src");
        renderStatus(d.status);
        info("Original gefunden", "Die Original-EXE ist jetzt gesichert. Du kannst Änderungen übernehmen.");
      } catch (err) { fail(err); }
    };
    n.append(el("p", { textContent: "Die installierte KerCom ist schon verändert (z.B. von Hand gepatcht), aber die unveränderte Original-EXE fehlt. Wähle eine unveränderte kercom.exe derselben Version – oder installiere KerCom neu." }), pick);
    n.hidden = false;
    return;
  }
  if (st.notice) {
    const nt = st.notice;
    const what = nt.old_version && nt.old_version !== nt.version
      ? `KerCom wurde aktualisiert (${nt.old_version} → ${nt.version}) und zeigt wieder das Standard-Overlay.`
      : "KerCom zeigt wieder das Standard-Overlay (vermutlich durch ein Update oder eine Neuinstallation).";
    const again = el("button", { className: "btn btn-primary", textContent: `„${nt.profile || "Mein Design"}“ erneut anwenden` });
    again.onclick = () => applyValues(nt.values || S.values, nt.profile);
    const hide = el("button", { className: "btn btn-ghost", textContent: "Ausblenden" });
    hide.onclick = async () => renderStatus((await api("dismiss_notice")).status);
    n.append(el("p", { textContent: what }), again, hide);
    n.hidden = false;
    return;
  }
  n.hidden = true;
}

async function chooseDir() {
  if (!S.desktop) return info("Nur im Programm", "Die Ordnerauswahl geht nur im KerCom-Patcher-Fenster.");
  try {
    const d = await api("choose_dir");
    if (d.cancelled) return;
    ov.removeAttribute("src");
    renderStatus(d.status);
  } catch (err) { fail(err); }
}

async function ensureStopped() {
  const st = (await api("status")).status;
  renderStatus(st);
  if (!st.running) return true;
  const r = await modal("KerCom läuft noch",
    ["Damit die Programmdatei ausgetauscht werden kann, muss KerCom beendet sein.",
      "Beim Beenden verlässt du alle Funkkreise."],
    [["Abbrechen", false], ["KerCom beenden", true, "btn-primary"]]);
  if (!r) return false;
  busy("KerCom wird beendet", "Einen Moment …");
  const d = await api("stop");
  unbusy();
  renderStatus(d.status);
  if (!d.stopped) { await info("KerCom läuft noch", "KerCom konnte nicht beendet werden. Bitte schließe es selbst (auch im Infobereich unten rechts)."); return false; }
  return true;
}

async function afterChange(title, res, applied) {
  const lines = [];
  if (applied) lines.push("Das angepasste Overlay ist jetzt in KerCom eingebaut.");
  else lines.push("KerCom ist wieder im Originalzustand.");
  if (res.places) lines.push("Die Anordnung der Kacheln wurde in KerCom gespeichert.");
  if (res.places_error) lines.push(el("p", { className: "warn", textContent: "Anordnung nicht gespeichert: " + res.places_error }));
  if (res.backup) lines.push(el("p", {}, "Die vorherige Programmdatei wurde gesichert als ", el("code", { textContent: res.backup }), "."));
  if (res.removed?.length) lines.push(`Ältere Sicherungen entfernt: ${res.removed.length} (es bleiben die letzten 3 und die Original-EXE).`);
  const r = await modal(title, lines, [["Schließen", false], ["KerCom starten", true, "btn-primary"]]);
  if (r) {
    try { await api("start"); } catch (err) { fail(err); }
  }
}

async function applyValues(values, profileName) {
  const r = await modal("Änderungen übernehmen?", [
    `Das Overlay-Design „${profileName}“ wird in KerCom eingebaut.`,
    el("ul", {},
      el("li", { textContent: "Die aktuelle kercom.exe wird umbenannt in kercom_old_<Datum>.exe (Sicherung)." }),
      el("li", { textContent: "Die angepasste kercom.exe wird in den KerCom-Ordner kopiert." }),
      el("li", { textContent: "Nur das Aussehen des Overlays ändert sich, alles andere bleibt wie es ist." }),
      S.placesMoved ? el("li", { textContent: "Deine Anordnung der Kacheln aus der Vorschau wird in KerCom gespeichert." }) : null),
  ], [["Abbrechen", false], ["Übernehmen", true, "btn-primary"]]);
  if (!r) return;
  try {
    if (!(await ensureStopped())) return;
    busy("Wird übernommen", "KerCom wird angepasst und geprüft …");
    const body = { name: profileName, values, places: S.placesMoved ? S.places : null };
    let d = await api("apply", body);
    if (d.running) { unbusy(); if (!(await ensureStopped())) return; busy("Wird übernommen", "…"); d = await api("apply", body); }
    if (d.result?.places) { S.placesMoved = false; renderPlacesHint(); }
    unbusy();
    renderStatus(d.status);
    await afterChange("Fertig!", d.result, true);
    renderStatus((await api("status")).status);
  } catch (err) { unbusy(); fail(err); }
}

$("btn-apply").onclick = () => applyValues(S.values, S.name + (isDirty() ? " (geändert)" : ""));
$("btn-restore").onclick = async () => {
  const r = await modal("Original wiederherstellen?",
    ["KerCom bekommt wieder das unveränderte Overlay. Deine Profile bleiben erhalten."],
    [["Abbrechen", false], ["Wiederherstellen", true, "btn-primary"]]);
  if (!r) return;
  try {
    if (!(await ensureStopped())) return;
    busy("Wird wiederhergestellt", "Einen Moment …");
    const d = await api("restore");
    unbusy();
    renderStatus(d.status);
    await afterChange("Original wiederhergestellt", d.result, false);
    renderStatus((await api("status")).status);
  } catch (err) { unbusy(); fail(err); }
};
$("btn-open-dir").onclick = () => api("open_dir").catch(fail);

// ---------------- KerCom SysTray ----------------
async function trayStatus() {
  try {
    const t = await api("tray/status");
    $("tray-dot").hidden = !t.on;
    return t;
  } catch { return null; }
}
$("btn-tray").onclick = async () => {
  const t = await trayStatus();
  if (!t) return;
  const on = el("input", { type: "checkbox", checked: t.on });
  const withKc = el("input", { type: "checkbox", checked: t.with_kercom, disabled: !t.on });
  const save = async () => {
    on.disabled = withKc.disabled = true;
    try {
      const r = await api("tray/set", { on: on.checked, with_kercom: withKc.checked });
      on.checked = r.on; withKc.checked = r.with_kercom;
      $("tray-dot").hidden = !r.on;
    } catch (err) { fail(err); }
    on.disabled = false; withKc.disabled = !on.checked;
  };
  on.onchange = save; withKc.onchange = save;
  await modal("KerCom SysTray", el("div", { className: "tray-box" },
    el("p", { textContent: "KerCom startet im Infobereich neben der Uhr statt in der Taskleiste. Ein Klick auf das KerCom-Symbol öffnet es." }),
    el("label", { className: "switch-row" }, el("span", { className: "switch" }, on, el("span")), el("b", { textContent: "KerCom SysTray" })),
    el("label", { className: "tray-check" }, withKc, el("span", { textContent: "KerCom beim Windows-Start mitstarten" }))),
  [["Schließen", true, "btn-primary"]]);
  trayStatus();
};

// ---------------- Info ----------------
const LINKS = [
  ["Homepage", "https://www.kerberos.navy", "www.kerberos.navy"],
  ["Discord", "https://discord.com/invite/kerberos", "discord.com/invite/kerberos"],
];
$("btn-about").onclick = () => {
  const link = ([label, url, text]) => {
    const a = el("a", { href: url, textContent: text, title: url });
    a.onclick = (e) => { e.preventDefault(); api("open_url", { url }).catch(fail); };
    return el("div", {}, label + ": ", a);
  };
  modal("Info", el("div", { className: "about" },
    el("p", { className: "about-name" }, "KerCom ", el("span", { textContent: "Patcher" })),
    el("p", { className: "about-ver", textContent: "Version " + $("app-version").textContent }),
    el("p", { className: "about-by", textContent: "designed by Meitscha" }),
    el("div", { className: "about-links" }, ...LINKS.map(link)),
    el("p", { className: "about-note", textContent: "Passt nur das Aussehen des KerCom-Overlays an." })),
  [["Schließen", true, "btn-primary"]]);
};

// regelmäßig nachsehen, ob KerCom läuft
setInterval(async () => {
  if (!$("modal").hidden) return;
  try { renderStatus((await api("status")).status); } catch { /* egal */ }
  trayStatus();
}, 5000);

// ---------------- Start ----------------
(async function init() {
  try {
    const d = await api("init");
    Object.assign(S, { settings: d.settings, defaults: d.defaults, builtins: d.builtins, profiles: d.profiles, desktop: d.desktop });
    $("app-version").textContent = d.version;
    S.name = d.current.name; S.saved = { ...d.current.values };
    S.places = d.places || null; S.placesMoved = false;
    buildSettings(); buildScenarios(); fillProfiles();
    setValues(d.current.values);
    setScenario("normal");
    renderStatus(d.status);
    fitStage();
    trayStatus();
  } catch (err) { fail(err); }
})();
