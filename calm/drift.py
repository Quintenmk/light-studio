"""Drift: wide, soft bands of color that slide across the desk."""
import math

SETTINGS = {"drift_speed": (0.5, 0.0, 3.0, 0.1), "drift_width": (24, 10, 60, 2)}
OWN_COLORS = False
SWELL = 0.05  # the light dips a little between two bands, so that even a single color drifts
DARKEST = 0.15  # a darker color of your own is shown this bright


def colors(scene, s, t, leds, pal):
    # Colors are mixed as squares, which keeps the light even: halfway from red to green is yellow, not brown.
    # It also keeps the fastest change (10 keys wide, 3 keys/s) under 0.7 per second, whatever the palette.
    stops = []
    for color in pal.stops:
        lift = max(0.0, DARKEST - max(color))
        stops.append([(v + lift) ** 2 for v in color])
    moved, out = s.drift_speed * t, []
    for led in leds:
        at = (led.u - moved) / s.drift_width % len(stops)  # in bands: 0 is the first color, 1 the second
        i, f = int(at), at % 1.0
        a, b = stops[i % len(stops)], stops[(i + 1) % len(stops)]
        k = math.sin(f * math.pi / 2) ** 2
        mixed = [x + (y - x) * k for x, y in zip(a, b)]
        even = (max(a) + (max(b) - max(a)) * k) / max(mixed)
        level = 1 - SWELL + SWELL * math.cos(f * math.tau)
        level *= even ** 0.25  # half of what the strongest channel lost; all of it would change too fast
        out.append(tuple(min(1.0, level * math.sqrt(v)) for v in mixed))
    return out
