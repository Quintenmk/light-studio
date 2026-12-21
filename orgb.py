"""Minimal OpenRGB SDK client (protocol 3) plus a helper to run the local server."""
import socket
import struct
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXE = HERE / "openrgb" / "OpenRGB Windows 64-bit" / "OpenRGB.exe"
HOST, PORT, PROTOCOL = "127.0.0.1", 6742, 3

COUNT, DATA, VERSION, NAME = 0, 1, 40, 50
UPDATE_LEDS, SET_CUSTOM_MODE = 1050, 1100


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def get(self, fmt):
        values = struct.unpack_from("<" + fmt, self.data, self.pos)
        self.pos += struct.calcsize("<" + fmt)
        return values[0] if len(values) == 1 else values

    def text(self):
        size = self.get("H")
        raw = self.data[self.pos:self.pos + size]
        self.pos += size
        return raw.rstrip(b"\0").decode("utf-8", "replace")


class Device:
    def __init__(self, index, data):
        r = Reader(data)
        r.get("Ii")  # data size, device type
        self.index, self.name = index, r.text()
        for _ in range(5):  # vendor, description, version, serial, location
            r.text()
        mode_count, self.active_mode = r.get("H"), r.get("i")
        self.modes = []
        for _ in range(mode_count):
            self.modes.append(r.text())
            r.get("12I")
            colors = r.get("H")  # read first: get() moves r.pos
            r.pos += 4 * colors
        self.zones = []
        for _ in range(r.get("H")):
            name = r.text()
            _type, _min, _max, leds = r.get("4I")
            matrix = r.get("H")  # key matrix
            r.pos += matrix
            self.zones.append((name, leds))
        self.leds = []
        for _ in range(r.get("H")):
            self.leds.append(r.text())
            r.get("I")


class Client:
    def __init__(self, name="Screen Sync"):
        self.sock = socket.create_connection((HOST, PORT), timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.send(0, VERSION, struct.pack("<I", PROTOCOL))
        self.receive(VERSION)
        self.send(0, NAME, name.encode() + b"\0")

    def send(self, device, packet, body=b""):
        self.sock.sendall(struct.pack("<4sIII", b"ORGB", device, packet, len(body)) + body)

    def _exact(self, size):
        out = bytearray()
        while len(out) < size:
            chunk = self.sock.recv(size - len(out))
            if not chunk:
                raise ConnectionError("OpenRGB closed the connection")
            out += chunk
        return bytes(out)

    def receive(self, wanted):
        while True:  # skip unsolicited notifications
            _magic, _device, packet, size = struct.unpack("<4sIII", self._exact(16))
            body = self._exact(size)
            if packet == wanted:
                return body

    def devices(self):
        self.send(0, COUNT)
        count = struct.unpack_from("<I", self.receive(COUNT))[0]
        found = []
        for i in range(count):
            self.send(i, DATA, struct.pack("<I", PROTOCOL))
            found.append(Device(i, self.receive(DATA)))
        return found

    def direct(self, device):
        self.send(device.index, SET_CUSTOM_MODE)

    def colors(self, device, rgb):
        """rgb: one (r, g, b) tuple per LED."""
        body = struct.pack("<H", len(rgb)) + b"".join(bytes((r, g, b, 0)) for r, g, b in rgb)
        self.send(device.index, UPDATE_LEDS, struct.pack("<I", len(body) + 4) + body)

    def close(self):
        self.sock.close()


def start_server():
    return subprocess.Popen(
        [str(EXE), "--config", str(HERE / "openrgb-config"), "--noautoconnect",
         "--server", "--server-host", HOST, "--server-port", str(PORT)],
        cwd=EXE.parent, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW)


def connect(names, timeout=30):
    """Wait until the server is up and every named device is detected."""
    deadline = time.monotonic() + timeout
    missing = list(names)
    while time.monotonic() < deadline:
        client = None
        try:
            client = Client()
            found = {d.name: d for d in client.devices() if d.name in names}
            missing = [n for n in names if n not in found]
            if not missing:
                return client, [found[n] for n in names]
        except OSError:
            pass
        if client:
            client.close()
        time.sleep(1)
    raise TimeoutError(f"OpenRGB not ready; missing: {missing}")
