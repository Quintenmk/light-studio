"""What a device looks like to the effects: a set of lights, each with a place on the desk.

Everything is measured in keys (one keyboard key is 1 wide, about 19 mm). The desk's x runs left to
right and y back to front; a normal keyboard without number pad covers 0 to 18.25 and 0 to 6.25.
"""
import math

TAU = 2 * math.pi
WIDE = 4.0  # a device longer than this has effects travel across it, instead of lighting up as one


class Light:
    """One light: where it is relative to its device's middle, and its place on a ring or strip."""
    __slots__ = ("dx", "dy", "angle", "t", "w")

    def __init__(self, dx=0.0, dy=0.0, angle=None, t=None, w=0.86):
        self.dx, self.dy, self.angle, self.t, self.w = dx, dy, angle, t, w


class Unit:
    """One thing you can place on the desk: a device, a strip on a motherboard header, a Hue light."""

    def __init__(self, uid, name, kind, lights, source=None, grid=False, sparse=False, resizable=None,
                 usable=True, note="", spot=None, addr=None):
        self.id, self.name, self.kind, self.lights, self.source = uid, name, kind, lights, source
        self.grid = grid            # keys in rows
        self.sparse = sparse        # a lone room light: effects reach it a bit wider
        self.resizable = resizable  # the most LEDs this strip can have, if you must say how many it has
        self.usable, self.note = usable, note
        self.spot = spot            # where the device itself says it stands, if it knows
        self.addr = addr            # private to the source
        self.gamma = 1.15 if grid else 1.6


# ---- shapes ------------------------------------------------------------------------
def ring(count, radius=1.21):
    return [Light(radius * math.cos(TAU * i / count), radius * math.sin(TAU * i / count), angle=TAU * i / count)
            for i in range(count)]


def strip(count, length=None):
    if count == 1:
        return [Light()]
    length = min(12.0, count * 0.6) if length is None else length
    return [Light(length * (i / (count - 1) - 0.5), t=i / (count - 1)) for i in range(count)]


def underglow(count):
    """The strip along a mouse's edge: a U seen from above."""
    return [Light(2.68 * (t - 0.5), 1.6 * math.sin(math.pi * t) - 0.4, t=t)
            for t in (i / max(1, count - 1) for i in range(count))]


def keys(matrix, width, height, count):
    """Lights of a key grid as the device reports it: `matrix` holds a light number (or None) per cell."""
    lights = [Light() for _ in range(count)]
    seen = set()
    for i, number in enumerate(matrix):
        if number is not None and number < count and number not in seen:
            seen.add(number)
            lights[number] = Light(i % width + 0.5 - width / 2, i // width + 0.5 - height / 2)
    return lights


def extent(lights):
    """Half the width and half the depth of a set of lights."""
    return max((abs(l.dx) for l in lights), default=0.0), max((abs(l.dy) for l in lights), default=0.0)


def turned(dx, dy, quarter):
    for _ in range(quarter % 4):
        dx, dy = -dy, dx
    return dx, dy


# ---- a first guess at where things stand -----------------------------------------------
LEFT = {"headset stand", "headset", "speaker", "microphone", "light"}
INSIDE = {"motherboard", "memory", "graphics card", "cooler", "case", "drive"}  # inside the PC


def guess_spot(unit, taken):
    """A free spot for a new device. taken: (x, y, half width, half depth) of what is already placed."""
    if unit.spot:
        return list(unit.spot)
    hw, hd = extent(unit.lights)
    hw, hd = max(hw, 1.3) + 0.4, max(hd, 0.8) + 0.4
    if unit.kind == "keyboard":
        x, y, step = 9.125, 3.125, (0, 7.0)
    elif unit.kind == "led strip":
        x, y, step = 9.125, -1.9, (0, -1.5)
    elif unit.kind in LEFT:
        x, y, step = -2.7, 3.75, (0, -1.0)
    elif unit.kind in INSIDE:
        x, y, step = 25.5, -1.0, (0, 1.0)
    else:  # mouse, mouse mat, keypad and anything unknown
        x, y, step = 20.93, 3.75, (1.0, 0)
    for _ in range(60):
        if all(abs(x - tx) >= hw + tw or abs(y - ty) >= hd + td for tx, ty, tw, td in taken):
            break
        x, y = x + step[0], y + step[1]
    return [x, y]
