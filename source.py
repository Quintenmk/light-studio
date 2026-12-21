"""The base every kind of device shares: finding, lighting, losing and finding again.

Each source (OpenRGB, Hue, the Apex keyboard, simulated devices) runs in its own thread with its own
speed, so a slow or broken one never holds up the others. A source only takes control of devices while
there is something to light, and gives them back afterwards.
"""
import threading
import time

import paths


class Lost(Exception):
    """A device or connection went away; the source tries again by itself."""


class Source:
    name = "Source"
    RATE, AHEAD = 40, 0.0  # updates per second; seconds a device needs before it shows an update
    RETRY = 3.0            # seconds between attempts after something went wrong
    LOOK = 2.0             # seconds between checks for new or removed devices

    def __init__(self, hub):
        self.hub, self.units = hub, []
        self.message, self.ready, self.fps = "", False, 0.0
        self.controlling = set()  # units being lit right now
        self.look_at = 0.0
        self.closing, self.nudge = threading.Event(), threading.Event()
        self.thread = threading.Thread(target=self._run, name=self.name, daemon=True)

    # ---- what each source fills in ----
    def look(self):
        """Find devices: return the units there are now. Raise Lost or OSError if that fails."""
        return []

    def take(self, units):
        """Take control of exactly these units (called again when the choice changes)."""

    def show(self, frames):
        """frames: (unit, colors from 0 to 1) for every unit in control."""

    def release(self):
        """Give every device back."""

    def drop(self):
        """Forget a broken connection."""

    # ---- running ----
    def start(self):
        self.thread.start()

    def wake(self):
        self.nudge.set()

    def look_now(self):
        """Search again right away."""
        self.look_at = 0.0
        self.nudge.set()

    def searching(self):
        """Is the first search still going on?"""
        return not self.ready

    def close(self):
        self.closing.set()
        self.nudge.set()
        if self.thread.is_alive():
            self.thread.join(12)

    def _set_units(self, units, message=""):
        changed = [(u.id, u.count, u.usable, u.note) for u in units] != \
                  [(u.id, u.count, u.usable, u.note) for u in self.units]
        if changed:
            self.units = units
        else:  # same devices: keep them, but take over fresh addresses
            for old, new in zip(self.units, units):
                old.addr = new.addr
        news = message != self.message or not self.ready
        self.message = message
        if changed or news:
            self.hub.units_changed()
        self.ready = True  # only now: the devices have their places

    def _run(self):
        frames, count_from = 0, time.perf_counter()
        due = count_from  # when the next update should go out; keeps the average speed right
        while not self.closing.is_set():
            began = time.perf_counter()
            pause = 0.25
            try:
                if began >= self.look_at:
                    self.look_at = began + self.LOOK
                    self._set_units(self.look())
                    if self.controlling:  # numbers may have moved: take control again where needed
                        self.take([u for u in self.units if u.id in self.controlling])
                wanted = [u for u in self.units if u.usable and self.hub.wants(u.id)]
                ids = {u.id for u in wanted}
                if ids != self.controlling:
                    if ids:
                        self.take(wanted)
                    else:
                        self.release()
                    self.controlling = ids
                if wanted:
                    self.show(self.hub.colors(wanted, self.AHEAD))
                    frames += 1
                    pause = 1 / self.RATE
            except Exception as error:  # noqa: BLE001 - one broken source must never stop the show
                if not isinstance(error, Lost):  # something it didn't expect
                    paths.note(error)
                self.controlling = set()
                try:
                    self.drop()
                except Exception:  # noqa: BLE001
                    pass
                self._set_units([], str(error) or type(error).__name__)
                self.look_at, pause = time.perf_counter() + self.RETRY, self.RETRY
            if began - count_from >= 2:
                self.fps, frames, count_from = frames / (began - count_from), 0, began
            due = max(due + pause, time.perf_counter() - pause)
            left = max(0.001, due - time.perf_counter())
            if self.controlling:  # sleep is exact; waiting for a nudge can take 16 ms longer than asked
                time.sleep(left)
            else:
                self.nudge.wait(left)
            if self.nudge.is_set():
                self.nudge.clear()
                due = time.perf_counter()
                if pause == self.RETRY:
                    self.look_at = 0.0
        try:
            if self.controlling:
                self.release()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.drop()
        except Exception:  # noqa: BLE001
            pass
