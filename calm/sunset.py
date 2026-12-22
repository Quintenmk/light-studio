"""Sunset: from warm white through orange to a dim red, and then it stays dim."""

SETTINGS = {"sunset_minutes": (30, 1, 60, 1), "sunset_end": (0.2, 0.15, 0.5, 0.05)}
OWN_COLORS = True

# Warm white, gold, orange, ember, deep red. Green and blue only ever go down, blue ahead of green, so no step
# turns pink or greenish. Red stays full here: the brightness comes separately.
SKY = [(1.0, 0.74, 0.42), (1.0, 0.62, 0.15), (1.0, 0.40, 0.02), (1.0, 0.20, 0.0), (1.0, 0.07, 0.0)]
HORIZON = (0.0, 0.12, 0.15)  # how much less red, green and blue there is at the far end of the desk


def curve(points, f):
    """One smooth bend (Bezier) from the first point to the last, pulled towards those in between."""
    while len(points) > 1:
        points = [tuple(x + (y - x) * f for x, y in zip(a, b)) for a, b in zip(points, points[1:])]
    return points[0]


def colors(scene, s, t, leds, pal):
    if not leds:
        return []
    f = min(1.0, t / (60 * s.sunset_minutes))
    f = f * f * (3 - 2 * f)  # sets off and comes to rest unnoticed
    level = 1 + (s.sunset_end - 1) * f
    sky = [level * v for v in curve(SKY, f)]
    along = [led.u for led in scene.leds]
    first, span = min(along), max(along) - min(along) or 1.0
    out = []
    for led in leds:
        u = led.u if led.place.long else scene.way * led.place.x  # a small device is one color
        far = min(1.0, max(0.0, (u - first) / span))
        out.append(tuple(v * (1 - far * less) for v, less in zip(sky, HORIZON)))
    return out
