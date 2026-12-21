"""How Light Studio knows what a device looks like and where its lights are.

No single source tells everything, so it takes the best answer available, in this order:

1. You: a type you chose, or lights you pointed out one by one.
2. KNOWN: models whose light positions are known, recognized by their USB number.
3. The device: OpenRGB reports a type (mouse, keyboard...), its zones ("Logo", "Scroll Wheel",
   "LED Strip") and the name of every key; a Hue bridge reports which lamp it is.
4. The type: a normal mouse has its wheel in front, its logo on the palm and a strip around its edge.

Sizes and places are in keys (19 mm), measured from the middle of the device, seen from above.
"""
import math

from shapes import TAU, Light

# ---- 2. known models ---------------------------------------------------------------------
# USB number: (type, (width, depth), a place for each light in OpenRGB's order, where that comes from)
KNOWN = {
    "1532:0099": ("mouse", (3.7, 6.8), [
        (0, 1.55), (0, -2.05),                                                  # logo, wheel
        (-1.3, -2.55), (-1.6, -1.3), (-1.6, 0.05), (-1.55, 1.45), (-0.75, 2.95),  # left side, front to back
        (0.75, 2.95), (1.5, 0.9), (1.6, -0.75), (1.35, -2.4)],                  # right side, back to front
        "Known model (Razer Basilisk V3)"),
}

# ---- types ----------------------------------------------------------------------------------
SIZES = {
    "keyboard": (18.6, 6.6), "keypad": (5.0, 7.0), "mouse": (3.5, 6.6), "mouse mat": (16.5, 13.5),
    "headset stand": (6.2, 6.2), "headset": (8.4, 7.6), "speaker": (4.6, 7.0), "microphone": (3.8, 6.0),
    "gamepad": (8.0, 5.6), "graphics card": (13.0, 5.0), "motherboard": (11.0, 11.0), "memory": (1.2, 7.0),
    "cooler": (6.3, 6.3), "case": (9.0, 12.0), "drive": (4.0, 5.4), "light": (3.0, 3.0),
    "accessory": (4.0, 4.0), "other": (4.0, 4.0),
}
def squares(size):
    """Every device covers a whole number of squares of the desk, so their edges can line up exactly."""
    return tuple(max(1, math.ceil(v - 0.3)) for v in size)


# Things you see as one object: an effect lights them up as a whole. It travels across everything else.
WHOLE = {"mouse", "headset stand", "headset", "speaker", "microphone", "gamepad", "cooler", "drive", "memory",
         "accessory", "other"}
CHOICES = ["keyboard", "keypad", "mouse", "mouse mat", "headset", "headset stand", "speaker", "microphone", "gamepad",
           "light", "led strip", "graphics card", "motherboard", "memory", "cooler", "case", "drive", "other"]
# Hue's own names for its lamps, and how each is drawn
LAMPS = {"hue_play": ("bar", (1.7, 4.2)), "hue_lightstrip": ("strip", None), "hue_lightstrip_tv": ("strip", None),
         "hue_lightstrip_pc": ("strip", None), "hue_signe": ("bar", (1.2, 5.6)), "hue_tube": ("strip", None),
         "hue_go": ("bowl", (3.4, 3.4)), "hue_iris": ("bowl", (3.4, 3.4)), "hue_bloom": ("bowl", (3.0, 3.0)),
         "table_shade": ("bowl", (3.4, 3.4))}

# ---- 3. standard key places, by OpenRGB's names: (x, y, width, height) from the top left corner --------
KEYS = {}


def _row(y, x, names, w=1.0, h=1.0):
    for name in names:
        KEYS[name] = (x + w / 2, y + h / 2, w, h)
        x += w


_row(0, 0, ["Escape"])
_row(0, 2, ["F1", "F2", "F3", "F4"])
_row(0, 6.5, ["F5", "F6", "F7", "F8"])
_row(0, 11, ["F9", "F10", "F11", "F12"])
_row(0, 15.25, ["Print Screen", "Scroll Lock", "Pause/Break"])
_row(1.25, 0, ["`", *"1234567890", "-", "="])
_row(1.25, 13, ["Backspace"], 2)
_row(1.25, 15.25, ["Insert", "Home", "Page Up"])
_row(2.25, 0, ["Tab"], 1.5)
_row(2.25, 1.5, [*"QWERTYUIOP", "[", "]"])
_row(2.25, 13.5, ["\\ (ANSI)"], 1.5)
_row(2.25, 13.5, ["Enter (ISO)"], 1.5, 2)
_row(2.25, 15.25, ["Delete", "End", "Page Down"])
_row(3.25, 0, ["Caps Lock"], 1.75)
_row(3.25, 1.75, [*"ASDFGHJKL", ";", "'", "#"])
_row(3.25, 12.75, ["Enter"], 2.25)
_row(4.25, 0, ["Left Shift"], 2.25)
_row(4.25, 1.25, ["\\ (ISO)"])
_row(4.25, 2.25, [*"ZXCVBNM", ",", ".", "/"])
_row(4.25, 12.25, ["Right Shift"], 2.75)
_row(4.25, 16.25, ["Up Arrow"])
_row(5.25, 0, ["Left Control", "Left Windows", "Left Alt"], 1.25)
_row(5.25, 3.75, ["Space"], 6.25)
_row(5.25, 10, ["Right Alt", "Right Windows", "Menu", "Right Control"], 1.25)
_row(5.25, 11.25, ["Right Fn"], 1.25)
_row(5.25, 15.25, ["Left Arrow", "Down Arrow", "Right Arrow"])
for _y, _names in ((1.25, ["Num Lock", "Number Pad /", "Number Pad *", "Number Pad -"]),
                   (2.25, ["Number Pad 7", "Number Pad 8", "Number Pad 9"]),
                   (3.25, ["Number Pad 4", "Number Pad 5", "Number Pad 6"]),
                   (4.25, ["Number Pad 1", "Number Pad 2", "Number Pad 3"])):
    _row(_y, 18.5, _names)
_row(2.25, 21.5, ["Number Pad +"], 1, 2)
_row(4.25, 21.5, ["Number Pad Enter"], 1, 2)
_row(5.25, 18.5, ["Number Pad 0"], 2)
_row(5.25, 20.5, ["Number Pad ."])
_row(0, 18.5, ["Media Previous", "Media Play/Pause", "Media Next", "Media Mute"])


def named_keys(names):
    """Real key places, if the device names enough of its keys the standard way."""
    short = [n[5:] if n.startswith("Key: ") else n for n in names]
    iso = "\\ (ISO)" in short
    spots = []
    for name in short:
        spot = KEYS.get("\\ (ANSI)" if name == "\\" else name)
        if name == "Left Shift" and iso:
            spot = (0.625, 4.75, 1.25, 1.0)
        spots.append(spot)
    found = [s for s in spots if s]
    if len(found) < 20 or len(found) < 0.7 * len(names):
        return None
    left, right = min(x - w / 2 for x, _, w, _ in found), max(x + w / 2 for x, _, w, _ in found)
    top, bottom = min(y - h / 2 for _, y, _, h in found), max(y + h / 2 for _, y, _, h in found)
    cx, cy, extra, lights = (left + right) / 2, (top + bottom) / 2, 0, []
    for spot in spots:
        if not spot:  # a light the standard doesn't know, like a logo: along the back edge
            spot = (left + 1 + extra * 0.8, top - 0.5, 0.6, 0.25)
            extra += 1
        x, y, w, h = spot
        lights.append(Light(x - cx, y - cy, w=w - 0.12, h=h - 0.12))
    return lights, (right - left + 0.7, bottom - top + (1.6 if extra else 0.7))


def key_grid(matrix):
    """Keys in the rows and columns the device reports, when their names don't help."""
    width, height, cells, count = matrix
    lights, seen = [Light() for _ in range(count)], set()
    for i, number in enumerate(cells):
        if number is not None and number < count and number not in seen:
            seen.add(number)
            lights[number] = Light(i % width + 0.5 - width / 2, i // width + 0.5 - height / 2)
    return lights, (width + 0.6, height + 0.6)


# ---- 4. where lights usually are, per type --------------------------------------------------------
def around(count, w, h, start=-0.25, turn=1.0):
    """Along an oval edge, clockwise; start and turn are parts of a full circle (-0.25 = the back)."""
    out = []
    for i in range(count):
        f = i / count if turn == 1.0 else i / max(1, count - 1)
        angle = TAU * (start + f * turn)
        out.append(Light(w * math.cos(angle), h * math.sin(angle), angle=angle % TAU, t=i / max(1, count - 1)))
    return out


def line(count, length, vertical=False, at=(0.0, 0.0)):
    out = []
    for i in range(count):
        t = i / (count - 1) if count > 1 else 0.5
        d = length * (t - 0.5)
        out.append(Light(at[0] + (0 if vertical else d), at[1] + (d if vertical else 0), t=t if count > 1 else None))
    return out


# Where a row of lights sits on some types: its length and how far forward, as parts of the size
ROWS = {"graphics card": (0.86, -0.43), "microphone": (0.4, 0.06), "gamepad": (0.38, -0.31), "case": (0.8, 0.3),
        "drive": (0.7, 0.3), "keypad": (0.86, 0.42)}


def usual(kind, size, zones):
    """A place for every light, from the type and the names of its zones."""
    hw, hd = size[0] / 2, size[1] / 2
    out, spare = [], 0
    many = [z for z in zones if z[1] > 1]
    for name, count, _matrix in zones:
        word, nth = name.lower(), next((i for i, z in enumerate(many) if z[0] == name), 0)
        side = -1 if "left" in word else 1 if "right" in word else 0
        if kind == "mouse" and count == 1:
            y = -0.62 * hd if "wheel" in word or "scroll" in word else 0.46 * hd if "logo" in word else -0.1 * hd + spare * 0.7
            spare += not ("wheel" in word or "scroll" in word or "logo" in word)
            part = [Light(side * 0.75 * hw, y)]
        elif kind == "mouse" and side:
            part = line(count, 1.3 * hd, True, (side * 0.88 * hw, 0))
        elif kind == "mouse":  # around the edge: down the left side and up the right, open at the cable
            part = around(count, 0.88 * hw, 0.86 * hd, start=-0.36, turn=-0.78)
            for light in part:
                light.angle = None
        elif kind in ("headset", "speaker") and (side or len(many) > 1 or len(zones) == 2):
            side = side or (-1 if len(out) == 0 else 1)
            wide = 0.28 if kind == "speaker" else 0.33
            part = around(count, 0.15 * size[0], 0.2 * size[1]) if kind == "speaker" else \
                around(count, 0.13 * size[0], 0.16 * size[1])
            for light in part:
                light.dx += side * wide * size[0]
                light.dy += 0.12 * size[1]
        elif kind in ("headset stand", "cooler") and count > 2:
            part = around(count, 0.82 * hw, 0.82 * hd)
        elif kind == "mouse mat" and count > 3:  # round the edge, from the back right to the back left
            part = edge(count, 0.96 * hw, 0.95 * hd)
        elif kind == "memory":
            part = line(count, 0.85 * size[1], True, (nth * 0.4, 0))
        elif count == 1:
            forward = ROWS.get(kind, (0, 0))[1]
            inward = 0 if not many else 0.6 if forward < 0 else -0.6  # next to the row, towards the middle
            y = 0.15 * size[1] if kind == "headset stand" else forward * size[1] + inward
            part = [Light((spare + 1) // 2 * (0.9 if spare % 2 else -0.9) + 0.0, y)]
            spare += 1
        else:
            length, forward = ROWS.get(kind, (0.86, 0.0))
            part = line(count, length * size[0], at=(0, forward * size[1] + nth * 0.9 - (len(many) - 1) * 0.45))
        out += part
    return out


def edge(count, hw, hd):
    """Along the right, front and left edge of a rectangle."""
    total, out = 4 * hd + 2 * hw, []
    for i in range(count):
        d = total * i / (count - 1)
        if d < 2 * hd:
            x, y = hw, -hd + d
        elif d < 2 * hd + 2 * hw:
            x, y = hw - (d - 2 * hd), hd
        else:
            x, y = -hw, hd - (d - 2 * hd - 2 * hw)
        out.append(Light(x, y, t=i / (count - 1)))
    return out


# ---- the answer ---------------------------------------------------------------------------------------
def dress(unit, own=None):
    """Give a unit its type, size and light places. own: what you chose for it: {"kind", "spots"}."""
    own = own or {}
    count = sum(z[1] for z in unit.zones)
    known = KNOWN.get(unit.usb or "")
    kind = own.get("kind") or (known[0] if known else unit.reported)
    unit.kind, unit.grid, unit.style = kind, False, None
    matrix = next((z for z in unit.zones if z[2]), None)
    size, source = squares(SIZES.get(kind, SIZES["other"])), "Estimated from the type of device"
    if kind == "speaker" and len(unit.zones) > 1:  # a pair
        size = 9.2, 6.4
    if kind in ("keyboard", "keypad") and matrix:
        rest = sum(z[1] for z in unit.zones if z is not matrix)
        named = named_keys(unit.names[:matrix[1]])
        lights, size = named or key_grid((*matrix[2], matrix[1]))
        source = "Read from the names of its keys" if named else "Read from the grid of keys it reports"
        if rest:  # a light bar: along the front
            lights = lights + line(rest, size[0] - 1.5, at=(0, size[1] / 2 + 0.1))
            size = size[0], size[1] + 0.8
        # the matrix may not be the first zone
        first = sum(z[1] for z in unit.zones[:unit.zones.index(matrix)])
        if first:
            lights = lights[matrix[1]:matrix[1] + first] + lights[:matrix[1]] + lights[matrix[1] + first:]
        unit.grid = True
    elif known and kind == known[0] and len(known[2]) == count:
        size, source = known[1], known[3]
        lights = [Light(x, y) for x, y in known[2]]
        at = 0
        for _name, n, _matrix in unit.zones:
            for i in range(n if n > 1 else 0):
                lights[at + i].t = i / (n - 1)
            at += n
    elif kind == "led strip" or (kind == "light" and (LAMPS.get(unit.lamp, ("",))[0] == "strip" or count > 1)):
        length = min(16.0, max(3.0, count * (1.6 if kind == "light" else 0.55)))
        lights, size, unit.style = line(count, length), (length + 1.0, 1.0), "strip"
        source = "A straight line; turn it, or point out the lights"
    elif kind == "light":
        unit.style, size = LAMPS.get(unit.lamp, ("bulb", (2.6, 2.6)))
        lights = [Light() for _ in range(count)]
        source = "Reported by the Hue bridge" if unit.lamp else source
    else:
        lights = usual(kind, size, unit.zones)
    spots = own.get("spots")
    if spots and len(spots) == count:
        source = "Set by you"
        for light, (x, y) in zip(lights, spots):
            light.dx, light.dy = x, y
            if light.angle is not None:
                light.angle = math.atan2(y, x) % TAU
    unit.lights, unit.size, unit.source_of_shape = lights, squares(size), source
    unit.gamma = 1.15 if unit.grid else 1.6
    unit.whole = kind in WHOLE
    return unit
