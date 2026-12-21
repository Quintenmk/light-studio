"""Light Studio 6: one light show over any set of devices.

    pythonw light_studio.py                     your own lights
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
    parser.add_argument("--no-window", action="store_true", help="only print the address of the page")
    options = parser.parse_args()
    if options.demo:
        folder = Path(tempfile.mkdtemp(prefix="light-studio-demo-"))
        hub = Hub(Store(folder / "studio.json", old=dict), [lambda h: sim.Sim(h, options.demo, delay=0.3)], exclusive=False)
    else:
        folder = paths.DATA
        if Window.already_open(folder):
            return
        from apex import Apex
        from orgb import OpenRGB
        hub = Hub(Store(), [OpenRGB, Apex, hue.Hue])
    app = App(hub, options.demo)
    window = Window(app, folder)
    hub.open()
    try:
        window.run(show=not options.no_window)
    finally:
        app.close()


if __name__ == "__main__":
    main()
