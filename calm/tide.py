"""Tide: a soft glow that rolls across the desk, rests, and rolls back."""
from math import cos, floor, pi, sin, sqrt

SETTINGS = {"tide_speed": (3.0, 1.0, 30.0, 0.5), "tide_width": (14, 6, 30, 1)}
OWN_COLORS = False
REST = 1.5  # seconds at each end, or less when it rolls fast
RISE = 0.4  # a light takes at least this many seconds from dim to bright
LOW = 0.25  # the glow that is always there
DRIFT = 0.04  # palette colors per second
LEAN = 0.3  # how far the front of the glow is ahead in the palette, in colors; its back is as far behind
DARKEST = 0.16  # a darker color of your own is shown this bright


def pace(s):
    """Speed and width. A narrow glow at high speed becomes both wider and slower, by the same factor."""
    give = sqrt(max(1.0, 1.5 * s.tide_speed * RISE / s.tide_width))  # 1.5: the top speed of an eased crossing
    return s.tide_speed / give, s.tide_width * give


def colors(scene, s, t, leds, pal):
    if not leds:
        return []
    way, places = scene.way, scene.places.values()
    begin = min(way * p.x - p.half_w * p.long for p in places)
    end = max(way * p.x + p.half_w * p.long for p in places)
    speed, width = pace(s)
    begin = min(begin, end - width)  # on a small desk it comes in from outside, so the light there swells and sinks

    crossing = (end - begin) / speed
    whole = crossing + min(REST, crossing / 5)
    n = floor(t / whole)
    f = min(1.0, (t - n * whole) / crossing)
    far = f * f * (3 - 2 * f)
    middle = end + (begin - end) * far if n % 2 else begin + (end - begin) * far
    lean = LEAN * 4 * f * (1 - f) * (-1 if n % 2 else 1)  # none at rest, so it can turn round unseen

    out, known, count = [], {}, len(pal.stops)
    for led in leds:
        u = led.u if led.place.long else way * led.place.x  # a small device is one color
        if u not in known:
            d = max(-1.0, min(1.0, (u - middle) / width))
            color = pal.smooth((t * DRIFT + lean * sin(d * pi / 2)) / count)
            lift = max(0.0, DARKEST - max(color))
            # the square root keeps the light even: halfway between two colors it would dip too far
            level = (LOW + (1 - LOW) * cos(d * pi / 2) ** 2) / sqrt(max(color) + lift)
            known[u] = tuple(level * (v + lift) for v in color)
        out.append(known[u])
    return out
