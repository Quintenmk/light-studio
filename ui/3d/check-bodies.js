// node ui/3d/check-bodies.js: is every body in bodies.js as big as its model, flat at y = 0, and does it stand by itself?
"use strict";
const fs = require("fs"), vm = require("vm"), any = () => new Proxy(function () {}, { get: (t, k) => k === "measureText" ? () => ({ width: 10 }) : k === Symbol.toPrimitive ? () => 0 : any(), apply: () => any(), set: () => true });
const read = f => fs.existsSync(__dirname + "/" + f) ? fs.readFileSync(__dirname + "/" + f, "utf8").replace(/^"use strict";/m, "") : "";
const products = fs.readdirSync(__dirname + "/products").map(f => "products/" + f);
vm.runInThisContext(["engine.js", "kit.js", "screens.js", ...products, "bodies.js"].map(read).join("\n") + "\n;Object.assign(globalThis, { Mat, V, Kit, Products, Bodies, KEY, rad });");

// Cables and their plugs are not solid: a part that reaches past this line is one of them
const CABLE = { hue: (lo, hi) => hi[0] > 4, mouse: lo => lo[2] < -6.6, mic: lo => lo[0] < -8.8, stand: lo => lo[2] < -10, camera: lo => lo[0] < -2.95, keyboard: lo => lo[2] < -7.5 };
const span = points => [0, 1, 2].map(k => points.reduce(([a, b], p) => [Math.min(a, p[k]), Math.max(b, p[k])], [Infinity, -Infinity]));
function model(product, options, device) {
  const o = { product, things: [], lit: [], lights: [], names: [], options, device }, stage = { mesh: s => ({ v: 1, shape: s }), picture: (w, h, d) => { d(any(), w, h); return 1; } };
  Products[product](new Kit(stage, o), product === "device" ? { ...options, device } : options); let cables = 0;
  const points = o.things.flatMap(t => {
    const p = t.mesh.shape.p, l = []; for (let i = 0; i < p.length; i += 3) l.push(Mat.at(t.model, p.slice(i, i + 3)).slice(0, 3));
    const s = span(l); if (!CABLE[product]?.(s.map(q => q[0]), s.map(q => q[1]))) return l; cables++; return [];
  });
  return { points, cables };
}
const around = [...Array(24).keys()].map(k => k * Math.PI / 12);
function corners(s) {
  const [x, y, z] = s.at, out = [];
  if (s.type === "round") for (const e of [-s.h / 2, s.h / 2]) for (const a of around) { const u = s.r * Math.cos(a), v = s.r * Math.sin(a); out.push(s.lying === "x" ? [x + e, y + u, z + v] : s.lying === "z" ? [x + u, y + v, z + e] : [x + u, y + e, z + v]); }
  else { const t = rad(s.turn || 0), c = Math.cos(t), n = Math.sin(t); for (const a of [-1, 1]) for (const b of [-1, 1]) for (const e of [-1, 1]) { const u = a * s.size[0] / 2, v = e * s.size[2] / 2; out.push([x + u * c + v * n, y + b * s.size[1] / 2, z - u * n + v * c]); } }
  return out;
}
function outside(s, p) { // how far a point is from a shape
  let [x, y, z] = p.map((v, k) => v - s.at[k]);
  if (s.type === "round") { if (s.lying === "x") [x, y] = [y, x]; if (s.lying === "z") [y, z] = [z, y]; return Math.hypot(Math.max(0, Math.hypot(x, z) - s.r), Math.max(0, Math.abs(y) - s.h / 2)); }
  const t = rad(s.turn || 0), c = Math.cos(t), n = Math.sin(t); return Math.hypot(...[x * c - z * n, y, x * n + z * c].map((v, k) => Math.max(0, Math.abs(v) - s.size[k] / 2)));
}
const hull = points => { // the outline around the feet, seen from above
  const l = points.map(p => [p[0], p[2]]).sort((a, b) => a[0] - b[0] || a[1] - b[1]), half = q => { const o = []; for (const p of q) { while (o.length > 1 && turn(o[o.length - 2], o[o.length - 1], p) <= 1e-9) o.pop(); o.push(p); } o.pop(); return o; };
  return [...half(l), ...half([...l].reverse())];
}, turn = (a, b, p) => (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);

let failed = false;
function check(name, product, options = {}, device = null, own = true) {
  const body = Bodies[product](options, device), wrong = [], expect = (ok, text) => { if (!ok) wrong.push(text); }, end = text => { failed ||= wrong.length > 0; console.log((wrong.length ? "WRONG " : "ok    ") + name.padEnd(22) + text + (wrong.length ? " | " + wrong.join(", ") : "")); };
  if (body.fixed) { expect(!body.shapes.length, "has shapes"); return end("fixed"); }
  const { shapes, mass, friction, bounce } = body, all = shapes.flatMap(corners);
  expect(mass > 0 && friction > 0 && friction <= 1 && bounce >= 0 && bounce < 1 && ["desk", "floor"].includes(body.lives) && typeof body.tip === "boolean", "weight, friction, bounce, lives or tip");
  expect(shapes.length > 0 && shapes.length <= 8 && all.flat().every(Number.isFinite), "shapes");
  const low = body.clip ? 0 : span(all)[1][0], feet = all.filter(p => Math.abs(p[1]) < 1e-9), base = hull(feet); expect(Math.abs(low) < 1e-9 && base.length > 2, "no flat base at y = 0");
  const size = s => s.type === "round" ? Math.PI * s.r ** 2 * s.h : s.size[0] * s.size[1] * s.size[2], total = shapes.reduce((a, s) => a + size(s), 0), heart = [0, 1, 2].map(k => shapes.reduce((a, s) => a + size(s) * s.at[k], 0) / total);
  const room = base.length > 2 ? Math.min(...base.map((a, i) => { const b = base[(i + 1) % base.length]; return turn(a, b, [heart[0], heart[2]]) / Math.hypot(b[0] - a[0], b[1] - a[1]); })) : 0, tilt = Math.atan2(room, heart[1]) * 180 / Math.PI;
  expect(body.clip ? room > 0 : tilt > 7, "falls over"); let text = `${shapes.length} shapes, ${mass} kg, falls over from ${tilt.toFixed(0)} degrees`;
  if (own) {
    const m = model(product, options, device), real = span(m.points), mine = span(all), off = Math.max(...real.flatMap((r, k) => r.map((v, e) => Math.abs(v - mine[k][e])))), gap = m.points.reduce((a, p) => Math.max(a, Math.min(...shapes.map(s => outside(s, p)))), 0);
    expect(off <= 1, "size: model " + real.map(r => r.map(v => v.toFixed(1)).join("..")).join(" ") + ", body " + mine.map(r => r.map(v => v.toFixed(1)).join("..")).join(" ")); expect(gap < (product === "chair" ? 10 : 5), "a part of the model is not covered");
    if (body.ledge) expect(Math.abs(body.ledge.y - real[1][1]) < 0.05 && body.ledge.width <= real[0][1] - real[0][0], "ledge");
    text += `, size within ${off.toFixed(1)} cm, at most ${gap.toFixed(1)} cm of the model outside it` + (m.cables ? `, without ${m.cables} cable parts` : "");
  }
  end(text);
}
check("room", "room"); check("desk", "desk");
for (const bottom of [12, 15.2, 25]) check("monitor, bottom " + bottom, "monitor", { bottom });
for (const p of ["camera", "hue", "keyboard", "mouse", "mic", "pc", "beanbag", "stand"]) check(p, p);
check("stand, straight back", "stand", { wide: 4.2, z: -8.2, cutBack: false });
for (const [seat, recline] of [[46, 14], [48, 11], [42, 25]]) check(`chair, ${seat} high, ${recline}`, "chair", { seat, recline });
const top = Bodies.monitor().shapes[5], low = Bodies.camera().shapes.filter(s => s.at[1] < 0);
if (low.some(s => Math.abs(s.at[2] - top.at[2]) < (s.size[2] + top.size[2]) / 2)) { failed = true; console.log("WRONG the camera does not fit over the edge of a monitor"); }
const SIZES = { keyboard: [18, 7], keypad: [5, 7], mouse: [4, 7], "mouse mat": [17, 14], "headset stand": [6, 6], headset: [9, 8], speaker: [5, 7], microphone: [4, 6], gamepad: [8, 6], light: [3, 3], "led strip": [16, 1], "graphics card": [13, 5], motherboard: [11, 11], memory: [1, 7], cooler: [6, 6], case: [9, 12], drive: [4, 6], other: [4, 4] };
for (const [kind, size] of Object.entries(SIZES)) check("device: " + kind, "device", {}, { id: "x", name: kind, kind, size, lights: kind === "led strip" ? Array.from({ length: 16 }, (_, i) => [i - 7.5, 0]) : [[0, 0]] }, !!Products.device);
process.exit(failed ? 1 : 0);
