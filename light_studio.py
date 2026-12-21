"""Light Studio: run and tune the light show from a window, with a live preview of every device.

    pythonw light_studio.py      (the "Light Studio" shortcut on the desktop starts this)

Everything changes live, even while the lights run, and is saved on its own (settings.json).
Drag the stand, mouse and Hue bars in the preview to where they are on the desk; the effects follow.

Layout: the preview on top (it grows with the window), then three panels:
    controls (mode, start, devices) | settings of the chosen mode | colors and brightness
"""
import math
import subprocess
import time
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

import light_show as L

BG, PANEL, CARD, FG, DIM, ACCENT, OFF = "#121218", "#1b1b24", "#24242f", "#ececf3", "#8d8da0", "#7c5cff", "#2b2b36"
VALUE = "#b9a8ff"  # slider numbers
CANVAS = "#0b0b0f"
W, H = 1080, 330  # preview drawing size; it is scaled to fit the window
KW = L.KEY_W * (W - 60)  # one key in the preview, in pixels
TOP, DEPTH = 100, 6.25 * KW * 0.85  # keyboard's back edge, and one keyboard depth, in pixels

MODE_TEXT = {"shot": "Shot", "surge": "Surge", "stream": "Stream", "pulse": "Pulse"}
MODE_ABOUT = {
    "shot": "The stand charges up and fires a shot over the keyboard and Hue bars into the mouse.",
    "surge": "A wave that speeds up through the middle and slows down again near the mouse.",
    "stream": "A steady flow of pulses moving at the same speed, with a faint beam between them.",
    "pulse": "A ring grows from the middle of the keyboard; then the stand, mouse and Hue bars light up.",
}
COLOR_ABOUT = {"drift": "All devices move slowly through the palette together.",
               "alternate": "Each shot, pass or pulse takes the next color of the palette."}
TAB_OF_MODE = {"shot": "Shot", "surge": "Surge", "stream": "Stream", "pulse": "Pulse"}


def seconds(v):
    return f"{v:.2f} s"


def count(word):
    return lambda v: f"{v:g} {word}" + ("" if v == 1 else "s")


def wrap_to_width(label, parent, margin=4):
    """Let a label's text wrap at whatever width its panel has."""
    parent.bind("<Configure>", lambda e: label.configure(wraplength=max(100, e.width - margin)), add="+")


def plain(step):
    decimals = len(f"{step}".split(".")[1]) if step < 1 else 0
    return lambda v: f"{v:.{decimals}f}"


# name: (label, short hint, how the value is shown, slider runs high-to-low)
SLIDERS = {
    "brightness": ("Brightness", "stand, keyboard and mouse", lambda v: f"{v * 100:.0f}%", False),
    "hue_brightness": ("Hue bars", "", lambda v: f"{v * 100:.0f}%", False),
    "color_drift": ("Drift speed", "how fast the colors change", plain(0.005), False),
    "tail_shift": ("Tail color shift", "tail vs. head color", plain(0.01), False),
    "charge": ("Charge-up", "stand builds up", seconds, False),
    "flight": ("Flight time", "stand to mouse", seconds, False),
    "after": ("Pause after the hit", "", lambda v: f"{v:.1f} s", False),
    "curve": ("Acceleration", "1 = steady, higher = speeds up", plain(0.05), False),
    "shot_tail": ("Tail length", "", plain(0.01), False),
    "shot_rows": ("Width", "key rows lit", count("row"), False),
    "surge_time": ("Time per pass", "", lambda v: f"{v:.1f} s", False),
    "surge_gap": ("Time between passes", "", seconds, False),
    "stream_speed": ("Speed", "", plain(0.05), False),
    "stream_gap": ("Distance between pulses", "avoid 0.30 and 0.60", plain(0.01), False),
    "stream_beam": ("Beam glow", "line between the pulses", plain(0.01), False),
    "pulse_step": ("Ring speed", "", lambda v: f"{1 / v:.1f} keys/s", True),
    "pulse_interval": ("Time between pulses", "", lambda v: f"{v:.1f} s", False),
    "pulse_thickness": ("Ring thickness", "", count("key"), False),
}


def close_competitors():
    """Close iCUE and Hue Sync, which would fight over the same lights; no window pops up."""
    for exe in ("iCUE.exe", "HueSync.exe"):
        subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)


def hex_of(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, v)) for v in rgb)


class Slider(tk.Frame):
    """Label and value on one line, then a track with a colored fill and a round handle.
    Click or drag anywhere on the track, or use the mouse wheel over it."""

    PAD, R = 10, 8

    def __init__(self, parent, name, on_change):
        super().__init__(parent, bg=PANEL)
        _, low, high, step, _, _ = L.SPECS[name]
        self.name, self.low, self.high, self.step = name, low, high, step
        self.integer = isinstance(L.SPECS[name][0], int)
        text, hint, self.fmt, self.reverse = SLIDERS[name]
        self.on_change = on_change
        top = tk.Frame(self, bg=PANEL)
        top.pack(fill="x")
        tk.Label(top, text=text, bg=PANEL, fg=FG, font=("Segoe UI", 10)).pack(side="left")
        if hint:
            tk.Label(top, text=hint, bg=PANEL, fg=DIM, font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
        self.number = tk.Label(top, bg=PANEL, fg=VALUE, font=("Segoe UI Semibold", 10))
        self.number.pack(side="right")
        self.track = tk.Canvas(self, height=22, bg=PANEL, highlightthickness=0, cursor="hand2")
        self.track.pack(fill="x")
        self.value = getattr(L.S, name)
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
    def __init__(self):
        super().__init__()
        self.title("Light Studio")
        self.configure(bg=BG)
        self.geometry("1120x830+20+10")
        self.minsize(1000, 720)
        self.engine = L.Engine()
        self.stand, self.keys, self.mouse = L.layout()
        self.hue = L.hue_leds()
        self.leds = self.stand + self.keys + self.mouse + self.hue
        self.vars, self.sliders, self.dragging = {}, {}, None
        self.items, self.centers = [], {}
        self.k, self.ox, self.oy = 1.0, 0.0, 0.0  # preview scale and offset
        self._save_job = self._draw_job = None
        self._style()
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.after(30, self.tick)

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
        style.configure("Sub.TLabel", background=PANEL, foreground=DIM, font=("Segoe UI Semibold", 9))
        # segmented buttons: mode, devices, color style, ring style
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
        self.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self, bg=CANVAS, highlightthickness=0, width=W, height=H)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=16, pady=(14, 0))
        self.canvas.bind("<Configure>", lambda _e: self.redraw_soon())
        ttk.Label(self, text="Tip: drag the stand, mouse and Hue bars to where they are on your desk.",
                  style="Tip.TLabel").grid(row=1, column=0, sticky="w", padx=18, pady=(4, 8))

        body = ttk.Frame(self, style="Back.TFrame")
        body.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 16))
        body.columnconfigure(0, minsize=300)
        body.columnconfigure(1, weight=3, uniform="panels")
        body.columnconfigure(2, weight=2, uniform="panels")
        body.rowconfigure(0, weight=1)
        controls = ttk.Frame(body, padding=16)
        controls.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.mode_panel = ttk.Frame(body, padding=16)
        self.mode_panel.grid(row=0, column=1, sticky="nsew", padx=(0, 10))
        self.mode_panel.bind("<Configure>", lambda e: self.mode_about.configure(wraplength=max(200, e.width - 36)))
        colors = ttk.Frame(body, padding=16)
        colors.grid(row=0, column=2, sticky="nsew")

        self._build_controls(controls)
        self._build_colors(colors)
        self._build_mode_panel()

    def _build_controls(self, panel):
        ttk.Label(panel, text="Mode", style="Head.TLabel").pack(anchor="w")
        self.mode_var = tk.StringVar(value=L.S.mode)
        self.segmented(panel, self.mode_var, [(m, MODE_TEXT[m]) for m in L.MODE_NAMES],
                       self.mode_changed).pack(fill="x", pady=(6, 12))
        self.go = ttk.Button(panel, text="Start lights", style="Go.TButton", takefocus=False, command=self.toggle)
        self.go.pack(fill="x")
        self.status = ttk.Label(panel, text="", style="Dim.TLabel", wraplength=268)
        self.status.pack(anchor="w", pady=(6, 14))

        ttk.Label(panel, text="Devices", style="Head.TLabel").pack(anchor="w")
        row = ttk.Frame(panel)
        row.pack(fill="x", pady=(6, 2))
        self.device_buttons = {}
        for i, (name, text) in enumerate((("keyboard", "Keyboard"), ("hue", "Hue bars"))):
            var = tk.BooleanVar(value=getattr(L.S, name))
            button = ttk.Checkbutton(row, variable=var, style="Seg.Toolbutton", takefocus=False,
                                     command=lambda n=name: self.device_changed(n))
            button.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 3, 0))
            row.columnconfigure(i, weight=1, uniform="dev")
            self.vars[name], self.device_buttons[name] = var, (button, text)
            self.label_device(name)
        ttk.Label(panel, text="Stand and mouse are always on. Changes apply at the next Start.",
                  style="Dim.TLabel", wraplength=268).pack(anchor="w", pady=(0, 14))

        bottom = ttk.Frame(panel)
        bottom.pack(side="bottom", fill="x")
        ttk.Label(bottom, text="Changes are saved automatically.", style="Dim.TLabel").pack(anchor="w", pady=(0, 4))
        ttk.Button(bottom, text="Reset positions", style="Small.TButton", takefocus=False,
                   command=self.reset_positions).pack(side="left")
        ttk.Button(bottom, text="Reset everything...", style="Small.TButton", takefocus=False,
                   command=self.reset).pack(side="left", padx=(6, 0))

    def _build_colors(self, panel):
        panel.columnconfigure(0, weight=1)
        ttk.Label(panel, text="Colors", style="Head.TLabel").grid(row=0, column=0, sticky="w")
        self.palette_var = tk.StringVar(value=L.S.palette)
        box = ttk.Combobox(panel, textvariable=self.palette_var, values=L.CHOICES["palette"][1], state="readonly")
        box.grid(row=1, column=0, sticky="ew", pady=(6, 6))
        box.bind("<<ComboboxSelected>>", lambda _e: self.set_choice("palette", self.palette_var.get()))
        self.color_mode_var = tk.StringVar(value=L.S.color_mode)
        self.segmented(panel, self.color_mode_var, [("drift", "Smooth drift"), ("alternate", "Alternate")],
                       lambda: self.set_choice("color_mode", self.color_mode_var.get())
                       ).grid(row=2, column=0, sticky="ew")
        self.color_about = ttk.Label(panel, style="Dim.TLabel", wraplength=240)
        self.color_about.grid(row=3, column=0, sticky="w", pady=(4, 6))
        wrap_to_width(self.color_about, panel, margin=36)

        self.custom_row = ttk.Frame(panel)
        self.custom_row.grid(row=4, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(self.custom_row, text="Your colors (click one to change it)", style="Dim.TLabel").pack(anchor="w")
        line = ttk.Frame(self.custom_row)
        line.pack(fill="x", pady=(2, 0))
        self.swatches = ttk.Frame(line)
        self.swatches.pack(side="left")
        ttk.Button(line, text="−", width=3, takefocus=False, command=self.remove_color).pack(side="right")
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
        panel = self.mode_panel
        for child in panel.winfo_children():
            child.destroy()
        for name in [n for n in self.sliders if L.SPECS[n][5] in TAB_OF_MODE.values()]:
            del self.sliders[name]
        mode = L.S.mode
        ttk.Label(panel, text=f"{MODE_TEXT[mode]} settings", style="Head.TLabel").pack(anchor="w")
        about = ttk.Label(panel, text=MODE_ABOUT[mode], style="Dim.TLabel",
                          wraplength=max(200, panel.winfo_width() - 36))
        about.pack(anchor="w", pady=(2, 8))
        self.mode_about = about
        for name, spec in L.SPECS.items():
            if spec[5] == TAB_OF_MODE[mode]:
                self.add_slider(panel, name)
        if mode == "pulse":
            ttk.Label(panel, text="Style", style="Sub.TLabel").pack(anchor="w", pady=(8, 2))
            self.vars["pulse_style"] = var = tk.StringVar(value=L.S.pulse_style)
            self.segmented(panel, var, [("ring", "Ring (ripple)"), ("filled", "Filled (blast)")],
                           lambda: self.set_choice("pulse_style", var.get())).pack(fill="x")

    def add_slider(self, parent, name):
        slider = Slider(parent, name, self.set_value)
        slider.pack(fill="x", pady=(0, 6))
        self.sliders[name] = slider

    # ---- preview ----
    def to_px(self, x, y):
        return self.ox + self.k * (30 + x * (W - 60)), self.oy + self.k * (TOP + y * DEPTH)

    def from_px(self, px, py):
        bx, by = (px - self.ox) / self.k, (py - self.oy) / self.k
        return (bx - 30) / (W - 60), (by - TOP) / DEPTH

    def redraw_soon(self):
        if self._draw_job:
            self.after_cancel(self._draw_job)
        self._draw_job = self.after(40, self._draw_devices)

    def _draw_devices(self):
        """Draw everything at the drawing size, then scale it to fit the preview and center it."""
        self._draw_job = None
        c = self.canvas
        cw, ch = max(c.winfo_width(), 100), max(c.winfo_height(), 60)
        self.k = min(cw / W, ch / H)
        self.ox, self.oy = (cw - W * self.k) / 2, (ch - H * self.k) / 2
        k, ox, oy = self.k, self.ox, self.oy
        c.delete("all")
        font = ("Segoe UI", max(8, round(9 * k)))

        def base(x, y):
            return 30 + x * (W - 60), TOP + y * DEPTH
        keys = []
        for led in self.keys:
            if led.kind != "key":
                keys.append(None)
                continue
            x, y = base(led.x, led.y)
            half = KW * (2.9 if led.code == 0x2C else 0.43)
            keys.append(c.create_rectangle(x - half, y - KW * 0.37, x + half, y + KW * 0.37,
                                           fill=OFF, outline="#33333f"))
        spots, self.centers = L.S.positions, {}
        dash = dict(outline="#3a3a48", dash=(4, 3))

        cx, cy = base(*spots["stand"])  # stand: ring of 8 lights + logo
        c.create_oval(cx - 48, cy - 48, cx + 48, cy + 48, fill=CANVAS, tags="stand", **dash)
        stand = []
        for led in self.stand[:8]:
            x, y = cx + 34 * math.cos(led.angle), cy + 34 * math.sin(led.angle)
            stand.append(c.create_oval(x - 9, y - 9, x + 9, y + 9, fill=OFF, outline="", tags="stand"))
        stand.append(c.create_rectangle(cx - 8, cy - 14, cx + 8, cy + 14, fill=OFF, outline="", tags="stand"))
        c.create_text(cx, cy + 58, text="stand", fill=DIM, font=font, tags="stand")

        mx, my = base(*spots["mouse"])  # mouse: logo, wheel, strip of 9 along its left side
        c.create_rectangle(mx - 52, my - 62, mx + 40, my + 62, fill=CANVAS, tags="mouse", **dash)
        c.create_oval(mx - 30, my - 55, mx + 30, my + 55, outline="#33333f", width=2, tags="mouse")
        mouse = [c.create_oval(mx - 9, my + 18, mx + 9, my + 36, fill=OFF, outline="", tags="mouse"),
                 c.create_rectangle(mx - 4, my - 45, mx + 4, my - 22, fill=OFF, outline="", tags="mouse")]
        for i in range(9):
            y = my - 44 + i * 11
            mouse.append(c.create_oval(mx - 45, y - 5, mx - 35, y + 5, fill=OFF, outline="", tags="mouse"))
        c.create_text(mx - 6, my + 72, text="mouse", fill=DIM, font=font, tags="mouse")

        hue = []
        for led in self.hue:
            tag = "hue_" + led.code
            hx, hy = base(*spots[tag])
            c.create_rectangle(hx - 19, hy - 38, hx + 19, hy + 38, fill=CANVAS, tags=tag, **dash)
            hue.append(c.create_rectangle(hx - 13, hy - 32, hx + 13, hy + 32, fill=OFF, outline="", tags=tag))
            c.create_text(hx + 26, hy, anchor="w", text=f"Hue {led.code}", fill=DIM, font=font, tags=tag)

        c.scale("all", 0, 0, k, k)
        c.move("all", ox, oy)
        for device in spots:
            self.centers[device] = self.to_px(*spots[device])
        self.items = stand + keys + mouse + hue
        for tag in self.centers:
            c.tag_bind(tag, "<ButtonPress-1>", lambda e, t=tag: self.drag_start(e, t))
            c.tag_bind(tag, "<B1-Motion>", self.drag_move)
            c.tag_bind(tag, "<ButtonRelease-1>", self.drag_end)
            c.tag_bind(tag, "<Enter>", lambda _e: c.configure(cursor="fleur"))
            c.tag_bind(tag, "<Leave>", lambda _e: c.configure(cursor="") if not self.dragging else None)

    def drag_start(self, event, device):
        cx, cy = self.centers[device]
        self.dragging, self.grab = device, (event.x - cx, event.y - cy)
        self.canvas.tag_raise(device)

    def drag_move(self, event):
        device = self.dragging
        if not device:
            return
        x, y = self.from_px(event.x - self.grab[0], event.y - self.grab[1])
        L.S.positions[device] = spot = L.clamp_position(device, x, y)
        px, py = self.to_px(*spot)
        cx, cy = self.centers[device]
        self.canvas.move(device, px - cx, py - cy)
        self.centers[device] = (px, py)

    def drag_end(self, _event):
        if self.dragging:
            self.dragging = None
            self.canvas.configure(cursor="")
            self.save_soon()

    def tick(self):
        now = time.monotonic()
        L.place(self.leds)
        for led in self.hue:
            led.spread = L.HUE_LIVE_SPREAD[L.S.mode]
        colors = self.engine.show.render(self.engine.clock.at(now), self.leds)
        ns, nk, nm = len(self.stand), len(self.keys), len(self.mouse)
        for i, (item, color) in enumerate(zip(self.items, colors)):
            if item is None:
                continue
            if i < ns or ns + nk <= i < ns + nk + nm:
                rgb = L.to_led(color)
            elif i < ns + nk:
                rgb = L.to_led(color, L.S.keyboard_gamma)
            else:
                rgb = tuple(round(255 * v * L.S.hue_brightness) for v in color)
            self.canvas.itemconfigure(item, fill=hex_of(rgb) if max(rgb) > 6 else OFF)
        running = self.engine.running()
        self.go.configure(text="Stop lights" if running else "Start lights",
                          style="Stop.TButton" if running else "Go.TButton")
        text = self.engine.status if running or self.engine.status.startswith("Error") else \
            "Preview only: the lights are off."
        if running and self.engine.fps:
            text += f"  ({self.engine.fps:.0f} updates/s)"
        self.status.configure(text=text, foreground="#ff6b6b" if text.startswith("Error") else DIM)
        self.after(30, self.tick)

    # ---- actions ----
    def save_soon(self):
        """Save a moment after the last change, so dragging a slider doesn't write the file 50 times."""
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(600, self._save_now)

    def _save_now(self):
        self._save_job = None
        L.S.save()

    def set_value(self, name, value):
        setattr(L.S, name, value)
        self.save_soon()

    def set_choice(self, name, value):
        setattr(L.S, name, value)
        if name in ("palette", "color_mode"):
            self.refresh_colors()
        self.save_soon()

    def device_changed(self, name):
        setattr(L.S, name, self.vars[name].get())
        self.label_device(name)
        self.save_soon()

    def label_device(self, name):
        button, text = self.device_buttons[name]
        button.configure(text=f"{text}: {'on' if self.vars[name].get() else 'off'}")

    def refresh_colors(self):
        """Show own colors only for the 'custom' palette, and drift sliders only for smooth drift."""
        self.color_about.configure(text=COLOR_ABOUT[L.S.color_mode])
        if L.S.palette == "custom":
            self.custom_row.grid()
            self._draw_swatches()
        else:
            self.custom_row.grid_remove()
        if L.S.color_mode == "drift":
            self.drift_rows.grid()
        else:
            self.drift_rows.grid_remove()

    def mode_changed(self):
        L.S.mode = self.mode_var.get()
        self.engine.clock.restart()
        self._build_mode_panel()
        self.save_soon()

    def toggle(self):
        if self.engine.running():
            self.status.configure(text="Stopping...")
            self.update_idletasks()
            self.engine.stop()
        else:
            self.engine.status = "Starting..."
            close_competitors()
            self.engine.start()

    def _draw_swatches(self):
        for child in self.swatches.winfo_children():
            child.destroy()
        for i, color in enumerate(L.S.custom_colors):
            swatch = tk.Label(self.swatches, bg=color, width=3, height=1, relief="flat", cursor="hand2")
            swatch.pack(side="left", padx=(0, 4))
            swatch.bind("<Button-1>", lambda _e, i=i: self.edit_color(i))

    def edit_color(self, i):
        chosen = colorchooser.askcolor(L.S.custom_colors[i], title="Choose a color", parent=self)[1]
        if chosen:
            L.S.custom_colors[i] = chosen
            self._draw_swatches()
            self.save_soon()

    def add_color(self):
        chosen = colorchooser.askcolor("#ffffff", title="Add a color", parent=self)[1]
        if chosen:
            L.S.custom_colors.append(chosen)
            self._draw_swatches()
            self.save_soon()

    def remove_color(self):
        if len(L.S.custom_colors) > 1:
            L.S.custom_colors.pop()
            self._draw_swatches()
            self.save_soon()

    def reset_positions(self):
        L.S.reset_positions()
        self._draw_devices()
        self.save_soon()

    def reset(self):
        if not messagebox.askyesno("Reset everything",
                                   "Put every setting and device position back to its default?", parent=self):
            return
        L.S.reset()
        self.mode_var.set(L.S.mode)
        self.palette_var.set(L.S.palette)
        self.color_mode_var.set(L.S.color_mode)
        for name in ("keyboard", "hue"):
            self.vars[name].set(getattr(L.S, name))
            self.label_device(name)
        for name, slider in self.sliders.items():
            slider.set(getattr(L.S, name))
        self.refresh_colors()
        self._draw_devices()
        self.mode_changed()

    def quit_app(self):
        if self.engine.running():
            self.status.configure(text="Giving the lights back...")
            self.update_idletasks()
            self.engine.stop()
        if self._save_job:
            self.after_cancel(self._save_job)
        L.S.save()
        self.destroy()


if __name__ == "__main__":
    Studio().mainloop()
