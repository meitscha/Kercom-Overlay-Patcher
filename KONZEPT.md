# KerCom Patcher – Konzept

Ziel: Orga-Mitglieder passen das KerCom-Ingame-Overlay per Mausklick an, ohne Code-Kenntnisse.
Ergebnis ist **eine einzelne `KerCom-Patcher.exe`**, die man weitergeben kann.

## Oberfläche

* **Links – Einstellungen** (deutsche Namen, gruppiert, jeweils mit „zurück auf Original“):
  * **Farben:** Akzent (Kästchen, Rahmen), lebt, bewusstlos, tot, HP voll / verletzt / kritisch,
    Lage/Feindmeldung, Ready Check, Text, Text gedämpft, Hintergrund.
  * **Größen & Deckkraft:** **HP-Balken-Höhe (2–16 px, Original 4)**, Schriftgröße, Deckkraft des Hintergrunds,
    Rahmenbreite, Abstände, Ecken-Rundung.
  * **Ein-/Ausblenden:** z.B. Zustandstext („lebt“), HP-Balken, Gruppentitel, Funkkreis-Kürzel.
* **Rechts – Vorschau:** das echte Overlay mit Testdaten, ändert sich sofort.
  Szenario-Knöpfe (Normal, Countdown, Ready Check, Leitung, Chat schreiben, Leer) und wählbarer Hintergrund
  (dunkel / hell / eigener Screenshot), um die Lesbarkeit zu prüfen.
* **Oben – Profil:** Auswahl, Neu, Umbenennen, Löschen, Importieren/Exportieren (`.json` zum Teilen in der Orga).
  Mitgeliefert: „Original“ plus 1–2 Beispielprofile.
* **Unten – Knöpfe:** Speichern · Zurücksetzen · Original wiederherstellen · **Änderungen übernehmen**.
* **Statuszeile:** gefundene KerCom-Version, ob die installierte EXE original oder gepatcht ist, welches Profil aktiv ist.

## Muss unverändert funktionieren

* KerCom startet und läuft wie gewohnt (Login, Funk, Plugins, Hauptfenster – alles unangetastet).
* Overlay: „Overlay anordnen“ / Kacheln ingame verschieben, Plätze merken, Klicks gehen durchs Overlay,
  Chat schreiben, Countdown, Ready Check, Tasten.
* Regeln dafür:
  * Der Patcher ändert **nur die Overlay-CSS**. Overlay-JavaScript, Hauptfenster und Rust-Teil bleiben Byte für Byte original.
  * Er hängt CSS nur an, löscht nichts. Selektoren für Anordnen-Modus (`.arranging`, `.dragging`, `.ov-arrange-bar`)
    und `position/left/top` der drei Kacheln werden nie überschrieben.
  * „Ausblenden“ betrifft nur Teile *innerhalb* der Kacheln (z.B. Zustandstext, HP-Balken), nie ganze Kacheln,
    und gilt im Anordnen-Modus nicht.
* Abnahme vor jeder Version: gepatchte EXE starten (Selbsttest), in der Vorschau Anordnen/Ziehen/Chat durchspielen,
  einmal ingame anordnen und verschieben.

## Ablauf „Änderungen übernehmen“

1. `%LOCALAPPDATA%\KerCom\kercom.exe` finden (Benutzername automatisch).
2. Läuft KerCom? → Hinweis + Knopf „KerCom beenden“.
3. Basis bestimmen: immer eine **unveränderte** EXE (installierte, falls original; sonst die gesicherte Original-EXE derselben Version).
4. Overlay-Dateien in der EXE **per Muster suchen** (`/assets/overlay-*.css`), nicht per festem Namen → übersteht Updates.
   Erkennt er die Farbnamen nicht mehr (Overlay umgebaut), bricht er mit klarer Meldung ab.
5. Aus dem Profil CSS-Zeilen erzeugen und **ans Original-CSS anhängen** (Original bleibt drin, nichts wird zerstört).
6. Neue EXE bauen, **Selbstkontrolle** (EXE-Kopf unverändert, Overlay-Datei wieder auslesbar und gleich).
7. Aktuelle EXE umbenennen in `kercom_old_JJJJ-MM-TT_HHMM.exe`, neue EXE als `kercom.exe` hineinkopieren.
8. Sicherungen: letzte 3 `kercom_old_*` behalten; die Original-EXE jeder Version zusätzlich dauerhaft als
   `kercom_original_<Version>.exe`.
9. Angebot: „KerCom jetzt starten“.

**Original wiederherstellen:** kopiert die passende Original-EXE zurück (vorher ebenfalls Sicherung).

## Nach KerCom-Updates

Ein Update ersetzt `kercom.exe` → Overlay ist wieder Standard. Beim Start erkennt der Patcher
„neue KerCom-Version, Original“ und bietet an: **„Dein Profil erneut anwenden“** (ein Klick).

## Technik

* Python + **pywebview** (Oberfläche in WebView2, das KerCom selbst schon voraussetzt) → Vorschau 1:1 wie im Spiel.
* Vorhandene, getestete Patch-Logik (`kercom_assets.py`) wird übernommen.
* Verpackt mit **PyInstaller** als eine EXE. Overlay-Originaldateien für die Vorschau liest der Patcher
  direkt aus der installierten KerCom-EXE – es werden keine KerCom-Dateien mitgeliefert.
* Profile & Einstellungen: `%APPDATA%\KerCom-Patcher\`.

## Risiken / Hinweise

* Unsignierte EXE → mögliche Fehlalarme (SmartScreen „Unbekannter Herausgeber“, einzelne Virenscanner). Im Begleittext erklären.
* Bauen die Entwickler das Overlay grundlegend um, muss der Patcher angepasst werden.
* Nur das Aussehen ändert sich; keine Funktion, keine Serverkommunikation.

## Später (nicht Version 1)

Countdown-/Bereit-Bilder ersetzen, HP-Grenzwerte (60 % / 30 %), Overlay-Teile umsortieren, englische Oberfläche.
