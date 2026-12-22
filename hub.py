"""The heart of Light Studio: brings the sources, the saved environments and the effects together."""
import ctypes as C
import threading
import time
from ctypes import wintypes as W

import effects
import models
import paths
import room
from effects import Place, Scene, Settings
from live import Live
from shapes import box, make_room, on_grid, usual_spot

FILE = paths.DATA / "studio.json"
MINE = {"keyboard", "mouse", "mouse mat", "headset", "headset stand", "light", "keypad", "led strip", "speaker",
        "gamepad", "microphone"}  # on from the start; parts inside the PC wait until you tick them

FADE = 2.5  # seconds a calm effect takes to change into what you choose


class Clock:
    def __init__(self):
        self.restart()

    def at(self, wall):
        return wall - self.began

    def restart(self):
        self.began = time.perf_counter()


def new_environment():
    return {"devices": {}, "start": None, "end": None, "center": None, "settings": Settings().dump()}


def from_before():
    """Take over what an earlier version saved: the environments of version 5 to 7, or version 4's settings."""
    old = paths.earlier("studio.json")
    if old and isinstance(old.get("environments"), dict):
        return {k: old[k] for k in ("environments", "current", "close_apps", "looks", "introduced") if k in old}
    old = paths.earlier("settings.json")
    if old:
        return {"environments": {"My desk": {**new_environment(), "settings": Settings(old).dump()}},
                "close_apps": ["Hue Sync", "Corsair iCUE"]}
    return {}


class Store:
    """Every saved environment, in data/studio.json."""

    def __init__(self, file=FILE, old=from_before):
        self.file = file
        data = paths.read_json(file)
        if data is None and file.exists():  # damaged: keep it aside instead of overwriting it
            file.replace(file.with_suffix(".broken.json"))
            data = {}
        if data is None:
            data = old() or {}
            for env in (data.get("environments") or {}).values():
                if isinstance(env, dict) and "introduced" not in data:
                    env["tidy"] = True  # since version 6 devices have their real size, so they need more room
        self.introduced = bool(data.get("introduced"))
        self.stay = data.get("stay") is not False  # keep the lights on when the window closes
        self.told = bool(data.get("told"))         # and that has been explained once
        looks = data.get("looks")
        self.looks = looks if isinstance(looks, dict) else {}  # types and light places you set, per device
        self.environments = {}
        for name, env in (data.get("environments") or {}).items():
            if isinstance(env, dict):
                self.environments[name] = {**new_environment(), **env}
        if not self.environments:
            self.environments["My desk"] = new_environment()
        for env in self.environments.values():
            if not isinstance(env.get("room"), dict) or not isinstance(env["room"].get("things"), dict):
                env["room"] = room.default(file.parent)
        self.current = data.get("current")
        if self.current not in self.environments:
            self.current = next(iter(self.environments))
        apps = data.get("close_apps")
        self.close_apps = apps if isinstance(apps, list) else []

    @property
    def environment(self):
        return self.environments[self.current]

    def save(self):
        paths.write_json(self.file, {"current": self.current, "environments": self.environments,
                                     "close_apps": self.close_apps, "looks": self.looks,
                                     "introduced": self.introduced, "stay": self.stay, "told": self.told})


class Hub:
    def __init__(self, store=None, sources=(), exclusive=True, live=None):
        self.lock = threading.RLock()
        self.store = store or Store()
        self.settings = Settings(self.store.environment["settings"])
        self.clock, self.scene, self.version = Clock(), Scene([]), 0
        self.live = live or Live()
        self.lit, self.identify, self.probe = False, {}, None
        self.exclusive, self._claim = exclusive, None
        self.moved = 0  # goes up when things were moved by anything but dragging them in the window
        self.before = {}, 0.0  # what was shown when a calm effect was changed, and when that was
        self.sources = [make(self) for make in sources]

    # ---- what the sources ask ----
    def wants(self, uid):
        """Should this device be lit right now?"""
        now, probe = time.perf_counter(), self.probe
        if self.identify.get(uid, 0) > now or (probe and probe[0] == uid and probe[2] > now):
            return True
        return self.lit and uid in self.scene.places

    def colors(self, units, ahead=0.0):
        """What these devices show at this moment. Also right while devices are moved or switched off."""
        now, scene, s = time.perf_counter(), self.scene, self.settings
        out, leds, parts = [], [], []
        for unit in units:
            place, probe = scene.places.get(unit.id), self.probe
            if probe and probe[0] == unit.id and probe[2] > now:  # one light at a time, to point out where it is
                out.append((unit, [(1.0, 1.0, 1.0) if i == probe[1] else (0.0, 0.0, 0.0) for i in range(unit.count)]))
            elif self.identify.get(unit.id, 0) > now:  # blink white: "this is me"
                on = (now * 2.5) % 1 < 0.6
                out.append((unit, [(1.0, 1.0, 1.0) if on else (0.0, 0.0, 0.0)] * unit.count))
            elif place and self.lit and len(place.leds) == unit.count:
                parts.append((len(out), len(leds)))
                out.append((unit, None))
                leds += place.leds
            else:
                out.append((unit, [(0.0, 0.0, 0.0)] * unit.count))
        if leds:
            lit = self.show(scene, leds, now, ahead)
            for at, first in parts:
                unit = out[at][0]
                out[at] = unit, lit[first:first + unit.count]
        return out

    def show(self, scene, leds, now, ahead=0.0):
        """The effect as it looks now. After a change to a calm one, it fades over from what was there."""
        lit, (old, since) = effects.render(scene, self.settings, self.clock.at(now + ahead), leds, self.live), self.before
        part = max(0.0, now - since) / FADE
        if not old or part >= 1:
            return lit
        part = 1 - (1 - part) ** 2  # starts at once, so the lights follow while you drag a slider
        return [effects.mix(old.get(led, color), color, part) for led, color in zip(leds, lit)]

    def keep(self, calm):
        """The effect is about to change. If it becomes a calm one, remember what is shown now."""
        now = time.perf_counter()
        self.before = ({}, 0.0) if not calm else ( dict(zip(self.scene.leds, self.show(self.scene, self.scene.leds, now))), now)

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
            for unit in found:
                models.dress(unit, self.store.looks.get(unit.id))
            if env["room"].get("devices"):
                room.settle_in(env, found)
                self.moved += 1
            tidy, first = env.get("tidy"), not env.get("seen_devices")
            taken = []
            # the keyboard first: everything else stands around it. Then what already has a place
            order = sorted(found, key=lambda u: (u.kind != "keyboard", u.kind != "mouse mat", devices.get(u.id, {}).get("x") is None))
            for unit in order:
                d = devices.setdefault(unit.id, {})
                if d.get("name") is None:
                    d.update(name=unit.name, turn=d.get("turn", 0), new=not first, on=first and unit.usable and unit.kind in MINE)
                if not unit.usable or not unit.lights:
                    continue
                turn = d.get("turn", 0)
                if d.get("at"):  # you put it down yourself
                    taken.append((d["x"], d["y"], *box(unit, turn)))
                    continue
                if unit.kind == "mouse mat":  # lies under the mouse, so it takes no room
                    if d.get("x") is None:
                        d["x"], d["y"] = usual_spot(unit)
                    d["x"], d["y"] = on_grid(unit, (d["x"], d["y"]), turn)
                    continue
                if d.get("x") is None:
                    d["x"], d["y"] = make_room(unit, usual_spot(unit), turn, taken)
                elif tidy and unit.id not in env.get("tidied", []):
                    d["x"], d["y"] = make_room(unit, (d["x"], d["y"]), turn, taken)
                    env.setdefault("tidied", []).append(unit.id)
                else:
                    d["x"], d["y"] = on_grid(unit, (d["x"], d["y"]), turn)  # placed before there was a grid
                taken.append((d["x"], d["y"], *box(unit, turn)))
            self.rebuild()

    def look_of(self, uid, **values):
        """You said what a device is, or where its lights are. None goes back to what was detected."""
        with self.lock:
            look = {**self.store.looks.get(uid, {}), **values}
            look = {k: v for k, v in look.items() if v}
            if look:
                self.store.looks[uid] = look
            else:
                self.store.looks.pop(uid, None)
            for unit in self.units():
                if unit.id == uid:
                    models.dress(unit, look)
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
            if (env.get("tidy") or not env.get("seen_devices")) and any(u.lights for u in self.units()):
                env["seen_devices"] = True
                env.pop("tidy", None)
                env.pop("tidied", None)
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
            if {"x", "y", "turn"} & values.keys() and "at" not in values:  # back on the grid, flat on the desk
                values |= {"at": None, "q": None}
                self.moved += 1
            self.store.environment["devices"].setdefault(uid, {}).update(values)
            self.rebuild()

    def put(self, poses):
        """Where things stand now, after you moved them in the window: (id, place, quaternion)."""
        with self.lock:
            env = self.store.environment
            good = [(uid, room.checked(at, q)) for uid, at, q in poses if uid in env["devices"] or uid in env["room"]["things"]]
            for uid, now in good:
                if uid in env["devices"]:
                    env["devices"][uid].update(now, **room.place(now["at"], now["q"]))
                else:
                    env["room"]["things"][uid].update(now)
            if any(uid in env["devices"] for uid, _ in good):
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
            env = self.store.environment
            for d in env["devices"].values():
                d.update(x=None, turn=0, at=None, q=None)
            env["room"] = {**room.default(self.store.file.parent), "hour": env["room"].get("hour")}
            self.moved += 1
            self.units_changed()

    # ---- environments ----
    def switch(self, name):
        with self.lock:
            self.save()
            self.store.current = name
            self.settings = Settings(self.store.environment["settings"])
            self.clock.restart()
            self.moved += 1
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
                self.moved += 1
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
        self.identify[uid] = time.perf_counter() + seconds
        self.wake()
        return True

    def wake(self):
        for source in self.sources:
            source.wake()

    def close(self):
        self.lit = False
        self.identify, self.probe = {}, None
        for source in self.sources:
            source.closing.set()
            source.wake()
        for source in self.sources:
            source.close()
        self.live.close()
