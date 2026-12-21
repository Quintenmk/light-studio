"""Test every scenario without touching a real light:  python check.py

Uses simulated devices, and pretend OpenRGB and Hue connections that speak the real protocols.
"""
import os
import socket
import struct
import tempfile
import threading
import time
import urllib.error
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import effects as E
import hue
import orgb
import sim
from hub import Hub, Store
from shapes import Light, Unit

FOLDER = Path(tempfile.mkdtemp(prefix="light-studio-check-"))


def store(name="studio", old=lambda: None):
    return Store(FOLDER / f"{name}-{time.monotonic_ns()}.json", old=old)


def until(test, seconds=6.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(0.02)
    return bool(test())


def open_hub(*sources, saved=None):
    h = Hub(saved or store(), sources, exclusive=False)
    h.open()
    assert until(lambda: all(s.ready for s in h.sources)), "never ready"
    return h


# ---- effects on every setup ------------------------------------------------------------
def check_effects(setups=None):
    """Every effect on every setup, both ways: values stay in range and every device lights up."""
    for name in setups or sim.SETUPS:
        h = open_hub(lambda x: sim.Sim(x, name))
        ids = list(h.scene.places)
        ways = [(None, None)] + ([(ids[-1], ids[0]), (ids[0], ids[0])] if ids else [])
        for start, end in ways:
            h.route(start=start, end=end)
            scene = h.scene
            for mode in E.MODE_NAMES:
                for curve in (1.0, 2.5):
                    s = E.Settings({"mode": mode, "curve": curve, "surge_curve": curve})
                    peak = {}
                    for i in range(240):
                        out = E.render(scene, s, i / 30, scene.leds)
                        for led, color in zip(scene.leds, out):
                            assert all(0 <= v <= 1 for v in color), (name, mode, color)
                            peak[led.place.id] = max(peak.get(led.place.id, 0), max(color))
                    if not ids:
                        continue
                    low, high = sorted((scene.start.x, scene.end.x))  # Shot stays between its start and end
                    dark = [i for i, v in peak.items() if v <= 0.35 and low <= scene.places[i].x <= high]
                    assert not dark, (name, mode, start, end, dark)
        h.close()


def check_route():
    h = open_hub(sim.Sim)
    names = lambda: (h.scene.start.unit.name, h.scene.end.unit.name)  # noqa: E731
    assert names() == ("Headphone stand", "Mouse"), names()
    mouse = next(u for u in h.units() if u.name == "Mouse")
    h.change(mouse.id, x=-12)  # dragged to the left: now it comes first
    assert names()[0] == "Mouse"
    h.route(start=next(u.id for u in h.units() if u.name == "Keyboard"))
    assert names()[0] == "Keyboard"
    h.close()


# ---- devices coming and going ---------------------------------------------------------
def check_hotplug():
    """Unplug one mid-show, break everything, and get it back; a second source never notices."""
    h = open_hub(sim.Sim, lambda x: sim.Sim(x, "led strips"))
    a, b = h.sources
    h.start()
    assert until(lambda: len(a.shown) == 5 and b.shown), (a.shown.keys(), b.shown.keys())
    gone = next(u for u in a.units if u.name == "Mouse")
    a.gone.add(gone.id)
    assert until(lambda: gone.id not in a.shown and len(a.shown) == 4)
    assert (gone.id, "Mouse") in h.missing()
    a.gone.clear()
    assert until(lambda: gone.id in a.shown), "did not come back"
    a.fail = "cable pulled out"
    assert until(lambda: a.message == "cable pulled out" and not a.units)
    before = b.frames_seen
    assert until(lambda: b.frames_seen > before + 5), "the other source stopped too"
    a.fail = None
    count = a.frames_seen
    assert until(lambda: a.frames_seen > count + 5 and len(a.shown) == 5), "did not recover"
    h.stop()
    assert until(lambda: not a.shown and not a.controlling), "lights not given back"
    h.close()


def check_slow_and_new():
    """Devices that appear one by one are all part of the first search; later ones are announced."""
    h = open_hub(lambda x: sim.Sim(x, delay=0.1))
    assert until(lambda: len(h.units()) == 5)
    h.settle()
    assert len(h.scene.places) == 5
    h.sources[0].all.append(sim.mouse("late", "Late mouse"))
    assert until(lambda: len(h.units()) == 6)
    late = next(d for d in h.store.environment["devices"].values() if d["name"] == "Late mouse")
    assert late["new"] and not late["on"] and len(h.scene.places) == 5
    h.close()


def check_twins():
    h = open_hub(lambda x: sim.Sim(x, "two of the same"))
    twins = [p for p in h.scene.places.values() if p.unit.name == "Mouse"]
    assert len(twins) == 2 and abs(twins[0].x - twins[1].x) > 2, "drawn on top of each other"
    h.blink(twins[1].id, 0.5)
    assert until(lambda: set(h.sources[0].shown) == {twins[1].id}), "identify lit the wrong one"
    assert until(lambda: not h.sources[0].shown), "identify never stopped"
    h.close()


def check_strip():
    h = open_hub(lambda x: sim.Sim(x, "led strips"))
    strip = next(u for u in h.units() if not u.usable)
    assert strip.id not in h.scene.places
    h.change(strip.id, count=42, on=True)
    # the simulator, like OpenRGB, only becomes usable once it knows the length
    assert until(lambda: any(u.id == strip.id and len(u.lights) == 42 for u in h.units()))
    assert until(lambda: strip.id in h.scene.places)
    h.close()


# ---- saved environments ------------------------------------------------------------------
def check_environments():
    h = open_hub(sim.Sim)
    keyboard = next(u.id for u in h.units() if u.name == "Keyboard")
    h.settings.mode = "pulse"
    h.settle()
    h.add("Evening")
    h.settings.mode = "surge"
    h.change(keyboard, x=3.0, on=False)
    h.switch("My desk")
    assert h.settings.mode == "pulse" and h.scene.places[keyboard].x != 3.0
    h.switch("Evening")
    h.save()
    file = h.store.file
    h.close()
    again = open_hub(sim.Sim, saved=Store(file, old=lambda: None))
    assert again.store.current == "Evening" and again.settings.mode == "surge" and not again.store.first_time
    assert keyboard not in again.scene.places and len(again.scene.places) == 4
    again.remove()
    assert again.store.current == "My desk"
    again.close()
    file.write_text("{ damaged")
    assert Store(file, old=lambda: None).environment["devices"] == {} and file.with_suffix(".broken.json").exists()


def check_other_port():
    """The same device in another USB port has another address; twins are never guessed."""
    lights = [Light()]
    unit = lambda i, n="Mouse": Unit(i, n, "mouse", lights)  # noqa: E731
    devices = {"orgb|Mouse|port 1": {"name": "Mouse", "on": True, "x": 5}}
    Hub._rename(devices, [unit("orgb|Mouse|port 2")])
    assert devices == {"orgb|Mouse|port 2": {"name": "Mouse", "on": True, "x": 5}}
    Hub._rename(devices, [unit("orgb|Mouse|a"), unit("orgb|Mouse|b")])
    assert "orgb|Mouse|port 2" in devices


def check_damaged_settings():
    s = E.Settings({"brightness": "loud", "shot_speed": float("nan"), "mode": "disco", "custom_colors": ["red"],
                    "curve": 99, "surge_gap": None})
    assert s.dump() == {**E.Settings().dump(), "curve": 2.5}


# ---- a pretend OpenRGB that speaks the real protocol ------------------------------------------
def text(t):
    raw = t.encode() + b"\0"
    return struct.pack("<H", len(raw)) + raw


def describe(name, kind, zones, serial="", location="HID: x", modes=(("Direct", 0x20),)):
    """zones: (name, least, most, count, matrix or None)"""
    body = struct.pack("<i", kind) + b"".join(map(text, (name, "Maker", "", "1", serial, location)))
    body += struct.pack("<Hi", len(modes), 0)
    for mode, flags in modes:
        body += text(mode) + struct.pack("<12I", 0, flags, *[0] * 10) + struct.pack("<H", 0)
    body += struct.pack("<H", len(zones))
    for zone, least, most, count, matrix in zones:
        body += text(zone) + struct.pack("<4I", 0, least, most, count)
        if matrix:
            w, h, cells = matrix
            body += struct.pack("<H2I", 8 + 4 * len(cells), h, w) + struct.pack(f"<{len(cells)}I", *cells)
        else:
            body += struct.pack("<H", 0)
    total = sum(z[3] for z in zones)
    body += struct.pack("<H", total) + b"".join(text(f"LED {i}") + struct.pack("<I", 0) for i in range(total))
    body += struct.pack("<H", total) + struct.pack(f"<{total}I", *[0] * total)
    return struct.pack("<I", len(body) + 4) + body


class FakeOpenRGB:
    def __init__(self, devices):
        self.devices, self.colors, self.direct = devices, {}, set()
        self.clients = []
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                client, _ = self.server.accept()
            except OSError:
                return
            self.clients.append(client)
            threading.Thread(target=self.talk, args=(client,), daemon=True).start()

    def talk(self, client):
        stream = client.makefile("rb")
        try:
            while head := stream.read(16):
                _, index, packet, size = struct.unpack("<4sIII", head)
                body = stream.read(size)
                if packet == orgb.VERSION:
                    self.reply(client, 0, packet, struct.pack("<I", 4))
                elif packet == orgb.COUNT:
                    self.reply(client, 0, packet, struct.pack("<I", len(self.devices)))
                elif packet == orgb.DATA:
                    self.reply(client, index, packet, describe(**self.devices[index]))
                elif packet == orgb.RESIZE_ZONE:
                    zone, count = struct.unpack("<ii", body)
                    z = self.devices[index]["zones"]
                    z[zone] = (*z[zone][:3], count, None)
                elif packet == orgb.SET_CUSTOM_MODE:
                    self.direct.add(self.devices[index]["name"])
                elif packet == orgb.UPDATE_LEDS and index < len(self.devices):
                    count = struct.unpack_from("<H", body, 4)[0]
                    assert len(body) == 6 + 4 * count == struct.unpack_from("<I", body)[0]
                    self.colors[self.devices[index]["name"]] = [tuple(body[6 + 4 * i:9 + 4 * i]) for i in range(count)]
        except (OSError, ValueError):
            pass

    @staticmethod
    def reply(client, index, packet, body):
        client.sendall(struct.pack("<4sIII", b"ORGB", index, packet, len(body)) + body)

    def announce(self):
        for client in self.clients:
            try:
                self.reply(client, 0, orgb.LIST_CHANGED, b"")
            except OSError:
                pass

    def hang_up(self):
        for client in self.clients:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            client.close()
        self.clients = []


def check_openrgb():
    none = 0xFFFFFFFF
    fake = FakeOpenRGB([
        dict(name="Tiny keyboard", kind=5, zones=[("Keys", 5, 5, 5, (3, 2, [0, 1, 2, 3, none, 4])),
                                                  ("Light bar", 4, 4, 4, None)], serial="K1"),
        dict(name="Board", kind=0, zones=[("Logo", 1, 1, 1, None), ("Header 1", 0, 500, 0, None),
                                          ("Header 2", 0, 500, 0, None)], serial="B1"),
        dict(name="Old lamp", kind=11, zones=[("Lamp", 3, 3, 3, None)], modes=(("Static", 0x220),)),
        dict(name="Pad", kind=7, zones=[("Edge", 20, 20, 20, None)], location="port 1"),
        dict(name="Pad", kind=7, zones=[("Edge", 20, 20, 20, None)], location="port 2"),
    ])
    h = open_hub(lambda x: orgb.OpenRGB(x, port=fake.port, own_server=False))
    source, units = h.sources[0], {u.id: u for u in h.units()}
    assert len(units) == 7, list(units)
    assert not next(u for u in units.values() if u.name == "Old lamp").usable, "would wear out its memory"
    keyboard = next(u for u in units.values() if u.kind == "keyboard")
    assert keyboard.grid and [(l.dx, l.dy) for l in keyboard.lights[:5]] == [(-1, -.5), (0, -.5), (1, -.5), (-1, .5), (1, .5)]
    h.settle()
    h.start()
    assert until(lambda: any(map(any, fake.colors.get("Tiny keyboard", []))))
    assert "Old lamp" not in fake.direct and "Board" not in fake.direct, "touched a device that was off"
    # tell it how long a strip is; only that header lights up
    header = next(u for u in units.values() if u.name.endswith("Header 2"))
    h.change(header.id, count=30, on=True)
    source.refresh_sizes()
    assert until(lambda: len(fake.colors.get("Board", [])) == 31 and any(map(any, fake.colors["Board"][1:])))
    assert fake.colors["Board"][0] == (0, 0, 0), "the logo is off, but got light"
    # unplug the first device: every number moves up one
    del fake.devices[0]
    fake.colors.clear()
    fake.announce()
    assert until(lambda: len(h.units()) == 6 and len(fake.colors.get("Board", [])) == 31), (len(h.units()), fake.colors.keys())
    # OpenRGB crashes and comes back
    source.RETRY = 0.3
    fake.hang_up()
    assert until(lambda: source.message or not source.client), "crash not noticed"
    fake.colors.clear()
    assert until(lambda: fake.colors.get("Board") and not source.message), source.message
    h.stop()
    assert until(lambda: not source.controlling)
    assert until(lambda: not any(map(any, fake.colors["Board"]))), "left on after Stop"
    h.close()


# ---- a pretend Hue bridge ----------------------------------------------------------------------
class FakeBridge:
    down, refuse, state, streamer = False, False, "inactive", None
    asked = []

    def __init__(self, conf):
        pass

    def identity(self):
        return "me"

    def areas(self):
        return self.ask("GET", "entertainment_configuration")

    def ask(self, method, path, body=None):
        cls = FakeBridge
        if cls.down:
            raise OSError("no route")
        if cls.refuse:
            raise urllib.error.HTTPError(path, 403, "no", None, None)
        if method == "PUT":
            cls.asked.append(body["action"])
            cls.state, cls.streamer = ("active", "me") if body["action"] == "start" else ("inactive", None)
            return []
        channel = lambda i, x, rid: {"channel_id": i, "position": {"x": x, "y": 1.0, "z": 0},  # noqa: E731
                                     "members": [{"service": {"rid": rid, "rtype": "entertainment"}, "index": i}]}
        return {"entertainment_configuration": [{
            "id": "a" * 36, "id_v1": "/groups/200", "metadata": {"name": "Desk"}, "status": cls.state,
            "active_streamer": {"rid": cls.streamer} if cls.streamer else None,
            "channels": [channel(0, -0.8, "s1")] + [channel(i, 0.1 * i, "s2") for i in range(1, 8)]}],
            "entertainment": [{"id": "s1", "owner": {"rid": "d1"}}, {"id": "s2", "owner": {"rid": "d2"}}],
            "device": [{"id": "d1", "metadata": {"name": "Lamp"}}, {"id": "d2", "metadata": {"name": "Gradient strip"}}],
        }[path]


class FakeLink:
    sent = []

    def __init__(self, host, identity, key):
        assert identity == b"me"

    def send(self, data):
        FakeLink.sent.append(data)

    def close(self):
        pass


def check_hue():
    conf = {"bridge": "192.0.2.1", "id": "test", "key": "k", "clientkey": "00" * 16, "area": "200"}
    hue.discover = lambda: []  # stay off the real network
    h = open_hub(lambda x: hue.Hue(x, conf, FakeBridge, FakeLink))
    source = h.sources[0]
    source.RETRY = 0.3
    watch = source._watch
    source._watch = lambda stop: watch(stop, 0.1)
    lamp, strip = h.units()
    assert (lamp.name, strip.name, len(strip.lights)) == ("Lamp", "Gradient strip", 7)
    assert lamp.spot[0] < strip.spot[0]
    h.start()
    assert until(lambda: len(FakeLink.sent) > 5)
    data = FakeLink.sent[-1]
    assert data[:11] == b"HueStream\x02\x00" and data[16:52] == b"a" * 36 and len(data) == 52 + 8 * 7
    # another app takes over: leave it alone, and carry on once it is done
    FakeBridge.streamer, count = "someone else", len(FakeBridge.asked)
    assert until(lambda: "Another app" in source.message), source.message
    time.sleep(0.8)
    assert FakeBridge.asked[count:] == [], "stopped someone else's stream"
    FakeBridge.state, FakeBridge.streamer = "inactive", None
    assert until(lambda: source.link and not source.message), source.message
    # the bridge drops out and comes back
    FakeBridge.down = True
    assert until(lambda: "does not answer" in source.message), source.message
    FakeBridge.down, FakeBridge.state = False, "inactive"
    count = len(FakeLink.sent)
    assert until(lambda: len(FakeLink.sent) > count + 5), source.message
    h.stop()
    assert until(lambda: FakeBridge.asked[-1] == "stop" and not source.link)
    FakeBridge.refuse = True
    source.look_now()
    assert until(lambda: "connect it again" in source.message), source.message
    h.close()


def check_no_hue():
    hue.saved, before = lambda: None, hue.saved
    h = open_hub(hue.Hue)
    hue.saved = before
    assert not h.units() and not h.sources[0].message
    h.close()


def run(job):
    """One test, in its own process."""
    name, args = job
    began = time.monotonic()
    title = " ".join([name[6:].replace("_", " "), *(f"({a[0]})" for a in args)])
    try:
        globals()[name](*args)
        return True, f"ok      {title}  ({time.monotonic() - began:.1f} s)"
    except Exception as error:  # noqa: BLE001 - report every test
        line = error.__traceback__
        while line.tb_next:
            line = line.tb_next
        return False, f"FAILED  {title}: {type(error).__name__} {error} (line {line.tb_lineno})"


if __name__ == "__main__":
    jobs = [("check_effects", ([setup],)) for setup in sim.SETUPS]
    jobs += [(n, ()) for n in list(globals()) if n.startswith("check_") and n != "check_effects"]
    good = True
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for passed, line in pool.map(run, jobs):
            good = good and passed
            print(line, flush=True)
    print("All scenarios passed." if good else "Some scenarios failed.")
    raise SystemExit(not good)
