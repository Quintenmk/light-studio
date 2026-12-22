"""The calm effects. One file each, and none of them flashes: a light takes at least two seconds from dim to bright.

Each file has SETTINGS, {name: (default, lowest, highest, step)}, and colors(scene, s, t, leds, pal), which gives
one color (red, green, blue from 0 to 1) per LED at show time t. OWN_COLORS means it doesn't use the palette.
"""
from . import breathe, drift, embers, sunset, tide

EFFECTS = {"drift": drift, "breathe": breathe, "embers": embers, "tide": tide, "sunset": sunset}
