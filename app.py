"""What the window can show and do. Each do_... method is one thing you can press."""
import math
import subprocess
import sys
import threading
import time

import blocking
import calm
import desktop
import effects as E
import hue
import models
import paths
import room
import sim
from shapes import on_grid

SHOW_OLDER = False  # links on the menu to the earlier versions on this PC
IN_USE = "Another version of Light Studio is using the lights. Close it first, then try again."


class App:
    def __init__(self, hub, demo=None):
        self.hub, self.demo, self.window = hub, demo, None
        self.running_apps, self.starting = [], False
        self.link, self.link_stop = None, None  # connecting a Hue bridge: {"step", "text", "bridges"}
        self.dirty_at, self.stopped = None, threading.Event()
        self.trouble = ""  # why your changes can't be saved, if so
        self.along = not demo and desktop.starts_along()
        self.example = self._example()
        self.lock = threading.Lock()
        threading.Thread(target=self._housekeeping, daemon=True).start()

    @staticmethod
    def _example():
        """A made-up desk, so there is always something to see."""
        spots = {"Headphone stand": (-4.0, 3.4), "Keyboard": (9.125, 3.125), "Mouse": (21.0, 3.6)}
        units = [models.dress(u) for u in sim.SETUPS["full desk"]()]
        return E.Scene([E.Place(u, *on_grid(u, u.spot or spots[u.name])) for u in units])

    def _housekeeping(self):
        """Save a moment after the last change, and keep an eye on other lighting apps."""
        looked = 0.0
        while not self.stopped.wait(0.2):
            try:
                if self.dirty_at and time.perf_counter() - self.dirty_at > 0.6:
                    self.dirty_at = None
                    self.hub.save()
                    self.trouble = ""
                if self.hub.store.introduced and not self.searching():  # until then, everything found simply belongs
                    self.hub.settle()
            except OSError as error:  # a full or locked disk: say so, and keep trying
                self.trouble = f"Your changes can't be saved right now ({error.strerror or error})"
                self.dirty_at = time.perf_counter() + 2
            except Exception as error:  # noqa: BLE001 - saving has to go on
                paths.note(error)
            if not self.demo and time.perf_counter() - looked > 15:
                try:
                    self.running_apps = blocking.running()
                except OSError:
                    pass
                looked = time.perf_counter()

    def close(self):
        self.stopped.set()
        if self.link_stop:
            self.link_stop.set()
        try:
            self.hub.save()
        except OSError:
            pass  # the lights still have to be given back
        finally:
            self.hub.close()

    def changed(self):
        self.dirty_at = time.perf_counter()

    # ---- showing ----
    def searching(self):
        return any(source.searching() for source in self.hub.sources)

    def hue_source(self):
        return next((s for s in self.hub.sources if isinstance(s, hue.Hue)), None)

    def scene(self):
        return self.hub.scene if self.hub.scene.leds or self.searching() else self.example

    def frame(self):
        """The version of the state these colors belong to, and one color per light."""
        hub, scene = self.hub, self.scene()
        s, out = hub.settings, []
        for led, color in zip(scene.leds, hub.show(scene, scene.leds, time.perf_counter())):
            unit = led.place.unit
            rgb = tuple(round(255 * v * s.hue_brightness) for v in color) if unit.id.startswith("hue|") else \
                E.to_led(color, s, unit.gamma)
            out.append("%02x%02x%02x" % tuple(max(0, min(255, v)) for v in rgb))
        return f"{hub.version} {'example' if scene is self.example else 'desk'} {''.join(out)}"

    @staticmethod
    def names(units):
        """Two of the same get a number."""
        counts, seen, out = {}, {}, {}
        for u in units:
            counts[u.name] = counts.get(u.name, 0) + 1
        for u in units:
            seen[u.name] = seen.get(u.name, 0) + 1
            out[u.id] = f"{u.name} {seen[u.name]}" if counts[u.name] > 1 else u.name
        return out

    @staticmethod
    def _device(unit, name, spot):
        return {"id": unit.id, "name": name, "kind": unit.kind, "product": room.product(unit), "gamma": unit.gamma, "style": unit.style, "size": unit.size, "grid": unit.grid,
                "shape": unit.source_of_shape, "resizable": unit.resizable, "hue": unit.id.startswith("hue|"),
                "lights": [[round(v, 3) for v in (li.dx, li.dy, li.w, li.h)] + [li.t is not None or li.angle is not None]
                           for li in unit.lights], **spot}

    def state(self):
        hub = self.hub
        with hub.lock:
            env, units, scene = hub.store.environment, hub.units(), self.scene()
            usable = [u for u in units if u.usable and u.lights]
            names, devices = self.names(usable), []
            for unit in usable:
                d = env["devices"].get(unit.id, {})
                devices.append(self._device(unit, names[unit.id], {
                    **room.pose(d), "options": room.options(env, unit), "x": d.get("x") or 0, "y": d.get("y") or 0, "turn": d.get("turn", 0), "on": bool(d.get("on")),
                    "new": bool(d.get("new")), "changed": unit.id in hub.store.looks}))
            strips = [{"id": u.id, "name": u.name, "most": u.resizable} for u in units
                      if u.resizable and not u.count]
            h, real = self.hue_source(), scene is not self.example
            return {
                "room": {"moved": hub.moved, "hour": env["room"].get("hour"), "floor": env["room"].get("floor", room.FLOOR),
                         "things": [{"id": i, **t} for i, t in env["room"]["things"].items()]},
                "version": hub.version, "demo": self.demo, "introduced": hub.store.introduced,
                "searching": self.searching(), "lit": hub.lit, "starting": self.starting,
                "devices": devices, "strips": strips,
                "missing": [] if self.searching() else [{"id": i, "name": n} for i, n in hub.missing()],
                "messages": [m for m in (self.trouble, *(s.message for s in hub.sources)) if m],
                "live": hub.live.message(hub.settings.mode), "stay": hub.store.stay, "along": self.along,
                "order": [p for p in scene.places] if real else [],
                "example": [] if real else [self._device(p.unit, p.unit.name, {
                    **room.pose({"x": p.x, "y": p.y}), "options": {}, "x": p.x, "y": p.y, "turn": 0, "on": True})
                                            for p in scene.places.values()],
                "environments": [{"name": name, "places": [
                    [i, d["x"], d["y"], d.get("turn", 0)] for i, d in e["devices"].items() if d.get("on") and d.get("x") is not None]}
                    for name, e in hub.store.environments.items()],
                "current": hub.store.current,
                "route": {"start": env["start"], "end": env["end"], "center": env["center"],
                          "from": scene.start.id if real and scene.places else None,
                          "to": scene.end.id if real and scene.places else None},
                "settings": hub.settings.dump(), "specs": {n: v[1:] for n, v in E.SPECS.items()},
                "palettes": {n: ["#%02x%02x%02x" % c for c in stops] for n, stops in E.PALETTES.items()},
                "kinds": models.CHOICES,
                "hue": h and {"connected": bool(h.conf), "ready": h.ready and not h.message, "message": h.message,
                              "areas": h.areas, "area": h.area["id"] if h.area else None, "link": self.link},
                "apps": [{"name": a, "running": a in self.running_apps, "close": a in hub.store.close_apps,
                          "about": blocking.APPS[a][1]} for a in blocking.APPS
                         if a in self.running_apps or a in hub.store.close_apps],
                "older": list(paths.versions()) if SHOW_OLDER and not self.demo else [],
            }

    # ---- doing ----
    def do(self, action, args):
        method = getattr(self, "do_" + action, None)
        if not method:
            return {"error": f"unknown action {action}"}
        with self.lock:
            answer = method(**args)
        if action not in ("probe", "identify", "watch", "note"):
            self.changed()
        return answer

    def _known(self, uid):
        if uid not in self.hub.store.environment["devices"]:
            raise ValueError("that device is not here")

    # lights
    def do_start(self):
        if self.starting or self.hub.lit:
            return None
        if not self.hub.claim():
            return {"error": IN_USE}
        apps = [] if self.demo else list(self.hub.store.close_apps)
        self.starting = True

        def work():
            try:
                if apps:
                    blocking.close([a for a in blocking.running() if a in apps])
            finally:
                with self.lock:
                    if self.starting:  # not if Stop was pressed meanwhile
                        self.hub.start()
                    self.starting = False
        threading.Thread(target=work, daemon=True).start()
        return None

    def do_stop(self):
        self.starting = False
        self.hub.stop()

    def do_set(self, name, value):
        s = self.hub.settings
        if name not in ("brightness", "hue_brightness"):
            self.hub.keep((value if name == "mode" else s.mode) in calm.EFFECTS)
        s.load({**s.dump(), name: value})
        if name == "mode":
            self.hub.clock.restart()

    def do_reset(self):
        self.hub.settings.reset()

    # devices
    def do_move(self, id, x, y):
        self._known(id)
        x, y = float(x), float(y)
        if math.isfinite(x) and math.isfinite(y):
            self.hub.change(id, x=round(2 * min(80, max(-60, x))) / 2, y=round(2 * min(50, max(-40, y))) / 2)

    def do_put(self, poses):
        """You moved these in the 3D room: (id, place in centimeters, direction as a quaternion)."""
        self.hub.put(poses)

    def do_hour(self, hour):
        """The time of day in the room; None follows the clock of this PC."""
        self.hub.store.environment["room"]["hour"] = None if hour is None else float(hour) % 24

    def do_place(self, places):
        """Put several devices back where they were."""
        for id, x, y, turn in places:
            if id in self.hub.store.environment["devices"]:
                self.do_move(id, x, y)
                self.hub.change(id, turn=float(turn) % 4)

    def do_turn(self, id):
        self._known(id)
        self.hub.change(id, turn=(self.hub.store.environment["devices"][id].get("turn", 0) + 1) % 4)

    def do_on(self, id, on):
        self._known(id)
        self.hub.change(id, on=bool(on), new=False)

    def do_identify(self, id):
        self._known(id)
        return None if self.hub.blink(id) else {"error": IN_USE}

    def do_kind(self, id, kind):
        self._known(id)
        self.hub.look_of(id, kind=kind if kind in models.CHOICES else None, spots=None)

    def do_spots(self, id, spots=None):
        self._known(id)
        if spots is not None:
            spots = [[round(float(x), 3), round(float(y), 3)] for x, y in spots]
            if not all(math.isfinite(v) and abs(v) < 40 for spot in spots for v in spot):
                raise ValueError("a light is too far from its device")
        self.hub.look_of(id, spots=spots)

    def do_probe(self, id=None, light=0):
        """Light up one light, for as long as the window keeps asking."""
        if id is None:
            self.hub.probe = None
            return None
        self._known(id)
        if not self.hub.claim():
            return {"error": IN_USE}
        self.hub.probe = (id, int(light), time.perf_counter() + 4)
        self.hub.wake()
        return None

    def do_strip(self, id, count):
        self._known(id)
        source = next((s for s in self.hub.sources if any(u.id == id for u in s.units)), None)
        unit = source and next(u for u in source.units if u.id == id)
        if not unit or not unit.resizable or not 1 <= int(count) <= unit.resizable:
            raise ValueError("that number of LEDs is not possible")
        self.hub.change(id, count=int(count), on=True, new=False)
        getattr(source, "refresh_sizes", source.look_now)()
        if self.hub.claim():
            self.hub.identify[id] = time.perf_counter() + 6
        return None

    def do_forget(self, id):
        self.hub.forget(id)

    def do_search(self):
        for source in self.hub.sources:
            getattr(source, "search_again", source.look_now)()

    def do_arrange(self):
        self.hub.rearrange()

    def do_route(self, **ends):
        self.hub.route(**{k: ends[k] or None for k in ("start", "end", "center") if k in ends})

    # environments
    def _resized(self):
        for source in self.hub.sources:
            getattr(source, "refresh_sizes", source.wake)()

    def _name(self, name):
        name = " ".join(str(name).split())[:40]
        if not name:
            return None, {"error": "Give it a name first."}
        if name in self.hub.store.environments and name != self.hub.store.current:
            return None, {"error": "There already is an environment with that name."}
        return name, None

    def do_open(self, name):
        if name in self.hub.store.environments and name != self.hub.store.current:
            self.hub.switch(name)
            self._resized()

    def do_new(self, name):
        name, wrong = self._name(name)
        if wrong or name == self.hub.store.current:
            return wrong or {"error": "There already is an environment with that name."}
        self.hub.add(name)
        self._resized()
        return None

    def do_rename(self, name):
        name, wrong = self._name(name)
        if wrong:
            return wrong
        self.hub.rename(name)
        return None

    def do_delete(self):
        if len(self.hub.store.environments) < 2:
            return {"error": "This is your only environment."}
        self.hub.remove()
        self._resized()
        return None

    def do_introduced(self):
        self.hub.store.introduced = True

    # Light Studio itself
    def do_stay(self, on):
        self.hub.store.stay = bool(on)

    def do_along(self, on):
        if not self.demo:
            desktop.start_along(bool(on))
            self.along = desktop.starts_along()

    def do_note(self, text):
        """Something went wrong in the page itself."""
        paths.note(f"In the window: {text}")

    def do_watch(self, page, on):
        """A page that is minimized or covered needs no colors."""
        (self.window.hidden.discard if on else self.window.hidden.add)(str(page))

    # other apps
    def do_app(self, name, close):
        apps = self.hub.store.close_apps
        if name in blocking.APPS:
            self.hub.store.close_apps = [a for a in apps if a != name] + ([name] if close else [])

    # Hue
    def do_hue_find(self, address=None):
        self.do_hue_cancel()
        self.link_stop = stop = threading.Event()
        self.link = {"step": "search", "text": "Looking for a bridge on your network..."}

        def work():
            bridges = [b for b in [hue.about(address)] if b] if address else hue.discover()
            if stop.is_set():
                return
            if not bridges:
                self.link = {"step": "none", "text": "There is no Hue bridge at that address." if address else
                             "No bridge found. Is it on the same network as this PC?"}
            elif len(bridges) == 1:
                self._press(bridges[0], stop)
            else:
                self.link = {"step": "choose", "text": "Which bridge?", "bridges": bridges}
        threading.Thread(target=work, daemon=True).start()

    def do_hue_choose(self, address):
        bridge = next((b for b in (self.link or {}).get("bridges", []) if b["address"] == address), None)
        if bridge:
            threading.Thread(target=self._press, args=(bridge, self.link_stop), daemon=True).start()

    def _press(self, bridge, stop):
        self.link = {"step": "press", "text": f"Press the round button on {bridge['name']} now."}
        conf = hue.press_button(bridge, stop)
        if stop.is_set():
            return
        if conf:
            self.link = None
            self.hue_source().connect_to(conf)
        else:
            self.link = {"step": "none", "text": "The button was not pressed in time."}

    def do_hue_cancel(self):
        if self.link_stop:
            self.link_stop.set()
        self.link = None

    def do_hue_area(self, id):
        h = self.hue_source()
        if h and h.conf and id in [i for i, _ in h.areas]:
            h.connect_to({**h.conf, "area": id})

    # leaving
    def do_older(self, version):
        """Close this version and open an earlier one; each keeps its own settings."""
        file = paths.versions().get(version)
        if not file or self.demo:
            return {"error": "That version is not on this PC."}

        def leave():
            self.window.closing.set()
            self.close()
            subprocess.Popen([sys.executable, str(file)], cwd=file.parent)
        threading.Thread(target=leave).start()
        return None
