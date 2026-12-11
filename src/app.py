"""KerCom Patcher – Overlay von KerCom ohne Code-Kenntnisse anpassen.

Start:  python app.py            -> eigenes Fenster (pywebview / WebView2)
        python app.py --browser  -> nur Server, Oberfläche im Browser (Entwicklung)
"""
import json
import mimetypes
import os
import re
import secrets
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

if "--tray" in sys.argv:   # KerCom-Tray: nur der Infobereich-Begleiter, kein Fenster
    import kercom_tray
    sys.exit(kercom_tray.run(sys.argv[1:]))

import theme
from exe_assets import AssetError, KercomExe
from kercom_install import Installation, OVERLAY_CSS, is_running, stop_kercom, read_places, write_places

APP_NAME = "KerCom Patcher"
APP_VERSION = "6.0.0-alpha"


def resource_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


UI_DIR = os.path.join(resource_dir(), "ui")
DATA_DIR = os.environ.get("KP_DATA_DIR") or os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "KerCom-Patcher")
PROFILE_DIR = os.path.join(DATA_DIR, "profile")
CONFIG = os.path.join(DATA_DIR, "config.json")
TOKEN = secrets.token_urlsafe(24)


# ---------------- Speicher ----------------
def load_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CONFIG + ".tmp", "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(CONFIG + ".tmp", CONFIG)


def safe_name(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", (name or "").strip())[:60].strip(". ")
    if not name:
        raise AssetError("Bitte einen Namen angeben.")
    return name


def profile_path(name):
    return os.path.join(PROFILE_DIR, safe_name(name) + ".json")


def list_profiles():
    names = list(theme.BUILTIN)
    if os.path.isdir(PROFILE_DIR):
        own = sorted(n[:-5] for n in os.listdir(PROFILE_DIR) if n.lower().endswith(".json"))
        names += [n for n in own if n not in theme.BUILTIN]
    return names


def read_profile(name):
    if name in theme.BUILTIN:
        return theme.clean(theme.BUILTIN[name])
    with open(profile_path(name), encoding="utf-8") as f:
        return theme.clean(json.load(f).get("values", {}))


def write_profile(name, values, path=None):
    name = safe_name(name)
    if path is None:
        if name in theme.BUILTIN:
            raise AssetError(f"„{name}“ ist ein mitgeliefertes Profil. Bitte unter einem anderen Namen speichern.")
        os.makedirs(PROFILE_DIR, exist_ok=True)
        path = profile_path(name)
    data = {"kercom_patcher_profile": 1, "name": name, "values": theme.clean(values)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return name


# ---------------- Zustand ----------------
class State:
    def __init__(self):
        self.cfg = load_config()
        self.inst = Installation(self.cfg.get("kercom_dir") or None)
        self.window = None
        self._preview = None
        self.lock = threading.Lock()

    def preview_exe(self):
        """EXE, aus der die Vorschau ihre Overlay-Dateien liest (möglichst die Original-EXE)."""
        if self._preview is None:
            st = self.inst.status()
            if not st["found"]:
                raise AssetError("KerCom nicht gefunden")
            path = self.inst.original_path(st["version"])
            self._preview = KercomExe.load(path if os.path.isfile(path) else self.inst.exe)
        return self._preview

    def reset_preview(self):
        self._preview = None

    def status(self):
        st = self.inst.status()
        st["notice"] = None
        applied = self.cfg.get("applied")
        if st["found"] and not st["error"] and applied and st["patched"] is False:
            st["notice"] = dict(profile=applied.get("profile"), version=st["version"],
                                old_version=applied.get("version"), values=applied.get("values"))
        return st


S = State()


# ---------------- API ----------------
def api_init(_):
    last = S.cfg.get("last_profile")
    if last not in list_profiles():
        last = "Original"
    try:
        values = read_profile(last)
    except (OSError, ValueError, AssetError):
        last, values = "Original", theme.defaults()
    return dict(app=APP_NAME, version=APP_VERSION, settings=theme.SETTINGS, defaults=theme.defaults(),
                builtins=list(theme.BUILTIN), profiles=list_profiles(), current=dict(name=last, values=values),
                places=read_places(), status=S.status(), desktop=S.window is not None)


def api_css(body):
    return dict(css=theme.css(body.get("values")))


def api_profile_load(body):
    name = body["name"]
    values = read_profile(name)
    S.cfg["last_profile"] = name
    save_config(S.cfg)
    return dict(name=name, values=values)


def api_profile_save(body):
    name = write_profile(body["name"], body["values"])
    S.cfg["last_profile"] = name
    save_config(S.cfg)
    return dict(name=name, profiles=list_profiles())


def api_profile_delete(body):
    name = safe_name(body["name"])
    if name in theme.BUILTIN:
        raise AssetError("Mitgelieferte Profile können nicht gelöscht werden.")
    os.remove(profile_path(name))
    return dict(profiles=list_profiles())


def _dialog(kind, **kw):
    if S.window is None:
        raise AssetError("Dateiauswahl gibt es nur im Programmfenster.")
    import webview
    res = S.window.create_file_dialog(kind, **kw)
    if not res:
        return None
    return res if isinstance(res, str) else res[0]


def api_profile_import(_):
    import webview
    path = _dialog(webview.OPEN_DIALOG, file_types=("KerCom-Patcher-Profil (*.json)",))
    if not path:
        return dict(cancelled=True)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or "values" not in data:
        raise AssetError("Diese Datei ist kein KerCom-Patcher-Profil.")
    name = safe_name(data.get("name") or os.path.splitext(os.path.basename(path))[0])
    base, i = name, 2
    while name in list_profiles():
        name, i = f"{base} ({i})", i + 1
    write_profile(name, data["values"])
    return dict(name=name, values=read_profile(name), profiles=list_profiles())


def api_profile_export(body):
    import webview
    name = safe_name(body["name"])
    path = _dialog(webview.SAVE_DIALOG, save_filename=f"{name}.json",
                   file_types=("KerCom-Patcher-Profil (*.json)",))
    if not path:
        return dict(cancelled=True)
    write_profile(name, body["values"], path=path)
    return dict(path=path)


def api_choose_dir(_):
    import webview
    path = _dialog(webview.FOLDER_DIALOG)
    if not path:
        return dict(cancelled=True)
    if not os.path.isfile(os.path.join(path, "kercom.exe")):
        raise AssetError("In diesem Ordner liegt keine kercom.exe.")
    S.inst = Installation(path)
    S.cfg["kercom_dir"] = path
    save_config(S.cfg)
    S.reset_preview()
    return dict(status=S.status())


def api_choose_original(_):
    import webview
    path = _dialog(webview.OPEN_DIALOG, file_types=("KerCom-Programm (*.exe)",))
    if not path:
        return dict(cancelled=True)
    st = S.inst.status()
    cand = KercomExe.load(path)
    if cand.is_patched:
        raise AssetError("Diese Datei ist selbst schon verändert. Bitte eine unveränderte kercom.exe wählen.")
    cand.rows()  # ist es überhaupt KerCom?
    if cand.version() != st["version"]:
        raise AssetError(f"Diese kercom.exe ist Version {cand.version()}, installiert ist {st['version']}.\n"
                         "Es wird die Original-EXE derselben Version gebraucht.")
    with open(S.inst.original_path(st["version"]), "wb") as f:
        f.write(cand.data)
    S.reset_preview()
    return dict(status=S.status())


def api_status(_):
    return dict(status=S.status())


def api_stop(_):
    ok = stop_kercom()
    return dict(stopped=ok, status=S.status())


def api_apply(body):
    with S.lock:
        if is_running():
            return dict(running=True)
        values = theme.clean(body.get("values"))
        res = S.inst.apply(values)
        if body.get("places"):
            try:
                res["places"] = bool(write_places(body["places"]))
            except AssetError as e:
                res["places_error"] = str(e)
        S.cfg["applied"] = dict(profile=body.get("name"), version=res["version"], values=values)
        save_config(S.cfg)
        S.reset_preview()
        return dict(result=res, status=S.status())


def api_restore(_):
    with S.lock:
        if is_running():
            return dict(running=True)
        res = S.inst.restore()
        S.cfg.pop("applied", None)
        save_config(S.cfg)
        S.reset_preview()
        return dict(result=res, status=S.status())


def api_dismiss_notice(_):
    S.cfg.pop("applied", None)
    save_config(S.cfg)
    return dict(status=S.status())


def api_start(_):
    S.inst.start()
    return dict(ok=True)


ALLOWED_URLS = ("https://www.kerberos.navy", "https://discord.com/invite/kerberos")


def api_open_url(body):
    url = body.get("url")
    if url not in ALLOWED_URLS:
        raise AssetError("Unbekannter Link.")
    import webbrowser
    webbrowser.open(url)
    return dict(ok=True)


def api_tray_status(_):
    import kercom_tray
    return kercom_tray.status()


def api_tray_set(body):
    import kercom_tray
    return kercom_tray.enable(bool(body.get("on")), bool(body.get("with_kercom")))


def api_open_dir(_):
    os.startfile(S.inst.dir)
    return dict(ok=True)


API = {
    "init": api_init, "css": api_css, "status": api_status,
    "profile/load": api_profile_load, "profile/save": api_profile_save, "profile/delete": api_profile_delete,
    "profile/import": api_profile_import, "profile/export": api_profile_export,
    "choose_dir": api_choose_dir, "choose_original": api_choose_original, "stop": api_stop, "apply": api_apply, "restore": api_restore,
    "dismiss_notice": api_dismiss_notice, "start": api_start, "open_dir": api_open_dir, "open_url": api_open_url,
    "tray/status": api_tray_status, "tray/set": api_tray_set,
}


# ---------------- HTTP ----------------
class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_POST(self):
        if not self.path.startswith("/api/"):
            return self._send(404, "", "text/plain")
        if self.headers.get("X-Token") != TOKEN:
            return self._send(403, "", "text/plain")
        fn = API.get(self.path[5:])
        if not fn:
            return self._send(404, "", "text/plain")
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            self._json(dict(ok=True, data=fn(body)))
        except AssetError as e:
            self._json(dict(ok=False, error=str(e)))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._json(dict(ok=False, error=f"Unerwarteter Fehler: {e}"))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            html = open(os.path.join(UI_DIR, "index.html"), encoding="utf-8").read()
            return self._send(200, html.replace("__TOKEN__", TOKEN), "text/html; charset=utf-8")
        if path.startswith("/ui/"):
            p = os.path.normpath(os.path.join(UI_DIR, path[4:]))
            if p.startswith(UI_DIR) and os.path.isfile(p):
                return self._send(200, open(p, "rb").read(), mimetypes.guess_type(p)[0] or "application/octet-stream")
            return self._send(404, "", "text/plain")
        if path == "/kc/overlay.html":
            return self._kercom("/overlay.html")
        if path.startswith("/assets/"):
            return self._kercom(path)
        self._send(404, "", "text/plain")

    def _kercom(self, key):
        """Dateien aus der KerCom-EXE für die Vorschau."""
        try:
            exe = S.preview_exe()
            if key == "/overlay.html":
                html = exe.get(key).decode("utf-8")
                html = html.replace("<head>", '<head><script src="/ui/mock.js"></script>', 1)
                html = html.replace("</head>", '<style>html,body{background:transparent!important}</style>'
                                    '<style id="kp-theme"></style></head>', 1)
                return self._send(200, html, "text/html; charset=utf-8")
            data = exe.get(key)
            if re.fullmatch(OVERLAY_CSS, key):
                data = data.decode("utf-8").split(theme.MARKER)[0].encode("utf-8")
            ctype = mimetypes.guess_type(key)[0] or "application/octet-stream"
            if key.endswith(".js"):
                ctype = "text/javascript"
            return self._send(200, data, ctype)
        except KeyError:
            return self._send(404, "", "text/plain")
        except AssetError as e:
            return self._send(404, str(e), "text/plain")

    def log_message(self, *a):
        pass


def serve(port=0):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd.server_address[1]


def main():
    if "--browser" in sys.argv:
        port = serve(int(os.environ.get("KP_PORT", "8766")))
        print(f"{APP_NAME}: http://127.0.0.1:{port}/")
        threading.Event().wait()
        return
    import webview
    port = serve()
    S.window = webview.create_window(f"{APP_NAME} {APP_VERSION}", f"http://127.0.0.1:{port}/",
                                     width=1400, height=860, min_size=(1100, 680), background_color="#15171a")
    webview.start()


if __name__ == "__main__":
    main()
