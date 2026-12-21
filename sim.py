"""Simulated devices, to try or test a setup without owning it. They can misbehave on purpose."""
import time

from shapes import Light, Unit, keys, ring, strip, underglow
from source import Lost, Source


def board(columns, rows):
    return keys(list(range(columns * rows)), columns, rows, columns * rows)


def make(uid, name, kind, lights, **more):
    return Unit(f"sim|{name}|{uid}", name, kind, lights, **more)


def keyboard(uid="1", name="Keyboard", columns=18, rows=6):
    return make(uid, name, "keyboard", board(columns, rows), grid=True)


def mouse(uid="1", name="Mouse"):
    return make(uid, name, "mouse", [Light(0.27), Light(-0.54), *underglow(9)])


def stand(uid="1"):
    return make(uid, "Headphone stand", "headset stand", [*ring(8), Light()])


def lamp(uid, x, name="Room light"):
    return make(uid, f"{name} {uid}", "light", [Light()], sparse=True, spot=(x, -1.9))


SETUPS = {
    "full desk": lambda: [stand(), keyboard(), mouse(), lamp("1", 1), lamp("2", 17)],
    "no lights": lambda: [],
    "only a keyboard": lambda: [keyboard()],
    "only a mouse": lambda: [mouse()],
    "only one lamp": lambda: [lamp("1", 9)],
    "small keyboard": lambda: [keyboard(columns=15, rows=5, name="Small keyboard"), mouse()],
    "big keyboard": lambda: [keyboard(columns=23, rows=6, name="Big keyboard"), mouse(), lamp("1", 4)],
    "no keyboard": lambda: [stand(), mouse(), lamp("1", 5), lamp("2", 12)],
    "two of the same": lambda: [keyboard(), mouse("left"), mouse("right")],
    "led strips": lambda: [keyboard(), make("1", "LED strip", "led strip", strip(60)),
                           make("2", "LED strip", "led strip", [], resizable=300, usable=False,
                                note="how many LEDs does this strip have?")],
    "six lamps": lambda: [lamp(str(i), i * 4.0) for i in range(6)],
}


class Sim(Source):
    name = "Simulated devices"
    LOOK, RETRY = 0.1, 0.2

    def __init__(self, hub, setup="full desk", delay=0.0):
        super().__init__(hub)
        self.all = SETUPS[setup]()
        self.delay, self.began = delay, time.monotonic()  # devices appear one by one, this far apart
        self.gone, self.fail = set(), None
        self.shown, self.frames_seen, self.released = {}, 0, 0

    def look(self):
        if self.fail:
            raise Lost(self.fail)
        arrived = len(self.all) if not self.delay else int((time.monotonic() - self.began) / self.delay)
        for unit in self.all:
            count = self.hub.strip_length(unit.id)
            if unit.resizable and count and count != len(unit.lights):
                self.all[self.all.index(unit)] = Unit(unit.id, unit.name, unit.kind, strip(count), resizable=unit.resizable)
        return [u for u in self.all[:arrived] if u.id not in self.gone]

    def show(self, frames):
        if self.fail:
            raise Lost(self.fail)
        self.frames_seen += 1
        self.shown = {u.id: self.hub.leds(u, colors) for u, colors in frames}

    def release(self):
        self.shown = {}
        self.released += 1
