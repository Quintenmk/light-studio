"""Light show engine: shot, surge, stream and pulse effects over the stand, keyboard, Hue bars and mouse.

Light Studio (light_studio.py) is the window for this. It still runs on its own too:

    python light_show.py                                  last saved settings
    python light_show.py --mode pulse --palette rainbow --alternate
    python light_show.py --check                          test the effects, touch no lights

While it runs in a command window:
    1 2 3 4  shot / surge / stream / pulse   P  next palette   + -  speed   A  background   Q  stop

Every effect is worked out from the clock alone, so the Hue bars can be told in advance.
Settings live in settings.json (Light Studio saves it).
"""
import argparse
import ctypes as C
import http.client
import json
import math
import random
import threading
import time
from ctypes import wintypes as W

import apex
import hue_stream
import orgb
from screen_sync import KEY_POS, MOUSE, STAND, choose_devices, server_running

SETTINGS_FILE = orgb.HERE / "settings.json"
FPS = 40
PALETTES = {
    "plasma": [(0, 90, 255), (140, 0, 255), (255, 0, 170), (0, 200, 255)],
    "fire": [(255, 190, 30), (255, 80, 0), (255, 10, 0), (255, 130, 0)],
    "ice": [(170, 240, 255), (0, 160, 255), (0, 50, 255), (110, 200, 255)],
    "toxic": [(170, 255, 0), (0, 255, 60), (0, 255, 190), (90, 255, 0)],
    "vapor": [(255, 0, 200), (0, 230, 255), (150, 0, 255), (255, 60, 120)],
    "rainbow": [(255, 0, 0), (255, 140, 0), (255, 255, 0), (0, 255, 0), (0, 220, 255), (0, 0, 255), (170, 0, 255)],
}

# name: (default, lowest, highest, step, label, tab)
SPECS = {
    "brightness": (1.0, 0.1, 1.0, 0.05, "Brightness", "General"),
    "hue_brightness": (0.6, 0.0, 1.0, 0.05, "Hue bars brightness", "General"),
    "color_drift": (0.015, 0.0, 0.2, 0.005, "Smooth colors: how fast they drift", "Colors"),
    "tail_shift": (0.04, 0.0, 0.3, 0.01, "Smooth colors: tail color shift", "Colors"),
    "charge": (0.8, 0.2, 7.8, 0.2, "Charge-up time (s)", "Shot"),
    "shot_speed": (25, 5, 100, 1, "Bullet speed (keys per second, average)", "Shot"),
    "after": (1.4, 0.2, 4.0, 0.1, "Pause after the hit (s)", "Shot"),
    "curve": (1.0, 1.0, 2.5, 0.05, "Acceleration (1 = steady, higher = speeds up)", "Shot"),
    "tail_keys": (7, 1, 25, 1, "Tail length (keys)", "Shot"),
    "shot_rows": (3.0, 1.0, 6.0, 0.5, "Width (key rows lit)", "Shot"),
    "surge_speed": (13, 5, 100, 1, "Speed (keys per second, average)", "Surge"),
    "surge_curve": (1.0, 1.0, 2.5, 0.05, "Acceleration (1 = steady, higher = faster in the middle)", "Surge"),
    "surge_gap": (1.3, 0.4, 3.0, 0.05, "Time between passes (s)", "Surge"),
    "stream_speed": (0.5, 0.1, 2.0, 0.05, "Speed", "Stream"),
    "stream_gap": (0.42, 0.15, 1.0, 0.01, "Distance between pulses", "Stream"),
    "stream_beam": (0.16, 0.0, 0.5, 0.01, "Beam glow", "Stream"),
    "pulse_step": (0.06, 0.02, 0.3, 0.01, "Seconds per key the ring grows", "Pulse"),
    "pulse_interval": (2.5, 0.3, 6.0, 0.1, "Time between pulses (s)", "Pulse"),
    "pulse_thickness": (1.5, 0.5, 4.0, 0.1, "Ring thickness (keys)", "Pulse"),
}
MODE_NAMES = ["shot", "surge", "stream", "pulse"]
CHOICES = {
    "mode": ("shot", MODE_NAMES),
    "palette": ("plasma", [*PALETTES, "custom"]),
    "color_mode": ("drift", ["drift", "alternate"]),
    "pulse_style": ("ring", ["ring", "filled"]),
}


# Where the devices stand: x along the desk (0 = far left, 1 = far right, keyboard from 0.16
# to 0.84), y front to back in keyboard heights (0 = keyboard's back edge, 1 = its front edge)
DEFAULT_POSITIONS = {"stand": [0.06, 0.6], "mouse": [0.94, 0.6],
                     "hue_left": [0.35, -0.3], "hue_right": [0.65, -0.3]}


class Settings:
    """Every setting the effects read; changes take effect on the next frame."""

    def __init__(self):
        self.reset()

    def reset(self):
        for name, spec in SPECS.items():
            setattr(self, name, spec[0])
        for name, (default, _) in CHOICES.items():
            setattr(self, name, default)
        self.custom_colors = ["#ff0000", "#00ff00", "#0000ff"]
        self.keyboard = self.hue = True
        self.reset_positions()
        # Fixed values (no longer in Light Studio): speed 1 (the command-line + and - keys still
        # change it), contrast for the stand and mouse and for the keyboard, keyboard updates per second,
        # background glow between effects (the command-line A key still turns it off and on)
        self.speed, self.gamma, self.keyboard_gamma, self.keyboard_fps = 1.0, 1.6, 1.15, 30
        self.ambient = 0.14

    def reset_positions(self):
        self.positions = {name: list(spot) for name, spot in DEFAULT_POSITIONS.items()}

    def names(self):
        return [*SPECS, *CHOICES, "custom_colors", "keyboard", "hue", "positions"]

    def load(self):
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        # Settings from before the shot had a speed and a tail in keys
        if "flight" in data and "shot_speed" not in data:
            data["shot_speed"] = round(0.99 / KEY_W / data["flight"])
        if "shot_tail" in data and "tail_keys" not in data:
            data["tail_keys"] = round((data["shot_tail"] + 0.05) / KEY_W * TAIL_FOLDS)
        # ... and from before the surge had a speed and an acceleration (it always moved like 1.9)
        if "surge_time" in data and "surge_speed" not in data:
            data["surge_speed"] = round(1.21 / KEY_W / data["surge_time"])
            data.setdefault("surge_curve", 1.9)
        for name in self.names():
            if name in data:
                value = data[name]
                if name in SPECS:
                    default, low, high, step = SPECS[name][:4]
                    value = low + round((min(high, max(low, value)) - low) / step) * step
                    value = type(default)(round(value, 6))
                elif name in CHOICES and value not in CHOICES[name][1]:
                    continue
                elif name == "positions":
                    spots = self.positions
                    for device, spot in value.items():
                        if device in spots and len(spot) == 2:
                            spots[device] = clamp_position(device, *map(float, spot))
                    continue
                setattr(self, name, value)

    def save(self):
        SETTINGS_FILE.write_text(json.dumps({n: getattr(self, n) for n in self.names()}, indent=2), encoding="utf-8")


KEYS_X = (0.16, 0.84)  # the keyboard, on the same left-to-right scale as the positions
HUE_X = {"left": 0.35, "right": 0.65}
# The shot flies from the stand to the mouse, so the stand stays left of the keyboard
# and the mouse right of it; the Hue bars can go anywhere
POSITION_LIMITS = {"stand": (0.0, KEYS_X[0] - 0.03), "mouse": (KEYS_X[1] + 0.03, 1.0),
                   "hue_left": (0.0, 1.0), "hue_right": (0.0, 1.0)}
# From behind the keyboard to just in front of it (bigger devices can't go quite as far back)
DEPTH_LIMITS = {"stand": (-0.25, 0.8), "mouse": (-0.18, 0.8), "hue_left": (-0.3, 0.8), "hue_right": (-0.3, 0.8)}


def clamp_position(device, x, y):
    (low, high), (back, front) = POSITION_LIMITS[device], DEPTH_LIMITS[device]
    return [min(high, max(low, x)), min(front, max(back, y))]


TAU = 2 * math.pi
KEY_W, KEY_H = (KEYS_X[1] - KEYS_X[0]) / 18.25, 1 / 6.25  # one key, in path units and in rows
TAIL_FOLDS = 2.3  # a tail's length is where it has faded to a tenth: 2.3 times its e-folding length

S = Settings()
S.load()
# How wide a shot looks on the bars (1 = as on the keyboard); the slow fallback needs it wider
HUE_LIVE_SPREAD = {"shot": 1.6, "surge": 1.3, "stream": 1.0, "pulse": 1.0}
HUE_SPREAD = {"shot": 2.5, "surge": 1.8, "stream": 1.0, "pulse": 1.0}



def stand_x():
    return S.positions["stand"][0]


def hit_x():
    """Where a surge or stream pulse reaches the mouse."""
    return S.positions["mouse"][0] - 0.01


MUZZLE_X = KEYS_X[0] + KEY_W / 2  # the bullet comes out at the keyboard's first keys


def shot_flight():
    """Seconds a bullet takes from the keyboard's left edge to the mouse."""
    return (S.positions["mouse"][0] - MUZZLE_X) / KEY_W / S.shot_speed


WHITE = (1.0, 1.0, 1.0)
STAND_KINDS, MOUSE_KINDS = {"ring", "stand_logo"}, {"strip", "mouse_logo", "wheel"}


# ---- colors -----------------------------------------------------------------
def hex_rgb(text):
    return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))


class Palette:
    """The colors for one frame: smooth drift through the palette, or alternating per shot."""

    def __init__(self):
        if S.palette == "custom" and S.custom_colors:
            self.stops = [hex_rgb(c) for c in S.custom_colors]
        else:
            self.stops = [tuple(v / 255 for v in c) for c in PALETTES.get(S.palette, PALETTES["plasma"])]
        self.alternate = S.color_mode == "alternate"

    def smooth(self, u):
        stops = self.stops
        u = (u % 1.0) * len(stops)
        i, f = int(u), u - int(u)
        f = f * f * (3 - 2 * f)
        a, b = stops[i % len(stops)], stops[(i + 1) % len(stops)]
        return tuple(x + (y - x) * f for x, y in zip(a, b))

    def event(self, k, start, shift=0.0):
        """Color of shot / pass / pulse number k, which started at show time `start`."""
        if self.alternate:
            return self.stops[k % len(self.stops)]
        return self.smooth(start * S.color_drift + shift)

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


def to_led(color, gamma=None):
    gamma = S.gamma if gamma is None else gamma
    return tuple(round(255 * S.brightness * v ** gamma) for v in color)


def xy(color):
    """Color to Hue's color coordinates."""
    r, g, b = (((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in color)
    X = r * 0.664511 + g * 0.154324 + b * 0.162028
    Y = r * 0.283881 + g * 0.668433 + b * 0.047685
    Z = r * 0.000088 + g * 0.072310 + b * 0.986039
    total = X + Y + Z or 1
    return [round(X / total, 3), round(Y / total, 3)]


# ---- where the lights are -----------------------------------------------------
class Led:
    __slots__ = ("kind", "x", "y", "angle", "t", "spread", "code")

    def __init__(self, kind, x, y=0.5, angle=0.0, t=0.0, code=None):
        self.kind, self.x, self.y, self.angle, self.t, self.spread, self.code = kind, x, y, angle, t, 1.0, code


def place(leds):
    """Put the stand, mouse and Hue bar lights where S.positions says; keys never move."""
    spots = S.positions
    for led in leds:
        kind = led.kind
        if kind in ("key", "none"):
            continue
        if kind == "ring":
            x, led.y = spots["stand"]
            led.x = x + 0.045 * math.cos(led.angle)
        elif kind == "stand_logo":
            led.x, led.y = spots["stand"]
        elif kind == "hue":
            led.x, led.y = spots["hue_" + led.code]
        else:  # mouse: logo, wheel, strip along its side
            x, led.y = spots["mouse"]
            led.x = x + {"mouse_logo": 0.01, "wheel": -0.02}.get(kind, -0.05 + 0.1 * led.t)


def hue_leds():
    return [Led("hue", x, code=side) for side, x in HUE_X.items()]


def layout():
    """Stand (8 ring lights + logo), keyboard (in apex.KEYS order), mouse (logo, wheel, 9 strip lights)."""
    stand = [Led("ring", 0, angle=TAU * i / 8) for i in range(8)]
    stand.append(Led("stand_logo", 0))
    keys = []
    for code in apex.KEYS:
        if code in KEY_POS:
            kx, ky = KEY_POS[code]
            keys.append(Led("key", KEYS_X[0] + (KEYS_X[1] - KEYS_X[0]) * kx, ky, code=code))
        else:
            keys.append(Led("none", -9, code=code))  # listed by the keyboard but not on a TKL
    mouse = [Led("mouse_logo", 0), Led("wheel", 0)] + [Led("strip", 0, t=i / 8) for i in range(9)]
    place(stand + mouse)
    return stand, keys, mouse


# ---- effects: each adds its light to the LEDs it reaches -------------------------
class Comet:
    """A bright head with a tail that cools from the head color to the tail color."""

    def __init__(self, head, lane, tail, front, width, color, tail_color, power, heat, floor=0.3, end=None):
        self.head, self.lane, self.tail, self.front, self.width = head, lane, tail, front, width
        self.color, self.tail_color, self.power, self.heat = color, tail_color, power, heat
        self.floor = floor  # how bright the rows outside the lane still are
        self.end = end  # nothing from here on is lit, nor the mouse: the bullet stops there

    def apply(self, leds, acc):
        for led, a in zip(leds, acc):
            if self.end is not None and (led.x >= self.end or led.kind in MOUSE_KINDS):
                continue
            tail, front = self.tail * led.spread, self.front * led.spread
            d = self.head - led.x
            if d > tail * 7 or d < -front * 4:
                continue
            along = math.exp(-d / tail) if d >= 0 else math.exp(-(d / front) ** 2)
            if led.kind == "key":  # brightest on its lane across the rows
                off = (led.y - self.lane(led.x)) / self.width
                along *= self.floor + (1 - self.floor) * math.exp(-off * off)
            p = along * self.power
            if p < 0.002:
                continue
            hot = self.heat * math.exp(-max(d, 0.0) / (tail * 0.35))
            for i in range(3):
                a[i] += p * (self.tail_color[i] + (self.color[i] - self.tail_color[i]) * along + hot)


class Light:
    """Light around a spot on the path, or on whole devices when radius is None."""

    def __init__(self, x, radius, color, power, kinds=None):
        self.x, self.radius, self.color, self.power, self.kinds = x, radius, color, power, kinds

    def apply(self, leds, acc):
        if self.power < 0.002:
            return
        for led, a in zip(leds, acc):
            if self.kinds is not None and led.kind not in self.kinds:
                continue
            g = self.power
            if self.radius:
                d = (led.x - self.x) / self.radius
                if d * d > 9:
                    continue
                g *= math.exp(-d * d)
            for i in range(3):
                a[i] += g * self.color[i]


class Orbit:
    """A light circling the stand's ring."""

    def __init__(self, angle, width, color, power):
        self.angle, self.width, self.color, self.power = angle, width, color, power

    def apply(self, leds, acc):
        for led, a in zip(leds, acc):
            if led.kind == "ring":
                d = (led.angle - self.angle + math.pi) % TAU - math.pi
                g = self.power * math.exp(-(d / self.width) ** 2)
                for i in range(3):
                    a[i] += g * self.color[i]


class Ripple:
    """A wave running outwards along the mouse strip."""

    def __init__(self, center, radius, thickness, color, power):
        self.center, self.radius, self.thickness, self.color, self.power = center, radius, thickness, color, power

    def apply(self, leds, acc):
        if self.power < 0.002:
            return
        for led, a in zip(leds, acc):
            if led.kind == "strip":
                d = (abs(led.t - self.center) - self.radius) / self.thickness
                if d * d < 9:
                    g = self.power * math.exp(-d * d)
                    for i in range(3):
                        a[i] += g * self.color[i]


class Beam:
    """A faint band along a lane across the whole keyboard."""

    def __init__(self, lane, color, power, width):
        self.lane, self.color, self.power, self.width = lane, color, power, width

    def apply(self, leds, acc):
        for led, a in zip(leds, acc):
            if led.kind == "key":
                off = (led.y - self.lane(led.x)) / self.width
                g = self.power * math.exp(-off * off)
                for i in range(3):
                    a[i] += g * self.color[i]


class Pulse:
    """A ring growing out of the keyboard's middle; outer devices light up as it reaches them."""

    def __init__(self, x, y, radius, color):
        self.x, self.y, self.radius, self.color = x, y, radius, color

    def apply(self, leds, acc):
        r, thick = self.radius, S.pulse_thickness
        for led, a in zip(leds, acc):
            if led.kind == "none":
                continue
            if led.kind == "key":
                d = math.hypot((led.x - self.x) / KEY_W, (led.y - self.y) / KEY_H)
                if d >= r or S.pulse_style == "ring":
                    g = math.exp(-((d - r) / thick) ** 2)
                else:  # filled: the area behind the edge keeps glowing and fades
                    g = math.exp(-(r - d) / (thick * 3))
            else:  # outer devices: straight-line distance across the desk, in keys
                d = math.hypot((led.x - self.x) / KEY_W, (led.y - self.y) / KEY_H)
                if r < d:
                    g = math.exp(-((d - r) / thick) ** 2)  # the edge arriving
                else:  # reached: glow, then fade, and let go just before the next pulse arrives,
                    # so a device shows one pulse's color and never a mix of several
                    since = (r - d) * S.pulse_step
                    next_edge = S.pulse_interval - 1.5 * thick * S.pulse_step  # next ring starts to show
                    handover = min(1.0, max(0.0, (next_edge - since) / PULSE_HANDOVER))
                    g = math.exp(-since / PULSE_GLOW) * handover
            if g > 0.002:
                for i in range(3):
                    a[i] += g * self.color[i]


def lane(_x):
    """Every effect runs straight across the middle of the keyboard rows."""
    return 0.5


# ---- the modes: each turns a time into (effects, the color of the moment) -----------
def shot(t, pal):
    out, hit = [], S.charge + shot_flight()
    cycle = hit + S.after
    n = int(t // cycle)
    now = t - n * cycle
    # During the pause everything turns gradually into the next shot's color, however long the pause is
    current = pal.between(n, n * cycle, (n + 1) * cycle, max(0.0, now - hit) / S.after)
    for k in (n - 1, n):
        if k >= 0:
            one_shot(t - k * cycle, k, k * cycle, pal, current, out)
    return out, current


def one_shot(now, k, start, pal, current, out):
    c, c2 = pal.event(k, start), pal.event(k, start, S.tail_shift)
    charge, flight, curve = S.charge, shot_flight(), S.curve
    origin, end = stand_x(), S.positions["mouse"][0]

    if now < charge:  # charging: two lights spin faster and faster round the stand
        k_ = now / charge
        spin = TAU * 3 * k_ * k_
        flicker = 0.8 + 0.2 * math.sin(now * 70 + k)
        p = (0.2 + 0.8 * k_) * flicker
        out += [Orbit(spin, 0.7, c, p), Orbit(spin + math.pi, 0.7, c, p),
                Light(0, None, c, k_ * k_ * flicker, {"stand_logo"}),
                Light(KEYS_X[0], 0.03, c, 0.4 * k_ ** 3 * flicker, {"key"})]
        return
    fired = now - charge
    out += [Light(origin - 0.01, 0.08, mix(c, WHITE, 0.2), 1.5 * fade(fired, 0.1)),  # muzzle flash
            Light(0, None, c, 0.6 * fade(fired, 0.35), STAND_KINDS),
            Light(MUZZLE_X, 0.07, c, 0.9 * fade(fired, 0.18), {"key"})]  # the keyboard glows with the stand

    # The bullet: it is at the first keys the moment the stand fires, so the shot has no gap in it,
    # whatever the speed and acceleration. Past the mouse the head only moves on so its tail runs into the mouse; `end` keeps it dark there
    s = fired / flight
    head = MUZZLE_X + (end - MUZZLE_X) * (s ** curve if s < 1 else 1 + curve * (s - 1))
    # half the lit rows either side of the middle reach half brightness; other rows stay nearly dark
    width = S.shot_rows / 2 * KEY_H / 0.83
    out.append(Comet(head, lane, S.tail_keys * KEY_W / TAIL_FOLDS, 0.03, width, c, c2, 1.3, 0.3,
                     floor=0.04, end=end))

    since = fired - flight
    if since >= 0:  # the bullet is at the mouse: only the mouse lights up
        out += [Light(0, None, mix(c, WHITE, 0.3), 1.3 * fade(since, 0.1), MOUSE_KINDS),
                Light(0, None, current, 0.9 * fade(since, 0.6), MOUSE_KINDS),  # fades along with the color
                Ripple(0.5, since * 2.0, 0.2, c2, fade(since, 0.45))]


def ease(s, curve):
    """Speeds up to the middle and slows down again: how far (0 to 1) at time s (0 to 1); curve 1 = steady."""
    return 0.5 * (2 * s) ** curve if s < 0.5 else 1 - 0.5 * (2 - 2 * s) ** curve


def unease(f, curve):
    """The time (0 to 1) at which ease() has come as far as f."""
    return ease(f, 1 / curve)


def surge_span():
    """Where a surge starts and ends (just outside the devices), and the seconds it takes."""
    start_x, end_x = stand_x() - 0.16, hit_x() + 0.17
    return start_x, end_x, (end_x - start_x) / KEY_W / S.surge_speed


def surge(t, pal):
    gap = S.surge_gap
    n = int(t // gap)
    current = pal.event(n, n * gap)
    spin = t * 3.0
    out = [Orbit(spin, 0.9, current, 0.3), Orbit(spin + math.pi, 0.9, current, 0.3)]
    for k in range(max(0, n - int((surge_span()[2] + 1) / gap) - 1), n + 1):
        one_surge(t - k * gap, k, k * gap, pal, out)
    return out, current


def one_surge(now, k, start, pal, out):
    c, c2 = pal.event(k, start), pal.event(k, start, S.tail_shift)
    start_x, end_x, span = surge_span()
    curve, path = S.surge_curve, end_x - start_x
    s_launch, s_arrive = (unease((x - start_x) / path, curve) for x in (stand_x(), hit_x()))
    if now < span:
        s = now / span
        # slow = a compact bright ball, fast = a long streak
        v = min(1.0, curve * (2 * min(s, 1 - s)) ** (curve - 1) / 1.9)
        out.append(Comet(start_x + path * ease(s, curve), lane, 0.03 + 0.15 * v, 0.025 + 0.03 * v, 0.4, c, c2,
                         0.9 + 0.4 * (1 - v), 0.15 + 0.25 * (1 - v)))
    out.append(Light(0, None, c, 0.7 * fade(now - span * s_launch, 0.2), STAND_KINDS))
    arrive = now - span * s_arrive
    if arrive >= 0:
        out += [Ripple(0.5, arrive * 2, 0.2, c2, 0.8 * fade(arrive, 0.35)),
                Light(0, None, c, 0.6 * fade(arrive, 0.45), MOUSE_KINDS)]


def stream_span():
    """Where stream pulses start and end."""
    return stand_x() - 0.11, hit_x() + 0.19


def stream(t, pal):
    interval = S.stream_gap / S.stream_speed
    start_x, end_x = stream_span()
    life = (end_x - start_x) / S.stream_speed
    n = int(t // interval)
    current = pal.event(n, n * interval)
    spin = t * 2.2
    out = [Beam(lane, current, S.stream_beam, 0.4),
           Orbit(spin, 0.8, current, 0.35), Orbit(spin + math.pi, 0.8, current, 0.35),
           Light(0, None, current, 0.15, MOUSE_KINDS)]
    for k in range(max(0, n - int(life / interval) - 3), n + 1):
        one_pulse(t - k * interval, k, k * interval, pal, out)
    return out, current


def one_pulse(now, k, launched, pal, out):
    c, c2 = pal.event(k, launched), pal.event(k, launched, S.tail_shift)
    speed = S.stream_speed
    start_x, end_x = stream_span()
    head = start_x + speed * now
    if head < end_x:
        out.append(Comet(head, lane, 0.1, 0.035, 0.38, c, c2, 1.0, 0.2))
    out.append(Light(0, None, c, 0.45 * fade(now - (stand_x() - start_x) / speed, 0.12), STAND_KINDS))
    arrive = now - (hit_x() - start_x) / speed
    if arrive >= 0:
        out += [Ripple(0.5, arrive * 2, 0.2, c2, 0.6 * fade(arrive, 0.3)),
                Light(0, None, c, 0.4 * fade(arrive, 0.3), MOUSE_KINDS)]


PULSE_CENTER = (9.25, 3.75)  # middle of the whole keyboard, in keys from its top-left corner
PULSE_START = 1.0  # the ring starts 1 key wide
PULSE_GLOW = 1.2  # seconds the outer devices keep glowing after the ring reaches them
PULSE_HANDOVER = 0.12  # seconds an outer device takes to let go of a color before the next pulse


def pulse(t, pal):
    x, y = KEYS_X[0] + KEY_W * PULSE_CENTER[0], PULSE_CENTER[1] * KEY_H
    reach = [math.hypot((px - x) / KEY_W, (py - y) / KEY_H) for px, py in S.positions.values()]
    farthest = 3 + max(reach)  # keys to the farthest device
    life = max(0.0, farthest - PULSE_START) * S.pulse_step + 4 * PULSE_GLOW
    interval = S.pulse_interval
    n = int(t // interval)
    out = []
    for k in range(max(0, n - int(life / interval) - 1), n + 1):
        now = t - k * interval
        if 0 <= now <= life:
            out.append(Pulse(x, y, PULSE_START + now / S.pulse_step, pal.event(k, k * interval)))
    # The background glow takes a pulse's color only once its ring reaches the outer devices,
    # so it never tints them with the next color while they still show the last one
    arrives = max(0.0, min(reach) - PULSE_START) * S.pulse_step
    shown = n if t - n * interval >= arrives else max(0, n - 1)
    return out, pal.event(shown, shown * interval)


MODES = {"shot": shot, "surge": surge, "stream": stream, "pulse": pulse}


class Show:
    @property
    def mode(self):
        return S.mode

    def render(self, t, leds):
        """Colors (0 to 1) for these LEDs at show time t."""
        pal = Palette()
        scene, current = MODES[S.mode](t, pal)
        if S.ambient:
            scene.append(Light(0, None, current, S.ambient * (0.75 + 0.25 * math.sin(TAU * t / 7))))
        acc = [[0.0, 0.0, 0.0] for _ in leds]
        for effect in scene:
            effect.apply(leds, acc)
        return [finish(a) for a in acc]


class Clock:
    """Show time: runs at the chosen speed and can restart, without jumps."""

    def __init__(self, speed):
        self.state = (0.0, time.monotonic(), speed)

    @property
    def speed(self):
        return self.state[2]

    def at(self, wall):
        base, since, speed = self.state
        return base + (wall - since) * speed

    def set_speed(self, speed):
        now = time.monotonic()
        self.state = (self.at(now), now, speed)

    def restart(self):
        self.state = (0.0, time.monotonic(), self.speed)


# ---- Hue bars -----------------------------------------------------------------
class HueLive:
    """Streams the bars 50 times a second over the channel Hue Sync uses (see hue_stream.py)."""
    RATE, AHEAD = 50, 0.04  # updates per second; seconds the bridge takes to show an update

    def __init__(self, show, clock):
        self.conf = hue_stream.config()
        if not self.conf.get("clientkey"):
            raise ConnectionError("no streaming key in hue.json")
        self.lights = [(int(self.conf[side]), Led("hue", x, code=side)) for side, x in HUE_X.items()
                       if self.conf.get(side)]
        self.show, self.clock = show, clock
        self.link = hue_stream.connect(self.conf)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def loop(self):
        leds = [led for _, led in self.lights]
        while not self.stop.is_set():
            began = time.monotonic()
            place(leds)
            for led in leds:
                led.spread = HUE_LIVE_SPREAD[S.mode]
            colors = self.show.render(self.clock.at(began + self.AHEAD), leds)
            try:
                self.link.send(hue_stream.frame(
                    [(light, tuple(v * S.hue_brightness for v in color)) for (light, _), color in zip(self.lights, colors)]))
            except OSError as error:
                print(f"Hue streaming stopped: {error}", flush=True)
                return
            self.stop.wait(max(0.0, 1 / self.RATE - (time.monotonic() - began)))

    def close(self):
        self.stop.set()
        self.thread.join(3)
        hue_stream.disconnect(self.conf, self.link)


class Hue:
    """Slow fallback: about 10 commands a second, so each bar gets a 0.2 s fade towards where
    the show will be when that fade ends."""
    STEP, FADE = 0.1, 0.2

    def __init__(self, show, clock):
        conf = hue_stream.config()
        self.host, self.base = conf["bridge"], f"/api/{conf['key']}"
        self.lights = [(conf[side], Led("hue", x, code=side)) for side, x in HUE_X.items() if conf.get(side)]
        self.show, self.clock = show, clock
        self.conn, self.delay = None, 0.05
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def request(self, method, path, body=None):
        if self.conn is None:
            self.conn = http.client.HTTPConnection(self.host, timeout=2)
        try:
            self.conn.request(method, self.base + path, None if body is None else json.dumps(body),
                              {"Content-Type": "application/json"})
            reply = json.loads(self.conn.getresponse().read())
        except (OSError, http.client.HTTPException, ValueError):
            self.conn.close()
            self.conn = None
            raise
        errors = [item["error"]["description"] for item in reply if isinstance(item, dict) and "error" in item] \
            if isinstance(reply, list) else []
        if errors:
            raise OSError(errors[0])
        return reply

    def busy(self):
        """Entertainment areas another app (like Hue Sync) is streaming to right now."""
        return [g["name"] for g in self.request("GET", "/groups").values() if g.get("stream", {}).get("active")]

    def loop(self):
        last, turn, warned = {}, 0, 0.0
        while not self.stop.is_set():
            began = time.monotonic()
            light, led = self.lights[turn % len(self.lights)]
            turn += 1
            place([led])
            led.spread = HUE_SPREAD[S.mode]
            when = self.clock.at(began + self.delay + self.FADE)
            # each bar is only updated every 0.2 s: take the brightest moment around then
            color = max((self.show.render(when + dt * self.clock.speed, [led])[0] for dt in (-0.08, 0, 0.08)), key=max)
            level = max(color)
            state = {"on": False} if level < 0.01 else \
                {"on": True, "bri": max(1, round(254 * level * S.hue_brightness)), "xy": xy(color)}
            if state != last.get(light):
                try:
                    self.request("PUT", f"/lights/{light}/state", {**state, "transitiontime": round(self.FADE * 10)})
                    self.delay += ((time.monotonic() - began) / 2 - self.delay) * 0.2
                    last[light] = state
                except (OSError, http.client.HTTPException, ValueError) as error:
                    if began - warned > 5:
                        print(f"Hue bars: {error}", flush=True)
                        warned = began
            self.stop.wait(max(0.0, self.STEP - (time.monotonic() - began)))

    def close(self):
        self.stop.set()
        self.thread.join(3)


# ---- running it ---------------------------------------------------------------
_claim = None


def claim():
    """Make sure no other light program drives the devices; held until this program exits."""
    global _claim
    if _claim:
        return True
    k32 = C.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = W.HANDLE
    k32.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
    handle = k32.CreateMutexW(None, False, "ScreenSyncRunning")
    if handle and C.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        _claim = handle
        return True
    if handle:
        k32.CloseHandle(W.HANDLE(handle))
    return False


class Engine:
    """Drives the devices in a background thread; the settings in S can change while it runs."""

    def __init__(self):
        self.show, self.clock = Show(), Clock(S.speed)
        self.thread, self.stop_event = None, threading.Event()
        self.status, self.fps = "Stopped", 0.0

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self):
        if self.running():
            return
        self.stop_event.clear()
        self.clock.restart()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self, wait=True):
        self.stop_event.set()
        if wait and self.thread:
            self.thread.join(10)

    def say(self, text):
        self.status = text
        print(text, flush=True)

    def _run(self):
        try:
            self._drive()
        except BaseException as error:  # noqa: BLE001 - shown to the user instead of lost
            self.say(f"Error: {error}")

    def _drive(self):
        if not claim():
            raise RuntimeError("another light program is already running; close it first")
        stand_leds, key_leds, mouse_leds = layout()
        leds = stand_leds + key_leds + mouse_leds
        ns, nk = len(stand_leds), len(key_leds)
        server = client = keyboard = hue = None
        parts = ["stand", "mouse"]
        try:
            self.say("Finding your devices...")
            choose_devices(True)
            if not server_running():
                server = orgb.start_server()
            client, (mouse, stand) = orgb.connect([MOUSE, STAND])
            if len(stand.leds) != ns or len(mouse.leds) != len(mouse_leds):
                raise RuntimeError(f"unexpected light count: stand {len(stand.leds)}, mouse {len(mouse.leds)}")
            for device in (mouse, stand):
                client.direct(device)
            if S.keyboard and apex.ENABLED:
                try:
                    keyboard = apex.Keyboard()
                    parts.append("keyboard")
                except OSError as error:
                    parts.append(f"no keyboard ({error})")
            if S.hue and (orgb.HERE / "hue.json").exists():
                try:
                    hue = HueLive(self.show, self.clock)
                    parts.append("Hue bars (real-time)")
                except (OSError, ConnectionError, ValueError, KeyError) as error:
                    hue = Hue(self.show, self.clock)
                    hue.thread.start()
                    parts.append(f"Hue bars (slow way: {error})")
            self.say("Running: " + ", ".join(parts))

            key_sent, key_last, frames, count_from = 0.0, None, 0, time.monotonic()
            while not self.stop_event.is_set():
                now = time.monotonic()
                place(stand_leds + mouse_leds)  # follows devices moved in Light Studio
                rendered = self.show.render(self.clock.at(now), leds)
                colors = [to_led(c, S.keyboard_gamma if ns <= i < ns + nk else S.gamma) for i, c in enumerate(rendered)]
                client.colors(stand, colors[:ns])
                client.colors(mouse, colors[ns + nk:])
                if keyboard and now - key_sent >= 1 / S.keyboard_fps:
                    keys = colors[ns:ns + nk]
                    if keys != key_last:  # nothing to send while it stays the same
                        try:
                            keyboard.colors(keys)
                            key_last = keys
                        except OSError as error:
                            apex.hid.hid_close(keyboard.dev)
                            keyboard = None
                            self.say(f"Keyboard lost ({error}); carrying on without it")
                    key_sent = now
                frames += 1
                if now - count_from >= 2:
                    self.fps, frames, count_from = frames / (now - count_from), 0, now
                self.stop_event.wait(max(0.0, 1 / FPS - (time.monotonic() - now)))
        finally:
            if hue:
                hue.close()
            if keyboard:
                keyboard.close()
            if client:
                try:
                    client.colors(stand, [(0, 0, 0)] * ns)
                    client.colors(mouse, [(0, 0, 0)] * len(mouse_leds))
                except OSError:
                    pass
                client.close()
            if server:
                server.terminate()
                server.wait(10)
            self.fps = 0.0
            if not self.status.startswith("Error"):
                self.say("Stopped")


# ---- command window -----------------------------------------------------------
HELP = "Keys: 1 shot  2 surge  3 stream  4 pulse  |  P palette  |  + - speed  |  A background  |  Q stop"


def status_line(engine):
    print(f"  {S.mode}, {S.palette} ({S.color_mode}), speed {S.speed:.2f}, "
          f"background {'on' if S.ambient else 'off'}", flush=True)


def handle_keys(engine):
    try:
        import msvcrt
        while msvcrt.kbhit():
            key = msvcrt.getwch().lower()
            if key in ("\x00", "\xe0"):  # arrow and function keys come in two parts
                msvcrt.getwch()
                continue
            if key in "1234":
                S.mode = MODE_NAMES[int(key) - 1]
                engine.clock.restart()
            elif key == "p":
                names = CHOICES["palette"][1]
                S.palette = names[(names.index(S.palette) + 1) % len(names)]
            elif key in "+=-_":
                S.speed = min(3.0, max(0.3, S.speed + (0.15 if key in "+=" else -0.15)))
                engine.clock.set_speed(S.speed)
            elif key == "a":
                S.ambient = 0 if S.ambient else SPECS["ambient"][0]
            elif key == "q":
                engine.stop(wait=False)
                return
            else:
                continue
            status_line(engine)
    except OSError:
        pass  # no console to read keys from


def run(options):
    for name in ("mode", "palette"):
        if getattr(options, name):
            setattr(S, name, getattr(options, name))
    if options.speed:
        S.speed = options.speed
    if options.ambient is not None:
        S.ambient = options.ambient
    if options.alternate:
        S.color_mode = "alternate"
    S.keyboard, S.hue = not options.no_keyboard, not options.no_hue
    engine = Engine()

    @C.WINFUNCTYPE(W.BOOL, W.DWORD)
    def on_close(_event):  # Ctrl+C or window closed: give the lights back first
        engine.stop()
        return True

    C.windll.kernel32.SetConsoleCtrlHandler(on_close, True)
    engine.start()
    print(HELP, flush=True)
    status_line(engine)
    start = time.monotonic()
    while engine.running():
        handle_keys(engine)
        if options.seconds and time.monotonic() - start > options.seconds:
            engine.stop(wait=False)
        time.sleep(0.05)
    engine.thread.join()
    print(f"Done. Last speed {engine.fps:.0f} frames per second." if engine.fps else "Done.")


def check():
    """Render every mode without hardware: timing, value ranges and a text picture over time."""
    stand, keys, mouse = layout()
    hue = hue_leds()
    leds = stand + keys + mouse + hue
    place(leds)
    assert len(stand) == 9 and len(keys) == len(apex.KEYS) and len(mouse) == 11
    ramp = " .:-=+*#%@"

    def shade(colors):
        return ramp[min(9, int(max(max(to_led(c)) for c in colors) / 256 * 10))]

    columns = [[] for _ in range(18)]
    for i, led in enumerate(keys):
        if led.kind == "key":
            columns[min(17, int((led.x - KEYS_X[0]) / KEY_W))].append(len(stand) + i)
    show, saved_mode = Show(), S.mode
    for name in MODES:
        S.mode = name
        for led in hue:
            led.spread = HUE_LIVE_SPREAD[name]
        times = []
        for frame in range(12 * FPS):
            a = time.perf_counter()
            out = show.render(frame / FPS, leds)
            times.append(time.perf_counter() - a)
            assert all(0.0 <= v <= 1.0 for color in out for v in color), (name, frame)
        times.sort()
        print(f"\n{name}: render {times[len(times) // 2] * 1000:.2f} ms typical, "
              f"{times[-1] * 1000:.2f} ms worst (budget {1000 / FPS:.0f} ms)")
        print("  time  stand  keyboard, left to right   mouse  hue L R")
        begin = {"shot": S.charge + shot_flight() + S.after, "surge": 3 * S.surge_gap, "stream": 5.0, "pulse": 0.0}[name]
        for step in range(22):
            t = begin + step * 0.06
            out = show.render(t, leds)
            ring = shade(out[:8]) + shade(out[8:9])
            board = "".join(shade([out[i] for i in col]) if col else " " for col in columns)
            m0 = len(stand) + len(keys)
            print(f"  {t:5.2f}  [{ring}]  [{board}]  [{shade(out[m0:m0 + len(mouse)])}]  "
                  f"[{shade(out[-2:-1])}{shade(out[-1:])}]")
    S.mode = saved_mode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=MODE_NAMES)
    parser.add_argument("--palette", choices=CHOICES["palette"][1])
    parser.add_argument("--alternate", action="store_true", help="each shot takes the next palette color")
    parser.add_argument("--speed", type=float)
    parser.add_argument("--ambient", type=float, help="background glow, 0 to 1")
    parser.add_argument("--seconds", type=float, default=0)
    parser.add_argument("--no-keyboard", action="store_true")
    parser.add_argument("--no-hue", action="store_true")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    check() if options.check else run(options)
