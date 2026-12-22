// The room: all products where they stand, the camera, and the light of the devices. It draws; it decides nothing.
"use strict";
const VIEWS = {
  Front: { at: [4, 16, 30], turn: 0, up: 12, far: 150 }, Room: { at: [8, 0, 45], turn: 26, up: 22, far: 205 }, Above: { at: [4, 0, 44], turn: 0, up: 84, far: 190 },
  Close: { at: [18, 2, 60], turn: 10, up: 36, far: 72 }, Behind: { at: [8, 14, 36], turn: 118, up: 14, far: 165 },
};
class Room3D {
  constructor(canvas) {
    this.stage = new Stage(canvas); this.canvas = canvas; this.objects = new Map(); this.goal = { ...VIEWS.Front }; this.cam = { ...this.goal };
    this.sky = { sun: [1.55, 1.27, 0.92], up: [0.3, 0.28, 0.265], down: [0.14, 0.125, 0.115], sunDir: V.norm([-0.34, 0.6, 0.72]) };
  }
  // One product. device: its entry in Light Studio's state, or null for things without lights
  build(id, product, at, q, options = {}, device = null) {
    const object = { id, product: Products[product] ? product : "device", at, q, matrix: Mat.pose(at, q), things: [], lit: [], lights: [], names: [], options, device, hidden: false };
    Products[object.product](new Kit(this.stage, object), object.product === "device" ? { ...options, device } : options);
    if (product === "room") for (const t of object.things) { // what may stand between you and the desk can step aside
      const p = t.mesh.shape.p; let front = -Infinity, right = -Infinity; for (let i = 0; i < p.length; i += 3) { const w = Mat.at(t.model, p.slice(i, i + 3)); front = Math.max(front, w[2]); right = Math.max(right, w[0]); }
      t.set = front < 2 ? "wall" : right < -90 ? "curtain" : "";
    }
    this.stage.add(object); this.objects.set(id, object); return object;
  }
  remove(id) { const o = this.objects.get(id); if (o) { this.stage.remove(o); this.objects.delete(id); } }
  pose(id, at, q) { const o = this.objects.get(id); o.at = at; o.q = q; o.matrix = Mat.pose(at, q); this.stage.stale = true; }
  // colors: device id -> [[red, green, blue], ...] as sent to its LEDs (0 to 255)
  light(colors) {
    const lights = [];
    for (const o of this.objects.values()) {
      if (o.hidden) continue; const own = colors[o.id], gamma = 2.5 / (o.device?.gamma || 1);
      const linear = own && own.map(c => c.map(v => (v / 255) ** gamma * 2.1));
      for (const l of o.lit) {
        if (l.thing) l.leds.forEach((k, i) => this.stage.color(l.thing.slot + i, linear?.[k] ? linear[k].map(v => v * l.power) : [0, 0, 0]));
        else { const sum = [0, 0, 0]; if (linear) for (const k of l.leds) if (linear[k]) for (let j = 0; j < 3; j++) sum[j] += linear[k][j] / l.leds.length; l.light.color = sum.map(v => v * l.power); }
      }
      for (const l of o.lights) if (l.color[0] + l.color[1] + l.color[2] > 0.01) { const m = o.matrix, a = l.aim; lights.push({ at: Mat.at(m, l.local).slice(0, 3), color: l.color, aim: a && [m[0] * a[0] + m[4] * a[1] + m[8] * a[2], m[1] * a[0] + m[5] * a[1] + m[9] * a[2], m[2] * a[0] + m[6] * a[1] + m[10] * a[2], a[3] || 1] }); }
    }
    this.stage.lights = lights;
  }
  eye(quick = 0.16) {
    const c = this.cam, g = this.goal, aspect = this.canvas.clientWidth / Math.max(1, this.canvas.clientHeight);
    for (const k of ["turn", "up", "far"]) c[k] += (g[k] - c[k]) * quick; c.at = c.at.map((v, i) => v + (g.at[i] - v) * quick);
    const a = rad(c.turn), b = rad(c.up), far = c.far * Math.max(1, 1.5 / aspect), e = [c.at[0] + far * Math.sin(a) * Math.cos(b), c.at[1] + far * Math.sin(b), c.at[2] + far * Math.cos(a) * Math.cos(b)];
    this.zoom = 1 / Math.tan(rad(19)); this.lens = Mat.mul(Mat.lens(rad(38), aspect, 5, 1100), Mat.look(e, c.at)); this.from = e; return e;
  }
  // The line from your eye through a spot on the canvas (in CSS pixels): where it starts and its direction
  ray(x, y) {
    const c = this.cam, z = V.norm(V.sub(this.from, c.at)), r = V.norm(V.cross([0, 1, 0], z)), u = V.cross(z, r), w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    const a = (2 * x / w - 1) * w / h / this.zoom, b = (1 - 2 * y / h) / this.zoom; return [this.from, V.norm([0, 1, 2].map(i => r[i] * a + u[i] * b - z[i]))];
  }
  spot(p) { const q = Mat.at(this.lens, p); return q[3] > 1 ? [(q[0] / q[3] + 1) / 2 * this.canvas.clientWidth, (1 - q[1] / q[3]) / 2 * this.canvas.clientHeight] : null; } // where a place is on the canvas
  draw(colors, keep = null) { // keep: the object you hold is never hidden
    const e = this.eye(), hide = (o, on) => { if (!!o.hidden !== on) { o.hidden = on; this.stage.stale = true; } };
    for (const o of this.objects.values()) {
      if (o.product === "room") { o.off.wall = e[2] < 4; o.off.curtain = e[0] < -95; } // you look through the wall and the curtain from behind them
      if (o.product === "chair") { const [x, , z] = o.at, t = Math.max(0, Math.min(1, ((x - e[0]) * (this.cam.at[0] - e[0]) + (z - e[2]) * (this.cam.at[2] - e[2])) / Math.max(1, (this.cam.at[0] - e[0]) ** 2 + (this.cam.at[2] - e[2]) ** 2)));
        const aside = Math.hypot(e[0] + t * (this.cam.at[0] - e[0]) - x, e[2] + t * (this.cam.at[2] - e[2]) - z); hide(o, o.id !== keep && this.goal.up < 60 && aside < 42 && t > 0); } // the chair steps aside when it blocks the desk
    }
    this.light(colors); this.stage.draw(this.lens, e, { ...this.sky, zoom: this.zoom });
  }
}
