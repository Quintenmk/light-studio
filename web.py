"""The window: a small server that only answers this PC, an Edge window without browser buttons, and when to quit."""
import http.client
import json
import os
import secrets
import subprocess
import threading
import time
import urllib.request
import webbrowser
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import desktop
import paths

TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}
# The page as it was when this program started: an update while it runs may not change only half of it
PAGE = {file.relative_to(paths.HERE / "ui").as_posix(): file.read_bytes() for file in (paths.HERE / "ui").rglob("*")
        if file.suffix in TYPES}
MINE = paths.DATA / "pictures.js"  # pictures from your own photos, like stickers on your PC; they never leave this PC
PAGE["3d/pictures.js"] = MINE.read_bytes() if MINE.exists() else b""
# Which program this is. After an update, or a step back to an earlier version, the files say something else
MADE = zlib.crc32(b"".join([file.read_bytes() for file in sorted([*paths.HERE.glob("*.py"), *paths.HERE.glob("calm/*.py")])] +
                           [PAGE[name] for name in sorted(PAGE)]))
FPS = 30
HELLO = b"Light Studio"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def _mine(self, key):
        """Only our own page may use this: it knows the key, and asks for this exact address."""
        window = self.server.window
        return self.headers.get("Host") == window.host and secrets.compare_digest(key or "", window.key)

    def _reply(self, code, body=b"", kind="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/events", "/ping"):
            asked = parse_qs(url.query)
            if not self._mine(asked.get("key", [""])[0]):
                return self._reply(403)
            return self._events(asked.get("page", [""])[0]) if url.path == "/events" else self._reply(200, HELLO)
        name = "index.html" if url.path == "/" else url.path[1:]
        if self.headers.get("Host") != self.server.window.host or name not in PAGE:
            return self._reply(404)
        return self._reply(200, PAGE[name], TYPES.get(Path(name).suffix, "application/octet-stream"))

    def do_POST(self):
        body = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1 << 20))
        if self.path != "/do" or not self._mine(self.headers.get("X-Key")):
            return self._reply(403)
        try:
            asked = json.loads(body)
            answer = self.server.window.app.do(asked.pop("action"), asked)
        except Exception as error:  # noqa: BLE001 - shown in the window instead of lost
            paths.note(error)
            answer = {"error": f"{type(error).__name__}: {error}"}
        return self._reply(200, json.dumps(answer or {}).encode(), "application/json")

    def _trouble(self, error):
        return (f"Light Studio can't show your desk right now ({type(error).__name__}: {error}). It keeps trying. "
                f"What went wrong is written down in {self.server.window.folder / 'errors.txt'}")

    def _events(self, page):
        """Everything the page shows: the state when it changes, and the colors 30 times a second."""
        window, app = self.server.window, self.server.window.app
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True
        me, last, checked, version, failed = object(), None, 0.0, None, 0
        window.viewers.add(me)
        try:
            self.wfile.write(b"retry: 500\n\n")  # ms until the page comes back after a hiccup
            while not window.closing.is_set():
                began, text, pause = time.perf_counter(), "", 1 / FPS
                try:
                    if began - checked > 0.15 or version != app.hub.version:
                        checked, version = began, app.hub.version
                        state, failed = json.dumps(app.state()), 0
                        if state != last:
                            last, text = state, f"event: state\ndata: {state}\n\n"
                    if page in window.hidden:
                        pause = 0.25
                    else:
                        text += f"data: {app.frame()}\n\n"
                except Exception as error:  # noqa: BLE001 - one picture that fails must not close the window
                    paths.note(error)
                    pause, failed = 0.25, failed + 1
                    if failed == 4:  # nothing to show for a second: say so
                        last, text = None, f"event: trouble\ndata: {json.dumps(self._trouble(error))}\n\n"
                self.wfile.write((text or ":\n\n").encode())  # always something, to notice that the page is gone
                self.wfile.flush()
                time.sleep(max(0.002, pause - (time.perf_counter() - began)))
            self.wfile.write(b"event: bye\ndata:\n\n")
        except OSError:
            pass  # the page went away
        finally:
            window.viewers.discard(me)
            window.hidden.discard(page)
            window.left_at = time.perf_counter()


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *_args):
        pass


class Window:
    """The page, the window that shows it, and the icon next to the clock."""
    TITLE = "Light Studio"  # the same as in ui/index.html

    def __init__(self, app, folder):
        self.app, self.folder = app, folder
        self.key = secrets.token_urlsafe(24)
        self.server = Server(("127.0.0.1", 0), Handler)
        self.server.window = self
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.address = f"http://{self.host}/?key={self.key}"
        self.viewers, self.hidden = set(), set()  # connected pages; and those nobody can see now
        self.left_at, self.opened_at = None, -10.0
        self.closing, self.closed = threading.Event(), threading.Event()
        self.browsers, self.tray = [], None
        app.window = self

    # ---- opening ----
    @staticmethod
    def already_open(folder, show=True):
        """A second start only brings back the window of the first, unless that one is another version."""
        open_now = paths.read_json(folder / "open.json")
        if not open_now or open_now.get("made") != MADE:
            return False
        try:
            address = str(open_now["address"])
            if not address.startswith("http://127.0.0.1:"):
                return False
            with urllib.request.urlopen(address.replace("/?", "/ping?"), timeout=2) as reply:
                if reply.read(100) != HELLO:  # another program has that number now
                    return False
        except (OSError, KeyError, ValueError, http.client.HTTPException):
            return False
        if show and not desktop.bring_forward(Window.TITLE):
            Window._show(address, folder)
        return True

    @staticmethod
    def _show(address, folder):
        for root in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            edge = Path(os.environ.get(root, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if edge.is_file():
                return subprocess.Popen([str(edge), f"--app={address}", f"--user-data-dir={folder / 'window'}",
                                         "--window-size=1280,900", "--no-first-run", "--no-default-browser-check",
                                         "--disable-background-mode", "--disable-sync"])
        webbrowser.open(address)
        return None

    def open(self):
        """Bring the window back, or open a new one."""
        if self.viewers and desktop.bring_forward(self.TITLE):
            return
        if time.perf_counter() - self.opened_at > 4:  # a double click must not open two
            self.opened_at = time.perf_counter()
            self.browsers.append(self._show(self.address, self.folder))

    # ---- the icon next to the clock ----
    def menu(self):
        hub, lit = self.app.hub, self.app.hub.lit or self.app.starting
        environments = [(name, lambda name=name: self.app.do("open", {"name": name}), name == hub.store.current)
                        for name in list(hub.store.environments)]
        return [("Open Light Studio", self.open, False), None,
                ("Stop lights" if lit else "Start lights", self.switch, False), None,
                *([*environments, None] if len(environments) > 1 else []),
                ("Quit", self.closing.set, False)]

    def switch(self):
        """Lights on or off, from the icon."""
        answer = self.app.do("stop" if self.app.hub.lit or self.app.starting else "start", {})
        if answer and self.tray:
            self.tray.say("The lights stay off", answer["error"])

    def about(self):
        hub = self.app.hub
        return f"{self.TITLE}: lights {'on' if hub.lit else 'off'} ({hub.store.current})"

    def leave(self):
        """Windows is shutting down: give the lights back first."""
        self.closing.set()
        self.closed.wait(4)

    # ---- running ----
    def _stays(self):
        """The window is closed. Carry on without it?"""
        app = self.app
        if not (app.hub.store.stay and (app.hub.lit or app.starting) and self.tray and self.tray.there):
            return False
        if not app.hub.store.told:
            app.hub.store.told = True
            app.changed()
            self.tray.say("Your lights stay on", "Light Studio is still here, next to the clock (perhaps behind the ^ "
                                                 "arrow). Click its icon to open it, or right-click to stop the lights "
                                                 "or quit.")
        return True

    def run(self, show=True, background=False, patience=5.0, tray=desktop.Tray):
        """Until you quit, or close the window while the lights are off. A reload may take a moment, so wait
        a little before deciding that the window is closed."""
        threading.Thread(target=self.server.serve_forever, args=(0.1,), daemon=True).start()
        if show:
            paths.write_json(self.folder / "open.json", {"address": self.address, "made": MADE})
            self.tray = tray(self.menu, self.about, self.leave)
            if not background:
                self.left_at = time.perf_counter() + 60  # the browser may need a while, but not forever
                self.open()
        else:
            print(self.address, flush=True)
        while not self.closing.wait(0.25):
            if not show:
                continue
            self.tray.refresh()
            if not self.viewers and self.left_at and time.perf_counter() - self.left_at > patience:
                self.left_at = None
                if not self._stays():
                    break
        self.closing.set()
        time.sleep(0.3)  # the page closes itself
        self.server.shutdown()
        if show:
            self.tray.close()
            (self.folder / "open.json").unlink(missing_ok=True)
            for browser in self.browsers:
                if browser and browser.poll() is None:
                    browser.terminate()
