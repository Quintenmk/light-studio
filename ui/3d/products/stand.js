// Corsair ST100 RGB, a headset stand: black base with a glowing line, aluminum upright that bends into a hook
"use strict";
Products.stand = (kit, { wide = 6, z = -6, cutBack = true } = {}) => {
  const plastic = { base: hex("#2a2a2e"), rough: 0.6 }, alu = { base: hex("#313238"), rough: 0.42, metal: 0.25 }, rubber = { base: hex("#26262a"), rough: 0.9 };

  // Base: a rectangle with cut-off corners. g makes the outline that much larger
  const outline = g => { const X = 7.5 + g, Z = 9.5 + g, a = 3 + g / 2, b = 4 + g * 2 / 3;
    return [[X, Z - b], [X - a, Z], [a - X, Z], [-X, Z - b], ...(cutBack ? [[-X, b - Z], [a - X, -Z], [X - a, -Z], [X, b - Z]] : [[-X, -Z], [X, -Z]])]; };
  kit.add(Shape.extrude(outline(-0.3), 0.5, 1, 0.05), move(0, 0, 0), rubber);
  kit.add(Shape.extrude(outline(0), 2.05, 1.1, 0.25), move(0, 0.35, 0), plastic);
  kit.glow(Shape.extrude(outline(0.08), 0.25, 1.1, 0.04), move(0, 0.32, 0), 1.2);

  // Upright and hook are one skin over pairs of [z, y]: first on the back and the top, then on the front and the underside
  const turn = [0, 12, 24, 33, 37, 43, 52, 64, 77, 90].map(g => { const c = Math.max(Math.cos(rad(g)), 1e-4), s = Math.max(Math.sin(rad(g)), 1e-4), far = Math.min(4.3 / c, 3.6 / s);
    return [[3.45 - far * c, 21.4 + far * s], [3.45 - 2.6 * c, 21.4 + 2.6 * s]]; });
  const pairs = [[[-0.85, 1.6], [0.85, 1.6]], [[-0.85, 12], [0.85, 12]], ...turn, [[5, 24.95], [5, 24]], [[6.5, 24.98], [6.5, 24.08]]];
  const lean = chain(move(0, 2.4, z - 0.4), rx(0.04), move(0, -2.4, 0));
  kit.add(Shape.loft(pairs.map(([p, q]) => { const d = Math.hypot(p[0] - q[0], p[1] - q[1]); return { o: [0, (p[1] + q[1]) / 2, (p[0] + q[0]) / 2], b: [0, (p[1] - q[1]) / d, (p[0] - q[0]) / d], w: wide, d, e: 10 }; }), undefined, undefined, 48), lean, alu);
  kit.add(Shape.box(wide + 0.04, 1.2, 0.5, 0.15), chain(lean, move(0, 24.67, 6.35)), alu); // the raised lip

  // The three sails
  const sails = kit.text(128, 128, g => { g.fillStyle = "#fff";
    for (const s of [[45, 38, 14, 62, 6, 108, 24, 95, 41, 96, 33, 68], [80, 8, 44, 42, 42, 94, 62, 86, 82, 92, 68, 52], [103, 36, 84, 60, 85, 92, 104, 92, 122, 106, 106, 74]]) {
      g.beginPath(); g.moveTo(s[0], s[1]); for (const k of [2, 6]) g.quadraticCurveTo(s[k], s[k + 1], s[k + 2], s[k + 3]); g.quadraticCurveTo(s[10], s[11], s[0], s[1]); g.closePath(); g.fill(); } });
  kit.glow(Shape.sheet(wide * 0.433, wide * 0.433), chain(lean, move(0, 18.7, 0.88)), 1.2, { picture: sails, cut: true });

  // USB plug with a ribbed sleeve and a short cable
  kit.add(Shape.box(2, 1, 2.4, 0.22), move(0.5, 1.3, -10.4), plastic);
  kit.add(Shape.loft([...Array(9)].map((_, k) => { const w = (k % 2 ? 0.74 : 0.94) - k * 0.015; return { o: [0.5, 1.3, -11.4 - k * 0.16], w, d: w }; }), [1, 0, 0], [0, 1, 0], 20), move(0, 0, 0), rubber);
  const path = [[0.5, 1.3, -12.5], [0.5, 1.3, -13.8], [0.8, 0.32, -14], [2.2, 0.32, -16]], mix = (list, t) => list.length > 1 ? mix(list.slice(1).map((p, k) => p.map((v, j) => list[k][j] * (1 - t) + v * t)), t) : list[0];
  kit.add(Shape.loft([...Array(15)].map((_, k) => { const t = k / 14, way = V.norm(V.sub(mix(path.slice(1), t), mix(path.slice(0, 3), t))), a = V.norm(V.cross([0, 1, 0], way)); return { o: mix(path, t), a, b: V.cross(way, a), w: 0.64, d: 0.64 }; }), undefined, undefined, 14), move(0, 0, 0), plastic);

  kit.lamp([0, 5, 12.5], 34); kit.lamp([10.5, 5, 0], 34);
  kit.label("Corsair ST100 RGB", 0, 28, 0);
};
