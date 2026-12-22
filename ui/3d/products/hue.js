// Philips Hue Play: a light bar standing upright, with its lit side to the wall (-z)
"use strict";
Products.hue = kit => {
  const black = { base: hex("#2a2a2e"), rough: 0.5 }, foot = { base: hex("#2d2d32"), rough: 0.4 };

  // A standing shape with round ends: rows of [z, radius]; the straight part runs from -half to half
  const pill = (half, rows, N = 56) => { const s = { p: [], n: [], u: [], i: [] };
    for (const [z, r] of rows) for (let k = 0; k < N; k++) { const t = (k + 0.5) / N * 2 * Math.PI, y = Math.sin(t); s.p.push(r * Math.cos(t), Math.sign(y) * half + r * y, z); s.u.push(0, 0); }
    for (let a = 0; a < (rows.length - 1) * N; a++) { const b = a % N === N - 1 ? a + 1 - N : a + 1; s.i.push(a, b, a + N, b, b + N, a + N); }
    return Shape.smooth(s); };
  kit.add(pill(10.85, [[-2, 0.001], [-2, 1.66], [-2, 1.66], [-1.95, 1.76], [-1.82, 1.8], [1.6, 1.8], [1.9, 1.74], [2.1, 1.58], [2.2, 1.3], [2.2, 0.001]]), move(0, 14.15, 0), black);
  kit.glow(pill(10.7, [[-1.9, 0.001], [-1.9, 1.3], [-1.9, 1.3], [-2.05, 1.3], [-2.13, 1.18], [-2.18, 0.9], [-2.2, 0.5], [-2.2, 0.001]]), move(0, 14.15, 0), 1.3);

  // Round foot with a short neck
  kit.add(Shape.tube(3.6, 0.5), move(0, 0.25, 0), foot);
  kit.add(Shape.loft([{ o: [0, 0.4, 0], w: 2.8, d: 3.2, e: 4 }, { o: [0, 0.8, 0], w: 2.1, d: 2.7, e: 4 }, { o: [0, 2.1, 0], w: 1.9, d: 2.6, e: 4 }]), move(0, 0, 0), foot);

  // Thin cable: out of the neck, over the edge of the foot, onto the desk
  const path = [[0.6, 1, -0.6], [2.5, 1, -2], [4, 0.2, -3.5], [7, 0.2, -5.5]], mix = (list, t) => list.length > 1 ? mix(list.slice(1).map((p, k) => p.map((v, j) => list[k][j] * (1 - t) + v * t)), t) : list[0];
  kit.add(Shape.loft([...Array(15)].map((_, k) => { const t = k / 14, way = V.norm(V.sub(mix(path.slice(1), t), mix(path.slice(0, 3), t))), a = V.norm(V.cross([0, 1, 0], way)); return { o: mix(path, t), a, b: V.cross(way, a), w: 0.4, d: 0.4 }; }), undefined, undefined, 12), move(0, 0, 0), black);

  for (const y of [7, 21]) kit.lamp([0, y, -4], 2300, [0, 0, -1, 0.7]);
  kit.label("Philips Hue Play", 0, 18, 3);
};
