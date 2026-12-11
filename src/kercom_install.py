"""KerCom-Installation finden, Original sichern, gepatchte EXE einsetzen, wiederherstellen."""
import datetime
import hashlib
import os
import subprocess
import time

import theme
from exe_assets import AssetError, KercomExe

EXE = "kercom.exe"
KEEP_OLD = 3
OVERLAY_CSS = r"/assets/overlay-[^/]+\.css"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def default_dir():
    return os.path.join(os.environ.get("LOCALAPPDATA", ""), "KerCom")


def _run(args):
    return subprocess.run(args, capture_output=True, text=True, encoding="oem", errors="replace",
                          creationflags=NO_WINDOW)


def is_running() -> bool:
    out = _run(["tasklist", "/FI", f"IMAGENAME eq {EXE}", "/NH", "/FO", "CSV"]).stdout.lower()
    return f'"{EXE}"' in out


def stop_kercom(timeout=8.0) -> bool:
    """Erst höflich, dann hart beenden. True, wenn KerCom danach nicht mehr läuft."""
    if not is_running():
        return True
    _run(["taskkill", "/IM", EXE, "/T"])
    end = time.time() + timeout
    while time.time() < end:
        if not is_running():
            return True
        time.sleep(0.3)
    _run(["taskkill", "/IM", EXE, "/T", "/F"])
    time.sleep(1.0)
    return not is_running()


PARTS = ("speakers", "group", "chat")


def settings_path():
    """KerComs eigene Einstellungen (dort speichert KerCom auch die Plätze der Overlay-Kacheln)."""
    return os.environ.get("KP_KERCOM_SETTINGS") or os.path.join(
        os.environ.get("APPDATA", ""), "navy.kerberos.kercom", "settings.json")


def clean_places(places):
    out = {}
    for part in PARTS:
        p = (places or {}).get(part)
        if not isinstance(p, dict):
            return None
        try:
            x, y = float(p["x"]), float(p["y"])
        except (KeyError, TypeError, ValueError):
            return None
        out[part] = {"x": min(max(x, 0.0), 1.0), "y": min(max(y, 0.0), 1.0)}
    return out


def read_places():
    """Aktuelle Plätze aus KerCom – None, wenn nicht lesbar."""
    try:
        import json
        with open(settings_path(), encoding="utf-8") as f:
            return clean_places(json.load(f)["overlay"]["places"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write_places(places):
    """Plätze in KerComs settings.json eintragen, alles andere bleibt unverändert. KerCom muss beendet sein."""
    import json
    places = clean_places(places)
    if places is None:
        raise AssetError("Ungültige Anordnung.")
    if is_running():
        raise AssetError("KerCom läuft noch – die Anordnung kann nur bei beendetem KerCom gespeichert werden.")
    path = settings_path()
    try:
        with open(path, "rb") as f:
            raw = f.read()
        data = json.loads(raw.decode("utf-8"))
        data["overlay"]["places"]  # noqa: B018 – muss existieren
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise AssetError(f"KerComs Einstellungen konnten nicht gelesen werden:\n{e}") from e
    data["overlay"]["places"] = places
    with open(path + ".kercom-patcher-backup", "wb") as f:
        f.write(raw)
    with open(path + ".kcp-tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False))
    os.replace(path + ".kcp-tmp", path)
    return places


def _sha(data):
    return hashlib.sha256(data).hexdigest()


class Installation:
    def __init__(self, folder=None):
        self.dir = folder or default_dir()

    @property
    def exe(self):
        return os.path.join(self.dir, EXE)

    def exists(self):
        return os.path.isfile(self.exe)

    def original_path(self, version):
        safe = "".join(c for c in version if c.isalnum() or c in ".-_") or "unbekannt"
        return os.path.join(self.dir, f"kercom_original_{safe}.exe")

    def old_files(self):
        if not os.path.isdir(self.dir):
            return []
        names = [n for n in os.listdir(self.dir) if n.lower().startswith("kercom_old_") and n.lower().endswith(".exe")]
        return sorted(names, reverse=True)  # Zeitstempel im Namen -> neueste zuerst

    # ---------- Zustand ----------
    def status(self):
        st = dict(dir=self.dir, found=self.exists(), running=is_running(), version=None, patched=None,
                  original=False, backups=self.old_files(), error=None, theme=None)
        if not st["found"]:
            return st
        try:
            cur = KercomExe.load(self.exe)
            st["version"] = cur.version()
            st["patched"] = cur.is_patched
            st["original"] = (not cur.is_patched) or os.path.isfile(self.original_path(st["version"]))
            if cur.is_patched:
                key = cur.find(OVERLAY_CSS)
                st["theme"] = theme.MARKER in cur.get(key).decode("utf-8", "replace")
        except (AssetError, OSError) as e:
            st["error"] = str(e)
        return st

    def base(self) -> KercomExe:
        """Unveränderte EXE der installierten Version (und als kercom_original_<v>.exe sichern)."""
        if not self.exists():
            raise AssetError(f"KerCom wurde nicht gefunden in:\n{self.dir}")
        cur = KercomExe.load(self.exe)
        orig_path = self.original_path(cur.version())
        if not cur.is_patched:
            if not os.path.isfile(orig_path) or _sha(open(orig_path, "rb").read()) != _sha(cur.data):
                with open(orig_path + ".tmp", "wb") as f:
                    f.write(cur.data)
                os.replace(orig_path + ".tmp", orig_path)
            return cur
        if os.path.isfile(orig_path):
            orig = KercomExe.load(orig_path)
            if orig.is_patched:
                raise AssetError("Die gesicherte Original-EXE ist selbst verändert. Bitte KerCom neu installieren.")
            return orig
        raise AssetError("Die installierte KerCom ist schon verändert und die Original-EXE fehlt.\n"
                         "Bitte KerCom neu installieren und danach den Patcher erneut benutzen.")

    def overlay_files(self, exe: KercomExe):
        key = exe.find(OVERLAY_CSS)
        original_css = exe.get(key).decode("utf-8").split(theme.MARKER)[0]
        missing = theme.check_original(original_css)
        if missing:
            raise AssetError("Das Overlay dieser KerCom-Version ist anders aufgebaut als erwartet "
                             f"(fehlt: {', '.join(missing)}).\nDer Patcher muss für diese Version angepasst werden.")
        return key, original_css

    # ---------- Ändern ----------
    def _swap_in(self, new_bytes: bytes):
        if is_running():
            raise AssetError("KerCom läuft noch. Bitte zuerst beenden.")
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        old = os.path.join(self.dir, f"kercom_old_{stamp}.exe")
        tmp = self.exe + ".kcp-neu"
        with open(tmp, "wb") as f:
            f.write(new_bytes)
        try:
            os.replace(self.exe, old)
        except OSError as e:
            os.remove(tmp)
            raise AssetError(f"Die alte kercom.exe konnte nicht umbenannt werden:\n{e}") from e
        try:
            os.replace(tmp, self.exe)
        except OSError as e:
            os.replace(old, self.exe)  # zurückrollen
            raise AssetError(f"Die neue kercom.exe konnte nicht geschrieben werden:\n{e}") from e
        removed = self._prune()
        return os.path.basename(old), removed

    def _prune(self):
        removed = []
        for name in self.old_files()[KEEP_OLD:]:
            try:
                os.remove(os.path.join(self.dir, name))
                removed.append(name)
            except OSError:
                pass
        return removed

    def apply(self, values):
        base = self.base()
        key, original_css = self.overlay_files(base)
        new_css = theme.build(original_css, values)
        new_bytes = base.patched({key: new_css.encode("utf-8")})
        old, removed = self._swap_in(new_bytes)
        return dict(version=base.version(), backup=old, removed=removed)

    def restore(self):
        base = self.base()
        cur = KercomExe.load(self.exe)
        if not cur.is_patched:
            return dict(version=base.version(), backup=None, removed=[], unchanged=True)
        old, removed = self._swap_in(base.data)
        return dict(version=base.version(), backup=old, removed=removed, unchanged=False)

    def start(self):
        if not self.exists():
            raise AssetError("kercom.exe nicht gefunden.")
        subprocess.Popen([self.exe], cwd=self.dir, creationflags=0x00000008)  # DETACHED_PROCESS
