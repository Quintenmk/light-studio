"""Everything OpenRGB supports: a small SDK client (protocol 3) and the source built on it."""
import select
import socket
import struct
import subprocess
import time

import apex
import paths
from shapes import Light, Unit, extent, keys, ring, strip, underglow
from source import Lost, Source

HOST, PORT, PROTOCOL = "127.0.0.1", 6742, 3
COUNT, DATA, VERSION, NAME, LIST_CHANGED, RESCAN = 0, 1, 40, 50, 100, 140
RESIZE_ZONE, UPDATE_LEDS, SET_CUSTOM_MODE = 1000, 1050, 1100
PER_LED, AUTO_SAVE = 0x20, 0x200  # mode flags: color per light; every change is written to the device's memory
KINDS = ["motherboard", "memory", "graphics card", "cooler", "led strip", "keyboard", "mouse", "mouse mat",
         "headset", "headset stand", "gamepad", "light", "speaker", "virtual", "drive", "case", "microphone",
         "accessory", "keypad"]
EMPTY = 0xFFFFFFFF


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


class Zone:
    def __init__(self, r):
        self.name = r.text()
        self.type, self.least, self.most, self.count = r.get("4I")
        size, at = r.get("H"), r.pos
        self.matrix = None
        if size >= 8:
            height, width = r.get("2I")
            cells = struct.unpack_from(f"<{width * height}I", r.data, r.pos)
            self.matrix = width, height, [None if c == EMPTY else c for c in cells]
        r.pos = at + size


class Device:
    def __init__(self, index, data):
        r = Reader(data)
        _size, kind = r.get("Ii")
        self.index, self.name = index, r.text()
        self.kind = KINDS[kind] if 0 <= kind < len(KINDS) else "other"
        self.vendor, self.about, self.version, self.serial, self.location = (r.text() for _ in range(5))
        mode_count, _active = r.get("H"), r.get("i")
        self.modes = []
        for _ in range(mode_count):
            name, numbers = r.text(), r.get("12I")
            colors = r.get("H")  # read first: get() moves r.pos
            r.pos += 4 * colors
            self.modes.append((name, numbers[1]))
        self.zones = [Zone(r) for _ in range(r.get("H"))]
        self.leds = []
        for _ in range(r.get("H")):
            self.leds.append(r.text())
            r.get("I")

    def live(self):
        """Can it take a stream of colors? Not if it has no such mode, or saves each one to its memory."""
        return any(name.lower() in ("direct", "custom") and flags & PER_LED and not flags & AUTO_SAVE
                   for name, flags in self.modes)


class Client:
    def __init__(self, name="Light Studio", host=HOST, port=PORT):
        self.sock = socket.create_connection((host, port), timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.changed = False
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

    def _packet(self):
        magic, _device, packet, size = struct.unpack("<4sIII", self._exact(16))
        if magic != b"ORGB" or size > 1 << 24:
            raise ConnectionError("unexpected answer from OpenRGB")
        if packet == LIST_CHANGED:
            self.changed = True
        return packet, self._exact(size)

    def receive(self, wanted):
        while True:
            packet, body = self._packet()
            if packet == wanted:
                return body

    def news(self):
        """Has OpenRGB said that devices came or went? Never waits."""
        while select.select([self.sock], [], [], 0)[0]:
            self._packet()
        return self.changed

    def count(self):
        self.send(0, COUNT)
        return struct.unpack_from("<I", self.receive(COUNT))[0]

    def devices(self):
        self.changed = False
        found = []
        for i in range(self.count()):
            self.send(i, DATA, struct.pack("<I", PROTOCOL))
            found.append(Device(i, self.receive(DATA)))
        return found

    def direct(self, index):
        self.send(index, SET_CUSTOM_MODE)

    def resize(self, index, zone, count):
        self.send(index, RESIZE_ZONE, struct.pack("<ii", zone, count))

    def rescan(self):
        self.send(0, RESCAN)

    def colors(self, index, rgb):
        """rgb: one (r, g, b) tuple per LED."""
        body = struct.pack("<H", len(rgb)) + b"".join(bytes((r, g, b, 0)) for r, g, b in rgb)
        self.send(index, UPDATE_LEDS, struct.pack("<I", len(body) + 4) + body)

    def close(self):
        self.sock.close()


# ---- from what OpenRGB reports to shapes ---------------------------------------------
def zone_lights(device, zone):
    if zone.matrix:
        width, height, cells = zone.matrix
        return keys(cells, width, height, zone.count)
    word = zone.name.lower()
    if zone.count >= 4 and (device.kind in ("headset stand", "cooler") or "ring" in word or "fan" in word):
        return ring(zone.count)
    if zone.count > 1 and device.kind == "mouse":
        return underglow(zone.count)
    return strip(zone.count)


def units_of(device, uid):
    """A device is one unit, but every strip you connect yourself (a motherboard header) is its own."""
    live = device.live()
    note = "" if live else "can't show moving effects, so it keeps its own light"
    body, spots, at, out = [], [], 0, []
    for number, zone in enumerate(device.zones):
        if zone.least != zone.most:
            lights = strip(zone.count) if zone.count else []
            out.append(Unit(f"{uid}|zone {number}", f"{device.name}: {zone.name}", "led strip", lights,
                            resizable=zone.most, usable=live and zone.count > 0,
                            note=note or ("" if zone.count else "how many LEDs does this strip have?"),
                            addr=(device.index, len(device.leds), at, zone.count, number)))
        else:
            body.append((zone, zone_lights(device, zone)))
            spots += range(at, at + zone.count)
        at += zone.count
    if not spots:
        if not out:
            out.append(Unit(uid, device.name, device.kind, [], usable=False, note="OpenRGB sees it, but no lights on it"))
        return out
    grid = device.kind in ("keyboard", "keypad") and any(z.matrix for z, _ in body)
    below = max((extent(part)[1] for zone, part in body if zone.matrix), default=0.0)
    lights, extra = [], 0
    single = sum(z.count == 1 for z, _ in body)
    for zone, part in body:
        if grid and not zone.matrix:  # a light bar on a keyboard: in front of the keys
            part = [Light(l.dx, l.dy + below + 1.0, t=l.t) for l in part]
        elif zone.count == 1 and single > 1:  # logo and wheel: next to each other instead of on one spot
            part = [Light((extra - (single - 1) / 2) * -0.8, 0.0)]
            extra += 1
        elif not zone.matrix and len(body) > 1 and part and part[0].angle is None and zone.count > 1 \
                and device.kind != "mouse":  # several strips: below each other
            part = [Light(l.dx, l.dy + extra * 1.0, t=l.t) for l in part]
            extra += 1
        lights += part
    out.insert(0, Unit(uid, device.name, device.kind, lights, grid=grid, usable=live, note=note,
                       addr=(device.index, len(device.leds), spots, None, None)))
    return out


def device_ids(devices):
    """A name for each device that survives a restart: by serial number, or by where it is plugged in."""
    ids = []
    for d in devices:
        base = uid = f"orgb|{d.name}|{d.serial or d.location}"
        number = 2
        while uid in ids:
            uid, number = f"{base}#{number}", number + 1
        ids.append(uid)
    return ids


def server_running():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((HOST, PORT)) == 0


def start_server():
    """Start our own copy of OpenRGB, without a window. Returns None if there is no such program."""
    folder = paths.find(paths.PROGRAM)
    if not folder:
        return None
    config = paths.DATA / "openrgb-config"
    config.mkdir(parents=True, exist_ok=True)
    if apex.present():  # that keyboard needs our own driver; two programs on it would fight
        file = config / "OpenRGB.json"
        data = paths.read_json(file) or {}
        detectors = data.setdefault("Detectors", {}).setdefault("detectors", {})
        if detectors.get(apex.OPENRGB_NAME) is not False:
            detectors[apex.OPENRGB_NAME] = False
            paths.write_json(file, data)
    return subprocess.Popen(
        [str(folder / "OpenRGB.exe"), "--config", str(config), "--noautoconnect",
         "--server", "--server-host", HOST, "--server-port", str(PORT)],
        cwd=folder, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)


class OpenRGB(Source):
    name = "OpenRGB"
    SETTLE = 3.0  # OpenRGB lists devices one by one while it searches: done when nothing new comes this long
    SLOW = 1 / 15  # graphics cards and memory sit on a slow line; more updates would only queue up

    def __init__(self, hub, port=PORT, own_server=True):
        super().__init__(hub)
        self.port, self.own_server = port, own_server
        self.client = self.server = None
        self.known, self.changed_at, self.started_at = None, 0.0, 0.0
        self.direct, self.sent = set(), {}
        self.rescan = self.resized = False

    def _connect(self):
        if self.own_server and not server_running():
            if self.server and self.server.poll() is None:
                pass  # still starting
            else:
                self.server = start_server()
                if not self.server:
                    raise Lost("OpenRGB is not installed next to Light Studio")
            end = time.monotonic() + 15
            while not server_running():
                if time.monotonic() > end or self.closing.is_set():
                    raise Lost("OpenRGB did not start")
                time.sleep(0.3)
        try:
            self.client = Client(port=self.port)
        except OSError:
            raise Lost("OpenRGB does not answer") from None
        self.known, self.started_at = None, time.monotonic()
        self.direct, self.sent = set(), {}

    def look(self):
        if not self.client:
            self._connect()
        if self.rescan:
            self.rescan = False
            self.client.rescan()
            self.changed_at = time.monotonic()
        now = time.monotonic()
        if self.known is None or self.resized or self.client.news() or self.client.count() != len(self.known):
            before = None if self.known is None else device_ids(self.known)
            devices, self.resized = self.client.devices(), False
            if before != device_ids(devices):
                self.changed_at = now
                self.direct = set()
            self.known, self.sent = devices, {}
            self._apply_sizes()
        units = []
        for device, uid in zip(self.known, device_ids(self.known)):
            if device.name == apex.OPENRGB_NAME and apex.present():
                continue
            units += units_of(device, uid)
        return units

    def searching(self):
        return not self.ready or (self.client is not None and time.monotonic() - self.changed_at < self.SETTLE)

    def _apply_sizes(self):
        """Tell OpenRGB how long the strips are that you entered earlier."""
        resized = False
        for device, uid in zip(self.known, device_ids(self.known)):
            for number, zone in enumerate(device.zones):
                if zone.least != zone.most:
                    want = self.hub.strip_length(f"{uid}|zone {number}")
                    if want is not None and want != zone.count and zone.least <= want <= zone.most:
                        self.client.resize(device.index, number, want)
                        resized = True
        if resized:
            time.sleep(0.2)
            self.known = self.client.devices()
            self.direct = set()

    def refresh_sizes(self):
        """The person changed a strip's length."""
        self.resized = True
        self.look_now()

    def search_again(self):
        self.rescan = True
        self.look_now()

    def take(self, units):
        numbers = {u.addr[0] for u in units}
        for number in {u.addr[0] for u in self.units if u.id in self.controlling} - numbers:
            self._black(number)
        for number in numbers - self.direct:
            self.client.direct(number)
        self.direct = numbers

    def show(self, frames):
        if self.client.news():
            self._set_units(self.look())
            here = {u.id: u for u in self.units}
            frames = [(here[u.id], colors) for u, colors in frames if u.id in here]
            self.take([u for u, _ in frames])
        whole = {}
        for unit, colors in frames:
            index, total, spots, count, _zone = unit.addr
            spots = range(spots, spots + count) if count is not None else spots
            leds = whole.setdefault(index, [(0, 0, 0)] * total)
            for spot, color in zip(spots, self.hub.leds(unit, colors)):
                leds[spot] = color
        now = time.monotonic()
        for index, leds in whole.items():
            last, at = self.sent.get(index, (None, 0.0))
            device = self.known[index]
            if device.location.startswith("I2C") and now - at < self.SLOW:
                continue
            if leds != last or now - at > 1:  # nothing to send while it stays the same
                self.client.colors(index, leds)
                self.sent[index] = leds, now

    def _black(self, index):
        if self.known and index < len(self.known):
            self.client.colors(index, [(0, 0, 0)] * len(self.known[index].leds))
            self.sent.pop(index, None)

    def release(self):
        for number in self.direct:
            self._black(number)
        self.direct = set()

    def drop(self):
        if self.client:
            self.client.close()
        self.client = self.known = None
        if self.server and self.closing.is_set():
            self.server.terminate()
            self.server.wait(10)
            self.server = None
