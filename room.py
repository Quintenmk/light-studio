"""The room in 3D: where everything stands, in centimeters, and how that belongs to the desk of the effects.

x runs to the right, y up from the desk top and z from the wall towards you; 0 is the middle of the desk's back edge.
The effects measure in keys: x to the right and y towards you. A pose is {"at": [x, y, z], "q": a quaternion}.
"""
import copy
import math

import paths

KEY = 1.905               # one keyboard key
ZERO = (-8.0, 53.43)      # where the effects' (0, 0) is in the room: x and z
UPRIGHT = [0.0, 0.0, 0.0, 1.0]
FLOOR = -75.0


def default(folder):
    """The room of a new environment. A room.json next to the saved environments replaces it with your own."""
    own = paths.read_json(folder / "room.json")
    if own and isinstance(own.get("things"), list):
        return {"hour": None, "floor": own.get("floor", FLOOR), "devices": own.get("devices", []),
                "own": {d["product"]: d["options"] for d in own.get("devices", []) if d.get("options")},
                "things": {t["id"]: {k: v for k, v in t.items() if k != "id"} for t in own["things"]}}
    thing = lambda product, x, y, z, **options: {"product": product, "at": [x, y, z], "q": UPRIGHT, "options": options}  # noqa: E731
    return {"hour": None, "floor": FLOOR, "devices": [], "things": {
        "room": thing("room", 0, 0, 0, floor=FLOOR), "desk": thing("desk", 0, 0, 0, floor=FLOOR),
        "monitor": thing("monitor", 8, 0, 23, picture="middle")}}


def product(unit):
    """The 3D model of a device; "device" is made from its type and lights."""
    name = unit.name.lower()
    if unit.kind == "keyboard" and "apex pro tkl" in name:
        return "keyboard"
    if unit.kind == "mouse" and (unit.usb == "1532:0099" or name.endswith("basilisk v3")):
        return "mouse"
    if unit.kind == "headset stand" and "st100" in name:
        return "stand"
    return "hue" if unit.kind == "light" and unit.lamp == "hue_play" else "device"


def pose(device):
    """Where a device stands in the room: exactly as you put it down, or from its place on the effects' desk."""
    if device.get("at"):
        return {"at": device["at"], "q": device["q"]}
    half = -device.get("turn", 0) * math.pi / 4
    at = [ZERO[0] + (device.get("x") or 0) * KEY, 0.0, ZERO[1] + (device.get("y") or 0) * KEY]
    return {"at": [round(v, 3) for v in at], "q": [0.0, round(math.sin(half), 6), 0.0, round(math.cos(half), 6)]}


def place(at, q):
    """The other way: a pose as the place and turn (in quarters) the effects use."""
    a, b, c, d = q
    angle = math.atan2(2 * (a * c + b * d), 1 - 2 * (a * a + b * b))
    return {"x": round((at[0] - ZERO[0]) / KEY, 3), "y": round((at[2] - ZERO[1]) / KEY, 3), "turn": round(-2 * angle / math.pi % 4, 4) % 4}


def checked(at, q):
    """A pose from the window, or a ValueError: only real numbers, inside the room, and a proper direction."""
    at, q = [float(v) for v in at], [float(v) for v in q]
    size = math.sqrt(sum(v * v for v in q))
    if len(at) != 3 or len(q) != 4 or not all(math.isfinite(v) and abs(v) < 1000 for v in at + q) or size < 0.5:
        raise ValueError("not a place")
    return {"at": [round(v, 3) for v in at], "q": [round(v / size, 6) for v in q]}


def settle_in(env, found):
    """The first time, devices that your own room.json knows go to their place in it. Of the same kind: from left to right."""
    waiting = env["room"].get("devices") or []
    for kind in {w.get("product") for w in waiting}:
        units = sorted((u for u in found if u.lights and product(u) == kind), key=lambda u: env["devices"].get(u.id, {}).get("x") or 0)
        spots = [w for w in waiting if w.get("product") == kind]
        if len(units) >= len(spots):
            for unit, spot in zip(units, spots):
                env["devices"].setdefault(unit.id, {}).update(checked(spot["at"], spot["q"]), **place(spot["at"], spot["q"]))
            waiting = [w for w in waiting if w not in spots]
    env["room"]["devices"] = waiting


def options(env, unit):
    """Small differences between two of the same product, like a narrower stand, come from your own room.json."""
    return copy.deepcopy(env["room"].get("own", {}).get(product(unit), {}))
