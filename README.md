# Light Studio

One light show across a Corsair ST100 headphone stand, a SteelSeries Apex Pro TKL keyboard,
a Razer Basilisk V3 mouse and two Philips Hue Play bars, on Windows.

Run `pythonw light_studio.py` for the window: a live preview, four modes (Shot, Surge, Stream, Pulse),
and settings that apply while the lights run. Drag the devices in the preview to match your desk.

## Files

| File | What it does |
|---|---|
| `light_studio.py` | The window |
| `light_show.py` | The effects and the engine that drives every device (`--check` tests without lights) |
| `hue_stream.py` | Real-time streaming to the Hue bars |
| `apex.py` | The keyboard, over USB |
| `orgb.py` | The stand and mouse, through OpenRGB |
| `screen_sync.py` | Earlier screen sync; also holds the key layout and OpenRGB start-up the light show uses |
| `light_shot.py`, `gpu_screen.py`, `icue.py`, `hue_keyboard.py`, `who_uses.py` | Earlier versions and helper tools |

## Not in this repository

- `hue.json`: the keys of your own Hue Bridge. Keep it private.
- `settings.json`: your own Light Studio settings, saved automatically.
- `openrgb/`: the portable OpenRGB 1.1 program.
