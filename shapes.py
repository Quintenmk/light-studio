"""What a device is to the effects: a set of lights, each with a place on the desk.

Everything is measured in keys (one keyboard key is 1 wide, about 19 mm). The desk's x runs left to
right and y back to front; a keyboard without number pad covers 0 to 18.25 and 0 to 6.25.
models.py works out where a device's lights are.
"""
import math

TAU = 2 * math.pi
WIDE = 4.0  # effects travel across a strip or keyboard longer than this, instead of lighting it up as one
MIDDLE = (9.125, 3.125)


class Light:
    """One light: where it is relative to its device's middle, and its place on a ring or strip."""
    __slots__ = ("dx", "dy", "angle", "t", "w", "h")

    def __init__(self, dx=0.0, dy=0.0, angle=None, t=None, w=0.0, h=0.0):
        self.dx, self.dy, self.angle, self.t, self.w, self.h = dx, dy, angle, t, w, h


class Unit:
    """One thing you can place on the desk: a device, a strip on a motherboard header, a Hue lamp.

    zones: (name, number of lights, None or (columns, rows, light number or None per cell)), as reported.
    models.dress() turns that into lights with places."""

    def __init__(self, uid, name, kind, zones, names=(), usb=None, lamp=None, sparse=False, resizable=None,
                 usable=True, note="", spot=None, addr=None):
        self.id, self.name, self.reported, self.zones, self.names = uid, name, kind, zones, list(names)
        self.usb, self.lamp = usb, lamp
        self.sparse = sparse        # a lone room light: effects reach it a bit wider
        self.resizable = resizable  # the most LEDs this strip can have, if you must say how many it has
        self.usable, self.note = usable, note
        self.spot = spot            # where the device itself says it stands, if it knows
        self.addr = addr            # private to the source
        self.kind, self.lights, self.size, self.grid, self.whole = kind, [], (4.0, 4.0), False, True
        self.gamma, self.style, self.source_of_shape = 1.6, None, ""

    @property
    def count(self):
        return sum(z[1] for z in self.zones)


def turned(dx, dy, quarter):
    """quarter: how many quarter turns; it can also be in between."""
    for _ in range(int(quarter % 4)):
        dx, dy = -dy, dx
    rest = quarter % 1 * TAU / 4
    return (dx * math.cos(rest) - dy * math.sin(rest), dx * math.sin(rest) + dy * math.cos(rest)) if rest else (dx, dy)


# ---- a first guess at where things stand -----------------------------------------------
LEFT = {"headset stand", "headset", "speaker", "microphone"}
INSIDE = {"motherboard", "memory", "graphics card", "cooler", "case", "drive"}  # inside the PC


def usual_spot(unit):
    if unit.spot:
        return list(unit.spot)
    if unit.kind == "keyboard":
        return list(MIDDLE)
    if unit.kind in ("led strip", "light"):
        return [MIDDLE[0], -3.0]
    if unit.kind in LEFT:
        return [-6.0, 3.4]
    if unit.kind in INSIDE:
        return [28.0, 1.0]
    return [21.0, 3.6]  # mouse, mouse mat, keypad and anything unknown


def box(unit, turn=0):
    w, d = unit.size
    if turn % 1:  # at an angle it needs more room
        c, s = abs(math.cos(turn * TAU / 4)), abs(math.sin(turn * TAU / 4))
        return (w * c + d * s) / 2, (w * s + d * c) / 2
    return (d / 2, w / 2) if turn % 2 else (w / 2, d / 2)


def on_grid(unit, spot, turn=0):
    """The desk is a grid of one key per square, and every device is a whole number of squares. This puts its
    edges on the nearest lines. Halfway between two lines is fine too: that is where middles can line up."""
    return [v if v * 2 % 1 == 0 else round(v - half) + half for v, half in zip(spot, box(unit, turn))]


def make_room(unit, spot, turn, taken, gap=1):
    """Move a device outwards until it no longer covers another. taken: (x, y, half width, half depth)."""
    x, y = on_grid(unit, spot, turn)
    hw, hd = box(unit, turn)
    back = unit.kind in ("light", "led strip")
    step = (0, -1) if back else (-1, 0) if x < MIDDLE[0] else (1, 0)
    for _ in range(400):
        if all(abs(x - tx) >= hw + tw + gap or abs(y - ty) >= hd + td + gap for tx, ty, tw, td in taken):
            break
        x, y = x + step[0], y + step[1]
    return [x, y]
