// The day in the room: sunlight through the closed curtains on the left, a lamp in the evening, and at night the moon.
"use strict";
class Sky {
  constructor(room) { this.room = room; this.hour = null; this.goal = 0; this.speed = 0; this.light = ""; }

  // The sun of today in the middle of the Netherlands, in hours of this PC's clock
  static sun(date = new Date()) {
    const day = (Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) - Date.UTC(date.getFullYear(), 0, 0)) / 864e5, turn = 2 * Math.PI / 365;
    const tilt = rad(-23.44) * Math.cos(turn * (day + 10)), late = 9.87 * Math.sin(2 * turn * (day - 81)) - 7.53 * Math.cos(turn * (day - 81)) - 1.5 * Math.sin(turn * (day - 81)); // minutes
    const half = Math.acos((Math.sin(rad(-0.83)) - Math.sin(rad(52.1)) * Math.sin(tilt)) / (Math.cos(rad(52.1)) * Math.cos(tilt))) * 12 / Math.PI;
    const noon = 12 - date.getTimezoneOffset() / 60 - 5.3 / 15 - late / 60; return { noon, rise: noon - half, set: noon + half };
  }
  static words(hour) {
    const { rise, noon, set } = Sky.sun(), h = (hour % 24 + 24) % 24;
    return h < rise - 1.2 || h >= 23.6 ? "Night" : h < rise + 0.5 ? "Dawn" : h < noon - 1.25 ? "Morning" : h < noon + 1.25 ? "Midday" : h < set - 0.9 ? "Afternoon" : h < set + 0.6 ? "Sunset" : "Evening";
  }
  static color(hour) { const c = Sky.at(hour).css; return `rgb(${c.map(Math.round).join(" ")})`; }

  // Everything that changes with the hour. day: light of the curtains, sun: the part of it that throws shadows, up and down: light from all around
  static at(hour, date) {
    const { rise, noon, set } = Sky.sun(date), h = (hour % 24 + 24) % 24, half = noon - rise;
    const night = { day: [0.16, 0.23, 0.41], sun: [0, 0, 0], up: [0.04, 0.05, 0.08], down: [0.022, 0.025, 0.038], soft: 0.2, expose: 1.5, emit: 0.62, css: [16, 20, 44] };
    const list = [
      [rise - 1.7, night],
      [rise - 0.75, { day: [0.42, 0.66, 1.15], sun: [0, 0, 0], up: [0.085, 0.11, 0.17], down: [0.045, 0.052, 0.072], soft: 0.25, expose: 1.35, emit: 0.68, css: [52, 74, 128] }],
      [rise, { day: [1.8, 1.65, 2.0], sun: [0.25, 0.17, 0.13], up: [0.19, 0.195, 0.235], down: [0.105, 0.1, 0.105], soft: 0.2, expose: 1.12, emit: 0.78, css: [214, 150, 150] }],
      [rise + 0.18 * half, { day: [3.5, 2.75, 1.9], sun: [4.0, 2.6, 1.35], up: [0.25, 0.24, 0.24], down: [0.15, 0.135, 0.12], soft: 0.16, expose: 0.95, emit: 0.9, css: [244, 190, 118] }],
      [rise + 0.5 * half, { day: [4.7, 4.6, 4.3], sun: [3.0, 2.75, 2.3], up: [0.33, 0.34, 0.355], down: [0.2, 0.195, 0.19], soft: 0.24, expose: 0.86, emit: 0.95, css: [168, 206, 236] }],
      [noon, { day: [5.3, 5.5, 5.7], sun: [2.7, 2.7, 2.65], up: [0.38, 0.4, 0.43], down: [0.23, 0.23, 0.23], soft: 0.3, expose: 0.8, emit: 0.95, css: [150, 204, 246] }],
      [set - 0.5 * half, { day: [4.7, 4.4, 3.8], sun: [3.5, 3.0, 2.2], up: [0.33, 0.33, 0.33], down: [0.2, 0.19, 0.175], soft: 0.22, expose: 0.86, emit: 0.95, css: [176, 206, 226] }],
      [set - 0.18 * half, { day: [3.7, 2.5, 1.3], sun: [6.0, 3.5, 1.4], up: [0.24, 0.215, 0.2], down: [0.145, 0.12, 0.1], soft: 0.11, expose: 0.94, emit: 0.88, css: [248, 184, 98] }],
      [set - 0.1, { day: [2.9, 1.45, 1.0], sun: [2.4, 0.95, 0.36], up: [0.2, 0.17, 0.19], down: [0.11, 0.088, 0.09], soft: 0.11, expose: 1.1, emit: 0.8, css: [240, 124, 92] }],
      [set + 0.35, { day: [1.15, 0.78, 1.3], sun: [0, 0, 0], up: [0.12, 0.115, 0.17], down: [0.066, 0.058, 0.078], soft: 0.11, expose: 1.2, emit: 0.75, css: [152, 92, 138] }],
      [set + 0.95, { ...night, day: [0.24, 0.34, 0.72], up: [0.055, 0.067, 0.11], down: [0.03, 0.033, 0.048], css: [66, 62, 110] }],
      [set + 1.6, { ...night, css: [40, 38, 74] }], [24, night], [24 + rise - 1.7, night],
    ];
    let i = 0; const t = h < list[0][0] ? h + 24 : h; while (list[i + 1][0] < t) i++;
    const ease = v => { v = Math.max(0, Math.min(1, v)); return v * v * (3 - 2 * v); }, mix = (a, b, k) => Array.isArray(a) ? a.map((v, j) => v + (b[j] - v) * k) : a + (b - a) * k;
    const [from, a] = list[i], [to, b] = list[i + 1], k = ease((t - from) / (to - from)), s = {}; for (const n in a) s[n] = mix(a[n], b[n], k);

    // One light throws shadows. Each goes out before the next one comes on, so its direction can change unseen
    const lamp = ease((h - set - 0.35) / 0.65) * (1 - ease((h - 23.3) / 0.6)), moon = ease(((h + 12) % 24 - 11.92) / 0.6) * (h < 12 ? 1 - ease((h - rise + 1.7) / 0.9) : 1);
    const across = Math.max(-1, Math.min(1, (h - noon) / half)); s.lamp = [0, 0, 0]; // through: how much the shadows belong to the light of the curtains
    if (lamp > 0) {
      const warm = (a, b) => a.map((v, j) => v * (1 - 0.6 * lamp) + b[j] * lamp); s.lamp = s.sun = [1.55, 1.27, 0.92].map(v => v * lamp);
      Object.assign(s, { light: "lamp", through: 0, sunDir: V.norm([-0.34, 0.6, 0.72]), soft: 0.055, up: warm(s.up, [0.28, 0.258, 0.23]), down: warm(s.down, [0.13, 0.115, 0.1]), expose: mix(s.expose, 1, lamp), emit: mix(s.emit, 0.85, lamp) });
    } else if (h > rise - 0.75 && h < set + 0.36) {
      const high = rad(13 + 33 * Math.cos(across * Math.PI / 2)), side = rad(40 - 14 * across);
      s.light = "sun"; s.through = ease((h - rise + 0.75) / 0.7) * (1 - ease((h - set + 0.1) / 0.45)); s.sunDir = [-Math.cos(high) * Math.cos(side), Math.sin(high), Math.cos(high) * Math.sin(side)];
    } else { s.light = "moon"; s.through = moon; s.sunDir = V.norm([-0.66, 0.55, 0.5]); s.sun = [0.2, 0.29, 0.5].map(v => v * moon); }
    s.back = mix(s.down, s.up, 0.5).map((v, j) => v * [0.32, 0.29, 0.25][j]); return s;
  }

  set(hour) { this.goal = (hour % 24 + 24) % 24; if (this.hour === null) { this.hour = this.goal; this.fill(); } }
  // Glides to the hour of set, the short way around the clock. Returns whether it changed anything
  step(seconds) {
    if (this.hour === null || this.hour === this.goal) return false;
    const quick = 5.6, gone = Math.exp(-quick * seconds), far = (this.hour - this.goal + 36) % 24 - 12, pull = (this.speed + quick * far) * seconds, left = (far + pull) * gone;
    this.speed = (this.speed - quick * pull) * gone;
    if (Math.abs(left) < 0.002 && Math.abs(this.speed) < 0.02) { this.hour = this.goal; this.speed = 0; } else this.hour = (this.goal + left + 24) % 24;
    this.fill(); return true;
  }
  fill() {
    const s = Sky.at(this.hour), old = this.room.sky, floor = [...this.room.objects.values()].find(o => o.product === "room")?.options.floor ?? -75;
    if (this.light === s.light && V.dot(old.sunDir, s.sunDir) > 0.99999) s.sunDir = old.sunDir; else { this.light = s.light; this.room.stage.stale = true; } // a quarter of a degree
    this.room.sky = { ...s, floor, pane: [floor + 58, floor + 222, 22, 205] };
  }
}
