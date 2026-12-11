"""Einstellungen des Overlays und daraus erzeugtes CSS.

Das CSS wird an die Original-Overlay-CSS angehängt. Es überschreibt Farben, Größen und
Sichtbarkeit innerhalb der Kacheln sowie den Platz des Countdown-/Ready-Check-Blocks (den
KerCom selbst nicht anordnen lässt) – nie Anordnen-Modus oder Fensterverhalten.
"""
import re

MARKER = "/* === KerCom-Patcher === */"

# Jede Einstellung: id, Gruppe, Beschriftung, Typ, Standard (= Original-KerCom), Zusatz
SETTINGS = [
    # ---- Farben ----
    dict(id="accent", group="Farben", label="Akzentfarbe", hint="Funkkreis-Kürzel, Rahmen links, Knöpfe", type="color", default="#c8102e"),
    dict(id="alive", group="Farben", label="Lebt (Rand der Kachel)", type="color", default="#2e9e4f"),
    dict(id="down", group="Farben", label="Bewusstlos (Kachel)", type="color", default="#c8102e"),
    dict(id="dead", group="Farben", label="Tot (Kachel)", type="color", default="#3a3d41"),
    dict(id="situation", group="Farben", label="Lage / Feindmeldung", type="color", default="#ff5a5a"),
    dict(id="ready", group="Farben", label="Ready Check (Rahmen, Tasten)", type="color", default="#e0a526"),
    dict(id="ready_ok", group="Farben", label="Bereit / alle bereit", type="color", default="#4cc76a"),
    dict(id="missed", group="Farben", label="Nicht bereit", type="color", default="#ff7a7a"),
    dict(id="text", group="Farben", label="Text", type="color", default="#f2f3f4"),
    dict(id="muted", group="Farben", label="Text gedämpft", hint="Platzhalter, „Countdown von …“, Tote", type="color", default="#aeb3b9"),
    dict(id="surface", group="Farben", label="Hintergrund der Kacheln", type="color", default="#000000"),
    dict(id="surface_alpha", group="Farben", label="Deckkraft Hintergrund", type="range", default=72, min=0, max=100, step=1, unit="%"),

    # ---- HP-Balken ----
    dict(id="hp_height", group="HP-Balken", label="Höhe", hint="Original 4 px", type="range", default=4, min=2, max=16, step=1, unit="px"),
    dict(id="hp_good", group="HP-Balken", label="Farbe voll (ab 60 %)", type="color", default="#2e9e4f"),
    dict(id="hp_hurt", group="HP-Balken", label="Farbe verletzt (30–59 %)", type="color", default="#d9a400"),
    dict(id="hp_critical", group="HP-Balken", label="Farbe kritisch (unter 30 %)", type="color", default="#c8102e"),
    dict(id="hp_track", group="HP-Balken", label="Farbe leerer Teil", type="color", default="#ffffff"),
    dict(id="hp_track_alpha", group="HP-Balken", label="Deckkraft leerer Teil", type="range", default=15, min=0, max=100, step=1, unit="%"),

    # ---- Größen ----
    dict(id="font_scale", group="Größen & Form", label="Schriftgröße", hint="zusätzlich zur Einstellung in KerCom", type="range", default=100, min=70, max=160, step=5, unit="%"),
    dict(id="tile_width", group="Größen & Form", label="Breite der Personen-Kacheln", type="range", default=8.5, min=6, max=16, step=0.5, unit="em"),
    dict(id="border_width", group="Größen & Form", label="Rahmen links", type="range", default=3, min=0, max=10, step=1, unit="px"),
    dict(id="radius", group="Größen & Form", label="Ecken abrunden", type="range", default=0, min=0, max=14, step=1, unit="px"),
    dict(id="gap", group="Größen & Form", label="Abstand zwischen Kacheln", type="range", default=4, min=0, max=14, step=1, unit="px"),

    # ---- Countdown & Ready Check (ein gemeinsamer Block im Overlay) ----
    dict(id="call_x", group="Countdown & Ready Check", label="Position waagerecht", hint="Mitte des Blocks; in der Vorschau unter „Anordnen“ auch per Maus", type="range", default=50, min=5, max=95, step=0.5, unit="%"),
    dict(id="call_y", group="Countdown & Ready Check", label="Position von oben", hint="Oberkante des Blocks", type="range", default=16, min=0, max=90, step=0.5, unit="%"),
    dict(id="countdown_size", group="Countdown & Ready Check", label="Größe Countdown", type="range", default=9.5, min=4, max=18, step=0.5, unit="em"),

    # ---- Anzeigen ----
    dict(id="show_state", group="Anzeigen", label="Zustandstext (lebt / bewusstlos / tot)", type="toggle", default=True),
    dict(id="show_hp", group="Anzeigen", label="HP-Balken", type="toggle", default=True),
    dict(id="show_group_title", group="Anzeigen", label="Name des Funkkreises im Gruppenfenster", type="toggle", default=True),
    dict(id="show_short", group="Anzeigen", label="Funkkreis-Kürzel bei Sprechern", type="toggle", default=True),
]

BY_ID = {s["id"]: s for s in SETTINGS}
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def defaults():
    return {s["id"]: s["default"] for s in SETTINGS}


def clean(values):
    """Unbekannte Schlüssel weg, fehlende auf Standard, Werte prüfen und begrenzen."""
    out = defaults()
    for k, v in (values or {}).items():
        s = BY_ID.get(k)
        if not s:
            continue
        if s["type"] == "color" and isinstance(v, str) and _HEX.fullmatch(v):
            out[k] = v.lower()
        elif s["type"] == "range" and isinstance(v, (int, float)) and not isinstance(v, bool):
            out[k] = min(max(float(v), s["min"]), s["max"])
            if float(out[k]).is_integer():
                out[k] = int(out[k])
        elif s["type"] == "toggle" and isinstance(v, bool):
            out[k] = v
    return out


def _rgba(hex_color, alpha_percent):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r}, {g}, {b}, {alpha_percent / 100:.2f})"


def _darker(hex_color, factor=0.8):
    r, g, b = (int(int(hex_color[i:i + 2], 16) * factor) for i in (1, 3, 5))
    return f"#{r:02x}{g:02x}{b:02x}"


def css(values) -> str:
    v = clean(values)
    if v == defaults():
        return ""
    f = v["font_scale"] / 100
    bw, r, gap = v["border_width"], v["radius"], v["gap"]
    hide = "body:not(.arranging)"  # im Anordnen-Modus bleibt alles sichtbar
    rules = [
        MARKER,
        ":root {",
        f"  --ov-accent: {v['accent']};",
        f"  --ov-alive: {v['alive']};",
        f"  --ov-down: {v['down']};",
        f"  --ov-dead: {v['dead']};",
        f"  --ov-text: {v['text']};",
        f"  --ov-muted: {v['muted']};",
        f"  --ov-surface: {_rgba(v['surface'], v['surface_alpha'])};",
        "}",
        f"body {{ font-size: {18 * f:.1f}px; }}",
        f"body[data-text-size=\"small\"] {{ font-size: {14 * f:.1f}px; }}",
        f"body[data-text-size=\"large\"] {{ font-size: {23 * f:.1f}px; }}",
        f".ov-button:hover {{ background: {_darker(v['accent'])}; }}",
        # Lage
        f".ov-situation-line {{ border-left-color: {v['situation']}; }}",
        f".ov-situation-tag {{ color: {v['situation']}; }}",
        # Ready Check
        f".ov-question {{ border-color: {v['ready']}; }}",
        f".ov-question-keys {{ color: {v['ready']}; }}",
        f".ov-question-fill {{ background: {v['ready']}; }}",
        f".ov-answered, .ov-lead-missed.all {{ color: {v['ready_ok']}; }}",
        f".ov-lead-missed {{ color: {v['missed']}; }}",
        # HP
        f".ov-hp {{ height: {v['hp_height']}px; background: {_rgba(v['hp_track'], v['hp_track_alpha'])}; }}",
        f".ov-hp-good {{ background: {v['hp_good']}; }}",
        f".ov-hp-hurt {{ background: {v['hp_hurt']}; }}",
        f".ov-hp-critical {{ background: {v['hp_critical']}; }}",
        # Größen & Form
        f".ov-people {{ grid-template-columns: repeat(var(--ov-columns, 2), {v['tile_width']}em); gap: {gap}px; }}",
        f".ov-speakers {{ gap: {gap}px; }}",
        f".ov-group, .ov-chat-line, .ov-situation-line, .ov-person {{ border-left-width: {bw}px; }}",
        ".ov-line, .ov-group, .ov-person, .ov-chat-line, .ov-situation-line, .ov-question, .ov-call-by,"
        f" .ov-answered, .ov-lead, .ov-lead-missed, .ov-short, .ov-chat-input {{ border-radius: {r}px; }}",
        f".ov-hp, .ov-hp-fill {{ border-radius: {min(r, v['hp_height'] // 2)}px; }}",
        f".ov-countdown-picture {{ height: {v['countdown_size']}em; }}",
        # Countdown & Ready Check: Platz des Blocks (Original: waagerecht mittig, 16 % von oben)
        f".ov-call {{ left: {v['call_x']}%; top: {v['call_y']}%; }}",
    ]
    if not v["show_state"]:
        rules.append(f"{hide} .ov-person-state > span:not(.ov-person-secs) {{ display: none; }}")
        rules.append(f"{hide} .ov-person-state:not(:has(.ov-person-secs)) {{ display: none; }}")
    if not v["show_hp"]:
        rules.append(f"{hide} .ov-hp {{ display: none; }}")
    if not v["show_group_title"]:
        rules.append(f"{hide} .ov-group-title {{ display: none; }}")
    if not v["show_short"]:
        rules.append(f"{hide} .ov-short {{ display: none; }}")
    return "\n".join(rules) + "\n"


REQUIRED_IN_ORIGINAL = ["--ov-accent", "--ov-alive", "--ov-down", ".ov-hp", ".ov-person", ".ov-group", ".ov-chat-line", ".ov-call"]


def check_original(original_css: str):
    """Fehlende Bausteine im Original-CSS – leer, wenn alles passt."""
    return [n for n in REQUIRED_IN_ORIGINAL if n not in original_css]


def build(original_css: str, values) -> str:
    base = original_css.split(MARKER)[0].rstrip()
    extra = css(values)
    return base + ("\n" + extra if extra else "\n")


# Mitgelieferte Profile
BUILTIN = {
    "Original": {},
    "Grün": {"accent": "#1e9e4a", "situation": "#5ad17a"},
    "Gut lesbar": {"hp_height": 10, "font_scale": 115, "surface_alpha": 85, "border_width": 5, "tile_width": 10},
}
