"""The heart of Light Studio: brings the sources, the saved environments and the effects together."""
import ctypes as C
import threading
import time
from ctypes import wintypes as W

import effects
import paths
from effects import Place, Scene, Settings
from shapes import extent, guess_spot

FILE = paths.DATA / "studio.json"
MINE = {"keyboard", "mouse", "mouse mat", "headset", "headset stand", "light", "keypad", "led strip", "speaker",
        "gamepad", "microphone"}  # on from the start; parts inside the PC wait until you tick them


class Clock:
    def __init__(self):
        self.restart()

    def at(self, wall):
        return wall - self.began

    def restart(self):
        self.began = time.monotonic()


def new_environment():
    return {"devices": {}, "start": None, "end": None, "center": None, "settings": Settings().dump()}


def from_version_4():
    """Version 4's settings and positions become the first environment."""
    file = paths.find("settings.json")
    old = paths.read_json(file) if file else None
    if not old:
        return None
    env, spots = new_environment(), old.get("positions") or {}
    env["settings"] = Settings(old).dump()
    names = {"stand": "Corsair ST100 RGB", "mouse": "Razer Basilisk V3"}
    try:
        for key, name in names.items():
            if key in spots:
                x, y = spots[key]
                env["devices"][f"name|{name}"] = {
                    "name": name, "on": True, "x": round((x - 0.16) * effects.P, 2), "y": round(y * 6.25, 2), "turn": 0}
        hue = [spots[k] for k in ("hue_left", "hue_right") if k in spots]
        env["hue_spots"] = [[round((x - 0.16) * effects.P, 2), round(y * 6.25, 2)] for x, y in hue]
    except (TypeError, ValueError):
        env["devices"], env["hue_spots"] = {}, []
    return env


class Store:
    """Every saved environment, in data/studio.json."""

    def __init__(self, file=FILE, old=from_version_4):
        self.file = file
        data = paths.read_json(file)
        self.first_time = data is None
        if data is None and file.exists():  # damaged: keep it aside instead of overwriting it
            file.replace(file.with_suffix(".broken.json"))
        data = data or {}
        self.environments = {}
        for name, env in (data.get("environments") or {}).items():
            if isinstance(env, dict):
                self.environments[name] = {**new_environment(), **env}
        if not self.environments:
            taken = old() if self.first_time else None
            self.environments["My desk"] = taken or new_environment()
        self.current = data.get("current")
        if self.current not in self.environments:
            self.current = next(iter(self.environments))
        self.close_apps = data.get("close_apps")
        if self.close_apps is None:  # version 4 always closed these two
            self.close_apps = ["Hue Sync", "Corsair iCUE"] if self.environment["devices"] else []

    @property
    def environment(self):
        return self.environments[self.current]

    def save(self):
        paths.write_json(self.file, {"current": self.current, "environments": self.environments,
                                     "close_apps": self.close_apps})


class Hub:
    def __init__(self, store=None, sources=(), exclusive=True):
        self.lock = threading.RLock()
        self.store = store or Store()
        self.settings = Settings(self.store.environment["settings"])
        self.clock, self.scene, self.version = Clock(), Scene([]), 0
        self.lit, self.identify = False, {}
        self.exclusive, self._claim = exclusive, None
        self.sources = [make(self) for make in sources]

    # ---- what the sources ask ----
    def wants(self, uid):
        """Should this device be lit right now?"""
        until = self.identify.get(uid)
        if until and time.monotonic() < until:
            return True
        return self.lit and uid in self.scene.places

    def colors(self, units, ahead=0.0):
        """What these devices show at this moment. Also right while devices are moved or switched off."""
        now, scene, s = time.monotonic(), self.scene, self.settings
        out, leds, parts = [], [], []
        for unit in units:
            place = scene.places.get(unit.id)
            if self.identify.get(unit.id, 0) > now:  # blink white: "this is me"
                on = (now * 2.5) % 1 < 0.6
                out.append((unit, [(1.0, 1.0, 1.0) if on else (0.0, 0.0, 0.0)] * len(unit.lights)))
            elif place and self.lit and len(place.leds) == len(unit.lights):
                parts.append((len(out), len(leds)))
                out.append((unit, None))
                leds += place.leds
            else:
                out.append((unit, [(0.0, 0.0, 0.0)] * len(unit.lights)))
        if leds:
            lit = effects.render(scene, s, self.clock.at(now + ahead), leds)
            for at, first in parts:
                unit = out[at][0]
                out[at] = unit, lit[first:first + len(unit.lights)]
        return out

    def leds(self, unit, colors):
        return [effects.to_led(c, self.settings, unit.gamma) for c in colors]

    def hue_brightness(self):
        return self.settings.hue_brightness

    def strip_length(self, uid):
        return self.store.environment["devices"].get(uid, {}).get("count")

    # ---- devices and their places ----
    def units(self):
        return [unit for source in self.sources for unit in source.units]

    def units_changed(self):
        """A source found, lost or changed devices."""
        with self.lock:
            env = self.store.environment
            devices, found = env["devices"], self.units()
            self._rename(devices, found)
            taken = []
            for unit in found:
                if unit.id in devices and devices[unit.id].get("x") is not None:
                    d = devices[unit.id]
                    taken.append((d["x"], d["y"], *(max(a, b) for a, b in zip(extent(unit.lights), (1.3, 0.8)))))
            first = not env.get("seen_devices")
            for unit in sorted(found, key=lambda u: u.kind != "keyboard"):
                d = devices.setdefault(unit.id, {})
                if d.get("name") is None:
                    d.update(name=unit.name, turn=0, new=not first, on=first and unit.usable and unit.kind in MINE)
                if d.get("x") is None and unit.lights:
                    spots = env.get("hue_spots")
                    if spots and unit.id.startswith("hue|"):
                        d["x"], d["y"] = spots.pop(0)
                    else:
                        d["x"], d["y"] = guess_spot(unit, taken)
                    taken.append((d["x"], d["y"], *(max(a, b) for a, b in zip(extent(unit.lights), (1.3, 0.8)))))
            self.rebuild()

    @staticmethod
    def _rename(devices, found):
        """Recognize a device that was saved under another number: moved to a different USB port, or
        taken over from version 4. Only when its name leaves no doubt."""
        here = {u.id for u in found}
        for unit in found:
            if unit.id in devices:
                continue
            name, rest = unit.name, unit.id.split("|")[3:]
            lost = [i for i, d in devices.items() if i not in here and d.get("name") == name and i.split("|")[3:] == rest]
            fresh = [u for u in found if u.name == name and u.id not in devices]
            if len(lost) == 1 and len(fresh) == 1:
                devices[unit.id] = devices.pop(lost[0])

    def settle(self):
        """The first search is over: from now on, anything unknown is announced as new."""
        with self.lock:
            env = self.store.environment
            if not env.get("seen_devices") and any(u.lights for u in self.units()):
                env["seen_devices"] = True
                self.save()

    def rebuild(self):
        with self.lock:
            env = self.store.environment
            places = []
            for unit in self.units():
                d = env["devices"].get(unit.id, {})
                if d.get("on") and unit.usable and unit.lights and d.get("x") is not None:
                    places.append(Place(unit, d["x"], d["y"], d.get("turn", 0)))
            self.scene = Scene(places, env["start"], env["end"], env["center"])
            self.version += 1

    def change(self, uid, **values):
        """Move, turn or switch one device."""
        with self.lock:
            self.store.environment["devices"].setdefault(uid, {}).update(values)
            self.rebuild()

    def route(self, **values):
        with self.lock:
            self.store.environment.update(values)
            self.rebuild()

    def missing(self):
        """Devices this environment uses that aren't there now: (id, name)."""
        here = {u.id for u in self.units()}
        return [(i, d.get("name", i)) for i, d in self.store.environment["devices"].items() if d.get("on") and i not in here]

    def forget(self, uid):
        with self.lock:
            self.store.environment["devices"].pop(uid, None)
            self.rebuild()

    def rearrange(self):
        """Back to the guessed places."""
        with self.lock:
            for d in self.store.environment["devices"].values():
                d["x"], d["turn"] = None, 0
            self.units_changed()

    # ---- environments ----
    def switch(self, name):
        with self.lock:
            self.save()
            self.store.current = name
            self.settings = Settings(self.store.environment["settings"])
            self.clock.restart()
            self.units_changed()

    def add(self, name):
        """A new environment starts as a copy of this one."""
        with self.lock:
            self.save()
            self.store.environments[name] = paths.json.loads(paths.json.dumps(self.store.environment))
            self.switch(name)

    def rename(self, name):
        with self.lock:
            old = self.store.current
            self.store.environments = {name if n == old else n: e for n, e in self.store.environments.items()}
            self.store.current = name
            self.save()

    def remove(self):
        with self.lock:
            if len(self.store.environments) > 1:
                del self.store.environments[self.store.current]
                self.store.current = next(iter(self.store.environments))
                self.settings = Settings(self.store.environment["settings"])
                self.units_changed()
                self.save()

    def save(self):
        with self.lock:
            self.store.environment["settings"] = self.settings.dump()
            self.store.save()

    # ---- running ----
    def claim(self):
        """Make sure no other light program (like version 4) drives the devices; held until this one exits."""
        if not self.exclusive or self._claim:
            return True
        k32 = C.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = W.HANDLE
        k32.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
        handle = k32.CreateMutexW(None, False, "ScreenSyncRunning")
        if handle and C.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
            self._claim = handle
            return True
        if handle:
            k32.CloseHandle(W.HANDLE(handle))
        return False

    def open(self):
        for source in self.sources:
            source.start()

    def start(self):
        if not self.claim():
            return False
        self.clock.restart()
        self.lit = True
        self.wake()
        return True

    def stop(self):
        self.lit = False
        self.wake()

    def blink(self, uid, seconds=3.0):
        if not self.claim():
            return False
        self.identify[uid] = time.monotonic() + seconds
        self.wake()
        return True

    def wake(self):
        for source in self.sources:
            source.wake()

    def close(self):
        self.lit = False
        self.identify = {}
        for source in self.sources:
            source.closing.set()
            source.wake()
        for source in self.sources:
            source.close()
