# KerCom Overlay Patcher

Passt das Ingame-Overlay von **KerCom** an.

Links Farben, Größen und Anzeigen einstellen, rechts sofort die Vorschau sehen, mit einem Klick in KerCom übernehmen.

![KerCom Patcher: links die Einstellungen, rechts die Vorschau des Overlays im Modus „Anordnen“](docs/screenshot.png)

> **Status: Alpha (6.0.0).** Nur das Aussehen des Overlays wird verändert; alle KerCom-Funktionen
> (Login, Funk, Plugins, Overlay ingame anordnen …) bleiben unverändert.

## Benutzen

1. `KerCom-Patcher.exe` aus den [Releases](https://github.com/meitscha/Kercom-Overlay-Patcher/releases) herunterladen und starten.
   Windows warnt evtl. („Unbekannter Herausgeber“), weil das Programm nicht signiert ist →
   *Weitere Informationen* → *Trotzdem ausführen*.
2. Einstellen, Vorschau prüfen, als Profil speichern.
3. **Änderungen übernehmen** – fertig.

Ausführlich: [ANLEITUNG.txt](ANLEITUNG.txt)

### Einstellbar (Alpha)

| Gruppe | Einstellungen |
|---|---|
| Farben | Akzent, lebt, bewusstlos, tot, Lage, Ready Check, bereit, nicht bereit, Text, Hintergrund + Deckkraft |
| HP-Balken | **Höhe 2–16 px** (Original 4), Farben voll / verletzt / kritisch, leerer Teil |
| Größen & Form | Schriftgröße, Kachelbreite, Rahmen, Ecken, Abstände |
| Countdown & Ready Check | Position (auch per Maus in der Vorschau), Countdown-Größe |
| Anzeigen | Zustandstext, HP-Balken, Funkkreis-Name, Funkkreis-Kürzel (im Anordnen-Modus immer sichtbar) |

Profile lassen sich als `.json` exportieren und in der Orga teilen.

Im Vorschau-Modus **Anordnen** lassen sich die Kacheln und der Block für Countdown / Ready Check / Bereit / Leitung verschieben. Die Anordnung bleibt beim Wechsel der Szenarien erhalten
und wird mit „Änderungen übernehmen“ in KerComs Einstellungen gespeichert (nur die Plätze, sonst nichts). Ingame anordnen geht für die Kacheln weiterhin. Der Platz des Countdown-/Ready-Check-Blocks gehört zum Profil
(Gruppe „Countdown & Ready Check“) und lässt sich nur im Patcher einstellen, weil KerCom ihn selbst nicht anordnen lässt.

## KerCom SysTray

Knopf **KerCom SysTray** unten im Patcher → Schalter an: KerCom startet dann immer im Infobereich neben der Uhr
statt in der Taskleiste, auch `_` legt es dorthin. Klick auf das Symbol öffnet KerCom, X beendet es wie gewohnt.
Optional: „KerCom beim Windows-Start mitstarten“.

Dafür läuft ein kleiner Begleiter im Hintergrund (`%LOCALAPPDATA%\KerCom-Patcher\KerCom-Tray.exe`, Autostart-Eintrag
„KerCom-Tray“). KerCom selbst wird dafür nicht verändert, das Overlay wird nicht angefasst.
Schalter aus (oder Rechtsklick aufs Symbol → „KerCom SysTray ausschalten“) entfernt beides wieder.

## Was beim Übernehmen passiert

1. KerCom wird gefunden (`%LOCALAPPDATA%\KerCom`) und – nach Rückfrage – beendet.
2. Basis ist immer die **unveränderte** `kercom.exe`; sie wird als `kercom_original_<Version>.exe` aufbewahrt.
3. Die Overlay-CSS wird aus der EXE gelesen, die eigenen Regeln werden angehängt, die neue EXE wird gebaut
   und **selbst geprüft** (Programmcode Byte für Byte unverändert, nur Overlay-Datei ersetzt).
4. Die aktuelle `kercom.exe` wird zu `kercom_old_<Datum>.exe` umbenannt (die letzten 3 bleiben),
   die neue wird eingesetzt.

**Original wiederherstellen** setzt die unveränderte EXE zurück. Nach einem KerCom-Update bietet der Patcher an,
das zuletzt benutzte Profil erneut anzuwenden.

## Technik

* Python 3.12, [pywebview](https://pywebview.flowrl.com/) (WebView2), verpackt mit PyInstaller.
* KerCom ist eine Tauri-2-App: Das Frontend liegt brotli-komprimiert in einer Asset-Tabelle der EXE.
  Der Patcher legt die geänderte Overlay-CSS in eine zusätzliche PE-Sektion `.kcmod` und biegt nur den
  Tabelleneintrag dieser einen Datei um (`src/exe_assets.py`).
* Die Overlay-Dateien werden per Muster (`/assets/overlay-*.css`) gesucht – das übersteht KerCom-Updates,
  solange das Overlay nicht grundlegend umgebaut wird. Sonst bricht der Patcher mit einer klaren Meldung ab.
* Die Vorschau lädt das echte Overlay aus der installierten KerCom und füttert es mit Testdaten (`src/ui/mock.js`).
  Es werden keine KerCom-Dateien mitgeliefert.

| Datei | Inhalt |
|---|---|
| `src/app.py` | Fenster, lokaler Server (nur 127.0.0.1, mit Zufalls-Token), API |
| `src/exe_assets.py` | Assets in der KerCom-EXE lesen/ersetzen, Selbstkontrolle |
| `src/theme.py` | Liste aller Einstellungen, Profil → CSS |
| `src/kercom_install.py` | Installation finden, beenden, sichern, einsetzen, wiederherstellen |
| `src/ui/` | Oberfläche (HTML/CSS/JS) und Testdaten für die Vorschau |

## Selbst bauen

```bat
build.bat
```

Ergebnis: `dist\KerCom-Patcher.exe`.

Entwickeln im Browser: `python src\app.py --browser` → http://127.0.0.1:8766/
(mit `KP_DATA_DIR=<Ordner>` und `kercom_dir` in dessen `config.json` gegen eine Test-Kopie statt der echten Installation).
