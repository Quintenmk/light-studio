"""Breathe: the whole desk gets brighter and dimmer together."""
from math import cos, tau

SETTINGS = {"breathe_time": (10.0, 1.0, 20.0, 0.5), "breathe_depth": (0.6, 0.2, 0.8, 0.05)}
OWN_COLORS = False
BREATHS = 6  # per palette color
SHIFT = 0.01  # how far the color lags per key along the route, as part of the way to the next color
LEAN = 0.27  # breathing in takes about 42% of the time, breathing out the rest


def breath(x):
    """How full the lungs are (0 to 1) at part x of a breath; it starts empty."""
    x *= tau
    return 0.5 - 0.5 * cos(x + LEAN * (1 - cos(x)))


def full(color):
    """The color at full brightness."""
    top = max(color)
    return tuple(v / top for v in color)


def shade(stops, at):
    """The color at `at` stops into the palette: just as bright between two colors as on them."""
    i = int(at // 1)
    f = at - i
    f *= f * (3 - 2 * f)
    return full([a + (b - a) * f for a, b in zip(stops[i % len(stops)], stops[(i + 1) % len(stops)])])


def colors(scene, s, t, leds, pal):
    breaths = t / s.breathe_time
    level = 1 - s.breathe_depth * (1 - breath(breaths % 1))
    stops = [full(c) for c in pal.stops if max(c)] or [(1.0, 1.0, 1.0)]  # black can't breathe
    out, known = [], {}
    for led in leds:
        u = led.u if led.place.long else scene.way * led.place.x  # a small device is one color
        if u not in known:
            known[u] = tuple(level * v for v in shade(stops, breaths / BREATHS - u * SHIFT))
        out.append(known[u])
    return out
