"""Light Studio's place in Windows: the icon next to the clock, its window, and starting along with Windows."""
import ctypes as C
import sys
import threading
import winreg
from ctypes import wintypes as W
from pathlib import Path

import paths

ICON = paths.HERE / "ui" / "icon.ico"
RUN, ENTRY = r"Software\Microsoft\Windows\CurrentVersion\Run", "Light Studio"
CLICKED, LEAVE = 0x8001, 0x8002  # our own messages
ADD, MODIFY, DELETE, SET_VERSION = 0, 1, 2, 4
SELECT, KEY_SELECT, CONTEXT_MENU, END_SESSION = 0x400, 0x401, 0x7B, 0x16

user, shell, kernel = C.WinDLL("user32", use_last_error=True), C.WinDLL("shell32"), C.WinDLL("kernel32")
PROC = C.WINFUNCTYPE(C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
EACH = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


class WindowClass(C.Structure):
    _fields_ = [("style", W.UINT), ("proc", PROC), ("extra", C.c_int), ("extra_window", C.c_int), ("module", W.HANDLE),
                ("icon", W.HANDLE), ("cursor", W.HANDLE), ("brush", W.HANDLE), ("menu", W.LPCWSTR), ("name", W.LPCWSTR)]


class IconData(C.Structure):
    _fields_ = [("size", W.DWORD), ("window", W.HWND), ("id", W.UINT), ("flags", W.UINT), ("message", W.UINT),
                ("icon", W.HANDLE), ("tip", W.WCHAR * 128), ("state", W.DWORD), ("state_mask", W.DWORD),
                ("text", W.WCHAR * 256), ("version", W.UINT), ("title", W.WCHAR * 64), ("text_flags", W.DWORD),
                ("guid", C.c_ubyte * 16), ("big_icon", W.HANDLE)]


for function, result, *takes in (
        (user.DefWindowProcW, C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM),
        (user.RegisterClassW, W.ATOM, C.POINTER(WindowClass)),
        (user.CreateWindowExW, W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, *[C.c_int] * 4, W.HWND, W.HMENU, W.HANDLE, C.c_void_p),
        (user.LoadImageW, W.HANDLE, W.HANDLE, W.LPCWSTR, W.UINT, C.c_int, C.c_int, W.UINT),
        (user.PostMessageW, W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM),
        (user.GetMessageW, C.c_int, C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT),
        (user.DispatchMessageW, C.c_ssize_t, C.POINTER(W.MSG)),
        (user.CreatePopupMenu, W.HMENU),
        (user.AppendMenuW, W.BOOL, W.HMENU, W.UINT, C.c_size_t, W.LPCWSTR),
        (user.SetMenuDefaultItem, W.BOOL, W.HMENU, W.UINT, W.UINT),
        (user.TrackPopupMenu, C.c_int, W.HMENU, W.UINT, C.c_int, C.c_int, C.c_int, W.HWND, C.c_void_p),
        (user.DestroyMenu, W.BOOL, W.HMENU),
        (user.DestroyWindow, W.BOOL, W.HWND),
        (user.SetForegroundWindow, W.BOOL, W.HWND),
        (user.EnumWindows, W.BOOL, EACH, W.LPARAM),
        (user.GetWindowTextW, C.c_int, W.HWND, W.LPWSTR, C.c_int),
        (user.GetClassNameW, C.c_int, W.HWND, W.LPWSTR, C.c_int),
        (user.GetWindowThreadProcessId, W.DWORD, W.HWND, C.POINTER(W.DWORD)),
        (user.SendMessageTimeoutW, C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT, W.UINT, C.c_void_p),
        (user.IsWindowVisible, W.BOOL, W.HWND),
        (user.IsIconic, W.BOOL, W.HWND),
        (user.ShowWindow, W.BOOL, W.HWND, C.c_int),
        (shell.Shell_NotifyIconW, W.BOOL, W.DWORD, C.POINTER(IconData)),
        (kernel.OpenProcess, W.HANDLE, W.DWORD, W.BOOL, W.DWORD),
        (kernel.WaitForSingleObject, W.DWORD, W.HANDLE, W.DWORD),
        (kernel.CloseHandle, W.BOOL, W.HANDLE),
        (kernel.GetModuleHandleW, W.HANDLE, W.LPCWSTR)):
    function.restype, function.argtypes = result, takes


class Tray:
    """The icon next to the clock, in its own thread.

    menu():   its lines as (text, what it does, ticked), or None for a divider. A click does the first.
    about():  what it says when you point at it.
    leave():  Windows is shutting down, or another version takes over; return only when everything is put away.
    """
    NAME = "LightStudioTray"  # how versions find each other: keep it

    def __init__(self, menu, about, leave):
        self.menu, self.about, self.leave = menu, about, leave
        self.there, self.window, self.icon, self.tip = False, None, None, ""
        self.leaving = False  # its thread is waiting until everything is put away
        ready = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(ready,), name="Tray", daemon=True)
        self.thread.start()
        ready.wait(5)

    def _data(self, flags=0, **values):
        data = IconData(size=C.sizeof(IconData), window=self.window, id=1, flags=flags, **values)
        return data

    def _add(self):
        """Also needed again after the taskbar itself restarts."""
        self.tip = self.about()[:127]
        self.there = bool(shell.Shell_NotifyIconW(ADD, self._data(0x87, message=CLICKED, icon=self.icon, tip=self.tip)))
        if self.there:
            shell.Shell_NotifyIconW(SET_VERSION, self._data(version=4))

    def refresh(self):
        """Call now and then: keeps what the icon says up to date, and adds it once there is a taskbar."""
        if not self.there:
            self._add()
        elif self.about()[:127] != self.tip:
            self.tip = self.about()[:127]
            shell.Shell_NotifyIconW(MODIFY, self._data(0x84, tip=self.tip))

    def say(self, title, text):
        """A message from Windows itself, for when there is no window to say it in."""
        shell.Shell_NotifyIconW(MODIFY, self._data(0x10, title=title[:63], text=text[:255], text_flags=0x4 | 0x10,
                                                   big_icon=self.icon))

    def close(self):
        shell.Shell_NotifyIconW(DELETE, self._data())
        self.there = False
        if self.window and not self.leaving:
            user.PostMessageW(self.window, LEAVE, 0, 0)
            self.thread.join(2)

    # ---- in the icon's own thread ----
    def _run(self, ready):
        try:
            self.proc = PROC(self._message)  # kept here: Windows calls it for as long as the window exists
            module, name = kernel.GetModuleHandleW(None), f"{self.NAME}{id(self)}"
            user.RegisterClassW(WindowClass(proc=self.proc, module=module, name=name))
            self.window = user.CreateWindowExW(0, name, name, 0, 0, 0, 0, 0, None, None, module, None)
            self.restarted = user.RegisterWindowMessageW("TaskbarCreated")
            self.icon = user.LoadImageW(None, str(ICON), 1, user.GetSystemMetrics(49), user.GetSystemMetrics(50), 0x10)
            self._add()
        finally:
            ready.set()
        message = W.MSG()
        while user.GetMessageW(message, None, 0, 0) > 0:
            user.DispatchMessageW(message)

    def _message(self, window, message, w, l):  # noqa: E741 - Windows' own names
        if message == CLICKED:
            what = l & 0xFFFF
            if what in (SELECT, KEY_SELECT):
                self._do(self.menu()[0])
            elif what == CONTEXT_MENU:
                self._open_menu(C.c_short(w & 0xFFFF).value, C.c_short(w >> 16 & 0xFFFF).value)
            return 0
        if message == END_SESSION and w:
            self.leaving = True
            self.leave()
            return 0
        if message == LEAVE:
            user.DestroyWindow(window)
            user.PostQuitMessage(0)
            return 0
        if message == getattr(self, "restarted", None):
            self._add()
        return user.DefWindowProcW(window, message, w, l)

    @staticmethod
    def _do(item):
        threading.Thread(target=item[1], daemon=True).start()

    def _open_menu(self, x, y):
        menu, items = user.CreatePopupMenu(), self.menu()
        for number, item in enumerate(items, 1):
            if item:
                user.AppendMenuW(menu, 0x8 if item[2] else 0, number, item[0].replace("&", "&&"))
            else:
                user.AppendMenuW(menu, 0x800, 0, None)
        user.SetMenuDefaultItem(menu, 1, 0)
        user.SetForegroundWindow(self.window)  # without this the menu stays when you click somewhere else
        chosen = user.TrackPopupMenu(menu, 0x102, x, y, 0, self.window, None)
        user.PostMessageW(self.window, 0, 0, 0)
        user.DestroyMenu(menu)
        if chosen:
            self._do(items[chosen - 1])


def bring_forward(title):
    """Show an open window with exactly this title. False if there is none."""
    found = []

    @EACH
    def look(window, _):
        text, kind = C.create_unicode_buffer(200), C.create_unicode_buffer(60)
        user.GetWindowTextW(window, text, 200)
        user.GetClassNameW(window, kind, 60)  # a browser: a folder can be called Light Studio too
        if text.value == title and kind.value.startswith("Chrome_") and user.IsWindowVisible(window):
            found.append(window)
        return True
    user.EnumWindows(look, 0)
    for window in found[:1]:
        if user.IsIconic(window):
            user.ShowWindow(window, 9)
        user.SetForegroundWindow(window)
    return bool(found)


def take_over(name=Tray.NAME, patience=10):
    """Let any other Light Studio give the lights back and quit, the way it does when Windows shuts down. This is how
    a new version takes the place of the old one. False if one is still there afterwards."""
    others = []

    @EACH
    def look(window, _):
        kind, process = C.create_unicode_buffer(60), W.DWORD()
        user.GetClassNameW(window, kind, 60)
        user.GetWindowThreadProcessId(window, process)
        if kind.value.startswith(name) and process.value != kernel.GetCurrentProcessId():
            others.append((window, process.value))
        return True
    user.EnumWindows(look, 0)
    gone = True
    for window, process in others:
        handle = kernel.OpenProcess(0x100000, False, process)  # only to see when it is gone
        user.SendMessageTimeoutW(window, END_SESSION, 1, 0, 2, 6000, None)
        if handle:
            gone = kernel.WaitForSingleObject(handle, int(patience * 1000)) == 0 and gone
            kernel.CloseHandle(handle)
    return gone


# ---- starting along with Windows ------------------------------------------------------------
def command():
    """What Windows starts: this version, straight to its place next to the clock."""
    quiet = Path(sys.executable).with_name("pythonw.exe")
    return f'"{quiet if quiet.exists() else sys.executable}" "{paths.HERE / "light_studio.py"}" --background'


def starts_along():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return winreg.QueryValueEx(key, ENTRY)[0] == command()
    except OSError:
        return False


def start_along(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if on:
            winreg.SetValueEx(key, ENTRY, 0, winreg.REG_SZ, command())
        elif starts_along():  # leave another version's entry alone
            winreg.DeleteValue(key, ENTRY)
