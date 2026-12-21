"""Light Studio 7: one light show over any set of devices.

    pythonw light_studio.py                     your own lights
    pythonw light_studio.py --background        no window: lights on, and an icon next to the clock
    pythonw light_studio.py --demo "full desk"  simulated devices (see sim.py for the setups)

Python finds and drives the lights; the window is a page (ui/) that only this program can talk to.
"""
import argparse
import tempfile
from pathlib import Path

import hue
import paths
import sim
from app import App
from hub import Hub, Store
from web import Window


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", choices=list(sim.SETUPS), help="simulated devices instead of real ones")
    parser.add_argument("--background", action="store_true", help="turn the lights on without opening the window")
    parser.add_argument("--no-window", action="store_true", help="only print the address of the page")
    options = parser.parse_args()
    if options.demo:
        folder = Path(tempfile.mkdtemp(prefix="light-studio-demo-"))
        hub = Hub(Store(folder / "studio.json", old=dict), [lambda h: sim.Sim(h, options.demo, delay=0.3)], exclusive=False)
    else:
        folder = paths.DATA
        if Window.already_open(folder, show=not options.background):
            return
        from apex import Apex
        from orgb import OpenRGB
        hub = Hub(Store(), [OpenRGB, Apex, hue.Hue])
    app = App(hub, options.demo)
    window = Window(app, folder)
    hub.open()
    background = options.background and hub.store.introduced
    if background:
        app.do("start", {})
    try:
        window.run(show=not options.no_window, background=background)
    finally:
        app.close()
        window.closed.set()


if __name__ == "__main__":
    main()
