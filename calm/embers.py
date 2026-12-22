"""Embers: a few keys at a time slowly glow up and fade, the rest is warm and steady."""
import math
import zlib
from functools import lru_cache

SETTINGS = {"embers_amount": (0.25, 0.05, 0.6, 0.05), "embers_time": (6, 4, 15, 1)}
OWN_COLORS = True
DIM = 0.2  # as dark as the bed gets


def scatter(n):
    """Two numbers from 0 to 1 that look random, but are always the same for the same n."""
    n = (n ^ n >> 15) * 0x2C1B3C6D & 0xFFFFFFFF
    n = (n ^ n >> 12) * 0x297A2D39 & 0xFFFFFFFF
    n ^= n >> 15
    return (n >> 16) / 65536, (n & 65535) / 65536


@lru_cache(64)
def habits(place):
    """What each key of a device keeps forever: its seed, its rhythm, where in it it starts, and its own bed."""
    known = {}
    for i, led in enumerate(place.leds):
        seed = zlib.crc32(f"{place.id} {i}".encode())
        (rhythm, start), (bed, _) = scatter(seed), scatter(seed ^ 0x5BD1E995)
        known[led] = seed, 0.8 + 0.4 * rhythm, start, DIM + 0.08 * bed
    return known


def warm(level):
    """Deep red-orange when dim, golden when bright."""
    heat = (level - DIM) / (1 - DIM)
    return level, level * (0.22 + 0.46 * heat), level * 0.14 * heat * heat


def colors(scene, s, t, leds, pal):
    length = s.embers_time
    rise = max(2.0, 0.4 * length)  # like real embers: they cool slower than they light up
    out = []
    for led in leds:
        place = led.place
        if not place.long:
            out.append(warm(0.62 + 0.03 * math.sin(math.tau * t / 23 + place.x)))
            continue
        # a key glows once in every turn, at another moment each time
        seed, rhythm, start, level = habits(place)[led]
        turn = length / s.embers_amount * rhythm
        n, since = divmod(t + start * turn, turn)
        wait, strength = scatter(seed + int(n) * 0x9E3779B1 & 0xFFFFFFFF)
        since -= wait * (turn - length)
        if 0 < since < length:
            part = since / rise if since < rise else (length - since) / (length - rise)
            level += (0.8 + 0.2 * strength - level) * (0.5 - 0.5 * math.cos(math.pi * part))
        out.append(warm(level))
    return out
