// What every product is made with. Each file in products/ adds one function to Products, which builds it at its own
// origin: the middle of its footprint, y = 0 where it rests, its front towards +z, in centimeters.
"use strict";
const { mul, move, rx, ry, rz, size, chain } = Mat, rad = d => d * Math.PI / 180, Products = {}, KEY = 1.905; // KEY: one keyboard key
const hex = h => [1, 3, 5].map(i => (parseInt(h.slice(i, i + 2), 16) / 255) ** 2.2);
class Kit {
  // object: {product, matrix, things, lit, lights, names, device}; device: what Light Studio says about it, if it has lights
  constructor(stage, object) {
    this.stage = stage; this.object = object; this.leds = object.device ? object.device.lights.map(([x, y]) => [x * KEY, y * KEY]) : [];
  }
  add(shape, m = Mat.id(), look = {}) { const t = { mesh: shape.v ? shape : this.mesh(shape), model: m, base: [0.02, 0.02, 0.024], rough: 0.6, metal: 0, glow: [0, 0, 0], ...look }; this.object.things.push(t); return t; }
  // A part that shows the color of the device's own LEDs. A long one, like a strip, shows several of them
  glow(shape, m, power = 1.2, look = {}) {
    const t = this.add(shape, m, { base: [0.01, 0.01, 0.01], noShadow: true, ...look }), p = t.mesh.shape.p, near = q => this.near(q[0], q[2]), L = this.leds;
    if (!L.length) return t;
    const middle = [m[12], m[13], m[14]], corners = []; for (let i = 0; i < p.length; i += 3) corners.push(Mat.at(m, p.slice(i, i + 3)));
    const wide = Math.max(...[0, 2].map(k => { let lo = Infinity, hi = -Infinity; for (const q of corners) { lo = Math.min(lo, q[k]); hi = Math.max(hi, q[k]); } return hi - lo; }));
    if (L.length === 1 || this.object.device.grid || wide < 3 || t.cut) this.object.lit.push({ thing: t, power, leds: [this.object.product === "stand" && t.cut ? L.reduce((b, q, i) => Math.hypot(...q) < Math.hypot(...L[b]) ? i : b, 0) : near(middle)] });
    else { t.leds = { count: L.length, map: corners.map(near) }; this.object.lit.push({ thing: t, power, leds: L.map((_, i) => i) }); }
    return t;
  }
  near(x, z) { let best = 0, least = Infinity; this.leds.forEach(([a, b], i) => { const d = (a - x) ** 2 + (b - z) ** 2; if (d < least) { least = d; best = i; } }); return best; }
  // Invisible light: from its LEDs (lamp), or always the same (shine). aim: [x, y, z, how narrow]
  lamp(at, power, aim) { const near = this.leds.map(([x, z], i) => [(x - at[0]) ** 2 + (z - at[2]) ** 2, i]).sort((a, b) => a[0] - b[0]).slice(0, this.object.device?.grid ? 24 : 4).map(q => q[1]); const l = { local: at, aim, color: [0, 0, 0] }; this.object.lights.push(l); this.object.lit.push({ light: l, power, leds: near }); return l; }
  shine(at, color, aim) { const l = { local: at, aim, color }; this.object.lights.push(l); return l; }
  text(w, h, draw) { return this.stage.picture(w, h, c => { c.clearRect(0, 0, w, h); draw(c, w, h); }); }
  mesh(shape) { return this.stage.mesh(shape); }
  label(text, x, y, z) { this.object.names.push({ text, local: [x, y, z] }); }
}
