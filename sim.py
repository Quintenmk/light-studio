"""Simulated devices, to try or test a setup without owning it. They can misbehave on purpose."""
import time

import models
from shapes import Unit
from source import Lost, Source

TKL = [n for n, (x, _, _, _) in models.KEYS.items() if x < 18.4 and "ISO" not in n and n not in ("#", "Right Fn")]
FULL = [n for n in models.KEYS if "ISO" not in n and n not in ("#", "Right Fn") and not n.startswith("Media")]
SMALL = [n for n, (x, y, _, _) in models.KEYS.items() if x < 15 and y > 1.2 and n in TKL]


def make(uid, name, kind, zones, names=(), **more):
    return Unit(f"sim|{name}|{uid}", name, kind, zones, names, **more)


def keyboard(uid="1", name="Keyboard", names=TKL):
    return make(uid, name, "keyboard", [("Keyboard", len(names), (len(names), 1, list(range(len(names)))))],
                ["Key: " + n for n in names])


def nameless(columns=16, rows=5):
    """A keyboard that only says it has rows and columns."""
    n = columns * rows
    return make("1", "Unnamed keyboard", "keyboard", [("Keys", n, (columns, rows, list(range(n))))])


def mouse(uid="1", name="Mouse", usb=None):
    return make(uid, name, "mouse", [("Logo", 1, None), ("Scroll Wheel", 1, None), ("LED Strip", 9, None)], usb=usb)


def stand(uid="1"):
    return make(uid, "Headphone stand", "headset stand", [("Base LED Strip", 8, None), ("Logo", 1, None)])


def lamp(uid, x, name="Room light", lamp="hue_play", count=1):
    return make(uid, f"{name} {uid}", "light", [("Lamp", count, None)], sparse=True, spot=(x, -3), lamp=lamp)


def thing(kind, *zones):
    return make("1", kind.capitalize(), kind, [(name, count, None) for name, count in zones])


SETUPS = {
    "full desk": lambda: [stand(), keyboard(), mouse(), lamp("1", 1), lamp("2", 17)],
    "real models": lambda: [keyboard(name="SteelSeries Apex Pro TKL"), mouse(name="Razer Basilisk V3", usb="1532:0099"),
                            make("1", "Corsair ST100 RGB", "headset stand", [("Base", 8, None), ("Logo", 1, None)]),
                            lamp("1", 0, "Hue Play"), lamp("2", 20, "Hue Play")],
    "no lights": lambda: [],
    "only a keyboard": lambda: [keyboard()],
    "only a mouse": lambda: [mouse()],
    "only one lamp": lambda: [lamp("1", 9, lamp="sultan_bulb")],
    "small keyboard": lambda: [keyboard(names=SMALL, name="Small keyboard"), mouse()],
    "big keyboard": lambda: [keyboard(names=FULL, name="Big keyboard"), mouse(), lamp("1", 4)],
    "unnamed keyboard": lambda: [nameless(), mouse()],
    "no keyboard": lambda: [stand(), mouse(), lamp("1", 5), lamp("2", 12)],
    "two of the same": lambda: [keyboard(), mouse("left"), mouse("right")],
    "led strips": lambda: [keyboard(), make("1", "LED strip", "led strip", [("Strip", 60, None)]),
                           make("2", "Header", "led strip", [("Header", 0, None)], resizable=300, usable=False)],
    "six lamps": lambda: [lamp(str(i), i * 4.0, lamp=["hue_play", "sultan_bulb", "hue_go"][i % 3]) for i in range(5)]
                         + [lamp("5", 20, "Gradient strip", "hue_lightstrip", 7)],
    "everything": lambda: [keyboard(), mouse(), thing("headset", ("Left", 8), ("Right", 8)),
                           thing("mouse mat", ("Edge", 20)), thing("speaker", ("Left", 6), ("Right", 6)),
                           thing("microphone", ("Ring", 8)), thing("gamepad", ("Bar", 5)), thing("keypad", ("Bar", 4)),
                           thing("graphics card", ("Side", 12)), thing("motherboard", ("Cover", 8)),
                           thing("memory", ("Stick", 8)), thing("cooler", ("Ring", 12)), thing("case", ("Front", 10)),
                           thing("drive", ("Bar", 4)), thing("other", ("A", 1), ("B", 3))],
}


class Sim(Source):
    name = "Simulated devices"
    LOOK, RETRY = 0.1, 0.2

    def __init__(self, hub, setup="full desk", delay=0.0):
        super().__init__(hub)
        self.all = SETUPS[setup]()
        self.delay, self.began = delay, time.perf_counter()  # devices appear one by one, this far apart
        self.gone, self.fail = set(), None
        self.shown, self.frames_seen, self.released = {}, 0, 0

    def searching(self):
        return not self.ready or time.perf_counter() - self.began < self.delay * (len(self.all) + 1)

    def look(self):
        if self.fail:
            raise Lost(self.fail)
        arrived = len(self.all) if not self.delay else int((time.perf_counter() - self.began) / self.delay)
        for unit in self.all:
            count = self.hub.strip_length(unit.id)
            if unit.resizable and count and count != unit.count:
                self.all[self.all.index(unit)] = Unit(unit.id, unit.name, "led strip", [("Header", count, None)],
                                                      resizable=unit.resizable)
        return [u for u in self.all[:arrived] if u.id not in self.gone]

    def show(self, frames):
        if self.fail:
            raise Lost(self.fail)
        self.frames_seen += 1
        self.shown = {u.id: self.hub.leds(u, colors) for u, colors in frames}

    def release(self):
        self.shown = {}
        self.released += 1
