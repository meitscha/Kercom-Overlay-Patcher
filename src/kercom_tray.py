"""KerCom SysTray: legt KerCom in den Infobereich (neben der Uhr).

Ein kleiner Begleiter, KerCom selbst bleibt unverändert:
* läuft unsichtbar im Hintergrund (auf Wunsch ab Windows-Start),
* sobald KerCom startet – egal wie –, kommt das Hauptfenster in den Infobereich,
* Minimieren (_) legt es ebenfalls dorthin statt in die Taskleiste,
* Klick auf das Symbol zeigt/versteckt KerCom, Rechtsklick öffnet ein Menü,
* das Overlay-Fenster wird nie angefasst,
* X beendet KerCom wie gewohnt; der Begleiter wartet auf den nächsten Start.

Nur Windows-Bordmittel (ctypes), keine Zusatzpakete.
"""
import ctypes
import ctypes.wintypes as w
import os
import subprocess
import sys
import time

TARGET_EXE = os.environ.get("KP_TRAY_TARGET_EXE", "kercom.exe").lower()   # zum Testen umstellbar
MAIN_TITLE = os.environ.get("KP_TRAY_TARGET_TITLE", "KerCom")
MAIN_CLASS = os.environ.get("KP_TRAY_TARGET_CLASS", "Tauri Window")
WND_CLASS = "KerComTrayWnd"
MUTEX = "Local\\KerComTray"

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
ENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
TIMERPROC = ctypes.WINFUNCTYPE(None, w.HWND, w.UINT, ctypes.c_size_t, w.DWORD)

WM_DESTROY, WM_CLOSE, WM_COMMAND, WM_TIMER = 0x0002, 0x0010, 0x0111, 0x0113
WM_LBUTTONUP, WM_RBUTTONUP, WM_APP = 0x0202, 0x0205, 0x8000
WM_TRAY = WM_APP + 1
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
SW_HIDE, SW_SHOW, SW_RESTORE = 0, 5, 9
MF_STRING, MF_SEPARATOR, MF_GRAYED = 0, 0x800, 1
TPM_RIGHTBUTTON, TPM_RETURNCMD = 0x2, 0x100
CMD_TOGGLE, CMD_QUIT_KERCOM, CMD_QUIT_TRAY, CMD_OFF = 1, 2, 3, 4
TIMER_ID = 1


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", w.HINSTANCE), ("hIcon", w.HICON), ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH),
                ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT),
                ("uCallbackMessage", w.UINT), ("hIcon", w.HICON), ("szTip", w.WCHAR * 128),
                ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256),
                ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", w.HICON)]


user32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.restype = w.HWND
user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterWindowMessageW.argtypes = [w.LPCWSTR]
user32.FindWindowW.restype = w.HWND
user32.FindWindowW.argtypes = [w.LPCWSTR, w.LPCWSTR]
user32.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.SetTimer.argtypes = [w.HWND, ctypes.c_size_t, w.UINT, w.LPVOID]
user32.SetTimer.restype = ctypes.c_size_t
user32.CreatePopupMenu.restype = w.HMENU
user32.AppendMenuW.argtypes = [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]
user32.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID]
user32.DestroyMenu.argtypes = [w.HMENU]
user32.LoadIconW.restype = w.HICON
user32.LoadIconW.argtypes = [w.HINSTANCE, w.LPVOID]
user32.EnumWindows.argtypes = [ENUMPROC, w.LPARAM]
user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
user32.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
user32.IsWindow.argtypes = [w.HWND]
user32.IsWindowVisible.argtypes = [w.HWND]
user32.IsIconic.argtypes = [w.HWND]
user32.SetForegroundWindow.argtypes = [w.HWND]
user32.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
user32.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
user32.DestroyWindow.argtypes = [w.HWND]
shell32.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.ExtractIconExW.argtypes = [w.LPCWSTR, ctypes.c_int, ctypes.POINTER(w.HICON), ctypes.POINTER(w.HICON), w.UINT]
kernel32.OpenProcess.restype = w.HANDLE
kernel32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
kernel32.CloseHandle.argtypes = [w.HANDLE]
kernel32.CreateMutexW.restype = w.HANDLE
kernel32.CreateMutexW.argtypes = [w.LPVOID, w.BOOL, w.LPCWSTR]
kernel32.GetModuleHandleW.restype = w.HMODULE
kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]


def kercom_exe_path():
    return os.environ.get("KP_TRAY_TARGET_PATH") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "KerCom", "kercom.exe")


def _process_exe(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = w.DWORD(1024)
        return buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        kernel32.CloseHandle(h)


def find_main_window():
    """Hauptfenster von KerCom (nicht das Overlay) – oder None."""
    found = []

    def cb(hwnd, _):
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, 256)
        if title.value != MAIN_TITLE:
            return True
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        if cls.value != MAIN_CLASS:
            return True
        pid = w.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if os.path.basename(_process_exe(pid.value)).lower() == TARGET_EXE:
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(ENUMPROC(cb), 0)
    return found[0] if found else None


def tray_running():
    return bool(user32.FindWindowW(WND_CLASS, None))


def stop_tray():
    """Laufenden Begleiter beenden (KerCom wird dabei wieder sichtbar)."""
    h = user32.FindWindowW(WND_CLASS, None)
    if h:
        user32.PostMessageW(h, WM_COMMAND, CMD_QUIT_TRAY, 0)
        for _ in range(30):
            if not tray_running():
                break
            time.sleep(0.1)
    return bool(h)


class Tray:
    """Wacht im Hintergrund. Jedes neu erscheinende KerCom-Hauptfenster kommt in den Infobereich.
    Das Symbol ist nur zu sehen, solange KerCom läuft."""

    def __init__(self):
        self.main = None            # aktuelles Hauptfenster von KerCom
        self.pending_hide = False   # neues Fenster: verstecken, sobald es sichtbar wird
        self.icon_shown = False
        self._wndproc = WNDPROC(self._proc)   # Referenz halten
        self.taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW(lpfnWndProc=self._wndproc, hInstance=hinst, lpszClassName=WND_CLASS)
        user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(0, WND_CLASS, "KerCom SysTray", 0, 0, 0, 0, 0, None, None, hinst, None)
        self.icon = self._load_icon()
        self.nid = NOTIFYICONDATAW(cbSize=ctypes.sizeof(NOTIFYICONDATAW), hWnd=self.hwnd, uID=1,
                                   uFlags=NIF_MESSAGE | NIF_ICON | NIF_TIP, uCallbackMessage=WM_TRAY, hIcon=self.icon)
        self.nid.szTip = "KerCom"
        user32.SetTimer(self.hwnd, TIMER_ID, 300, None)
        self.tick()

    def _load_icon(self):
        small = w.HICON()
        try:
            if shell32.ExtractIconExW(kercom_exe_path(), 0, None, ctypes.byref(small), 1) and small:
                return small
        except OSError:
            pass
        return user32.LoadIconW(None, ctypes.c_void_p(32512))  # IDI_APPLICATION

    def _icon(self, on):
        if on != self.icon_shown:
            shell32.Shell_NotifyIconW(NIM_ADD if on else NIM_DELETE, ctypes.byref(self.nid))
            self.icon_shown = on

    # ---- KerCom-Fenster ----
    def visible(self):
        return bool(self.main and user32.IsWindowVisible(self.main) and not user32.IsIconic(self.main))

    def show(self):
        if self.main:
            self.pending_hide = False
            user32.ShowWindow(self.main, SW_RESTORE)
            user32.SetForegroundWindow(self.main)

    def hide(self):
        if self.main:
            user32.ShowWindow(self.main, SW_HIDE)

    def toggle(self):
        self.hide() if self.visible() else self.show()

    def tick(self):
        if not (self.main and user32.IsWindow(self.main)):
            found = find_main_window()
            if found != self.main:
                self.main = found
                self.pending_hide = bool(found)   # neues KerCom -> gleich in den Infobereich
        if not self.main:
            self._icon(False)
            return
        self._icon(True)
        if user32.IsWindowVisible(self.main):
            if self.pending_hide or user32.IsIconic(self.main):   # neu gestartet oder minimiert
                self.pending_hide = False
                self.hide()

    # ---- Menü ----
    def menu(self):
        m = user32.CreatePopupMenu()
        user32.AppendMenuW(m, MF_STRING, CMD_TOGGLE, "KerCom verstecken" if self.visible() else "KerCom anzeigen")
        user32.AppendMenuW(m, MF_STRING | (0 if self.main else MF_GRAYED), CMD_QUIT_KERCOM, "KerCom beenden")
        user32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(m, MF_STRING, CMD_OFF, "KerCom SysTray ausschalten")
        pt = w.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(m, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, self.hwnd, None)
        user32.DestroyMenu(m)
        if cmd:
            self.command(cmd)

    def command(self, cmd):
        if cmd == CMD_TOGGLE:
            self.toggle()
        elif cmd == CMD_QUIT_KERCOM and self.main:
            user32.PostMessageW(self.main, WM_CLOSE, 0, 0)   # wie Klick auf X
        elif cmd == CMD_OFF:
            set_autostart(False)
            self.quit()
        elif cmd == CMD_QUIT_TRAY:
            self.quit()

    def quit(self):
        if self.main and user32.IsWindow(self.main) and not user32.IsWindowVisible(self.main):
            user32.ShowWindow(self.main, SW_SHOW)
        self._icon(False)
        user32.DestroyWindow(self.hwnd)

    def _proc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TRAY:
                if lparam & 0xFFFF == WM_LBUTTONUP:
                    self.toggle()
                elif lparam & 0xFFFF == WM_RBUTTONUP:
                    self.menu()
                return 0
            if msg == WM_TIMER:
                self.tick()
                return 0
            if msg == WM_COMMAND:
                self.command(wparam & 0xFFFF)
                return 0
            if msg == self.taskbar_created:   # Explorer neu gestartet -> Symbol neu anlegen
                self.icon_shown = False
                self.tick()
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception:  # noqa: BLE001 – ein Fehler darf die Nachrichtenschleife nicht beenden
            pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


# ---------------- Einrichten (vom Patcher aus) ----------------
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "KerCom-Tray"


def install_dir():
    return os.path.join(os.environ.get("LOCALAPPDATA", ""), "KerCom-Patcher")


def command(with_kercom=False):
    """Befehlszeile für den Begleiter. Die EXE wird an einen festen Ort kopiert, damit er auch dann
    funktioniert, wenn der Patcher aus „Downloads“ gestartet und später gelöscht wurde."""
    extra = ["--tray"] + (["--start-kercom"] if with_kercom else [])
    if getattr(sys, "frozen", False):
        os.makedirs(install_dir(), exist_ok=True)
        dst = os.path.join(install_dir(), "KerCom-Tray.exe")
        src = sys.executable
        if os.path.normcase(os.path.abspath(src)) != os.path.normcase(dst):
            same = os.path.isfile(dst) and os.path.getsize(dst) == os.path.getsize(src) \
                and int(os.path.getmtime(dst)) >= int(os.path.getmtime(src))
            if not same:
                stop_tray()   # alte Version beenden, damit sie ersetzt werden kann
                import shutil
                shutil.copy2(src, dst)
        return [dst] + extra
    return [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")] + extra


def start_tray(argv=None):
    if tray_running():
        return True
    subprocess.Popen(argv or command(), close_fds=True, creationflags=0x00000008)  # DETACHED_PROCESS
    for _ in range(50):
        if tray_running():
            return True
        time.sleep(0.1)
    return tray_running()


def autostart_value():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, RUN_NAME)[0]
    except OSError:
        return None


def set_autostart(on, with_kercom=False):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command(with_kercom)))
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


def status():
    v = autostart_value()
    running = tray_running()
    return dict(on=bool(v) or running, running=running, with_kercom=bool(v and "--start-kercom" in v))


def enable(on, with_kercom=False):
    """Der eine Schalter: an = Begleiter jetzt starten und mit Windows starten; aus = beides weg."""
    if on:
        set_autostart(True, with_kercom)
        start_tray(command())
    else:
        set_autostart(False)
        stop_tray()
    return status()


def run(argv=()):
    mutex = kernel32.CreateMutexW(None, False, MUTEX)
    if ctypes.get_last_error() == 183:   # läuft schon
        return 0
    tray = Tray()
    if "--start-kercom" in argv and not tray.main:
        exe = kercom_exe_path()
        if os.path.isfile(exe):
            subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True)
    msg = w.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    kernel32.CloseHandle(mutex)
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
