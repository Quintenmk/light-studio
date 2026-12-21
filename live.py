"""What an effect can follow besides the clock: the sound this PC plays (sound.py) and its screen (screen.py).

Each reader runs in its own thread, and only while an effect asks for it. What it reads stays in memory
for a moment and is never saved or sent anywhere.
"""
import threading
import time

import paths


class Reader:
    IDLE = 2.0  # seconds after the last question before it stops reading
    TROUBLE = "It can't be read right now."

    def __init__(self):
        self.message, self.asked = "", -self.IDLE
        self.thread, self.lock = None, threading.Lock()

    def follow(self):
        """Read until nobody wants it any more. Raise OSError if that fails; it is tried again."""

    def ask(self):
        """An effect needs this now: start reading, or keep going."""
        self.asked = time.perf_counter()
        if not (self.thread and self.thread.is_alive()):
            with self.lock:
                if not (self.thread and self.thread.is_alive()):
                    self.thread = threading.Thread(target=self._run, name=type(self).__name__, daemon=True)
                    self.thread.start()

    def wanted(self):
        return time.perf_counter() - self.asked < self.IDLE

    def _run(self):
        while self.wanted():
            try:
                self.follow()
            except Exception as error:  # noqa: BLE001 - unplugged, locked, in use: say so and try again
                paths.note(error)
                self.message = self.TROUBLE
                time.sleep(1)
        self.message = ""

    def close(self):
        self.asked = -self.IDLE
        if self.thread and self.thread.is_alive():
            self.thread.join(1.5)


class Live:
    """Both readers, in the time of the show."""

    def __init__(self, clock, sound=None, screen=None):
        if sound is None:
            from sound import Sound
            sound = Sound()
        if screen is None:
            from screen import Screen
            screen = Screen()
        self.clock, self.sound, self.screen = clock, sound, screen

    def heard(self, t, sense):
        """The last beats, newest first, as (seconds ago, strength, number, when it was), and how loud the
        bass and everything together are now (0 to 1)."""
        self.sound.ask()
        ears, began = self.sound.ears, self.clock.began
        ears.sense = sense
        return [(t - (at - began), power, number, at - began) for at, power, number in ears.beats], ears.bass, ears.loud

    def picture(self, calm):
        """(columns, rows, and running totals of red, green, blue and weight), or None before the first picture."""
        self.screen.ask()
        self.screen.calm = calm
        return self.screen.picture

    def message(self, mode):
        """What the person should know about the sound or the screen, if anything."""
        if mode == "music":
            return self.sound.message or ("" if self.sound.ears.hears() else "It is quiet now. Play some music.")
        return self.screen.message if mode == "screen" else ""

    def close(self):
        self.sound.close()
        self.screen.close()
