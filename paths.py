"""Where version 5 keeps its files, and where it finds what version 4 already had."""
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
PROGRAM = Path("openrgb") / "OpenRGB Windows 64-bit"


def find(name):
    """A file or folder next to this program, or in a folder above it (version 4's)."""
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
    os.replace(spare, path)
