"""Where this version keeps its files, and where it finds what earlier versions already had."""
import json
import os
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
PROGRAM = Path("openrgb") / "OpenRGB Windows 64-bit"


def find(name):
    """A file or folder next to this program, or in a folder above it (an earlier version's)."""
    for folder in (HERE, *HERE.parents[:2]):
        if (folder / name).exists():
            return folder / name
    return None


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def write_json(path, data):
    """Write to a second file first, so a crash halfway never damages the saved one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    spare = path.with_suffix(".tmp")
    spare.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for wait in (0.02, 0.05, 0.1, 0.2, None):
        try:
            return os.replace(spare, path)
        except PermissionError:  # a virus scanner or backup is just looking at it
            if wait is None:
                raise
            time.sleep(wait)


def earlier(name):
    """The newest copy of a data file that an earlier version left behind."""
    for file in (HERE.parent / "v6" / "data" / name, HERE.parent / "v5" / "data" / name, find(name)):
        data = read_json(file) if file else None
        if data:
            return data
    return None


def versions():
    """Earlier versions of Light Studio on this PC: name -> its program."""
    places = {"6": HERE.parent / "v6" / "light_studio.py", "5": HERE.parent / "v5" / "light_studio.py",
              "4": HERE.parents[1] / "light_studio.py"}
    return {v: file for v, file in places.items() if file.exists() and
            (v != "4" or (file.parent / "light_show.py").exists())}
