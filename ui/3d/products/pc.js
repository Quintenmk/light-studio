"use strict";
// Corsair 110R, 21 wide, 48 high and 41.8 deep. The flat front stands in a frame with an air gap on both sides, the left is dark glass
// with the ASUS TUF card glowing behind it, and the owner's own city magnets sit on the front and the right. Places are measured from the photos.
Products.pc = (kit, options = {}) => {
  const STEEL = { base: hex("#2b2b2e"), rough: 0.58 }, FRAME = { base: hex("#303033"), rough: 0.5 }, DEEP = { base: hex("#121214"), rough: 0.9 }, HOLE = { base: hex("#09090b"), rough: 0.8 };
  const METAL = { base: hex("#6b6e74"), rough: 0.4, metal: 0.7 }, RUBBER = { base: hex("#1c1c1e"), rough: 0.95 }, back = (x, y, z) => chain(move(x, y, z), ry(Math.PI));
  const box = (w, h, d, x, y, z, look = STEEL, round = 0.08) => kit.add(Shape.box(w, h, d, round, 1), move(x, y, z), look), both = f => { f(-1); f(1); };
  const holes = (g, w, h, step, r, inside = () => true) => { for (let y = step / 2, k = 0; y < h; y += step * 0.87, k++) for (let x = step / 2 + (k % 2) * step / 2; x < w; x += step) if (inside(x, y)) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); } };

  // The steel box: a dark inside with plates on it. The thin gaps between the plates are its seams
  box(20.6, 44.9, 36.9, 0, 25.15, -2.05, DEEP);
  box(21, 0.5, 39.2, 0, 47.65, -1.3); both(s => box(0.3, 0.7, 39.2, s * 10.35, 47.3, -1.3));
  box(0.3, 44.1, 39.1, 10.35, 24.85, -1.3); box(21, 0.4, 41.4, 0, 2.55, -0.1); box(20.9, 45, 0.3, 0, 25.1, -20.65);
  for (const z of [-19.2, 19]) { box(14.6, 2, 2.1, 0, 1.6, z); both(s => { box(3.2, 2.5, 2.4, s * 8.7, 1.45, z, STEEL, 0.25); box(2.4, 0.3, 1.6, s * 8.7, 0.15, z, RUBBER); }); }

  // Front: the frame, and the panel standing 1.2 forward between the two air gaps
  both(s => { box(0.55, 45.4, 2.4, s * 10.225, 25, 19.55, FRAME); box(0.3, 45, 7, s * 10.1, 25, 15.4, FRAME); });
  box(21, 0.5, 2.4, 0, 47.7, 19.55, FRAME); box(21, 0.5, 2.4, 0, 2.5, 19.5, FRAME);
  box(14, 44, 3.7, 0, 24.9, 18.05, DEEP); kit.add(Shape.box(16.6, 45.4, 1.2, 0.12, 3), move(0, 24.65, 20.3), { base: hex("#2d2d30"), rough: 0.52 });
  const sails = kit.text(120, 136, g => {
    g.fillStyle = "#fff"; for (const [x, y, top, w, low] of [[4, 100, 34, 34, 104], [38, 108, 4, 38, 114], [78, 118, 42, 34, 130]]) { g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + w * 0.72, y - (y - top) * 0.42, x + w * 0.6, top); g.quadraticCurveTo(x + w * 1.22, y - (y - top) * 0.35, x + w, low); g.quadraticCurveTo(x + w * 0.5, y - 9, x, y); g.fill(); }
  });
  kit.add(Shape.sheet(1.3, 1.47), move(0, 6.76, 20.915), { base: hex("#8b8e94"), rough: 0.35, picture: sails, cut: true, noShadow: true });

  // Top: a magnetic mesh over the fans, and the buttons and ports in the front edge
  kit.add(Shape.slab(14.8, 0.08, 29, 0.7), move(0, 47.93, -3.4), FRAME);
  kit.add(Shape.sheet(13.8, 28), chain(move(0, 47.985, -3.4), rx(-Math.PI / 2)), { base: [1, 1, 1], rough: 0.75, noShadow: true, picture: kit.text(345, 700, (g, w, h) => { g.fillStyle = "#36363a"; g.fillRect(0, 0, w, h); g.fillStyle = "#0e0e10"; holes(g, w, h, 6, 2.1); }) });
  kit.add(Shape.slab(8.9, 0.04, 1.5, 0.4), move(-1.1, 47.955, 19.5), { base: hex("#1b1b1d"), rough: 0.3 });
  const disc = (r, h, x, top, look) => kit.add(Shape.tube(r, h), move(x, top - h / 2, 19.5), look);
  disc(0.56, 0.12, -4.5, 47.985, { base: hex("#d8dade"), rough: 0.4, glow: [0.72, 0.75, 0.82], noShadow: true }); disc(0.41, 0.13, -4.5, 48, { base: hex("#2a2a2d"), rough: 0.35 });
  for (const x of [-2.75, -0.95]) { box(1.36, 0.1, 0.62, x, 47.945, 19.5, METAL, 0.04); box(1.2, 0.1, 0.46, x, 47.95, 19.5, HOLE, 0.03); box(1, 0.1, 0.16, x, 47.955, 19.4, { base: hex("#2a5cae"), rough: 0.5 }, 0.03); }
  disc(0.34, 0.11, 1.72, 47.985, METAL); disc(0.2, 0.12, 1.72, 47.995, HOLE); disc(0.17, 0.1, 2.75, 47.99, FRAME);

  // Left: dark glass. What you see through it is a dim picture just in front, because the glass itself is drawn solid
  const side = (z, y, out) => chain(move(-10.5 - out, y, z), ry(-Math.PI / 2)); kit.add(Shape.box(0.3, 44.1, 39.1, 0.06, 2), move(-10.35, 24.85, -1.3), { base: hex("#0b0d15"), rough: 0.08 });
  const inside = kit.text(768, 880, (g, w, h) => {
    const P = w / 38.3, X = z => (z + 20.45) * P, Y = y => (46.8 - y) * P, rect = (z, y, a, b, color) => { g.fillStyle = color; g.fillRect(X(z), Y(y), a * P, b * P); };
    const light = (z, y, r, color, first = 1) => { const l = g.createRadialGradient(X(z), Y(y), 0, X(z), Y(y), r * P); l.addColorStop(0, `rgba(${color},${first})`); l.addColorStop(0.4, `rgba(${color},${first * 0.32})`); l.addColorStop(1, `rgba(${color},0)`); g.fillStyle = l; g.fillRect(X(z - r), Y(y + r), 2 * r * P, 2 * r * P); };
    g.fillStyle = "#0a0c12"; g.fillRect(0, 0, w, h); rect(-18, 46, 25, 31, "#0f1217"); rect(-9, 41, 9, 9.5, "#171a20"); for (let k = 0; k < 9; k++) rect(-8.7 + k, 40.7, 0.5, 8.9, "#0d0f13"); for (const z of [2.2, 3.2, 4.2, 5.2]) rect(z, 44.5, 0.55, 13.2, "#1a1d24"); // the board, its cooler and memory
    light(-14.3, 41, 7, "34,150,84", 0.42); g.lineWidth = 0.35 * P; g.strokeStyle = "rgba(52,160,96,.26)"; g.beginPath(); g.arc(X(-14.3), Y(41), 4.4 * P, 0, 7); g.stroke(); // the green fan at the back
    g.lineWidth = 0.5 * P; g.strokeStyle = "rgba(40,130,78,.2)"; for (let k = 0; k < 7; k++) { const a = k / 7 * 2 * Math.PI; g.beginPath(); g.moveTo(X(-14.3) + Math.cos(a) * 1.4 * P, Y(41) + Math.sin(a) * 1.4 * P); g.quadraticCurveTo(X(-14.3) + Math.cos(a + 0.2) * 3 * P, Y(41) + Math.sin(a + 0.2) * 3 * P, X(-14.3) + Math.cos(a + 0.65) * 4.2 * P, Y(41) + Math.sin(a + 0.65) * 4.2 * P); g.stroke(); }
    g.fillStyle = "#2d7f53"; g.beginPath(); g.arc(X(-14.3), Y(41), 1.35 * P, 0, 7); g.fill(); light(-14.3, 41, 1.9, "84,200,136", 0.55);
    light(1.8, 27.5, 15, "18,140,150", 0.42); light(3, 13.5, 14, "18,140,150", 0.34); // the card's light on what is around it
    rect(-19, 28.4, 29.5, 5.2, "#14171c"); rect(-19, 28.4, 29.5, 0.16, "#262d34"); rect(-19, 23.4, 29.5, 0.2, "#133238"); for (const z of [-15.5, -7.5, 6.5]) rect(z, 27.6, 0.12, 3.6, "#0b0d10"); light(1.8, 26, 4.6, "30,190,200", 0.6); // the card, seen from its long edge
    rect(-19.5, 12.2, 37.5, 9.4, "#0a0b10"); for (const [high, a] of [[2.2, 0.1], [1.3, 0.14], [0.7, 0.2], [0.3, 0.42]]) { const l = g.createLinearGradient(X(-13), 0, X(15), 0); l.addColorStop(0, "rgba(40,190,200,0)"); l.addColorStop(0.45, `rgba(40,190,200,${a})`); l.addColorStop(0.75, `rgba(40,190,200,${a * 0.8})`); l.addColorStop(1, "rgba(40,190,200,0)"); g.fillStyle = l; g.fillRect(X(-13), Y(12.3 + high / 2), 28 * P, high * P); }
  });
  kit.add(Shape.sheet(38.3, 43.9), side(-1.3, 24.85, 0.012), { base: hex("#1c1f28"), rough: 0.08, picture: inside, glow: [0.6, 0.6, 0.6], noShadow: true });
  const tuf = kit.text(206, 184, g => { g.fillStyle = "#fff"; for (const p of [[0, 0, 48, 28, 48, 124, 0, 92], [54, 32, 100, 60, 100, 184, 54, 152], [106, 60, 152, 32, 152, 152, 106, 184], [158, 28, 206, 0, 206, 46, 158, 74], [158, 80, 206, 52, 206, 92, 158, 124]]) { g.beginPath(); for (let k = 0; k < p.length; k += 2) g.lineTo(p[k], p[k + 1]); g.fill(); } });
  kit.add(Shape.sheet(2.5, 2.23), side(1.8, 25.9, 0.03), { base: [0, 0, 0], picture: tuf, cut: true, glow: [0.1, 1.1, 1.2], noShadow: true });

  // Back: the fan behind its grille, the ports, the card slots and the power supply
  const grille = (w, h, x, y, round, look) => kit.add(Shape.sheet(w, h), back(x, y, -20.865), { ...HOLE, ...look, cut: true, noShadow: true, picture: kit.text(Math.round(w * 26), Math.round(h * 26), (g, a, b) => { g.fillStyle = "#fff"; holes(g, a, b, 13, 5, round ? (p, q) => Math.hypot(p - a / 2, q - b / 2) < a / 2 - 5 : undefined); }) });
  kit.add(Shape.arc(6.1, 0.09, 0, 2 * Math.PI, 3), chain(move(-3, 40.2, -20.8), rx(Math.PI / 2)), FRAME); grille(11.6, 11.6, -3, 40.2, true, { glow: [0.004, 0.035, 0.014] });
  box(4.5, 15.6, 0.1, 7, 38, -20.82, METAL); for (const [x, y, w, h] of [[6, 44.6, 1.3, 1.4], [8, 44.6, 1.3, 1.4], [6, 42.3, 1.5, 0.7], [8, 42.3, 1.5, 0.7], [6, 41, 1.5, 0.7], [8, 41, 1.5, 0.7], [6, 38.8, 1.5, 1.4], [8, 38.8, 1.5, 0.7], [6.2, 35.6, 0.9, 0.9], [7.8, 35.6, 0.9, 0.9], [6.2, 34, 0.9, 0.9], [7.8, 34, 0.9, 0.9]]) box(w, h, 0.1, x, y, -20.845, HOLE, 0.03);
  box(12.6, 14.6, 0.06, 1.6, 22.4, -20.8, DEEP); for (let k = 0; k < 7; k++) { const y = 28.5 - k * 2.03, card = k < 2; box(11.9, 1.78, 0.1, 1.6, y, -20.83, card ? METAL : { base: hex("#3b3b3f"), rough: 0.5 }); if (card) for (const x of k ? [-3, -1.6, -0.2, 1.2, 2.6, 4, 5.4] : [-2.6, -0.4, 1.8, 4]) box(k ? 0.9 : 1.6, k ? 1.1 : 0.65, 0.1, x, y, -20.848, HOLE, 0.03); }
  box(15, 8.6, 0.08, 1, 7.7, -20.82, { base: hex("#232326"), rough: 0.6 }); grille(9.2, 7.6, -1.6, 7.7, false); box(2.9, 2.3, 0.1, 6.2, 9.2, -20.84, HOLE, 0.04); box(1.4, 2, 0.1, 6.2, 5.9, -20.84, HOLE, 0.04);

  // The magnets: each one is a real piece with its own outline and thickness, and the photo lies on its face
  if (typeof PICTURES !== "undefined") for (const [name, W, H, place] of [["side", 39.3, 45.3, chain(move(10.5, 25.35, -1.25), ry(Math.PI / 2))], ["front", 16.6, 45.4, move(0, 24.65, 20.9)]]) {
    const { w, h, all } = PICTURES.cut[name], empty = () => ({ p: [], n: [], u: [], i: [] }), face = empty(), edges = [empty(), empty()]; // edges: of wood, of brass
    for (const m of all) {
      const s = edges[m.pin], first = face.p.length / 3, at = []; let from = 0;
      for (let k = 0; k < m.p.length; k += 2) { const u = m.p[k] / 10 / w, v = m.p[k + 1] / 10 / h; at.push([(u - 0.5) * W, (0.5 - v) * H]); face.p.push(...at[k / 2], m.deep); face.n.push(0, 0, 1); face.u.push(u, v); }
      for (const k of m.t) face.i.push(first + k);
      for (const count of m.loops) { const start = s.p.length / 3; for (let k = 0; k < count; k++) { const a = at[from + (k + count - 1) % count], b = at[from + (k + 1) % count], n = V.norm([b[1] - a[1], a[0] - b[0], 0]), c = start + 2 * k, d = start + 2 * ((k + 1) % count); s.p.push(...at[from + k], -0.02, ...at[from + k], m.deep); s.n.push(...n, ...n); s.u.push(0, 0, 0, 0); s.i.push(c, d, c + 1, d, d + 1, c + 1); } from += count; }
    }
    if (edges[0].i.length) kit.add(edges[0], place, { base: hex("#5f4735"), rough: 0.7 }); if (edges[1].i.length) kit.add(edges[1], place, { base: hex("#b08f52"), rough: 0.35, metal: 0.8 });
    const thing = kit.add(face, place, { ...STEEL, noShadow: true, hidden: true }); if (typeof Image === "undefined") continue;
    const image = new Image(); image.onload = () => { thing.picture = kit.stage.picture(w, h, g => g.drawImage(image, 0, 0, w, h)); Object.assign(thing, { base: [0.95, 0.95, 0.95], rough: 0.38, glow: [0.045, 0.045, 0.045], hidden: false }); if (thing.slot !== undefined) kit.stage.look(thing); }; image.src = PICTURES[name];
  }
  kit.label("Corsair 110R", 0, 52, 0);
};
