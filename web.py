"""The window: a small server that only answers this PC, and an Edge window without browser buttons."""
import json
import os
import secrets
import subprocess
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import paths

UI = paths.HERE / "ui"
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}
FPS = 30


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
        if url.path == "/events":
            if self._mine(parse_qs(url.query).get("key", [""])[0]):
                return self._events()
            return self._reply(403)
        if url.path == "/ping":
            return self._reply(200 if self._mine(parse_qs(url.query).get("key", [""])[0]) else 403)
        file = UI / ("index.html" if url.path == "/" else Path(url.path).name)
        if self.headers.get("Host") != self.server.window.host or not file.is_file():
            return self._reply(404)
        return self._reply(200, file.read_bytes(), TYPES.get(file.suffix, "application/octet-stream"))

    def do_POST(self):
        body = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1 << 20))
        if self.path != "/do" or not self._mine(self.headers.get("X-Key")):
            return self._reply(403)
        try:
            asked = json.loads(body)
            answer = self.server.window.app.do(asked.pop("action"), asked)
        except Exception as error:  # noqa: BLE001 - shown in the window instead of lost
            answer = {"error": f"{type(error).__name__}: {error}"}
        return self._reply(200, json.dumps(answer or {}).encode(), "application/json")

    def _events(self):
        """Everything the page shows: the state when it changes, and the colors 30 times a second."""
        window, app = self.server.window, self.server.window.app
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True
        window.viewers += 1
        last, checked, version = None, 0.0, None
        try:
            while not window.closing.is_set():
                began = time.monotonic()
                if began - checked > 0.15 or version != app.hub.version:
                    checked, version = began, app.hub.version
                    state = json.dumps(app.state())
                    if state != last:
                        last = state
                        self.wfile.write(f"event: state\ndata: {state}\n\n".encode())
                self.wfile.write(f"data: {app.frame()}\n\n".encode())
                self.wfile.flush()
                time.sleep(max(0.002, 1 / FPS - (time.monotonic() - began)))
        except OSError:
            pass  # the page went away
        finally:
            window.viewers -= 1
            window.left_at = time.monotonic()


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *_args):
        pass


class Window:
    def __init__(self, app, folder):
        self.app, self.folder = app, folder
        self.key = secrets.token_urlsafe(24)
        self.server = Server(("127.0.0.1", 0), Handler)
        self.server.window = self
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.address = f"http://{self.host}/?key={self.key}"
        self.viewers, self.left_at = 0, None
        self.closing, self.browser = threading.Event(), None
        app.window = self

    @staticmethod
    def already_open(folder):
        """A second start only brings back the window of the first."""
        open_now = paths.read_json(folder / "open.json")
        if not open_now:
            return False
        try:
            address = str(open_now["address"])
            if not address.startswith("http://127.0.0.1:"):
                return False
            urllib.request.urlopen(address.replace("/?", "/ping?"), timeout=2).close()
        except (OSError, KeyError, ValueError):
            return False
        Window._show(address, folder)
        return True

    @staticmethod
    def _show(address, folder):
        for root in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            edge = Path(os.environ.get(root, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if edge.is_file():
                return subprocess.Popen([str(edge), f"--app={address}", f"--user-data-dir={folder / 'window'}",
                                         "--window-size=1280,900", "--no-first-run", "--no-default-browser-check",
                                         "--disable-background-timer-throttling", "--disable-sync"])
        webbrowser.open(address)
        return None

    def run(self, show=True, patience=5.0):
        """Until the window is closed. A reload may take a moment, so wait a little before giving up."""
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        if show:
            paths.write_json(self.folder / "open.json", {"address": self.address})
            self.browser = self._show(self.address, self.folder)
        else:
            print(self.address, flush=True)
        while not self.closing.wait(0.25):
            if show and self.viewers == 0 and self.left_at and time.monotonic() - self.left_at > patience:
                break
        self.closing.set()
        time.sleep(0.2)
        self.server.shutdown()
        if show:
            (self.folder / "open.json").unlink(missing_ok=True)
            if self.browser and self.browser.poll() is None:
                self.browser.terminate()
