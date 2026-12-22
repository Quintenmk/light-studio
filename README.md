# Light Studio

One light show across every light on your desk: keyboard, mouse, headset stand, LED strips and
Philips Hue, moving together. For Windows.

![A desk in 3D in Light Studio: a keyboard, mouse, headset stand and two light bars, lit in soft colors in the evening](docs/desk.jpg)

Your desk is a 3D room. Pick up your devices and put them where they really stand, and the effects travel across
them that way:

- **Shot** charges up at one end of the desk and fires into the other.
- **Surge** sends a wave from side to side.
- **Pulse** grows a ring over the keyboard, and everything around it lights up together as the ring leaves it.
- **Screen** spreads the colors on your main screen over the whole desk.

Four calm effects are slow and soft. Speed them up if you want more life, down to about one second:

- **Drift** slides wide, soft bands of color across the desk, or lets them stand still.
- **Breathe** makes the whole desk slowly brighter and dimmer.
- **Embers** lets a few keys at a time glow up and fade, while the lamps stay warm and steady.
- **Tide** rolls a soft glow over the desk, rests, and rolls it back.

The room follows the time of day, from dawn to night, and everything in it has weight: things land, bump into each
other and can be stacked.

Save several environments, change everything while the lights run, and unplug a device mid-show
without stopping the rest. Close the window and the lights stay on: Light Studio waits next to the clock
(perhaps behind the ^ arrow), where you can stop the lights, switch environments or quit.

> This is a personal project in an early stage. It is tested mostly with simulated devices, so real
> hardware may still surprise you.

## What works with it

- Devices that [OpenRGB](https://openrgb.org) supports and that can show live colors
- Philips Hue lights in an entertainment area (make one in the Hue app first)
- The SteelSeries Apex Pro TKL (USB 1038:1614), through its own driver

## Getting started

You need Windows, Python 3 (made with 3.13; no extra packages) and Microsoft Edge, which shows the window.

1. Download this repository.
2. Download the Windows 64-bit version of [OpenRGB](https://openrgb.org) (made with 1.1) and unpack it so that this
   file exists: `openrgb/OpenRGB Windows 64-bit/OpenRGB.exe`. Only using Hue? Then you can skip this.
3. Start it:

   ```
   pythonw light_studio.py
   ```

The first time, it finds your lights and walks you through setting up your desk. Nothing lights up
until you press Start or Blink. Other lighting apps can fight over the same lights; it shows which ones
are running and closes only those you choose.

Good to know:

- Drag a thing to move it, scroll while you hold it to turn it, and drag beside things to look around. What you let go
  glides onto a grid of one key per square, or level with something close by; hold Alt to put it down freely. The arrow
  keys move it one square (with Shift: half a square). Ctrl+Z undoes a move.
- The slider at the top right shows the room at any time of day. It only changes the picture, not your lights.
- Under Settings, General you choose whether the lights stay on when the window closes, and whether they turn on
  when Windows starts.
- Screen follows the main screen, upright only. Copy-protected video can show up as black, so the lights stay dark.
- Something doesn't work? Light Studio writes down what goes wrong in `data/errors.txt`. That file stays on your PC.

No lights at hand? Try a simulated desk:

```
python light_studio.py --demo "full desk"
```

## How it knows what a device looks like

OpenRGB says what a device is and how many lights it has, but not where they sit. So Light Studio takes
the best answer it can get, in this order:

1. **You**: choose the type yourself, or point out the lights one by one.
2. **Known models**, by USB number. For now that is the Razer Basilisk V3.
3. **What the device reports**: key names, zones like "Logo" and "Scroll Wheel", or the kind of Hue lamp.
4. **Its type**: where the lights usually are on such a device.

Adding a model is one entry in `KNOWN` in [models.py](models.py). The order of the Basilisk's lights comes from
SignalRGB's public device plugins.

## Privacy

Everything runs on your own PC. The window is a local page that only this program can use. Your Hue keys and
settings stay in the `data` folder, which is never part of the repository. Light Studio goes online for one
thing: if no Hue bridge answers on your network, it asks Philips' own finder (discovery.meethue.com).

Screen only looks while you use it. It keeps a picture of at most 40 by 40 colors in memory, and saves or sends
nothing.

## For developers

| File | What it does |
|---|---|
| `light_studio.py`, `web.py`, `app.py` | Starting, the window, and what its buttons do |
| `ui/` | The page: screens (`app.js`), the 3D desk in it (`desk3d.js`), flat device drawings (`draw.js`), looks (`style.css`) |
| `ui/3d/` | The 3D room: drawing (`engine.js`, `room3d.js`), day and night (`sky.js`), weights and shapes (`bodies.js`), moving (`physics.js`), and a file for each product |
| `room.py` | Where everything stands in the room, and how that belongs to the effects |
| `models.py`, `shapes.py` | What devices look like, and where they stand |
| `hub.py` | Saved environments, and which device shows what |
| `effects.py`, `calm/` | The effects, for lights in any arrangement; the calm ones have a file each |
| `live.py`, `screen.py`, `com.py` | Following the screen of this PC |
| `desktop.py` | The icon next to the clock, and starting along with Windows |
| `source.py`, `orgb.py`, `hue.py` + `hue_stream.py`, `apex.py` | Finding, lighting, losing and finding again |
| `blocking.py` | Other lighting apps, and closing the ones you choose |
| `sim.py`, `check.py` | Simulated devices and tests |

`python check.py` tests every scenario without touching a light; `python check.py screen hue` runs only those. With
Node, `node ui/3d/check-physics.js` and `node ui/3d/check-bodies.js` test the 3D room, and `python ui/3d/shot.py out.png
"view=Room&hour=20"` takes a picture of it. Your own room can go in `data/room.json`; that file stays on your PC.

Earlier versions are in the history of this repository, as the tags `v1` to `v7`. If you update Light Studio, or go back, open it again:
it closes the one that still runs and takes its place.

---

The 3D desk uses [cannon-es](https://github.com/pmndrs/cannon-es) for its physics (MIT license, in `ui/3d/vendor/`).

Not affiliated with OpenRGB, Philips Hue, SteelSeries, Razer, Corsair or SignalRGB.
