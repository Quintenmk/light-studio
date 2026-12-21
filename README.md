# Light Studio 6

One light show across all the lights on a desk, on Windows: anything OpenRGB supports, Philips Hue
entertainment areas, and the SteelSeries Apex Pro TKL.

Run `pythonw light_studio.py`. The first time it finds your lights and walks you through setting up
your desk; after that it opens on the menu. Nothing lights up until you press Start or Blink.

Try it without hardware: `python light_studio.py --demo "full desk"` (other setups are in `sim.py`).

## How it knows what a device looks like

The best answer it can get, in this order (`models.py`):

1. **You**: Settings > a device > its type, or "Lights in the wrong place?" to point them out one by one.
2. **Known models**, by USB number. Their light places are in `KNOWN`; adding a model is one entry.
3. **What the device reports**: OpenRGB gives its type, zones ("Logo", "Scroll Wheel", "LED Strip") and
   key names; the Hue bridge says which lamp it is.
4. **Its type**: where the lights usually are on a mouse, headset, fan and so on.

OpenRGB does not report where a light sits on a device, which is why 1, 2 and 4 are needed. The order of
the Basilisk V3's lights comes from SignalRGB's public device plugins.

## Going back

The menu opens earlier versions if they are on this PC. Each keeps its own settings; version 6 reads
those of version 5 (or 4) once, to start with.

## Files

| File | What it does |
|---|---|
| `light_studio.py`, `web.py`, `app.py` | Starting, the window, and what its buttons do |
| `ui/` | The page: screens (`app.js`), device drawings (`draw.js`), looks (`style.css`) |
| `models.py`, `shapes.py` | What devices look like, and where they stand |
| `hub.py` | Saved environments, and which device shows what |
| `effects.py` | Shot, Surge and Pulse, for lights in any arrangement |
| `source.py`, `orgb.py`, `hue.py` + `hue_stream.py`, `apex.py` | Finding, lighting, losing and finding again |
| `blocking.py` | Other lighting apps, and closing the ones you choose |
| `sim.py`, `check.py` | Simulated devices, and `python check.py` to test every scenario without lights |

## Not in this repository

- `data/`: your environments, the keys of your Hue bridge (private) and OpenRGB's settings.
- `openrgb/`: the portable OpenRGB 1.1 program, here or in a folder above.
