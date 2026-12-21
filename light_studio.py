"""Light Studio 5: one light show over any set of devices.

    pythonw light_studio.py                     your own lights
    pythonw light_studio.py --demo "full desk"  simulated devices (see sim.py for the setups)

The preview is on top. Below it are two pages: Effects (mode, colors, start) and Devices (what is
connected, where the effects start and end, Hue, other lighting apps). Everything changes live, even
while the lights run, and is saved on its own in the chosen environment.
"""
import argparse
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, messagebox, simpledialog, ttk

import blocking
import effects as E
import hue
import paths
import sim
from hub import Hub, Store

BG, PANEL, CARD, FG, DIM, ACCENT, OFF = "#121218", "#1b1b24", "#24242f", "#ececf3", "#8d8da0", "#7c5cff", "#2b2b36"
VALUE = "#b9a8ff"  # slider numbers
CANVAS, WARN, BAD = "#0b0b0f", "#ffc266", "#ff6b6b"
VIEW = (-5.4, -3.9, 23.9, 7.3)  # the part of the desk the preview always shows, in keys

MODE_TEXT = {"shot": "Shot", "surge": "Surge", "pulse": "Pulse"}
MODE_ABOUT = {
    "shot": "The first device charges up and fires a shot across the desk into the last one.",
    "surge": "A wave that travels from the first device to the last.",
    "pulse": "A ring grows from the middle; the other devices light up as it reaches them.",
}
COLOR_ABOUT = {"drift": "All devices move slowly through the palette together.",
               "alternate": "Each shot, pass or pulse takes the next color of the palette."}
IN_USE = "Another version of Light Studio is using the lights. Close it first, then try again."


def seconds(v):
    return f"{v:.2f} s"


def count(word):
    return lambda v: f"{v:g} {word}" + ("" if v == 1 else "s")


def plain(step):
    decimals = len(f"{step}".split(".")[1]) if step < 1 else 0
    return lambda v: f"{v:.{decimals}f}"


# name: (label, how the value is shown, slider runs high-to-low)
SLIDERS = {
    "brightness": ("Brightness", lambda v: f"{v * 100:.0f}%", False),
    "hue_brightness": ("Hue lights", lambda v: f"{v * 100:.0f}%", False),
    "color_drift": ("Drift speed", plain(0.005), False),
    "tail_shift": ("Tail color shift", plain(0.01), False),
    "charge": ("Charge-up", lambda v: f"{v:.1f} s", False),
    "shot_speed": ("Bullet speed", lambda v: f"{v} keys/s", False),
    "after": ("Pause after the hit", lambda v: f"{v:.1f} s", False),
    "curve": ("Acceleration", plain(0.05), False),
    "tail_keys": ("Tail length", count("key"), False),
    "shot_rows": ("Width", count("row"), False),
    "surge_speed": ("Speed", lambda v: f"{v} keys/s", False),
    "surge_curve": ("Acceleration", plain(0.05), False),
    "surge_gap": ("Time between passes", seconds, False),
    "pulse_step": ("Ring speed", lambda v: f"{1 / v:.1f} keys/s", True),
    "pulse_interval": ("Time between pulses", lambda v: f"{v:.1f} s", False),
    "pulse_thickness": ("Ring thickness", count("key"), False),
}


def hex_of(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, v)) for v in rgb)


class Slider(tk.Frame):
    """Label and value on one line, then a track with a colored fill and a round handle.
    Click or drag anywhere on the track, or use the mouse wheel over it."""

    PAD, R = 10, 8

    def __init__(self, parent, name, value, on_change):
        super().__init__(parent, bg=PANEL)
        _, low, high, step, _ = E.SPECS[name]
        self.name, self.low, self.high, self.step = name, low, high, step
        self.integer = isinstance(E.SPECS[name][0], int)
        text, self.fmt, self.reverse = SLIDERS[name]
        self.on_change = on_change
        top = tk.Frame(self, bg=PANEL)
        top.pack(fill="x")
        tk.Label(top, text=text, bg=PANEL, fg=FG, font=("Segoe UI", 10)).pack(side="left")
        self.number = tk.Label(top, bg=PANEL, fg=VALUE, font=("Segoe UI Semibold", 10))
        self.number.pack(side="right")
        self.track = tk.Canvas(self, height=22, bg=PANEL, highlightthickness=0, cursor="hand2")
        self.track.pack(fill="x")
        self.value = value
        self.track.bind("<Configure>", lambda _e: self.draw())
        self.track.bind("<Button-1>", self.pointer)
        self.track.bind("<B1-Motion>", self.pointer)
        for widget in (self.track, self):
            widget.bind("<MouseWheel>", self.wheel)
        self.draw()

    def fraction(self):
        f = (self.value - self.low) / (self.high - self.low)
        return 1 - f if self.reverse else f

    def draw(self):
        c, pad = self.track, self.PAD
        width = max(c.winfo_width(), 2 * pad + 1)
        x = pad + self.fraction() * (width - 2 * pad)
        c.delete("all")
        c.create_line(pad, 11, width - pad, 11, width=6, capstyle="round", fill=OFF)
        c.create_line(pad, 11, x, 11, width=6, capstyle="round", fill=ACCENT)
        c.create_oval(x - self.R, 11 - self.R, x + self.R, 11 + self.R, fill="white", outline=ACCENT, width=2)
        self.number.configure(text=self.fmt(self.value))

    def set(self, value, notify=False):
        steps = round((min(self.high, max(self.low, value)) - self.low) / self.step)
        value = round(self.low + steps * self.step, 6)
        value = int(value) if self.integer else value
        changed = value != self.value
        self.value = value
        self.draw()
        if notify and changed:
            self.on_change(self.name, value)

    def pointer(self, event):
        width = self.track.winfo_width()
        f = min(1.0, max(0.0, (event.x - self.PAD) / max(1, width - 2 * self.PAD)))
        f = 1 - f if self.reverse else f
        self.set(self.low + f * (self.high - self.low), notify=True)

    def wheel(self, event):
        direction = 1 if event.delta > 0 else -1
        self.set(self.value + direction * self.step * (-1 if self.reverse else 1), notify=True)


class Studio(tk.Tk):
    def __init__(self, hub, demo=None):
        super().__init__()
        self.hub, self.demo = hub, demo
        self.title("Light Studio 5" + (f" - demo: {demo}" if demo else ""))
        self.configure(bg=BG)
        self.geometry("1120x880+20+10")
        self.minsize(1000, 780)
        self.dragging = None
        self.items, self.boxes = [], {}
        self.k, self.ox, self.oy = 1.0, 0.0, 0.0  # preview scale and offset
        self._save_job = self._draw_job = None
        self.drawn = self.listed = None
        self.example = E.Scene([E.Place(u, *spot) for u, spot in self._example()])
        self.scene = self.hub.scene
        self.starting, self.problem, self.others, self.linking = False, "", [], None
        self.page = tk.StringVar(value="devices" if hub.store.first_time else "effects")
        self._style()
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.hub.open()
        self.look_for_apps()
        self._tick_job = self.after(30, self.tick)

    @staticmethod
    def _example():
        spots = {"Headphone stand": (-2.7, 3.75), "Keyboard": (9.125, 3.125), "Mouse": (20.9, 3.75)}
        return [(u, u.spot or spots[u.name]) for u in sim.SETUPS["full desk"]()]

    @property
    def s(self):
        return self.hub.settings

    # ---- look ----
    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=PANEL, foreground=FG, fieldbackground=CARD, bordercolor=OFF,
                        lightcolor=PANEL, darkcolor=PANEL, font=("Segoe UI", 10), focuscolor=PANEL)
        style.configure("TFrame", background=PANEL)
        style.configure("Back.TFrame", background=BG)
        style.configure("TLabel", background=PANEL, foreground=FG)
        style.configure("Dim.TLabel", background=PANEL, foreground=DIM, font=("Segoe UI", 9))
        style.configure("Tip.TLabel", background=BG, foreground=DIM, font=("Segoe UI", 9))
        style.configure("Head.TLabel", background=PANEL, foreground=FG, font=("Segoe UI Semibold", 12))
        # segmented buttons: mode, devices, color style
        style.configure("Seg.Toolbutton", background=CARD, foreground=DIM, padding=(10, 7), anchor="center",
                        font=("Segoe UI Semibold", 10), focuscolor=CARD)
        style.map("Seg.Toolbutton", background=[("selected", ACCENT), ("active", OFF)],
                  foreground=[("selected", "white"), ("active", FG)])
        style.configure("TButton", background=CARD, foreground=FG, padding=(10, 6), focuscolor=CARD)
        style.map("TButton", background=[("active", OFF)])
        style.configure("Small.TButton", background=PANEL, foreground=DIM, padding=(8, 4), font=("Segoe UI", 9),
                        focuscolor=PANEL)
        style.map("Small.TButton", background=[("active", CARD)], foreground=[("active", FG)])
        style.configure("Go.TButton", background=ACCENT, foreground="white", font=("Segoe UI Semibold", 13),
                        padding=(10, 12), focuscolor=ACCENT)
        style.map("Go.TButton", background=[("active", "#6a4be0")])
        style.configure("Stop.TButton", background="#3a2f5c", foreground="white", font=("Segoe UI Semibold", 13),
                        padding=(10, 12), focuscolor="#3a2f5c")
        style.map("Stop.TButton", background=[("active", "#4a3c75")])
        style.configure("TCombobox", arrowcolor=FG, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", FG)],
                  selectbackground=[("readonly", CARD)], selectforeground=[("readonly", FG)])
        self.option_add("*TCombobox*Listbox.background", CARD)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))

    def segmented(self, parent, var, options, command):
        """A row of buttons where exactly one is lit: clearer than radio buttons."""
        row = ttk.Frame(parent)
        for i, (value, text) in enumerate(options):
            ttk.Radiobutton(row, text=text, value=value, variable=var, style="Seg.Toolbutton", takefocus=False,
                            command=command).grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 3, 0))
            row.columnconfigure(i, weight=1, uniform="seg")
        return row

    # ---- layout ----
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._build_top()
        self.canvas = tk.Canvas(self, bg=CANVAS, highlightthickness=0, width=1080, height=330)
        self.canvas.grid(row=1, column=0, sticky="nsew", padx=16, pady=(10, 0))
        self.canvas.bind("<Configure>", lambda _e: self.redraw_soon())
        self.notice = ttk.Label(self, text="", style="Tip.TLabel")
        self.notice.grid(row=2, column=0, sticky="w", padx=18, pady=(4, 6))

        pages = ttk.Frame(self, style="Back.TFrame")
        pages.grid(row=3, column=0, sticky="nsew", padx=16, pady=(0, 16))
        pages.columnconfigure(0, weight=1)
        pages.rowconfigure(0, weight=1, minsize=400)
        self.effects_page = ttk.Frame(pages, style="Back.TFrame")
        self.devices_page = ttk.Frame(pages, style="Back.TFrame")
        for page in (self.effects_page, self.devices_page):
            page.grid(row=0, column=0, sticky="nsew")
        body = self.effects_page
        body.columnconfigure(0, minsize=300)
        body.columnconfigure(1, weight=3, uniform="panels")
        body.columnconfigure(2, weight=2, uniform="panels")
        body.rowconfigure(0, weight=1)
        controls = ttk.Frame(body, padding=16)
        controls.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.mode_panel = ttk.Frame(body, padding=16)
        self.mode_panel.grid(row=0, column=1, sticky="nsew", padx=(0, 10))
        self.mode_panel.bind("<Configure>", lambda e: self.mode_about.configure(wraplength=max(200, e.width - 36)))
        self.color_panel = ttk.Frame(body, padding=16)
        self.color_panel.grid(row=0, column=2, sticky="nsew")
        self._build_controls(controls)
        self._build_devices()
        self.show_settings()
        self.show_page()

    def _build_top(self):
        top = ttk.Frame(self, style="Back.TFrame")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 0))
        self.segmented(top, self.page, [("effects", "Effects"), ("devices", "Devices")],
                       self.show_page).pack(side="left")
        ttk.Label(top, text="Environment", style="Tip.TLabel").pack(side="left", padx=(24, 6))
        self.env_var = tk.StringVar(value=self.hub.store.current)
        self.env_box = ttk.Combobox(top, textvariable=self.env_var, state="readonly", width=22)
        self.env_box.pack(side="left")
        self.env_box.bind("<<ComboboxSelected>>", lambda _e: self.switch(self.env_var.get()))
        for text, command in (("New", self.new_env), ("Rename", self.rename_env), ("Delete", self.delete_env)):
            ttk.Button(top, text=text, style="Small.TButton", takefocus=False, command=command).pack(side="left", padx=(6, 0))
        if not self.demo and version_4():
            ttk.Button(top, text="Back to version 4", style="Small.TButton", takefocus=False,
                       command=self.back_to_4).pack(side="right")
        self.list_envs()

    def show_page(self):
        (self.effects_page if self.page.get() == "effects" else self.devices_page).tkraise()

    def _build_controls(self, panel):
        ttk.Label(panel, text="Mode", style="Head.TLabel").pack(anchor="w")
        self.mode_var = tk.StringVar()
        self.segmented(panel, self.mode_var, [(m, MODE_TEXT[m]) for m in E.MODE_NAMES],
                       self.mode_changed).pack(fill="x", pady=(6, 12))
        self.go = ttk.Button(panel, text="Start lights", style="Go.TButton", takefocus=False, command=self.toggle)
        self.go.pack(fill="x")
        self.status = ttk.Label(panel, text="", style="Dim.TLabel", wraplength=268)
        self.status.pack(anchor="w", pady=(8, 14))
        bottom = ttk.Frame(panel)
        bottom.pack(side="bottom", fill="x")
        ttk.Label(bottom, text="Changes are saved automatically.", style="Dim.TLabel").pack(anchor="w", pady=(0, 4))
        ttk.Button(bottom, text="Reset effects and colors...", style="Small.TButton", takefocus=False,
                   command=self.reset).pack(side="left")

    def show_settings(self):
        """Fill the page from the chosen environment."""
        self.mode_var.set(self.s.mode)
        self._build_mode_panel()
        self._build_colors()

    def _build_colors(self):
        panel = self.color_panel
        for child in panel.winfo_children():
            child.destroy()
        panel.columnconfigure(0, weight=1)
        ttk.Label(panel, text="Colors", style="Head.TLabel").grid(row=0, column=0, sticky="w")
        self.palette_var = tk.StringVar(value=self.s.palette)
        box = ttk.Combobox(panel, textvariable=self.palette_var, values=E.CHOICES["palette"][1], state="readonly")
        box.grid(row=1, column=0, sticky="ew", pady=(6, 6))
        box.bind("<<ComboboxSelected>>", lambda _e: self.set_choice("palette", self.palette_var.get()))
        self.color_mode_var = tk.StringVar(value=self.s.color_mode)
        self.segmented(panel, self.color_mode_var, [("drift", "Smooth drift"), ("alternate", "Alternate")],
                       lambda: self.set_choice("color_mode", self.color_mode_var.get())
                       ).grid(row=2, column=0, sticky="ew")
        self.color_about = ttk.Label(panel, style="Dim.TLabel", wraplength=240)
        self.color_about.grid(row=3, column=0, sticky="w", pady=(4, 6))

        self.custom_row = ttk.Frame(panel)
        self.custom_row.grid(row=4, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(self.custom_row, text="Your colors (click one to change it)", style="Dim.TLabel").pack(anchor="w")
        line = ttk.Frame(self.custom_row)
        line.pack(fill="x", pady=(2, 0))
        self.swatches = ttk.Frame(line)
        self.swatches.pack(side="left")
        ttk.Button(line, text="\u2212", width=3, takefocus=False, command=self.remove_color).pack(side="right")
        ttk.Button(line, text="+", width=3, takefocus=False, command=self.add_color).pack(side="right", padx=4)

        self.drift_rows = ttk.Frame(panel)
        self.drift_rows.grid(row=5, column=0, sticky="ew")
        for name in ("color_drift", "tail_shift"):
            self.add_slider(self.drift_rows, name)
        ttk.Label(panel, text="Brightness", style="Head.TLabel").grid(row=6, column=0, sticky="w", pady=(10, 0))
        light = ttk.Frame(panel)
        light.grid(row=7, column=0, sticky="ew", pady=(4, 0))
        for name in ("brightness", "hue_brightness"):
            self.add_slider(light, name)
        self.refresh_colors()

    def _build_mode_panel(self):
        """Only the settings of the mode that is chosen."""
        panel, mode = self.mode_panel, self.s.mode
        for child in panel.winfo_children():
            child.destroy()
        ttk.Label(panel, text=f"{MODE_TEXT[mode]} settings", style="Head.TLabel").pack(anchor="w")
        self.mode_about = ttk.Label(panel, text=MODE_ABOUT[mode], style="Dim.TLabel",
                                    wraplength=max(200, panel.winfo_width() - 36))
        self.mode_about.pack(anchor="w", pady=(2, 8))
        for name, spec in E.SPECS.items():
            if spec[4] == MODE_TEXT[mode]:
                self.add_slider(panel, name)

    def add_slider(self, parent, name):
        Slider(parent, name, getattr(self.s, name), self.set_value).pack(fill="x", pady=(0, 6))

    # ---- devices page ----
    def _build_devices(self):
        page = self.devices_page
        page.columnconfigure(0, weight=3, uniform="dev")
        page.columnconfigure(1, weight=2, uniform="dev")
        page.rowconfigure(0, weight=1)
        left = ttk.Frame(page, padding=16)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        head = ttk.Frame(left)
        head.pack(fill="x")
        ttk.Label(head, text="Your devices", style="Head.TLabel").pack(side="left")
        ttk.Button(head, text="Guess places again", style="Small.TButton", takefocus=False,
                   command=self.rearrange).pack(side="right")
        ttk.Button(head, text="Search again", style="Small.TButton", takefocus=False,
                   command=self.search_again).pack(side="right")
        ttk.Label(left, text="Tick what takes part. Identify makes a device blink, so you know which one it is.",
                  style="Dim.TLabel").pack(anchor="w", pady=(2, 6))
        self.rows = self._scrolling(left)
        side = ttk.Frame(page, padding=16)
        side.grid(row=0, column=1, sticky="nsew")
        self.side = self._scrolling(side)

    @staticmethod
    def _scrolling(parent):
        """A list that gets a scroll bar when it is longer than its panel."""
        holder = tk.Frame(parent, bg=PANEL)
        holder.pack(fill="both", expand=True)
        view = tk.Canvas(holder, bg=PANEL, highlightthickness=0, height=200, width=200)
        bar = ttk.Scrollbar(holder, orient="vertical", command=view.yview)
        view.pack(side="left", fill="both", expand=True)
        view.configure(yscrollcommand=bar.set)
        rows = ttk.Frame(view)
        window = view.create_window(0, 0, window=rows, anchor="nw")

        def fit(_event=None):
            view.configure(scrollregion=view.bbox("all"))
            if rows.winfo_reqheight() > view.winfo_height() > 1:
                bar.pack(side="right", fill="y")
            else:
                bar.pack_forget()
                view.yview_moveto(0)

        def scroll(event):
            if rows.winfo_reqheight() > view.winfo_height():
                view.yview_scroll(-1 if event.delta > 0 else 1, "units")
        rows.bind("<Configure>", fit)
        view.bind("<Configure>", lambda e: (view.itemconfigure(window, width=e.width), fit()))
        holder.bind("<Enter>", lambda _e: holder.bind_all("<MouseWheel>", scroll))
        holder.bind("<Leave>", lambda _e: holder.unbind_all("<MouseWheel>"))
        return rows

    def hue_source(self):
        return next((x for x in self.hub.sources if isinstance(x, hue.Hue)), None)

    def list_devices(self):
        """Rebuild the page when something about the devices changed."""
        env, units = self.hub.store.environment, self.hub.units()
        missing, h = self.hub.missing(), self.hue_source()
        state = (self.hub.version, self.hub.store.current, tuple(missing), tuple(self.others), self.linking,
                 self.searching(), tuple(x.message for x in self.hub.sources), h and (bool(h.conf), tuple(h.areas)))
        if state == self.listed:
            return
        self.listed = state
        for child in [*self.rows.winfo_children(), *self.side.winfo_children()]:
            child.destroy()
        names = self.names(units)
        for unit in sorted(units, key=lambda u: (not u.usable, u.name, u.id)):
            self._device_row(unit, names[unit.id], env["devices"].get(unit.id, {}))
        for uid, name in missing if not self.searching() else []:
            row = ttk.Frame(self.rows)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=name, foreground=DIM).pack(side="left", padx=(26, 8))
            ttk.Label(row, text="not found", style="Dim.TLabel", foreground=WARN).pack(side="left")
            ttk.Button(row, text="Remove", style="Small.TButton", takefocus=False,
                       command=lambda u=uid: self.change(self.hub.forget, u)).pack(side="right")
        if not units:
            ttk.Label(self.rows, text="Searching..." if self.searching() else
                      "No lights found. Check that they are plugged in, connect a Hue bridge on the right, "
                      "or close other lighting apps. Then search again.", style="Dim.TLabel",
                      wraplength=520).pack(anchor="w", pady=6)
        self._route(names)
        self._hue_panel(h)
        self._apps_panel()

    @staticmethod
    def names(units):
        """Two of the same get a number."""
        counts, seen, out = {}, {}, {}
        for u in units:
            counts[u.name] = counts.get(u.name, 0) + 1
        for u in units:
            seen[u.name] = seen.get(u.name, 0) + 1
            out[u.id] = f"{u.name} ({seen[u.name]})" if counts[u.name] > 1 else u.name
        return out

    def _tick(self, parent, on, command, text=""):
        var = tk.BooleanVar(value=on)
        tick = tk.Checkbutton(parent, text=text, variable=var, bg=PANEL, activebackground=PANEL, selectcolor=CARD,
                              fg=FG, activeforeground=FG, highlightthickness=0, bd=0, takefocus=False,
                              font=("Segoe UI", 10), command=lambda: command(var.get()))
        tick.var = var
        return tick

    def _device_row(self, unit, name, saved):
        row = ttk.Frame(self.rows)
        row.pack(fill="x", pady=2)
        tick = self._tick(row, bool(saved.get("on")) and unit.usable,
                          lambda on: self.change(self.hub.change, unit.id, on=on, new=False))
        tick.pack(side="left")
        if unit.usable:
            ttk.Button(row, text="Identify", style="Small.TButton", takefocus=False,
                       command=lambda: self.identify(unit.id)).pack(side="right")
        else:
            tick.configure(state="disabled")
        if unit.resizable:
            ttk.Button(row, text="Number of LEDs...", style="Small.TButton", takefocus=False,
                       command=lambda: self.strip_length(unit)).pack(side="right")
        short = name if len(name) < 44 else "..." + name[-38:]
        ttk.Label(row, text=short, foreground=FG if unit.usable else DIM).pack(side="left", padx=(2, 8))
        count, fresh = len(unit.lights), saved.get("new") and unit.usable
        if unit.usable:
            ttk.Label(row, text="new" if fresh else f"{count} light" + ("" if count == 1 else "s"),
                      style="Dim.TLabel", foreground=ACCENT if fresh else DIM).pack(side="left")
        if unit.note:
            ttk.Label(self.rows, text=unit.note, style="Dim.TLabel").pack(anchor="w", padx=(26, 0))

    def _route(self, names):
        side, env, places = self.side, self.hub.store.environment, self.hub.scene.places
        ttk.Label(side, text="Route", style="Head.TLabel").pack(anchor="w")
        grid = ttk.Frame(side)
        grid.pack(fill="x", pady=(4, 12))
        grid.columnconfigure(1, weight=1)
        for i, (key, text, auto) in enumerate((("start", "Shot and Surge start at", "Automatic (leftmost)"),
                                               ("end", "and end at", "Automatic (rightmost)"),
                                               ("center", "Pulse starts at", "Automatic (keyboard or middle)"))):
            ttk.Label(grid, text=text, style="Dim.TLabel").grid(row=i, column=0, sticky="w", pady=2)
            ids = [None, *places]
            box = ttk.Combobox(grid, state="readonly", values=[auto, *(names[p] for p in places)])
            box.current(ids.index(env[key]) if env[key] in ids else 0)
            box.grid(row=i, column=1, sticky="ew", padx=(8, 0), pady=2)
            box.bind("<<ComboboxSelected>>",
                     lambda _e, k=key, b=box, ids=ids: self.change(self.hub.route, **{k: ids[b.current()]}))

    def _hue_panel(self, h):
        if not h:
            return
        side = self.side
        ttk.Label(side, text="Philips Hue", style="Head.TLabel").pack(anchor="w")
        trouble = self.linking or h.message
        text = trouble or ("Not connected." if not h.conf else "Connected." if h.ready else "Connecting...")
        ttk.Label(side, text=text, style="Dim.TLabel", wraplength=340,
                  foreground=WARN if trouble else DIM).pack(anchor="w", pady=(2, 4))
        line = ttk.Frame(side)
        line.pack(fill="x", pady=(0, 12))
        if len(h.areas) > 1:
            box = ttk.Combobox(line, state="readonly", values=[n for _, n in h.areas], width=20)
            ids = [i for i, _ in h.areas]
            box.current(ids.index(h.area["id"]) if h.area and h.area["id"] in ids else 0)
            box.pack(side="left", padx=(0, 6))
            box.bind("<<ComboboxSelected>>", lambda _e: h.connect_to({**h.conf, "area": ids[box.current()]}))
        elif h.areas:
            ttk.Label(line, text=f"Area: {h.areas[0][1]}", style="Dim.TLabel").pack(side="left", padx=(0, 6))
        if not self.linking:
            ttk.Button(line, text="Connect another bridge" if h.conf else "Connect a bridge",
                       style="Small.TButton", takefocus=False, command=self.link_hue).pack(side="left")

    def _apps_panel(self):
        side, chosen = self.side, self.hub.store.close_apps
        shown = [a for a in blocking.APPS if a in self.others or a in chosen]
        if not shown:
            return
        ttk.Label(side, text="Other lighting apps", style="Head.TLabel").pack(anchor="w")
        ttk.Label(side, text="These may fight over the same lights. Ticked ones are closed when you press Start.",
                  style="Dim.TLabel", wraplength=340).pack(anchor="w", pady=(2, 4))
        for app in shown:
            self._tick(side, app in chosen, lambda on, a=app: self.tick_app(a, on),
                       app + (" (running)" if app in self.others else "")).pack(anchor="w")
            if blocking.APPS[app][1]:
                ttk.Label(side, text=blocking.APPS[app][1].capitalize() + ".", style="Dim.TLabel", wraplength=320,
                          foreground=WARN if app in chosen else DIM).pack(anchor="w", padx=(22, 0))

    # ---- preview ----
    def to_px(self, x, y):
        return self.ox + self.k * x, self.oy + self.k * y

    def redraw_soon(self):
        if self._draw_job:
            self.after_cancel(self._draw_job)
        self._draw_job = self.after(40, self._draw)

    def searching(self):
        return any(source.searching() for source in self.hub.sources)

    def shown(self):
        """The real devices; an example desk when there are none, so there is always something to see."""
        return self.hub.scene if self.hub.scene.leds or self.searching() else self.example

    def _draw(self):
        """Draw every device where it stands, scaled so that everything fits."""
        self._draw_job = None
        c = self.canvas
        self.drawn = self.hub.version
        self.scene = scene = self.shown()
        left, top, right, bottom = VIEW
        for p in scene.places.values():
            left, right = min(left, p.x - p.half_w - 1.5), max(right, p.x + p.half_w + 1.5)
            top, bottom = min(top, p.y - p.half_d - 1.5), max(bottom, p.y + p.half_d + 2)
        cw, ch = max(c.winfo_width(), 100), max(c.winfo_height(), 60)
        self.k = k = min(cw / (right - left), ch / (bottom - top))
        self.ox, self.oy = (cw - (right + left) * k) / 2, (ch - (bottom + top) * k) / 2
        c.delete("all")
        font = ("Segoe UI", max(8, round(k * 0.26)))
        self.items, self.boxes = [], {}
        names = self.names([p.unit for p in scene.places.values()])
        for number, (uid, p) in enumerate(scene.places.items()):
            tag, unit = f"device{number}", p.unit
            self.boxes[tag] = uid
            edge = 0.6 if not unit.sparse else 0.15
            hw, hd = max(p.half_w + edge, 0.75), max(p.half_d + edge, 1.25 if unit.sparse else 0.75)
            x0, y0 = self.to_px(p.x - hw, p.y - hd)
            x1, y1 = self.to_px(p.x + hw, p.y + hd)
            c.create_rectangle(x0, y0, x1, y1, fill=CANVAS, outline="#3a3a48", dash=(4, 3), tags=tag)
            gap = 2 * max(p.half_w, p.half_d) / max(1, len(p.leds) - 1)
            r = max(0.1, gap * 0.48) if p.long and not unit.grid else 0.27
            for light, led in zip(unit.lights, p.leds):
                a, b = (light.w / 2, 0.37) if unit.grid else (0.4, 0.95) if unit.sparse else (r, r)
                box = (*self.to_px(led.x - a, led.y - b), *self.to_px(led.x + a, led.y + b))
                draw = c.create_rectangle if unit.grid or unit.sparse else c.create_oval
                self.items.append(draw(*box, fill=OFF, outline="#33333f" if unit.grid else "", tags=tag))
            name = names[uid] if len(names[uid]) < 26 else names[uid][:23] + "..."
            if self.s.mode != "pulse" and scene.start is not scene.end:
                name += " (start)" if p is scene.start else " (end)" if p is scene.end else ""
            c.create_text((x0 + x1) / 2, y1 + 4, anchor="n", text=name, fill=DIM, font=font, tags=tag)
            if scene is not self.example:
                c.tag_bind(tag, "<ButtonPress-1>", lambda e, t=tag: self.drag_start(e, t))
                c.tag_bind(tag, "<B1-Motion>", self.drag_move)
                c.tag_bind(tag, "<ButtonRelease-1>", self.drag_end)
                c.tag_bind(tag, "<Button-3>", lambda _e, t=tag: self.turn(t))
                c.tag_bind(tag, "<Enter>", lambda _e: c.configure(cursor="fleur"))
                c.tag_bind(tag, "<Leave>", lambda _e: c.configure(cursor="") if not self.dragging else None)

    def drag_start(self, event, tag):
        p = self.hub.scene.places.get(self.boxes[tag])
        if p:
            self.dragging, self.grab = self.boxes[tag], (tag, event.x, event.y, p.x, p.y)
            self.canvas.tag_raise(tag)

    def drag_move(self, event):
        place = self.dragging and self.hub.scene.places.get(self.dragging)
        if not place:
            return
        tag, px, py, x, y = self.grab
        x = min(60.0, max(-40.0, x + (event.x - px) / self.k))
        y = min(30.0, max(-20.0, y + (event.y - py) / self.k))
        self.canvas.move(tag, (x - place.x) * self.k, (y - place.y) * self.k)
        self.hub.change(place.id, x=round(x, 3), y=round(y, 3))

    def drag_end(self, _event):
        if self.dragging:
            self.dragging = None
            self.canvas.configure(cursor="")
            self._draw()
            self.save_soon()

    def turn(self, tag):
        uid = self.boxes[tag]
        self.change(self.hub.change, uid, turn=(self.hub.store.environment["devices"][uid].get("turn", 0) + 1) % 4)

    def tick(self):
        now, searching = time.monotonic(), self.searching()
        if not searching:
            self.hub.settle()
        shown = self.shown()
        if self.dragging and len(shown.leds) == len(self.items):
            self.scene = shown  # the drawing moves along by itself
        elif self.drawn != self.hub.version or shown is not self.scene:
            self.dragging = None  # a device came or went
            self._draw()
        colors = E.render(self.scene, self.s, self.hub.clock.at(now), self.scene.leds)
        for item, led, color in zip(self.items, self.scene.leds, colors):
            unit = led.place.unit
            rgb = tuple(round(255 * v * self.s.hue_brightness) for v in color) if unit.id.startswith("hue|") else \
                E.to_led(color, self.s, unit.gamma)
            self.canvas.itemconfigure(item, fill=hex_of(rgb) if max(rgb) > 6 else OFF)
        if not self.dragging:
            self.list_devices()
        self._say(searching)
        self._tick_job = self.after(30, self.tick)

    def _say(self, searching):
        lit, scene = self.hub.lit, self.hub.scene
        self.go.configure(text="Stop lights" if lit else "Closing other apps..." if self.starting else "Start lights",
                          style="Stop.TButton" if lit else "Go.TButton")
        count = len(scene.places)
        if self.problem:
            text, color = self.problem, BAD
        elif lit:
            speeds = [f"{x.name} {x.fps:.0f}/s" for x in self.hub.sources if x.controlling and x.fps]
            text = f"Running on {count} device" + ("" if count == 1 else "s") + "." + \
                (f" Updates: {', '.join(speeds)}." if speeds else "")
            color = DIM
        else:
            text, color = "Preview only: the lights are off.", DIM
        self.status.configure(text=text, foreground=color)
        news = [f"{name} not found" for _, name in self.hub.missing()] if not searching else []
        news += [source.message for source in self.hub.sources if source.message]
        fresh = [d.get("name", "") for d in self.hub.store.environment["devices"].values() if d.get("new")]
        if fresh and not searching:
            news.append(f"New: {', '.join(fresh)} (see Devices)")
        if searching:
            news.insert(0, "Looking for your lights...")
        elif not scene.leds:
            news.insert(0, "Example desk, because no " + ("lights are ticked" if self.hub.units() else "lights were found"))
        self.notice.configure(text="   |   ".join(news)[:180] or "Tip: drag a device to where it is on your desk; "
                              "right-click turns it.", foreground=WARN if news and not searching else DIM)

    # ---- actions ----
    def save_soon(self):
        """Save a moment after the last change, so dragging a slider doesn't write the file 50 times."""
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(600, self._save_now)

    def _save_now(self):
        self._save_job = None
        self.hub.save()

    def change(self, action, *args, **values):
        action(*args, **values)
        self.save_soon()

    def set_value(self, name, value):
        setattr(self.s, name, value)
        self.save_soon()

    def set_choice(self, name, value):
        setattr(self.s, name, value)
        self.refresh_colors()
        self.save_soon()

    def refresh_colors(self):
        """Show own colors only for the 'custom' palette, and drift sliders only for smooth drift."""
        self.color_about.configure(text=COLOR_ABOUT[self.s.color_mode])
        if self.s.palette == "custom":
            self.custom_row.grid()
            self._draw_swatches()
        else:
            self.custom_row.grid_remove()
        (self.drift_rows.grid if self.s.color_mode == "drift" else self.drift_rows.grid_remove)()

    def mode_changed(self):
        self.s.mode = self.mode_var.get()
        self.hub.clock.restart()
        self._build_mode_panel()
        self._draw()
        self.save_soon()

    def in_background(self, work, done):
        """Run something slow without freezing the window; `done` gets its answer, or the error."""
        box = []

        def run():
            try:
                box.append(work())
            except Exception as error:  # noqa: BLE001 - handed over instead of lost
                box.append(error)

        def check():
            if box:
                done(box[0])
            else:
                self.after(100, check)
        threading.Thread(target=run, daemon=True).start()
        check()

    def look_for_apps(self, again=True):
        def done(found):
            if isinstance(found, list):
                self.others = found
            if again:
                self.after(15000, self.look_for_apps)
        self.in_background(list if self.demo else blocking.running, done)

    def tick_app(self, app, on):
        apps = self.hub.store.close_apps
        if on and app not in apps:
            apps.append(app)
        elif not on and app in apps:
            apps.remove(app)
        self.listed = None
        self.save_soon()

    def toggle(self):
        self.problem = ""
        if self.hub.lit:
            self.hub.stop()
            return
        if self.starting:
            return
        if not self.hub.claim():
            self.problem = IN_USE
            return
        self.starting = True
        chosen = [] if self.demo else list(self.hub.store.close_apps)

        def done(left):
            self.starting = False
            self.hub.start()
            if isinstance(left, list) and left:
                self.problem = f"{' and '.join(left)} would not close, so some lights may flicker."
        self.in_background(lambda: blocking.close([a for a in blocking.running() if a in chosen]) if chosen else [], done)

    def identify(self, uid):
        if not self.hub.blink(uid):
            messagebox.showinfo("Identify", IN_USE, parent=self)

    def strip_length(self, unit):
        source = next((x for x in self.hub.sources if any(u.id == unit.id for u in x.units)), None)
        count = simpledialog.askinteger("Number of LEDs", "How many LEDs does this strip have?\n\nIt blinks afterwards: "
                                        "if the end stays dark, enter a higher number.", parent=self,
                                        initialvalue=len(unit.lights) or None, minvalue=1, maxvalue=unit.resizable)
        if count and source:
            self.change(self.hub.change, unit.id, count=count, on=True, new=False)
            getattr(source, "refresh_sizes", source.look_now)()
            self.after(1000, lambda: self.hub.blink(unit.id, 6))

    def search_again(self):
        for source in self.hub.sources:
            getattr(source, "search_again", source.look_now)()
        self.look_for_apps(again=False)

    def rearrange(self):
        if messagebox.askyesno("Guess places again", "Put every device back at a guessed place?", parent=self):
            self.change(self.hub.rearrange)

    def link_hue(self):
        h, stop = self.hue_source(), threading.Event()
        self.linking = "Looking for a bridge on your network..."

        def found(bridges):
            if isinstance(bridges, list) and bridges:
                press(bridges)
                return
            self.linking = None
            address = simpledialog.askstring("Hue bridge", "No bridge found by itself. Enter its address\n"
                                             "(Hue app: Settings > Bridges > i), or press Cancel.", parent=self)
            if address:
                self.linking = "Trying that address..."
                self.in_background(lambda: [b for b in [hue.about(address.strip())] if b], press)

        def press(bridges):
            if not isinstance(bridges, list) or not bridges:
                self.linking = None
                messagebox.showinfo("Hue bridge", "There is no Hue bridge at that address.", parent=self)
                return
            bridge = bridges[0]
            if len(bridges) > 1:
                bridge = next((b for b in bridges if messagebox.askyesno(
                    "Hue bridge", f"Connect {b['name']} ({b['address']})?", parent=self)), None)
            if not bridge:
                self.linking = None
                return
            self.linking = f"Press the round button on {bridge['name']} now (you have 45 seconds)."
            self.in_background(lambda: hue.press_button(bridge, stop), linked)

        def linked(conf):
            self.linking = None
            if isinstance(conf, dict):
                h.connect_to(conf)
            else:
                messagebox.showinfo("Hue bridge", "The button was not pressed in time. Try again when you are ready.",
                                    parent=self)
        self.in_background(hue.discover, found)

    # ---- environments ----
    def list_envs(self):
        self.env_box.configure(values=list(self.hub.store.environments))
        self.env_var.set(self.hub.store.current)

    def _changed_env(self):
        self.list_envs()
        self.show_settings()
        for source in self.hub.sources:
            getattr(source, "refresh_sizes", source.wake)()

    def switch(self, name):
        self.hub.switch(name)
        self.hub.save()
        self._changed_env()

    def ask_name(self, title, text, value=""):
        name = (simpledialog.askstring(title, text, initialvalue=value, parent=self) or "").strip()[:40]
        if name and name in self.hub.store.environments:
            if name != value:
                messagebox.showinfo(title, "There already is an environment with that name.", parent=self)
            return None
        return name or None

    def new_env(self):
        name = self.ask_name("New environment", "Name (it starts as a copy of this one):")
        if name:
            self.hub.add(name)
            self.hub.save()
            self._changed_env()

    def rename_env(self):
        name = self.ask_name("Rename", "New name:", self.hub.store.current)
        if name:
            self.hub.rename(name)
            self.list_envs()

    def delete_env(self):
        if len(self.hub.store.environments) < 2:
            messagebox.showinfo("Delete", "This is your only environment.", parent=self)
        elif messagebox.askyesno("Delete", f"Delete the environment \"{self.hub.store.current}\"?", parent=self):
            self.hub.remove()
            self._changed_env()

    # ---- own colors ----
    def _draw_swatches(self):
        for child in self.swatches.winfo_children():
            child.destroy()
        for i, color in enumerate(self.s.custom_colors):
            swatch = tk.Label(self.swatches, bg=color, width=3, height=1, relief="flat", cursor="hand2")
            swatch.pack(side="left", padx=(0, 4))
            swatch.bind("<Button-1>", lambda _e, i=i: self.edit_color(i))

    def edit_color(self, i):
        chosen = colorchooser.askcolor(self.s.custom_colors[i], title="Choose a color", parent=self)[1]
        if chosen:
            self.s.custom_colors[i] = chosen
            self._draw_swatches()
            self.save_soon()

    def add_color(self):
        chosen = colorchooser.askcolor("#ffffff", title="Add a color", parent=self)[1]
        if chosen:
            self.s.custom_colors.append(chosen)
            self._draw_swatches()
            self.save_soon()

    def remove_color(self):
        if len(self.s.custom_colors) > 1:
            self.s.custom_colors.pop()
            self._draw_swatches()
            self.save_soon()

    def reset(self):
        if messagebox.askyesno("Reset", "Put the effects, colors and brightness of this environment back to their "
                               "defaults? Your devices stay where they are.", parent=self):
            self.s.reset()
            self.show_settings()
            self.save_soon()

    def quit_app(self):
        self.status.configure(text="Giving the lights back...")
        self.update_idletasks()
        if self._save_job:
            self.after_cancel(self._save_job)
        self.after_cancel(self._tick_job)
        self.hub.save()
        self.hub.close()
        self.destroy()

    def back_to_4(self):
        """Close this version and open the one before it; both keep their own settings."""
        old = version_4()
        self.quit_app()
        subprocess.Popen([sys.executable, str(old)], cwd=old.parent)


def version_4():
    """Version 4's window, if this copy lives inside its folder (versions/v5)."""
    file = paths.HERE.parents[1] / "light_studio.py"
    return file if file.exists() and (file.parent / "light_show.py").exists() else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", choices=list(sim.SETUPS), help="simulated devices instead of real ones")
    options = parser.parse_args()
    if options.demo:
        file = Path(tempfile.mkdtemp(prefix="light-studio-demo-")) / "studio.json"
        hub = Hub(Store(file, old=lambda: None), [lambda h: sim.Sim(h, options.demo, delay=0.3)], exclusive=False)
        Studio(hub, options.demo).mainloop()
        return
    from apex import Apex
    from orgb import OpenRGB
    Studio(Hub(Store(), [OpenRGB, Apex, hue.Hue])).mainloop()


if __name__ == "__main__":
    main()
