"""Light Studio: one light show over any set of devices.

    pythonw light_studio.py                     your own lights
    pythonw light_studio.py --background        no window: lights on, and an icon next to the clock
    pythonw light_studio.py --demo "full desk"  simulated devices (see sim.py for the setups)

Python finds and drives the lights; the window is a page (ui/) that only this program can talk to.
"""
import argparse
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

import desktop
import hue
import paths
import sim
from app import App
from hub import Hub, Store
from web import Window


def write_down_errors(folder):
    """Normally there is no console, and what goes wrong would be gone without a trace."""
    paths.errors = folder / "errors.txt"
    sys.excepthook = lambda *e: (paths.note(e[1]), sys.__excepthook__(*e))
    threading.excepthook = lambda e: (paths.note(e.exc_value), threading.__excepthook__(e))
    sys.unraisablehook = lambda e: (paths.note(e.exc_value), sys.__unraisablehook__(e))  # while Windows calls us


def tidy(folder):
    """Remove what a simulated desk saved, unless something went wrong. The browser may need a moment to let go."""
    for _ in range(15):
        if not folder.exists() or paths.errors.exists():
            return
        shutil.rmtree(folder, ignore_errors=True)
        time.sleep(0.2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", choices=list(sim.SETUPS), help="simulated devices instead of real ones")
    parser.add_argument("--background", action="store_true", help="turn the lights on without opening the window")
    parser.add_argument("--no-window", action="store_true", help="only print the address of the page")
    options = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="light-studio-demo-")) if options.demo else paths.DATA
    write_down_errors(folder)
    if options.demo:
        if (paths.DATA / "room.json").exists():  # simulated devices in your own room
            shutil.copy(paths.DATA / "room.json", folder)
        hub = Hub(Store(folder / "studio.json", old=dict), [lambda h: sim.Sim(h, options.demo, delay=0.3)], exclusive=False)
    else:
        if Window.already_open(folder, show=not options.background):
            return
        desktop.take_over()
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
        if options.demo:
            tidy(folder)


if __name__ == "__main__":
    main()
