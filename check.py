"""Test every scenario without touching a real light:  python check.py          everything
                                                    python check.py hue screen  only these

Uses simulated devices, and pretend OpenRGB and Hue connections that speak the real protocols.
"""
import atexit
import itertools
import json
import math
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import winreg
from array import array
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import blocking
import calm
import desktop
import effects as E
import hue
import models
import orgb
import paths
import room
import sim
import web
from app import App
from hub import Hub, Store
from live import Live
from screen import Screen
from shapes import Unit, box
from web import Window

FOLDER = Path(tempfile.mkdtemp(prefix="light-studio-check-"))
atexit.register(shutil.rmtree, FOLDER, ignore_errors=True)


def store(name="studio", old=dict):
    return Store(FOLDER / f"{name}-{time.monotonic_ns()}.json", old=old)


def until(test, seconds=6.0):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        if test():
            return True
        time.sleep(0.02)
    return bool(test())


class FakeLive:
    """A screen that is red on the left and blue on the right."""
    def __init__(self):
        self.shows = Screen(open_screen=None)
        self.show(lambda x, y: (255, 0, 0) if x < 0.5 else (0, 0, 255))

    def show(self, color, columns=30, rows=16, passed=9.0):
        self.shows.blend(columns, rows, b"".join(
            bytes((*reversed(color((x + .5) / columns, (y + .5) / rows)), 0)) for y in range(rows) for x in range(columns)), passed)

    def picture(self, _calm):
        return self.shows.picture

    def message(self, _mode):
        return ""

    def close(self):
        pass


def open_hub(*sources, saved=None):
    h = Hub(saved or store(), sources, exclusive=False, live=FakeLive())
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
            for mode in [*E.MODES, "screen"]:
                for curve in (1.0, 2.5):
                    s = E.Settings({"mode": mode, "curve": curve, "surge_curve": curve})
                    peak = {}
                    for i in range(240):
                        out = E.render(scene, s, i / 30, scene.leds, h.live)
                        for led, color in zip(scene.leds, out):
                            assert all(0 <= v <= 1 for v in color), (name, mode, color)
                            peak[led.place.id] = max(peak.get(led.place.id, 0), max(color))
                    if not ids:
                        continue
                    low, high = sorted((scene.start.x, scene.end.x))  # Shot stays between its start and end
                    dark = [i for i, v in peak.items() if v <= 0.35 and low <= scene.places[i].x <= high]
                    assert not dark, (name, mode, start, end, dark)
        h.close()


def check_calm(mode):
    """A calm effect is slow until you speed it up, never goes dark on any setup, and does what it promises."""
    pace = {"drift": ("drift_speed", 1), "breathe": ("breathe_time", 2), "embers": ("embers_time", 2), "tide": ("tide_speed", 1)}[mode]  # the setting, and which of its ends is the slow one
    spec = calm.EFFECTS[mode].SETTINGS
    corners = [{}] + [dict(zip(spec, ends)) for ends in itertools.product(*((v[1], v[2]) for v in spec.values()))]
    for name in sim.SETUPS:
        h = open_hub(lambda x, n=name: sim.Sim(x, n))
        leds = h.scene.leds
        for n, corner in enumerate(corners):
            for colors in (["#ff0000", "#00ff00", "#0000ff"], ["#ffffff", "#0000ff"])[:1 if n else 2]:
                s = E.Settings({"mode": mode, "palette": "custom", "custom_colors": colors, "color_mode": "alternate", **corner})
                slow = not corner or corner[pace[0]] == spec[pace[0]][pace[1]]
                for start, seconds in ((0, 40 if name == "full desk" else 8), (1796, 8), (3e6, 5)):
                    last = None
                    for i in range(int(seconds * 15)):
                        now = E.render(h.scene, s, start + i / 15, leds, h.live)
                        where = name, corner, start + i / 15
                        assert len(now) == len(leds) and all(0 <= v <= 1 for c in now for v in c), where
                        assert min((max(c) for c in now), default=1) >= 0.1, ("goes dark", *where)
                        for a, b in zip(now, last or now):
                            assert max(abs(x - y) for x, y in zip(a, b)) * 15 <= (0.8 if slow else 5), ("too fast", *where, a, b)
                        last = now
                # each device is asked for separately, and must show the same picture
                assert all(E.render(h.scene, s, 77.7, p.leds, h.live) == [c for c, li in zip(E.render(h.scene, s, 77.7, leds, h.live), leds)
                                                                         if li.place is p] for p in h.scene.places.values()), name
        h.close()
    h = open_hub(sim.Sim)
    s, keys = E.Settings({"mode": mode}), next(p for p in h.scene.places.values() if p.unit.kind == "keyboard").leds
    look = lambda t, leds=keys, **own: E.render(h.scene, E.Settings({**s.dump(), **own}), t, leds, h.live)  # noqa: E731
    bright = lambda t, leds=keys, **own: [max(c) for c in look(t, leds, **own)]  # noqa: E731
    small = [li for p in h.scene.places.values() if not p.long for li in p.leds]
    for _way in range(2):
        globals()["promise_" + mode](h.scene, look, bright, keys, small)
        h.route(start=h.scene.end.id, end=h.scene.start.id)  # and from right to left
        keys = next(p for p in h.scene.places.values() if p.unit.kind == "keyboard").leds
        small = [li for p in h.scene.places.values() if not p.long for li in p.leds]
    h.close()


def check_fade():
    """Changing a calm effect, also by dragging a slider, never makes the lights jump; a lively one answers at once."""
    h = open_hub(sim.Sim)
    app, leds, clock = App(h, "full desk"), h.scene.leds, [100.0]
    real, time.perf_counter = time.perf_counter, lambda: clock[0]
    try:
        app.do("set", {"name": "mode", "value": "drift"})
        clock[0] += 50
        last = h.show(h.scene, leds, clock[0])
        steps = [("drift_speed", 0.5 + i / 10) for i in range(20)] + [("mode", m) for m in ("breathe", "embers", "tide", "drift")] + [("palette", "fire")]
        for name, value in steps:
            app.do("set", {"name": name, "value": value})
            for i in range(2 if name == "drift_speed" else 120):
                clock[0] += 0.025
                now = h.show(h.scene, leds, clock[0])
                worst = max(abs(x - y) for a, b in zip(now, last) for x, y in zip(a, b))
                assert worst < 0.05, (name, value, i, worst)
                last = now
        assert now == E.render(h.scene, h.settings, h.clock.at(clock[0]), leds), "still fading"
        app.do("set", {"name": "drift_width", "value": 40})
        app.do("set", {"name": "mode", "value": "pulse"})
        assert h.show(h.scene, leds, clock[0]) == E.render(h.scene, h.settings, h.clock.at(clock[0]), leds)
    finally:
        time.perf_counter = real
        app.close()


def promise_drift(scene, look, _bright, keys, _small):
    """The picture moves along the route at the chosen speed; at speed 0 it stands still."""
    assert look(5, drift_speed=0) == look(5000, drift_speed=0)
    assert len(set(look(5, drift_speed=0))) > 10, "a still desk still shows its bands"
    row = sorted((li for li in keys if abs(li.y - keys[0].y) < 0.1), key=lambda li: li.u)
    a, b = row[0], next(li for li in row if li.u >= row[0].u + 6)
    then = look(20, [a], drift_speed=0.5)[0]
    later = look(20 + (b.u - a.u) / 0.5, [b], drift_speed=0.5)[0]
    assert max(abs(x - y) for x, y in zip(then, later)) < 0.02, (then, later)
    assert max(abs(x - y) for p, q in zip(look(20), look(40)) for x, y in zip(p, q)) > 0.1, "it moves"


def promise_breathe(scene, look, bright, _keys, _small):
    """Everything together, in the chosen rhythm."""
    levels = [bright(20 + i / 4, scene.leds) for i in range(40)]
    assert all(max(v) - min(v) < 0.02 for v in levels), "not together"
    line = [v[0] for v in levels]
    assert max(line) > 0.85 and 0.3 < min(line) / max(line) < 0.5, line  # depth 60%
    ups = [a < b for a, b in zip(line, line[1:] + line[:1])]
    assert sum(a != b for a, b in zip(ups, ups[1:] + ups[:1])) == 2, "one breath in 10 seconds"


def promise_embers(_scene, look, bright, keys, small):
    """A few keys glow, each in its own time. Everything else is steady, and all of it is warm."""
    frames = [bright(20 + i / 2) for i in range(80)]
    shares = [sum(v > 0.5 for v in f) / len(f) for f in frames]
    assert 0.03 < min(shares) and max(shares) < 0.45, shares
    assert sum(max(f[k] for f in frames) > 0.5 for k in range(len(keys))) > 0.6 * len(keys), "always the same keys"
    few, many = (sum(sum(v > 0.5 for v in bright(20 + i, embers_amount=a)) for i in range(30)) for a in (0.05, 0.6))
    assert many > 3 * few, (few, many)
    steady = [bright(20 + i, small) for i in range(40)]
    assert all(max(v) - min(v) < 0.15 for v in zip(*steady)), "a lamp is not steady"
    assert all(r >= g >= b for t in (0, 33) for r, g, b in look(t) + look(t, small)), "not warm"


def promise_tide(scene, _look, bright, keys, _small):
    """The glow goes over, rests, and comes back the same way."""
    middle = lambda t: sum(v ** 4 * li.u for v, li in zip(bright(t, scene.leds), scene.leds)) / sum(v ** 4 for v in bright(t, scene.leds))  # noqa: E731
    line = [middle(i / 2) for i in range(160)]
    turns = [b for a, b, c in zip(line, line[1:], line[2:]) if (b - a) * (c - b) < -1e-9 and abs(b - a) + abs(c - b) > 0.02]
    assert max(line) - min(line) > 8, (min(line), max(line))
    assert line.index(max(line[:60])) > line.index(min(line[:60])), "it starts at the start of the route"
    far = line.index(max(line))
    assert min(line[far:]) < min(line) + 3, "it never comes back"
    assert len(turns) < 14, turns
    assert max(max(bright(i / 2)) for i in range(80)) > 0.75


def check_pulse():
    """A small device never shows two pulses' colors at once."""
    h = open_hub(sim.Sim)
    stand = next(p for p in h.scene.places.values() if p.unit.kind == "headset stand")
    s = E.Settings({"mode": "pulse", "palette": "rainbow", "color_mode": "alternate", "pulse_interval": 0.9, "pulse_step": 0.18})
    for i in range(300):
        assert len(set(E.render(h.scene, s, 5 + i / 30, stand.leds))) == 1, i
    h.close()
    # everything around the keyboard pulses together, however far it stands and however slow the ring is
    for setup in ("real models", "no keyboard", "six lamps", "led strips", "two of the same"):
        h = open_hub(lambda x, n=setup: sim.Sim(x, n))
        for i, uid in enumerate(h.scene.places):
            p = h.scene.places[uid]
            if p.unit.kind != "keyboard":
                h.change(uid, x=p.x + (-25 if p.x < 9 else 12) - 3 * i, y=p.y - 4 * i)
        s = E.Settings({"mode": "pulse", "pulse_step": 0.22, "pulse_interval": 3.0, "palette": "custom", "custom_colors": ["#ffffff"]})
        scene, first = h.scene, {}
        for i in range(400):
            for led, color in zip(scene.leds, E.render(scene, s, i / 100, scene.leds)):
                if color[0] > 0.5 and led.place.unit.kind != "keyboard":
                    first.setdefault(led.place.id, i / 100)
        assert len(first) == sum(p.unit.kind != "keyboard" for p in scene.places.values()), (setup, first)
        assert max(first.values()) - min(first.values()) <= 0.02, (setup, first)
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


def check_grid():
    """Every device covers whole squares and stands on the lines, also one that was placed before there was a grid."""
    for name in sim.SETUPS:
        h = open_hub(lambda hub, n=name: sim.Sim(hub, n))
        app = App(h, name)
        for turn in range(2):
            for p in h.scene.places.values():
                assert all(isinstance(v, int) for v in p.unit.size), (name, p.id, p.unit.size)
                assert all(v * 2 % 1 == 0 for v in (p.x, p.y)), (name, p.id, p.x, p.y)
            for uid in list(h.scene.places):
                app.do("move", {"id": uid, "x": 3.21, "y": 7.77})
                app.do("turn", {"id": uid})
        app.close()
    old = store()
    old.environment["devices"] = {"sim|Mouse|1": {"name": "Mouse", "on": True, "x": 22.349, "y": 3.029, "turn": 0}}
    h = open_hub(sim.Sim, saved=old)
    mouse = h.scene.places["sim|Mouse|1"]
    assert (mouse.x, mouse.y) == (22, 3.5), (mouse.x, mouse.y)
    h.close()


def check_room():
    """Everything keeps its exact place in the 3D room, and the effects follow it, also at an angle."""
    for x, y, turn in ((9.5, 3.5, 0), (-4, 3, 1), (22, -3, 3)):  # there and back
        there = room.pose({"x": x, "y": y, "turn": turn})
        assert room.place(**there) == {"x": x, "y": y, "turn": turn}, (x, y, turn, there)
    saved = store()
    h = open_hub(lambda x: sim.Sim(x, "real models"), saved=saved)
    app = App(h, "real models")
    state = app.state()
    assert [d["product"] for d in sorted(state["devices"], key=lambda d: d["name"])] == ["stand", "hue", "hue", "mouse", "keyboard"]
    uid = next(d["id"] for d in state["devices"] if d["product"] == "keyboard")
    s, before = E.Settings({"mode": "drift", "drift_speed": 0}), h.scene.places[uid]
    first = E.render(h.scene, s, 0, before.leds)
    half = math.pi / 8  # turned 45 degrees to the left, and lifted onto something
    app.do("put", {"poses": [[uid, [30.0, 4.0, 40.0], [0, math.sin(half), 0, math.cos(half)]], ["monitor", [1, 0, 20], [0, 0, 0, 2]]]})
    now = h.scene.places[uid]
    assert abs(now.x - (30 - room.ZERO[0]) / room.KEY) < 0.01 and E.render(h.scene, s, 0, now.leds) != first
    a, b, c, d = before.leds[0], before.leds[-1], now.leds[0], now.leds[-1]
    assert abs(math.hypot(a.x - b.x, a.y - b.y) - math.hypot(c.x - d.x, c.y - d.y)) < 1e-3, "a turned device changed its shape"
    turned = math.atan2(b.y - a.y, b.x - a.x) - math.atan2(d.y - c.y, d.x - c.x)
    assert abs(turned % math.tau - math.pi / 4) < 0.01, "it turned the other way"
    mine = next(x for x in app.state()["devices"] if x["id"] == uid)
    assert mine["at"] == [30.0, 4.0, 40.0] and next(t for t in app.state()["room"]["things"] if t["id"] == "monitor")["q"] == [0, 0, 0, 1]
    for wrong in ([uid, [float("nan"), 0, 0], [0, 0, 0, 1]], [uid, [0, 0, 5000], [0, 0, 0, 1]], [uid, [0, 0, 0], [0, 0, 0, 0]]):
        try:
            app.do("put", {"poses": [wrong]})
            raise AssertionError(("accepted", wrong))
        except ValueError:
            pass
    app.do("put", {"poses": [["nobody", [0, 0, 0], [0, 0, 0, 1]]]})
    moved = h.moved
    app.do("hour", {"hour": 21.5})
    app.do("new", {"name": "Evening"})  # a copy, with its own room from now on
    app.do("put", {"poses": [["monitor", [9, 0, 25], [0, 0, 0, 1]]]})
    h.units_changed()
    assert h.scene.places[uid].x == now.x, "a search moved it"
    app.do("open", {"name": "My desk"})
    assert h.moved > moved and app.state()["room"]["hour"] == 21.5
    assert h.store.environment["room"]["things"]["monitor"]["at"] == [1, 0, 20]
    app.do("turn", {"id": uid})  # by the old way: flat on the desk again
    assert not h.store.environment["devices"][uid].get("at")
    app.do("arrange", {})
    assert h.store.environment["room"]["things"]["monitor"]["at"] != [1, 0, 20]
    app.close()
    again = Store(saved.file)
    assert again.environments["Evening"]["room"]["things"]["monitor"]["at"] == [9, 0, 25]
    # your own room.json: its things, and its places for devices it knows
    folder = Path(tempfile.mkdtemp(dir=FOLDER))
    spots, slant = [[-20, 0, 20], [30, 0, 21]], [0, math.sin(0.35), 0, math.cos(0.35)]
    paths.write_json(folder / "room.json", {"floor": -80, "things": [{"id": "lamp", "product": "monitor", "at": [0, 0, 9], "q": [0, 0, 0, 1]}],
                                            "devices": [{"product": "mouse", "at": [45, 0, 70], "q": slant}, *({"product": "hue", "at": at, "q": [0, 0, 0, 1]} for at in spots)]})
    h = open_hub(lambda x: sim.Sim(x, "real models"), saved=Store(folder / "studio.json", old=dict))
    app = App(h, "real models")
    state = app.state()
    assert state["room"]["floor"] == -80 and [t["id"] for t in state["room"]["things"]] == ["lamp"]
    assert [d["at"] for d in sorted(state["devices"], key=lambda d: d["name"]) if d["product"] == "hue"] == spots
    placed = next(d for d in state["devices"] if d["product"] == "mouse")
    assert abs((placed["turn"] * math.pi / 2 + 0.7) % math.tau) < 0.01 and placed["on"], placed["turn"]
    app.close()


def check_screen():
    """Every light takes the color of its own side of the screen, fades to a new one, and goes dark with it."""
    h, s = open_hub(sim.Sim), E.Settings({"mode": "screen"})
    place = {p.unit.name: p for p in h.scene.places.values()}
    show = lambda name: E.render(h.scene, s, 0, place[name].leds, h.live)  # noqa: E731
    for name in ("Headphone stand", "Room light 1"):
        assert all(c[0] > 0.9 and c[2] < 0.1 for c in show(name)), (name, show(name))
    for name in ("Mouse", "Room light 2"):
        assert all(c[2] > 0.9 and c[0] < 0.1 for c in show(name)), (name, show(name))
    h.live.shows.calm = 0.2
    h.live.show(lambda x, y: (0, 0, 0), passed=0.1)
    assert 0.3 < max(show("Mouse")[0]) < 0.95, "should fade, not jump"
    h.live.show(lambda x, y: (0, 0, 0))
    assert max(max(c) for name in place for c in show(name)) == 0, "dark scenes stay dark"
    h.live.shows.picture = None
    assert max(max(c) for c in show("Keyboard")) == 0
    h.close()


def check_live():
    """The readers only work while an effect asks, tell what is wrong, and start again by themselves."""
    class Gpu:
        width, height, opened, closed, broken = 4, 3, 0, 0, False

        def __init__(self):
            Gpu.opened += 1

        def grab(self):
            if Gpu.broken:
                raise OSError("locked")
            return bytes([0, 0, 200, 0] * 12)

        def close(self):
            Gpu.closed += 1

    screen = Screen(Gpu)
    screen.IDLE = 0.3
    live = Live(screen=screen)
    assert not Gpu.opened
    assert until(lambda: live.picture(0.0)) and not live.message("screen")
    assert until(lambda: Gpu.closed == 1), "kept reading while nobody asked"
    Gpu.broken = True
    assert until(lambda: live.picture(0.0) and "can't be read" in live.message("screen"))
    Gpu.broken = False
    assert until(lambda: live.picture(0.0) and not live.message("screen")), "did not recover"
    live.close()
    assert until(lambda: Gpu.opened == Gpu.closed)


# ---- devices coming and going ---------------------------------------------------------
def check_even():
    """Updates go out at an even pace, not in the 16 ms steps of Windows' usual clock."""
    h = open_hub(sim.Sim)
    source, times = h.sources[0], []
    source.LOOK, show = 60, source.show
    source.show = lambda frames: (times.append(time.perf_counter()), show(frames))
    h.start()
    time.sleep(2)
    h.close()
    gaps = sorted(b - a for a, b in zip(times[5:], times[6:]))
    assert abs(gaps[len(gaps) // 2] - 1 / source.RATE) < 0.002, gaps[len(gaps) // 2]
    assert gaps[int(len(gaps) * 0.8)] < 1 / source.RATE + 0.006, gaps[-20:]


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
    strip = next(u for u in h.units() if u.resizable)
    assert strip.id not in h.scene.places
    h.change(strip.id, count=42, on=True)
    # the simulator, like OpenRGB, only becomes usable once it knows the length
    assert until(lambda: any(u.id == strip.id and len(u.lights) == 42 for u in h.units()))
    assert until(lambda: strip.id in h.scene.places)
    h.close()


# ---- what devices look like ------------------------------------------------------------------
def check_shapes():
    """Every light gets its own place on its device, for every type you can choose."""
    for setup in sim.SETUPS.values():
        for unit in setup():
            for kind in [None, *models.CHOICES]:
                models.dress(unit, {"kind": kind})
                assert len(unit.lights) == unit.count, (unit.name, kind)
                w, d = box(unit)
                spots = [(round(li.dx, 3), round(li.dy, 3)) for li in unit.lights]
                assert all(abs(x) <= w + 0.3 and abs(y) <= d + 0.3 for x, y in spots), (unit.name, kind, spots)
                if unit.kind == unit.reported:
                    assert len(set(spots)) == len(spots), (unit.name, kind, "lights on top of each other")


def check_recognition():
    """The best answer wins: you, then a known model, then what the device says, then its type."""
    basilisk = models.dress(sim.mouse(usb="1532:0099"))
    logo, wheel, *edge = basilisk.lights
    assert "Known" in basilisk.source_of_shape and wheel.dy < 0 < logo.dy
    assert [li.dx < 0 for li in edge] == [True] * 5 + [False] * 4 and edge[0].dy < edge[3].dy
    names = sim.TKL
    board = models.dress(sim.keyboard())
    a, space = board.lights[names.index("A")], board.lights[names.index("Space")]
    assert space.w > 5 and a.dy < space.dy and "names" in board.source_of_shape
    assert "grid" in models.dress(sim.nameless()).source_of_shape
    h = open_hub(sim.Sim)
    mouse = next(u for u in h.units() if u.name == "Mouse")
    spots = [[i * 0.1, 1.0] for i in range(11)]
    h.look_of(mouse.id, spots=spots)
    h.save()
    file = h.store.file
    h.close()
    again = open_hub(sim.Sim, saved=Store(file, old=dict))
    mouse = next(u for u in again.units() if u.name == "Mouse")
    assert [[li.dx, li.dy] for li in mouse.lights] == spots and mouse.source_of_shape == "Set by you"
    again.look_of(mouse.id, spots=None)
    assert mouse.source_of_shape != "Set by you"
    again.close()


def check_room():
    """Nothing covers anything else, neither in a guess nor in places taken over from version 5."""
    def overlaps(h):
        places = [p for p in h.scene.places.values() if p.unit.kind != "mouse mat"]
        out = []
        for i, a in enumerate(places):
            for b in places[:i]:
                (aw, ad), (bw, bd) = box(a.unit), box(b.unit)
                if abs(a.x - b.x) < aw + bw and abs(a.y - b.y) < ad + bd:
                    out.append((a.unit.name, b.unit.name))
        return out
    for name in sim.SETUPS:
        h = open_hub(lambda x: sim.Sim(x, name))
        if name != "six lamps":  # those stand where the bridge says, in the same row
            assert not overlaps(h), (name, overlaps(h))
        h.close()
    old = {"environments": {"Old desk": {"seen_devices": True, "settings": {"mode": "pulse"}, "devices": {
        "sim|Headphone stand|1": {"name": "Headphone stand", "on": True, "x": -2.89, "y": 3.78, "turn": 0},
        "sim|Keyboard|1": {"name": "Keyboard", "on": True, "x": 9.125, "y": 3.125, "turn": 0},
        "sim|Mouse|1": {"name": "Mouse", "on": True, "x": 20.93, "y": 3.75, "turn": 0},
        "sim|Room light 1|1": {"name": "Room light 1", "on": True, "x": 0.05, "y": -1.88, "turn": 0}}}},
        "current": "Old desk", "close_apps": ["Hue Sync"]}
    h = open_hub(sim.Sim, saved=store(old=lambda: old))
    assert h.settings.mode == "pulse" and h.store.current == "Old desk" and not h.store.introduced
    assert not overlaps(h), overlaps(h)
    assert h.scene.start.unit.name == "Headphone stand" and h.scene.end.unit.name == "Mouse"
    h.settle()
    x = h.scene.places["sim|Mouse|1"].x
    h.change("sim|Mouse|1", x=12.0)  # moved by hand afterwards: stays there
    h.units_changed()
    assert x > 18 and h.scene.places["sim|Mouse|1"].x == 12.0
    h.close()


# ---- the window --------------------------------------------------------------------------------
def check_window():
    """The page gets what it needs, every button does its job, and other pages on this PC get nothing."""
    h = open_hub(sim.Sim)
    app = App(h, "full desk")
    window = Window(app, FOLDER)
    threading.Thread(target=window.server.serve_forever, daemon=True).start()

    def ask(path, body=None, key=window.key, host=None):
        request = urllib.request.Request(f"http://{window.host}{path}", body, {"X-Key": key, **({"Host": host} if host else {})})
        try:
            with urllib.request.urlopen(request, timeout=3) as reply:
                return reply.status, reply.read(20000)
        except urllib.error.HTTPError as error:
            return error.code, b""
    do = lambda action, **args: json.loads(ask("/do", json.dumps({"action": action, **args}).encode())[1])  # noqa: E731
    for file in ("/", "/app.js", "/draw.js", "/desk3d.js", "/style.css", "/icon.svg", "/3d/engine.js", "/3d/pictures.js", "/3d/products/desk.js"):
        assert ask(file)[0] == 200, file
    assert ask("/../app.py")[0] == 404 and ask("/hub.py")[0] == 404
    assert ask("/do", b"{}", key="wrong")[0] == 403 and ask("/events?key=wrong")[0] == 403
    assert ask("/ping?key=" + window.key, host="evil.example")[0] == 403
    assert ask("/ping?key=" + window.key) == (200, b"Light Studio")
    state, mouse = app.state(), next(u.id for u in h.units() if u.name == "Mouse")
    version, which, colors = app.frame().split(" ")
    assert which == "desk" and int(version) == state["version"] and len(colors) == 6 * len(h.scene.leds)
    assert not any(d["kind"] == "led strip" for d in state["devices"])
    assert do("start") == {} and until(lambda: h.sources[0].shown)
    do("move", id=mouse, x=30, y=2)
    do("turn", id=mouse)
    assert h.scene.places[mouse].x == 30 and h.store.environment["devices"][mouse]["turn"] == 1
    assert do("probe", id=mouse, light=3) == {}
    assert until(lambda: [i for i, c in enumerate(h.sources[0].shown[mouse]) if c == (255, 255, 255)] == [3])
    do("probe")
    assert do("place", places=[[mouse, 21, 3, 0], ["nothing", 1, 1, 0]]) == {}
    assert (h.scene.places[mouse].x, h.store.environment["devices"][mouse]["turn"]) == (21, 0)
    do("stay", on=False)
    assert app.state()["stay"] is False and h.store.stay is False
    do("set", name="mode", value="screen")
    assert len(app.frame().split(" ")) == 3 + (h.live.__class__ is Live)
    do("set", name="mode", value="shot")
    do("on", id=mouse, on=False)
    assert mouse not in h.scene.places
    for wrong in (dict(action="move", id="nothing", x=1, y=1), dict(action="nonsense"), dict(action="set", name="mode"),
                  dict(action="spots", id=mouse, spots=[["a", 1]])):
        assert "error" in do(**wrong), wrong
    assert "error" in do("new", name=" ") and do("new", name="Evening") == {} and h.store.current == "Evening"
    assert "error" in do("rename", name="My desk") and do("open", name="My desk") == {}
    assert do("stop") == {} and until(lambda: not h.sources[0].shown)
    # Stop also counts while other apps are still being closed
    blocking.running, blocking.close = lambda: ["Hue Sync"], lambda apps: time.sleep(0.5)
    app.demo, h.store.close_apps = None, ["Hue Sync"]
    do("start")
    assert app.starting and do("stop") == {}
    time.sleep(0.8)
    assert not h.lit and not app.starting
    do("start")
    assert until(lambda: h.sources[0].shown) and not app.starting
    window.closing.set()
    window.server.shutdown()
    app.close()


def check_closing():
    """Closing the window keeps the lights on if you want that, and otherwise ends the program."""
    class Icon:
        there = True

        def __init__(self, menu, about, leave):
            self.menu, self.about, self.said, self.gone = menu, about, [], False

        def refresh(self):
            pass

        def say(self, *text):
            self.said.append(text)

        def close(self):
            self.gone = True

    def run(lit, stay=True, there=True):
        h = open_hub(sim.Sim)
        h.store.stay = stay
        window = Window(App(h, "full desk"), Path(tempfile.mkdtemp(dir=FOLDER)))
        opened = []
        window.open = lambda: opened.append(1)
        icon = type("Icon", (Icon,), {"there": there})
        thread = threading.Thread(target=window.run, kwargs={"patience": 0.5, "tray": icon}, daemon=True)
        thread.start()
        if lit:
            window.app.do("start", {})
            assert until(lambda: h.lit)
        page = urllib.request.urlopen(f"http://{window.host}/events?page=a&{window.address.split('?')[1]}", timeout=5)
        assert page.readline() == b"retry: 500\n" and until(lambda: window.viewers and opened)
        page.close()  # the window is closed
        return h, window, thread
    for case in (dict(lit=False), dict(lit=True, stay=False), dict(lit=True, there=False)):
        h, window, thread = run(**case)
        thread.join(6)
        assert not thread.is_alive() and window.tray.gone and not (window.folder / "open.json").exists(), case
        window.app.close()
        assert not h.sources[0].shown
    h, window, thread = run(lit=True)
    assert until(lambda: window.tray.said), "did not say that it stays"
    time.sleep(1)
    assert thread.is_alive() and h.sources[0].shown and h.store.told
    assert Window.already_open(window.folder, show=False)
    lines = {line[0]: line for line in window.tray.menu() if line}
    assert "Stop lights" in lines and "lights on" in window.tray.about()
    lines["Stop lights"][1]()
    assert until(lambda: not h.sources[0].shown) and "Start lights" in [line[0] for line in window.tray.menu() if line]
    window.app.do("new", {"name": "Evening"})
    ticked = [line[0] for line in window.tray.menu() if line and line[2]]
    assert ticked == ["Evening"], ticked
    lines["Quit"][1]()
    thread.join(6)
    assert not thread.is_alive() and not Window.already_open(window.folder, show=False)
    window.app.close()


def check_stream():
    """One picture that fails does not close the window; a covered window gets no colors; lasting trouble is
    shown, and written down once."""
    h = open_hub(sim.Sim)
    window = Window(App(h, "full desk"), FOLDER)
    threading.Thread(target=window.server.serve_forever, daemon=True).start()
    page = urllib.request.urlopen(f"http://{window.host}/events?page=p1&{window.address.split('?')[1]}", timeout=5)
    kinds = lambda count: [page.readline()[:5] for _ in range(count)]  # noqa: E731
    assert b"event" in kinds(8) and b"data:" in kinds(4)
    frame, window.app.frame = window.app.frame, lambda: 1 / 0
    time.sleep(0.4)
    window.app.frame = frame
    assert until(lambda: b"data:" in kinds(2)), "never came back"
    window.app.do("watch", {"page": "p1", "on": False})
    until(lambda: kinds(1) == [b":\n"])
    assert b"data:" not in kinds(6)
    window.app.do("watch", {"page": "p1", "on": True})
    assert until(lambda: b"data:" in kinds(1))
    paths.errors, state = FOLDER / "errors.txt", window.app.state
    window.app.state = lambda: {}["no such thing"]
    assert until(lambda: page.readline() == b"event: trouble\n") and b"KeyError" in page.readline()
    window.app.state = state
    assert until(lambda: page.readline() == b"event: state\n"), "the desk never came back"
    window.app.do("note", {"text": "x is not defined"})
    text, paths.errors = paths.errors.read_text(encoding="utf-8"), None
    assert text.count("KeyError") == 1 and "In the window: x is not defined" in text
    window.closing.set()
    rest = page.read()
    assert b"event: bye" in rest
    window.server.shutdown()
    window.app.close()


def check_hello():
    """Another program on the port of an earlier start is not taken for Light Studio."""
    stranger = socket.create_server(("127.0.0.1", 0))

    def answer():
        client, _ = stranger.accept()
        client.recv(1000)
        client.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nhi")
        client.close()
    threading.Thread(target=answer, daemon=True).start()
    folder = Path(tempfile.mkdtemp(dir=FOLDER))
    paths.write_json(folder / "open.json", {"address": f"http://127.0.0.1:{stranger.getsockname()[1]}/?key=x"})
    assert not Window.already_open(folder, show=False)


def check_taking_over():
    """After an update, or a step back, opening Light Studio replaces the one that still runs, and the lights go back first."""
    h = open_hub(sim.Sim)
    window = Window(App(h, "full desk"), Path(tempfile.mkdtemp(dir=FOLDER)))
    threading.Thread(target=window.server.serve_forever, daemon=True).start()
    file = window.folder / "open.json"
    for made, same in ((web.MADE, True), (web.MADE + 1, False), (None, False)):  # None: from before versions had this
        paths.write_json(file, {"address": window.address, **({"made": made} if made else {})})
        assert Window.already_open(window.folder, show=False) == same, made
    window.server.shutdown()
    window.app.close()
    # another program with an icon of its own: never the real name here, or this would close your Light Studio
    name, done = f"LightStudioCheck{os.getpid()}x", FOLDER / "given back.txt"
    other = subprocess.Popen([sys.executable, "-B", "-c", f"""
import desktop, pathlib, threading, time
desktop.Tray.NAME, desktop.Tray._add, asked = {name!r}, lambda self: None, threading.Event()
def leave():
    time.sleep(0.5)
    pathlib.Path({str(done)!r}).write_text("yes")
    asked.set()
tray = desktop.Tray(list, str, leave)
print("ready", flush=True)
asked.wait(20)
"""], cwd=paths.HERE, stdout=subprocess.PIPE, text=True)
    assert other.stdout.readline().strip() == "ready"
    assert desktop.take_over(name + "nobody") and other.poll() is None, "closed the wrong one"
    assert desktop.take_over(name) and other.poll() is not None and done.read_text() == "yes"
    other.stdout.close()


# ---- saved environments ------------------------------------------------------------------
def check_saving():
    """A file that is held for a moment is saved a moment later; a full disk is reported and never stops the rest."""
    file, real, tries = FOLDER / "held.json", os.replace, []

    def held(a, b):
        tries.append(1)
        if len(tries) < 3:
            raise PermissionError("in use")
        real(a, b)
    os.replace = held
    paths.write_json(file, {"a": 1})
    os.replace = real
    assert paths.read_json(file) == {"a": 1} and len(tries) == 3
    h = open_hub(sim.Sim)
    app, save = App(h, "full desk"), h.store.save

    def full():
        raise OSError(28, "No space left on device")
    h.store.save = full
    app.do("set", {"name": "brightness", "value": 0.5})
    assert until(lambda: any("can't be saved" in m for m in app.state()["messages"]))
    h.store.save = save
    assert until(lambda: not app.state()["messages"]), app.state()["messages"]
    assert paths.read_json(h.store.file)["environments"]["My desk"]["settings"]["brightness"] == 0.5
    h.store.save = full
    h.start()
    assert until(lambda: h.sources[0].shown)
    app.close()
    assert not h.sources[0].shown, "lights not given back"


def check_from_version_6():
    """Everything from version 6 stays as it was: places, types you chose, and no first-time setup."""
    saved = {"current": "B", "close_apps": ["Hue Sync"], "introduced": True, "looks": {"sim|Mouse|1": {"kind": "speaker"}},
             "environments": {"A": {"devices": {}}, "B": {"seen_devices": True, "settings": {"mode": "pulse"}, "devices": {
                 "sim|Keyboard|1": {"name": "Keyboard", "on": True, "x": 9.0, "y": 3.0, "turn": 0},
                 "sim|Mouse|1": {"name": "Mouse", "on": True, "x": 10.0, "y": 3.0, "turn": 1}}}}}
    earlier, paths.earlier = paths.earlier, lambda name: saved if name == "studio.json" else None
    try:
        from hub import from_before
        s = store(old=from_before)
    finally:
        paths.earlier = earlier
    h = open_hub(sim.Sim, saved=s)
    mouse = h.scene.places["sim|Mouse|1"]
    assert s.introduced and s.stay and s.current == "B" and h.settings.mode == "pulse"
    assert (mouse.x, mouse.y, mouse.unit.kind) == (10.0, 3.0, "speaker"), "moved although you put it there"
    h.close()


def check_startup():
    """Starting along with Windows: only this version's own entry is ever added or removed."""
    desktop.RUN = f"Software\\Light Studio check {os.getpid()}"  # not the place Windows really looks
    try:
        assert not desktop.starts_along()
        desktop.start_along(True)
        assert desktop.starts_along() and desktop.command().endswith("--background")
        mine, desktop.command = desktop.command, lambda: "another version"
        desktop.start_along(False)
        desktop.command = mine
        assert desktop.starts_along(), "removed another version's entry"
    finally:
        desktop.start_along(False)
        assert not desktop.starts_along()
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, desktop.RUN)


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
    again = open_hub(sim.Sim, saved=Store(file, old=dict))
    assert again.store.current == "Evening" and again.settings.mode == "surge" and again.store.introduced is False
    assert keyboard not in again.scene.places and len(again.scene.places) == 4
    again.remove()
    assert again.store.current == "My desk"
    again.close()
    file.write_text("{ damaged")
    assert Store(file, old=dict).environment["devices"] == {} and file.with_suffix(".broken.json").exists()


def check_other_port():
    """The same device in another USB port has another address; twins are never guessed."""
    unit = lambda i, n="Mouse": Unit(i, n, "mouse", [("Logo", 1, None)])  # noqa: E731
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
    assert keyboard.grid and [(li.dx, li.dy) for li in keyboard.lights[:5]] == [(-1, -.5), (0, -.5), (1, -.5), (-1, .5), (1, .5)]
    assert keyboard.count == len(keyboard.lights) == 9 and keyboard.lights[-1].dy > 1, "the light bar belongs in front"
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
            "device": [{"id": "d1", "metadata": {"name": "Lamp", "archetype": "hue_play"}},
                       {"id": "d2", "metadata": {"name": "Gradient strip", "archetype": "hue_lightstrip"}}],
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
    assert lamp.spot[0] < strip.spot[0] and (lamp.style, strip.style) == ("bar", "strip")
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
    began = time.perf_counter()
    title = " ".join([name[6:].replace("_", " "), *(f"({a if isinstance(a, str) else a[0]})" for a in args)])
    try:
        globals()[name](*args)
        return True, f"ok      {title}  ({time.perf_counter() - began:.1f} s)"
    except Exception as error:  # noqa: BLE001 - report every test
        line = error.__traceback__
        while line.tb_next:
            line = line.tb_next
        return False, f"FAILED  {title}: {type(error).__name__} {error} (line {line.tb_lineno})"


if __name__ == "__main__":
    jobs = [("check_effects", ([setup],)) for setup in sim.SETUPS]
    jobs += [(n, ()) for n in list(globals()) if n.startswith("check_") and n not in ("check_effects", "check_calm")]
    jobs += [("check_calm", (mode,)) for mode in calm.EFFECTS]
    jobs = [job for job in jobs if not sys.argv[1:] or any(word in f"{job[0]} {job[1]}" for word in sys.argv[1:])]
    good = True
    with ProcessPoolExecutor(min(8, max(2, (os.cpu_count() or 2) // 2))) as pool:
        for passed, line in pool.map(run, jobs):
            good = good and passed
            print(line, flush=True)
    print("All scenarios passed." if good else "Some scenarios failed.")
    raise SystemExit(not good)
