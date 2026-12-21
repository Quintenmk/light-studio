# Light Studio 5

One light show across all the lights on a desk, on Windows: anything OpenRGB supports, Philips Hue
entertainment areas, and the SteelSeries Apex Pro TKL.

Run `pythonw light_studio.py`. It searches by itself, guesses where everything stands and shows a live
preview. Drag devices to match your desk; right-click turns one. Nothing lights up until you press
Start or Identify.

Try it without hardware: `python light_studio.py --demo "full desk"` (other setups are in `sim.py`).

## Going back

Version 4 is in the folder above this one and on the branch `v4-pulse`. It keeps its own settings:
version 5 only reads them once, to start with your positions and Hue bridge. Use the button "Back to
version 4", or the old shortcut.

## Files

| File | What it does |
|---|---|
| `light_studio.py` | The window |
| `hub.py` | Saved environments, and which device shows what |
| `effects.py`, `shapes.py` | Shot, Surge and Pulse, for lights in any arrangement |
| `source.py` | What every kind of device shares: searching, lighting, losing and finding again |
| `orgb.py`, `hue.py` + `hue_stream.py`, `apex.py` | OpenRGB, Philips Hue and the Apex keyboard |
| `blocking.py` | Other lighting apps, and closing the ones you tick |
| `sim.py`, `check.py` | Simulated devices, and `python check.py` to test every scenario without lights |

## Not in this repository

- `data/`: your environments, the keys of your Hue bridge (private) and OpenRGB's settings.
- `openrgb/`: the portable OpenRGB 1.1 program, here or in a folder above.
