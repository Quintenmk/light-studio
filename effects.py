"""The effects: Shot, Surge, Pulse, Music and Screen, for any set of devices.

Nothing here knows a brand or a model. Each effect only looks at where each light is and at the route:
the device it starts from and the device it ends at. Everything is worked out from the clock, so every
device can be told in advance what to show; Music and Screen also follow what live.py hears and sees.
Distances are in keys (see shapes.py).
"""
import math

from shapes import TAU, WIDE, turned

PALETTES = {
    "plasma": [(0, 90, 255), (140, 0, 255), (255, 0, 170), (0, 200, 255)],
    "fire": [(255, 190, 30), (255, 80, 0), (255, 10, 0), (255, 130, 0)],
    "ice": [(170, 240, 255), (0, 160, 255), (0, 50, 255), (110, 200, 255)],
    "toxic": [(170, 255, 0), (0, 255, 60), (0, 255, 190), (90, 255, 0)],
    "vapor": [(255, 0, 200), (0, 230, 255), (150, 0, 255), (255, 60, 120)],
    "rainbow": [(255, 0, 0), (255, 140, 0), (255, 255, 0), (0, 255, 0), (0, 220, 255), (0, 0, 255), (170, 0, 255)],
}
# name: (default, lowest, highest, step, tab)
SPECS = {
    "brightness": (1.0, 0.1, 1.0, 0.05, "General"),
    "hue_brightness": (0.6, 0.0, 1.0, 0.05, "General"),
    "color_drift": (0.015, 0.0, 0.2, 0.005, "Colors"),
    "tail_shift": (0.04, 0.0, 0.3, 0.01, "Colors"),
    "charge": (0.8, 0.2, 7.8, 0.2, "Shot"),
    "shot_speed": (25, 5, 100, 1, "Shot"),
    "after": (1.4, 0.2, 4.0, 0.1, "Shot"),
    "curve": (1.0, 1.0, 2.5, 0.05, "Shot"),
    "tail_keys": (7, 1, 25, 1, "Shot"),
    "shot_rows": (3.0, 1.0, 6.0, 0.5, "Shot"),
    "surge_speed": (13, 5, 100, 1, "Surge"),
    "surge_curve": (1.0, 1.0, 2.5, 0.05, "Surge"),
    "surge_gap": (1.3, 0.4, 3.0, 0.05, "Surge"),
    "pulse_step": (0.06, 0.05, 0.3, 0.01, "Pulse"),
    "pulse_interval": (2.5, 0.3, 3.0, 0.1, "Pulse"),
    "pulse_thickness": (1.5, 0.5, 4.0, 0.1, "Pulse"),
    "music_height": (0.5, 0.0, 1.0, 0.05, "Music"),
    "music_fall": (0.3, 0.1, 1.0, 0.05, "Music"),
    "music_width": (2, 1, 4, 1, "Music"),
    "screen_calm": (0.15, 0.0, 1.0, 0.05, "Screen"),
    "screen_boost": (1.5, 1.0, 2.5, 0.1, "Screen"),
}
MODE_NAMES = ["shot", "surge", "pulse", "music", "screen"]
CHOICES = {
    "mode": ("shot", MODE_NAMES),
    "palette": ("plasma", [*PALETTES, "custom"]),
    "color_mode": ("drift", ["drift", "alternate"]),
}
BANDS = 20        # Music: from bass to treble (see sound.py)
AMBIENT = 0.14   # background glow between effects
TAIL_FOLDS = 2.3  # a tail's length is where it has faded to a tenth: 2.3 times its e-folding length
SPREAD = {"shot": 1.6, "surge": 1.3, "pulse": 1.0}  # how much wider an effect looks on lone room lights
WHITE = (1.0, 1.0, 1.0)
P = 18.25 / 0.68  # version 4 measured in "paths" (the whole desk is 1); this many keys


def is_color(text):
    return isinstance(text, str) and len(text) == 7 and text[0] == "#" and \
        all(c in "0123456789abcdefABCDEF" for c in text[1:])


class Settings:
    """Every setting the effects read; changes take effect on the next frame."""

    def __init__(self, data=None):
        self.reset()
        self.load(data or {})

    def reset(self):
        for name, spec in SPECS.items():
            setattr(self, name, spec[0])
        for name, (default, _) in CHOICES.items():
            setattr(self, name, default)
        self.custom_colors = ["#ff0000", "#00ff00", "#0000ff"]

    def load(self, data):
        """Take over saved values; anything missing or damaged keeps its default."""
        for name, (default, low, high, step, _) in SPECS.items():
            value = data.get(name)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                value = low + round((min(high, max(low, value)) - low) / step) * step
                setattr(self, name, type(default)(round(value, 6)))
        for name, (_, options) in CHOICES.items():
            if data.get(name) in options:
                setattr(self, name, data[name])
        colors = data.get("custom_colors")
        if isinstance(colors, list) and colors and all(is_color(c) for c in colors):
            self.custom_colors = list(colors)

    def dump(self):
        return {name: getattr(self, name) for name in [*SPECS, *CHOICES, "custom_colors"]}


# ---- colors -----------------------------------------------------------------
class Palette:
    """The colors for one frame: smooth drift through the palette, or alternating per shot."""

    def __init__(self, s):
        if s.palette == "custom":
            self.stops = [tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)) for c in s.custom_colors]
        else:
            self.stops = [tuple(v / 255 for v in c) for c in PALETTES[s.palette]]
        self.alternate, self.drift = s.color_mode == "alternate", s.color_drift

    def smooth(self, u):
        stops = self.stops
        u = (u % 1.0) * len(stops)
        i, f = int(u), u - int(u)
        return mix(stops[i % len(stops)], stops[(i + 1) % len(stops)], f * f * (3 - 2 * f))

    def event(self, k, start, shift=0.0):
        """Color of shot / pass / pulse number k, which started at show time `start`."""
        return self.stops[k % len(self.stops)] if self.alternate else self.smooth(start * self.drift + shift)

    def between(self, k, start, following, f):
        """Color on the way (f from 0 to 1) from shot k, started at `start`, to the next, at `following`."""
        f = f * f * (3 - 2 * f)
        a, b = self.event(k, start), self.event(k + 1, following)
        color = mix(a, b, f)
        level = (max(a) + (max(b) - max(a)) * f) / (max(color) or 1)  # halfway is as bright as the ends
        return tuple(v * level for v in color)


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def fade(since, length):
    return math.exp(-since / length) if since >= 0 else 0.0


def finish(a):
    """Light that adds up past full turns white-hot instead of clipping."""
    top = max(a)
    if top <= 1:
        return tuple(max(0.0, v) for v in a)
    w = min(1.0, (top - 1) * 0.25)
    return tuple(max(0.0, v) / top * (1 - w) + w for v in a)


def to_led(color, s, gamma):
    return tuple(round(255 * s.brightness * v ** gamma) for v in color)


# ---- the setup ------------------------------------------------------------------
class Led:
    __slots__ = ("place", "x", "y", "u", "lane", "angle", "t", "sparse")


class Place:
    """One device where it stands on the desk."""

    def __init__(self, unit, x, y, turn=0):
        self.unit, self.id, self.x, self.y = unit, unit.id, x, y
        self.leds = []
        spots = [turned(l.dx, l.dy, turn) for l in unit.lights]
        for light, (dx, dy) in zip(unit.lights, spots):
            led = Led()
            led.place, led.x, led.y, led.u = self, x + dx, y + dy, x + dx
            led.lane = dy if unit.grid else None
            led.angle, led.t, led.sparse = light.angle, light.t, unit.sparse
            self.leds.append(led)
        self.half_w = max((abs(dx) for dx, _ in spots), default=0.0)
        self.half_d = max((abs(dy) for _, dy in spots), default=0.0)
        self.long = not unit.whole and 2 * max(self.half_w, self.half_d) > WIDE  # Pulse travels across it
        self.wide = not unit.whole and 2 * self.half_w > WIDE  # Shot and Surge travel across it


class Scene:
    """All devices in place, and the route the effects take. Never changes: moving something makes a new one."""

    def __init__(self, places, start=None, end=None, center=None):
        self.places = {p.id: p for p in places}
        self.leds = [led for p in places for led in p.leds]
        ordered = sorted(places, key=lambda p: (p.x, p.y))
        self.start = self.places.get(start) or next((p for p in ordered if p.id != end), None) or \
            (ordered[0] if ordered else None)
        others = [p for p in ordered if p is not self.start]  # starting and ending at one device only if it is alone
        self.end = next((p for p in others if p.id == end), None) or (others[-1] if others else self.start)
        self.center = self.places.get(center)
        if not places:
            return
        # u runs along the route: from left to right, or the other way when you choose it so
        self.way = way = -1 if self.end.x < self.start.x else 1
        for led in self.leds:
            led.u = way * led.x
        first, last = self.start, self.end
        self.start_u, self.end_u = way * first.x, way * last.x
        self.crossing = first is last or last.wide  # the bullet runs over the last device instead of into it
        # the bullet leaves the start at the keyboard's first keys, or at the nearest light if there is none
        between = [p for p in places if p is not first and p is not last]
        boards = [p for p in between if p.unit.grid and way * p.x + p.half_w > self.start_u]
        self.boards = boards
        if first.wide or first is last:
            self.muzzle = self.start_u - first.half_w
        elif boards:  # or at another device before it; lone lamps don't count
            self.muzzle = min(led.u for p in between if not p.unit.sparse for led in p.leds
                              if p in boards or led.u > self.start_u)
        else:
            ahead = [led.u for p in places if p is not first for led in p.leds if led.u > self.start_u]
            self.muzzle = min(ahead, default=self.start_u)
        self.target = self.end_u + (last.half_w if self.crossing else 0.0)
        self.muzzle = min(self.muzzle, self.target)
        # where Pulse starts: the chosen device, else a keyboard, else the middle of everything
        middle = self.center or next((p for p in ordered if p.unit.kind == "keyboard"), None)
        if middle:
            shift = (0.125, 0.625) if middle.unit.kind == "keyboard" else (0.0, 0.0)
            self.cx, self.cy = middle.x + shift[0], middle.y + shift[1]
        else:
            xs, ys = [led.x for led in self.leds] or [0], [led.y for led in self.leds] or [0]
            self.cx, self.cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        self._areas, self._bars = {}, {}

    def bars(self, width):
        """Music: light -> (bar, its bands from and up to, the light's row, how many rows (0: one color), 0 to 1 across)."""
        if width not in self._bars:
            wide, known = [p for p in self.places.values() if p.wide], {}  # the bars stand on these
            edges = [p.x + side * (p.half_w + 0.5) for p in wide for side in (-1, 1)] or [led.x for led in self.leds]
            left, span = min(edges), max(edges) - min(edges)
            count = max(1, round(span / width)) if wide else 6
            for led in self.leds:
                p = led.place
                share = min(1.0, max(0.0, ((led.x if p.wide else p.x) - left) / span)) if span > 1 else 0.0
                bar = min(count - 1, int(share * count))
                if p.long and p.half_d > 0.7:  # rows of a keyboard, or a strip that runs from front to back
                    rows, row = 2 * p.half_d + 1, p.y + p.half_d - led.y
                else:
                    rows = row = 0
                if rows or p.wide:
                    low, high = int(bar * BANDS / count), math.ceil((bar + 1) * BANDS / count)
                else:  # one color: listen to a third of the sound
                    low = round(share * BANDS * 2 / 3)
                    high = low + BANDS // 3
                known[led] = bar, low, high, row, rows, (bar + 0.5) / count
            self._bars = {width: known}
        return self._bars[width]

    def areas(self, columns, rows):
        """The part of the screen each light looks at, when the picture is spread out over the whole desk:
        light -> (left, right, top, bottom) in cells of a picture this big."""
        known = self._areas.get((columns, rows))
        if known is None:
            across, deep = ([getattr(led, axis) for led in self.leds] for axis in "xy")
            known = {}
            for led in self.leds:
                reach = SEES["lamp" if led.sparse else "key" if led.lane is not None else "light"]
                left, right = cells(led.x, min(across), max(across), reach[0], columns)
                known[led] = left, right, *cells(led.y, min(deep), max(deep), reach[1], rows)
            self._areas = {(columns, rows): known}
        return known


SEES = {"key": (0.04, 0.09), "light": (0.07, 0.13), "lamp": (0.18, 0.35)}  # how far, as part of the screen


def cells(at, low, high, reach, count):
    """From and up to which cell a light looks, along one side of the picture."""
    if high - low < 1:  # everything stands in one line: look at all of it
        return 0, count
    middle = (at - low) / (high - low)
    first = min(count - 1, int(max(0.0, middle - reach) * count))
    return first, max(first + 1, math.ceil(min(1.0, middle + reach) * count))


# ---- building blocks: each adds its light to the LEDs it reaches -------------------
class Comet:
    """A bright head with a tail that cools from the head color to the tail color."""

    def __init__(self, head, tail, front, width, color, tail_color, power, heat, floor, spread, end=None, skip=None):
        self.head, self.tail, self.front, self.width = head, tail, front, width
        self.color, self.tail_color, self.power, self.heat, self.floor = color, tail_color, power, heat, floor
        self.spread, self.end, self.skip = spread, end, skip  # nothing from `end` on is lit, nor device `skip`

    def apply(self, leds, acc):
        for led, a in zip(leds, acc):
            if self.end is not None and (led.u >= self.end or led.place is self.skip):
                continue
            k = self.spread if led.sparse else 1.0
            tail, front = self.tail * k, self.front * k
            d = self.head - led.u
            if d > tail * 7 or d < -front * 4:
                continue
            along = math.exp(-d / tail) if d >= 0 else math.exp(-(d / front) ** 2)
            if led.lane is not None:  # on keys: brightest on its lane across the rows
                off = led.lane / self.width
                along *= self.floor + (1 - self.floor) * math.exp(-off * off)
            p = along * self.power
            if p < 0.002:
                continue
            hot = self.heat * math.exp(-max(d, 0.0) / (tail * 0.35))
            for i in range(3):
                a[i] += p * (self.tail_color[i] + (self.color[i] - self.tail_color[i]) * along + hot)


class Glow:
    """Light around a spot on the route, or on whole devices when radius is None."""

    def __init__(self, u, radius, color, power, only=None):
        self.u, self.radius, self.color, self.power, self.only = u, radius, color, power, only

    def apply(self, leds, acc):
        if self.power < 0.002:
            return
        for led, a in zip(leds, acc):
            if self.only is not None and not self.only(led):
                continue
            g = self.power
            if self.radius:
                d = (led.u - self.u) / self.radius
                if d * d > 9:
                    continue
                g *= math.exp(-d * d)
            for i in range(3):
                a[i] += g * self.color[i]


class Orbit:
    """A light circling a ring."""

    def __init__(self, place, angle, width, color, power):
        self.place, self.angle, self.width, self.color, self.power = place, angle, width, color, power

    def apply(self, leds, acc):
        for led, a in zip(leds, acc):
            if led.place is self.place and led.angle is not None:
                d = (led.angle - self.angle + math.pi) % TAU - math.pi
                g = self.power * math.exp(-(d / self.width) ** 2)
                for i in range(3):
                    a[i] += g * self.color[i]


class Ripple:
    """A wave running outwards from the middle of a strip."""

    def __init__(self, place, radius, color, power):
        self.place, self.radius, self.color, self.power = place, radius, color, power

    def apply(self, leds, acc):
        if self.power < 0.002:
            return
        for led, a in zip(leds, acc):
            if led.place is self.place and led.t is not None:
                d = (abs(led.t - 0.5) - self.radius) / 0.2
                if d * d < 9:
                    g = self.power * math.exp(-d * d)
                    for i in range(3):
                        a[i] += g * self.color[i]


PULSE_EDGE = 0.4  # how softly the ring's edges end, in keys
PULSE_GLOW = 1.2  # seconds a small device keeps glowing after the ring reaches it
PULSE_HANDOVER = 0.12  # seconds a small device takes to let go of a color before the next pulse


class Ring:
    """A glow that grows until it is as thick as the ring, then lets go of the middle and travels
    outwards; it crosses long devices, and small ones light up as its front reaches them."""

    def __init__(self, scene, s, front, color):
        self.x, self.y, self.front, self.color, self.s = scene.cx, scene.cy, front, color, s

    def apply(self, leds, acc):
        front, thick, s = self.front, self.s.pulse_thickness, self.s
        back = front - thick  # below 0 while it still grows: then there is no hole in the middle yet
        for led, a in zip(leds, acc):
            spot = led if led.place.long else led.place  # a small device lights up as one
            d = math.hypot(spot.x - self.x, spot.y - self.y)
            if d > front:
                g = math.exp(-((d - front) / PULSE_EDGE) ** 2)
            elif not led.place.long:  # reached: glow, then fade, and let go just before the next pulse
                # arrives, so a device shows one pulse's color and never a mix of several
                since = (front - d) * s.pulse_step
                next_edge = s.pulse_interval - 2 * PULSE_EDGE * s.pulse_step  # next ring starts to show
                handover = min(1.0, max(0.0, (next_edge - since) / PULSE_HANDOVER))
                g = math.exp(-since / PULSE_GLOW) * handover
            elif d >= back:
                g = 1.0
            else:  # the area behind the ring keeps glowing and fades
                g = math.exp(-(back - d) / (thick * 3))
            if g > 0.002:
                for i in range(3):
                    a[i] += g * self.color[i]


# ---- the modes: each turns a time into (effects, the color of the moment) -----------
def shot_flight(sc, s):
    """Seconds a bullet takes from the start to the end of its route."""
    return max(0.15, (sc.target - sc.muzzle) / s.shot_speed)


def shot(sc, s, t, pal, _live):
    out, hit = [], s.charge + shot_flight(sc, s)
    cycle = hit + s.after
    n = int(t // cycle)
    now = t - n * cycle
    # During the pause everything turns gradually into the next shot's color, however long the pause is
    current = pal.between(n, n * cycle, (n + 1) * cycle, max(0.0, now - hit) / s.after)
    for k in (n - 1, n):
        if k >= 0:
            one_shot(sc, s, t - k * cycle, k, k * cycle, pal, current, out)
    return out, current


def one_shot(sc, s, now, k, start, pal, current, out):
    c, c2 = pal.event(k, start), pal.event(k, start, s.tail_shift)
    first, last, muzzle, target = sc.start, sc.end, sc.muzzle, sc.target
    long_start = first.wide or first is last
    on_first, on_last = (lambda led: led.place is first), (lambda led: led.place is last)
    on_boards = lambda led: led.place in sc.boards  # noqa: E731

    if now < s.charge:  # charging: two lights spin faster and faster round a ring; the rest builds up
        k_ = now / s.charge
        spin = TAU * 3 * k_ * k_
        flicker = 0.8 + 0.2 * math.sin(now * 70 + k)
        p = (0.2 + 0.8 * k_) * flicker
        if long_start:
            out.append(Glow(muzzle, 0.08 * P, c, k_ * k_ * flicker, on_first))
        else:
            out += [Orbit(first, spin, 0.7, c, p), Orbit(first, spin + math.pi, 0.7, c, p),
                    Glow(0, None, c, k_ * k_ * flicker, lambda led: led.place is first and led.angle is None)]
        out.append(Glow(muzzle - 0.5, 0.03 * P, c, 0.4 * k_ ** 3 * flicker, on_boards))
        return
    fired = now - s.charge
    flash = muzzle if long_start else sc.start_u - 0.01 * P
    out += [Glow(flash, 0.08 * P, mix(c, WHITE, 0.2), 1.5 * fade(fired, 0.1)),  # muzzle flash
            Glow(muzzle, 0.07 * P, c, 0.9 * fade(fired, 0.18), on_boards)]  # the keyboard glows with the start
    if not long_start:
        out.append(Glow(0, None, c, 0.6 * fade(fired, 0.35), on_first))

    # The bullet: it is at the first lights the moment the start fires, so the shot has no gap in it,
    # whatever the speed and acceleration. Past the target the head only moves on so its tail runs in
    flight = shot_flight(sc, s)
    f = fired / flight
    head = muzzle + (target - muzzle) * (f ** s.curve if f < 1 else 1 + s.curve * (f - 1))
    # half the lit rows either side of the middle reach half brightness; other rows stay nearly dark
    out.append(Comet(head, s.tail_keys / TAIL_FOLDS, 0.03 * P, s.shot_rows / 2 / 0.83, c, c2, 1.3, 0.3, 0.04,
                     SPREAD["shot"], None if sc.crossing else target, last))

    since = fired - flight
    if since >= 0:  # the bullet has arrived: only the last device lights up
        radius = 0.12 * P if sc.crossing and last.wide else None
        out += [Glow(target, radius, mix(c, WHITE, 0.3), 1.3 * fade(since, 0.1), on_last),
                Glow(target, radius, current, 0.9 * fade(since, 0.6), on_last)]  # fades along with the color
        if not radius:
            out.append(Ripple(last, since * 2.0, c2, fade(since, 0.45)))


def ease(f, curve):
    """Speeds up to the middle and slows down again: how far (0 to 1) at time f (0 to 1); curve 1 = steady."""
    return 0.5 * (2 * f) ** curve if f < 0.5 else 1 - 0.5 * (2 - 2 * f) ** curve


def surge_span(sc, s):
    """Where a surge starts and ends (just outside the devices), and the seconds it takes."""
    begin = sc.start_u - max(0.16 * P, sc.start.half_w)
    end = sc.end_u + max(0.16 * P, sc.end.half_w)
    return begin, end, (end - begin) / s.surge_speed


def surge(sc, s, t, pal, _live):
    gap = s.surge_gap
    n = int(t // gap)
    current = pal.event(n, n * gap)
    spin = t * 3.0
    out = [Orbit(sc.start, spin, 0.9, current, 0.3), Orbit(sc.start, spin + math.pi, 0.9, current, 0.3)]
    for k in range(max(0, n - int((surge_span(sc, s)[2] + 1) / gap) - 1), n + 1):
        one_surge(sc, s, t - k * gap, k, k * gap, pal, out)
    return out, current


def one_surge(sc, s, now, k, start, pal, out):
    c, c2 = pal.event(k, start), pal.event(k, start, s.tail_shift)
    begin, end, span = surge_span(sc, s)
    curve, path, first, last = s.surge_curve, end - begin, sc.start, sc.end
    if now < span:
        f = now / span
        # slow = a compact bright ball, fast = a long streak
        v = min(1.0, curve * (2 * min(f, 1 - f)) ** (curve - 1) / 1.9)
        out.append(Comet(begin + path * ease(f, curve), (0.03 + 0.15 * v) * P, (0.025 + 0.03 * v) * P, 2.5, c, c2,
                         0.9 + 0.4 * (1 - v), 0.15 + 0.25 * (1 - v), 0.3, SPREAD["surge"]))
    if first is last:
        return
    launch, arrive = (span * ease((u - begin) / path, 1 / curve) for u in (sc.start_u, sc.end_u - 0.01 * P))
    if not first.wide:
        out.append(Glow(0, None, c, 0.7 * fade(now - launch, 0.2), lambda led: led.place is first))
    since = now - arrive
    if since >= 0 and not last.wide:
        out += [Ripple(last, since * 2, c2, 0.8 * fade(since, 0.35)),
                Glow(0, None, c, 0.6 * fade(since, 0.45), lambda led: led.place is last)]


def pulse(sc, s, t, pal, _live):
    small = [math.hypot(p.x - sc.cx, p.y - sc.cy) for p in sc.places.values() if not p.long]
    farthest = 3 + max(math.hypot(led.x - sc.cx, led.y - sc.cy) for led in sc.leds)
    life = farthest * s.pulse_step + 4 * PULSE_GLOW
    interval = s.pulse_interval
    n = int(t // interval)
    out = []
    for k in range(max(0, n - int(life / interval) - 1), n + 1):
        now = t - k * interval
        if 0 <= now <= life:
            out.append(Ring(sc, s, now / s.pulse_step, pal.event(k, k * interval)))
    # The background glow takes a pulse's color only once its ring reaches the small devices,
    # so it never tints them with the next color while they still show the last one
    arrives = min(small, default=0.0) * s.pulse_step
    shown = n if t - n * interval >= arrives else max(0, n - 1)
    return out, pal.event(shown, shown * interval)


def music(sc, s, t, leds, live):
    """Bars on the desk: bass on the left, treble on the right. On a keyboard they rise from the front row to
    the back. A small device or lamp has one color, and is as bright as the part of the sound it stands in."""
    levels, pal, bars, out = live.levels(s.music_fall), Palette(s), sc.bars(s.music_width), []
    curve, known = 2 ** (2.6 * (0.6 - s.music_height)), {}
    for led in leds:
        color, low, high, row, rows, share = bars[led]
        if (low, high) not in known:
            part = levels[low:high]
            known[low, high] = (max(part) if rows else sum(part) / len(part)) ** curve
        level = known[low, high]
        if rows:
            level = min(1.0, max(0.0, level * rows - row))  # the top row of a bar fades in
        shine = 0.05 + 0.95 * level
        out.append(tuple(v * shine for v in (pal.stops[color % len(pal.stops)] if pal.alternate
                                             else pal.smooth(0.85 * share + t * pal.drift))))
    return out


MODES = {"shot": shot, "surge": surge, "pulse": pulse}


def screen(sc, s, leds, live):
    """Every light takes the color of the part of the screen it stands for. Dark scenes stay dark."""
    picture = live.picture(s.screen_calm)
    if not picture:
        return [(0.0, 0.0, 0.0)] * len(leds)
    columns, rows, *sums = picture
    areas, out = sc.areas(columns, rows), []
    for led in leds:
        left, right, top, bottom = areas[led]
        r, g, b, weight = (part[bottom][right] - part[top][right] - part[bottom][left] + part[top][left] for part in sums)
        gray = (r + g + b) / 3
        color = [min(1.0, max(0.0, (gray + (v - gray) * s.screen_boost) / weight / 255)) for v in (r, g, b)]
        bright = max(color)
        # brightness follows the strongest channel, so mixed colors aren't dimmed more than pure ones
        out.append(tuple(bright ** 0.7 * (v / bright) ** 0.9 for v in color) if bright > 0.004 else (0.0, 0.0, 0.0))
    return out


def render(scene, s, t, leds, live=None):
    """Colors (0 to 1) for these LEDs of the scene at show time t."""
    if not leds:
        return []
    if s.mode == "screen":
        return screen(scene, s, leds, live)
    if s.mode == "music":
        return music(scene, s, t, leds, live)
    parts, current = MODES[s.mode](scene, s, max(0.0, t), Palette(s), live)
    parts.append(Glow(0, None, current, AMBIENT * (0.75 + 0.25 * math.sin(TAU * t / 7))))
    acc = [[0.0, 0.0, 0.0] for _ in leds]
    for part in parts:
        part.apply(leds, acc)
    return [finish(a) for a in acc]
