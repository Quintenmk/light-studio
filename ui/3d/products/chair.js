"use strict";
// Secretlab OMEGA 2020, SoftWeave Charcoal Blue. The upholstery is a skin over measured outlines, cut into panels along the real seams.
Products.chair = (kit, options = {}) => {
  const seat = options.seat ?? 46, lean = options.recline ?? 14, { sin, cos, sqrt, abs, max, min, hypot, PI } = Math, SIDES = [-1, 1];
  const cloth = { base: hex("#5d5f66"), rough: 0.95 }, middle = { base: hex("#52555d"), rough: 0.95 }, suede = { base: hex("#2a2a2f"), rough: 0.9 }, velour = { base: hex("#29292e"), rough: 0.97 };
  const plastic = { base: hex("#2c2c31"), rough: 0.5 }, soft = { base: hex("#303035"), rough: 0.4 }, alu = { base: hex("#55565d"), rough: 0.32, metal: 0.6 };
  const thread = { base: hex("#6fcdf5"), rough: 0.7, noShadow: true }, ink = { base: hex("#6fcdf5"), rough: 0.6, cut: true, noShadow: true };

  // ---- tools ----
  const steps = (a, b, n) => Array.from({ length: n + 1 }, (_, i) => a + (b - a) * i / n), empty = () => ({ p: [], n: [], u: [], i: [] });
  const put = (shape, look, ...m) => kit.add(shape, m.length ? chain(...m) : Mat.id(), look);
  const along = rows => t => { // a flowing line through a table of measurements
    let i = 0; while (i < rows.length - 2 && t > rows[i + 1][0]) i++;
    const a = rows[max(0, i - 1)], b = rows[i], c = rows[i + 1], d = rows[min(rows.length - 1, i + 2)], h = c[0] - b[0], k = max(0, min(1, (t - b[0]) / h)), k2 = k * k, k3 = k2 * k;
    return b.slice(1).map((v, j) => { const q = j + 1, s = (c[q] - a[q]) / (c[0] - a[0]) * h, e = (d[q] - b[q]) / (d[0] - b[0]) * h; return (2 * k3 - 3 * k2 + 1) * v + (k3 - 2 * k2 + k) * s + (3 * k2 - 2 * k3) * c[q] + (k3 - k2) * e; });
  };
  const skin = (rows, columns, f) => { // one panel: f(row, 0 to 1 across) gives each place; a picture on it stands upright when the rows go up
    const s = empty(), N = columns + 1; rows.forEach((r, j) => { for (let k = 0; k <= columns; k++) { s.p.push(...f(r, k / columns)); s.u.push(k / columns, 1 - j / (rows.length - 1)); } });
    for (let r = 0; r < rows.length - 1; r++) for (let k = 0; k < columns; k++) { const q = r * N + k; s.i.push(q, q + 1, q + N, q + 1, q + N + 1, q + N); }
    return Shape.smooth(s);
  };
  const sew = (s, path, up = [0, 0, 1], r = 0.2) => { // separate stitches along a path, all in one shape
    const far = [0]; for (let i = 1; i < path.length; i++) far.push(far[i - 1] + hypot(...V.sub(path[i], path[i - 1])));
    const at = d => { let i = 1; while (i < path.length - 1 && far[i] < d) i++; const k = (d - far[i - 1]) / (far[i] - far[i - 1] || 1); return path[i - 1].map((v, j) => v + (path[i][j] - v) * k); };
    for (let d = 0; d + 0.76 <= far[far.length - 1]; d += 1.02) {
      const A = at(d), Z = at(d + 0.76), t = V.norm(V.sub(Z, A)), x = V.norm(V.cross(t, up)), z = V.cross(x, t), first = s.p.length / 3;
      for (const q of [A, Z]) for (const [a, b] of [[1, 1], [-1, 1], [-1, -1], [1, -1]]) { const n = V.norm(x.map((v, j) => v * a + z[j] * b)); s.p.push(...q.map((v, j) => v + n[j] * r)); s.n.push(...n); s.u.push(0, 0); }
      for (let k = 0; k < 4; k++) { const a = first + k, b = first + (k + 1) % 4; s.i.push(a, b, a + 4, b, b + 4, a + 4); }
    }
  };
  const drum = (r, h, r2 = r, around = 24) => { const b = min(0.35, h / 4, r / 3); return Shape.loft([[-h / 2, r - b], [-h / 2 + b, r], [h / 2 - b, r2], [h / 2, r2 - b]].map(([y, q]) => ({ o: [0, y, 0], w: 2 * q, d: 2 * q })), undefined, undefined, around); };
  // A bolster in cross-section: from the seam (m, f) up its inner face to a, then over the top (pulled by c) to e
  const inner = (s, k) => { const x = s.a[0] - s.m, z = s.a[1] - s.f, l = hypot(x, z) || 1, b = s.puff * sin(PI * k); return [s.m + x * k - z / l * b, s.f + z * k + x / l * b]; };
  const crest = (s, k) => [0, 1].map(j => (1 - k) ** 2 * s.a[j] + 2 * k * (1 - k) * s.c[j] + k * k * s.e[j]);

  // ---- pictures ----
  const LINES = { S: [[1, 0, 0, 0, 0, 0.5, 1, 0.5, 1, 1, 0, 1]], E: [[0, 0, 1, 0], [0, 0.5, 1, 0.5], [0, 1, 1, 1]], C: [[1, 0, 0, 0, 0, 1, 1, 1]], R: [[0, 1, 0, 0, 1, 0, 1, 0.55, 0, 0.55], [0.45, 0.55, 1, 1]], T: [[0, 0, 1, 0], [0.5, 0, 0.5, 1]], L: [[0, 0, 0, 1, 1, 1]], A: [[0, 1, 0, 0, 1, 0, 1, 1], [0, 0.6, 1, 0.6]], B: [[0, 0, 1, 0, 1, 1, 0, 1, 0, 0], [0, 0.5, 1, 0.5]], O: [[0, 0, 1, 0, 1, 1, 0, 1, 0, 0]], M: [[0, 1, 0, 0, 0.5, 0.5, 1, 0, 1, 1]], G: [[1, 0, 0, 0, 0, 1, 1, 1, 1, 0.5, 0.6, 0.5]] };
  const write = (g, word, x, y, w, h, gap, line) => { g.strokeStyle = "#fff"; g.lineWidth = line; g.lineCap = "square"; [...word].forEach((l, i) => { for (const q of LINES[l]) { g.beginPath(); for (let k = 0; k < q.length; k += 2) g[k ? "lineTo" : "moveTo"](x + i * (w + gap) + q[k] * w, y + q[k + 1] * h); g.stroke(); } }); };
  const brand = kit.text(640, 256, g => {
    g.fillStyle = "#fff"; g.beginPath(); g.moveTo(10, 26); g.lineTo(194, 26); g.lineTo(102, 234); g.closePath(); g.fill();
    g.globalCompositeOperation = "destination-out"; g.lineWidth = 13; g.beginPath(); for (const [x, y] of [[0, 14], [204, 14], [102, 250]]) { g.moveTo(102, 98); g.lineTo(x, y); } g.stroke(); g.globalCompositeOperation = "source-over";
    write(g, "SECRET", 236, 40, 46, 64, 22, 15); write(g, "LAB", 440, 152, 46, 64, 22, 15);
  });
  const omega = kit.text(512, 512, g => {
    g.fillStyle = "#fff"; g.beginPath(); g.ellipse(256, 218, 200, 204, 0, 0, 7); g.moveTo(368, 224); g.ellipse(256, 224, 112, 176, 0, 0, 7); g.fill("evenodd"); g.clearRect(220, 330, 72, 182);
    for (const d of SIDES) { g.beginPath(); [[36, 392], [36, 494], [214, 494], [230, 376], [206, 376], [186, 428], [112, 428]].forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](256 + d * x, y)); g.closePath(); g.fill(); }
  });
  const tag = kit.text(256, 64, g => write(g, "OMEGA", 16, 14, 32, 36, 16, 8));

  // ---- backrest, in its own upright place: y from 0 to 85, the middle panel near z = 0 ----
  const B = chain(move(0, seat - 1, -27), rx(-rad(lean)), move(0, -4, 3));
  const outline = along([ // height, half the width, half the middle panel, front, how far the wings come forward, thickness
    [0, 21.6, 14.5, 0, 2.5, 8], [6, 23.4, 14.5, 0.8, 6, 9], [14, 24, 14.5, 1.8, 9, 10], [22, 23.6, 14.5, 2.2, 9.6, 10], [32, 23.9, 14.8, 1.8, 8, 10], [42, 25.8, 15, 0.8, 6, 9.5], [50, 27, 15, 0, 4.6, 9],
    [55, 26.5, 15, -0.2, 3.8, 8.5], [60, 22.9, 15, -0.2, 2.6, 8], [65, 18.9, 15.2, 0, 1.4, 7.6], [70, 16.8, 15, 0.3, 0.7, 7.4], [77, 14.9, 13.4, 0.6, 0.4, 7], [85, 13.8, 12.3, 0.6, 0.3, 6.6]]);
  const round = (y, top, r) => y <= top - r ? 1 : sqrt(max(0, 1 - ((y - top + r) / r) ** 2));
  const cut = y => {
    const [W, M, F, C, T] = outline(y), r = 7 * (1 - round(y, 85, 7)), q = max(0.02, round(y, 85, 3.6) * round(-y, 0, 3)), w = W - r, m = M - r, f = F - T / 2 * (1 - q), c = C * q;
    return { w, m, f, q, back: F - T / 2 * (1 + q), a: [m + (w - m) * 0.58, f + c * 0.8], c: [w + 0.6, f + c * 1.15 + 0.3 * q], e: [w, f + c - 3.6 * q], puff: 0.9 * q };
  };
  const face = (y, x) => { const s = cut(y); return s.f + s.q * 0.9 * (1 - min(1, abs(x) / s.m) ** 6); };
  const rear = (s, k) => { const x = cos(PI * k); return [s.w * Math.sign(x) * abs(x) ** 0.6, s.e[1] - (s.e[1] - s.back) * max(0, sin(PI * k)) ** 0.6]; };
  const high = [0, 0.4, 1.2, 3, 6, 10, 14, 18, 22, 26, 30, 34, 38, 42, 46, 50, 53, 55, 57, 59, 61, 63, 65, 67, 70, 73, 76, 78, 79.6, 81, 82.2, 83.2, 84, 84.5, 84.85, 85], sewn = empty();
  kit.add(skin(high, 28, (y, k) => { const x = cut(y).m * (2 * k - 1); return [x, y, face(y, x)]; }), B, middle);
  kit.add(skin(high, 36, (y, k) => { const [x, z] = rear(cut(y), k); return [x, y, z]; }), B, cloth);
  for (const d of SIDES) {
    const over = (y, k) => { const [x, z] = crest(cut(y), k); return [d * x, y, z]; };
    kit.add(skin(high, 6, (y, k) => { const [x, z] = inner(cut(y), k); return [d * x, y, z]; }), B, cloth);
    kit.add(skin(high.filter(y => y <= 53), 9, over), B, suede); kit.add(skin(high.filter(y => y >= 53), 9, over), B, cloth);
    sew(sewn, steps(3, 84.2, 64).map(y => { const s = cut(y); return [d * s.a[0], y, s.a[1] + 0.12]; }));
    sew(sewn, steps(3, 83.4, 64).map(y => { const s = cut(y); return [d * (s.w + 0.06), y, s.e[1]]; }));
    sew(sewn, steps(0, 1, 8).map(k => { const [x, z] = crest(cut(53), k); return [d * (x + 0.1 * k), 53, z + 0.1 * (1 - k)]; }), [0, 1, 0]);
    kit.add(Shape.loft([[-2, 5], [4, 8.4], [12, 7.4], [20, 5], [25, 3]].map(([y, w]) => ({ o: [d * 24.7, y, -3.5], w: 1.9, d: w, e: 4 })), undefined, undefined, 20), B, plastic);
  }
  kit.add(sewn, B, thread);
  kit.add(skin(steps(35.5, 52.5, 10), 10, (y, k) => { const x = 17 * (k - 0.5); return [x, y, face(y, x) + 0.3]; }), B, { ...ink, picture: omega });
  kit.add(skin(steps(71.2, 77.6, 6), 10, (y, k) => { const x = 16 * (k - 0.5); return [x, y, face(y, x) + 0.3]; }), B, { ...ink, picture: brand });
  kit.add(skin(steps(0.66, 0.4, 3), 8, (q, k) => { const y = 44.4 + 6.4 * k, [x, z] = crest(cut(y), q); return [x + 0.2, y, z + 0.25]; }), B, { ...ink, picture: tag });

  // ---- head pillow, strapped on upside down ----
  const neck = 67.5, deep = 5.3, plump = along([[0, -1.2, 18.6, 9.2], [4, -1, 19.2, 9.2], [8, 0, 20, 8.8], [12, 2, 18, 7.6], [15, 5, 12, 6], [16.8, 7.4, 6, 4], [17.5, 8.4, 2.4, 2]]); // from the middle: height of its middle, tall, thick
  kit.add(Shape.loft([-17.5, -17.1, -16.3, -15, -13, -10.5, -8, -5, -2.5, 0, 2.5, 5, 8, 10.5, 13, 15, 16.3, 17.1, 17.5].map(x => { const [y, w, d] = plump(abs(x)); return { o: [x, neck + y, deep], w, d, e: 2.3, a: [0, 1, 0], b: [0, 0, 1] }; })), B, velour);
  kit.add(skin(steps(neck + 1.9, neck - 3.7, 6), 10, (y, k) => { const x = 14 * (0.5 - k), [m, w, d] = plump(abs(x)); return [x, y, deep + d / 2 * (1 - min(1, abs(2 * (y - neck - m) / w)) ** 2.3) ** (1 / 2.3) + 0.3]; }), B, { ...ink, picture: brand });
  const about = (y, k) => { const s = cut(y), side = k < 0.5 ? 1 : -1, j = k < 0.5 ? k : 1 - k, [x, z] = j < 0.1 ? inner(s, j / 0.1) : j < 0.24 ? crest(s, (j - 0.1) / 0.14) : rear(s, (k - 0.24) / 0.52); return j < 0.24 ? [side * x, z] : [x, z]; };
  const strap = (y, k, lift) => { const [x, z] = about(y, k), a = about(y, max(0, k - 0.004)), b = about(y, min(1, k + 0.004)), X = b[0] - a[0], Z = b[1] - a[1], l = hypot(X, Z) || 1; return [x - Z / l * lift, y, z + X / l * lift]; };
  kit.add(skin([[neck - 1.8, 0], [neck - 1.7, 0.35], [neck + 1.7, 0.35], [neck + 1.8, 0]], 72, ([y, lift], k) => strap(y, k, lift)), B, { base: hex("#303035"), rough: 0.85 });
  { const [x, y, z] = strap(neck, 0.66, 0.6); put(Shape.box(4.4, 4.4, 1.1, 0.35, 2), soft, B, move(x, y, z), ry(rad(22))); }

  // ---- seat: a line over the cushion, from the back to the front edge and down, with the same kind of bolsters beside it ----
  const spine = s => { // z, y, and which way is out
    if (s < 45.5) return [s - 25, seat, 0, 1]; if (s < 54.14) { const a = (s - 45.5) / 5.5; return [20.5 + 5.5 * sin(a), seat - 5.5 + 5.5 * cos(a), sin(a), cos(a)]; }
    if (s < 59.2) return [26, seat - 5.5 - (s - 54.14), 1, 0]; const a = (s - 59.2) / 1.5; return [24.5 + 1.5 * cos(a), seat - 10.56 - 1.5 * sin(a), cos(a), -sin(a)];
  };
  const on = (s, x, out) => { const [z, y, Z, Y] = spine(s); return [x, y + Y * out, z + Z * out]; };
  const pan = along([[0, 23.4, 15.5, 4.2], [8, 24.2, 16, 5.6], [22, 25, 16.5, 6], [36, 25, 16.5, 5.2], [45, 24.6, 16.2, 3.8], [51, 24, 15.6, 2.4], [56, 23.4, 15, 1.4], [61.55, 22.6, 14.6, 0.6]]); // half the width, half the cushion, height of the bolsters
  const side = s => { const [w, m, c] = pan(s), drop = 4.2 - 2.4 * max(0, min(1, (s - 48) / 9)); return { w, m, f: -1, a: [m + (w - m) * 0.45, c], c: [w + 0.6, c + 1], e: [w, c - drop], puff: 0.6 }; }, top = (s, x) => -(min(1, abs(x) / side(s).m) ** 6);
  const deepness = [0, 3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 42.5, 45.5, 47, 48.5, 50, 51.4, 52.8, 54.14, 55.8, 57.5, 59.2, 60, 60.8, 61.55], sewnSeat = empty();
  kit.add(skin(deepness, 24, (s, k) => { const x = side(s).m * (2 * k - 1); return on(s, x, top(s, x)); }), Mat.id(), middle);
  kit.add(skin(steps(54, 61.3, 8), 16, (s, k) => { const x = (side(s).m - 4.4 + 3.2 * (s - 54) / 7.3) * (2 * k - 1); return on(s, x, top(s, x) + 0.2); }), Mat.id(), suede);
  sew(sewnSeat, [...steps(61, 53.6, 8).map(s => [-1, s]), ...steps(-0.9, 0.9, 12).map(x => [x, 53.6]), ...steps(53.6, 61, 8).map(s => [1, s])].map(([k, s]) => { const x = k * (side(s).m - 4 + 3.2 * max(0, s - 54) / 7.3); return on(s, x, top(s, x) + 0.12); }));
  for (const d of SIDES) {
    const flank = f => (s, k) => { const [x, y] = f(side(s), k); return on(s, d * x, y); };
    kit.add(skin(deepness.filter(s => s <= 48.5), 7, flank(inner)), Mat.id(), suede); kit.add(skin(deepness.filter(s => s >= 48.5), 7, flank(inner)), Mat.id(), cloth);
    kit.add(skin(deepness, 9, flank(crest)), Mat.id(), cloth);
    kit.add(skin(deepness.filter(s => s <= 59.2), 6, (s, k) => { const q = side(s), [, y, z] = on(s, 0, q.e[1]); return [d * (q.w - 2.4 * k ** 1.5 + 0.7 * sin(PI * k)), y + (seat - 12.2 - y) * k, z]; }), Mat.id(), cloth);
    sew(sewnSeat, steps(1, 60.6, 60).map(s => { const q = side(s); return on(s, d * q.a[0], q.a[1] + 0.1); }), [1, 0, 0]);
    sew(sewnSeat, steps(1, 60.6, 60).map(s => { const [x, y] = crest(side(s), 0.5); return on(s, d * (x + 0.08), y + 0.08); }), [1, 0, 0]);
  }
  kit.add(sewnSeat, Mat.id(), thread);
  put(Shape.box(45.6, 10.4, 47, 2.6, 3), cloth, move(0, seat - 6.9, -1)); put(Shape.slab(44, 1.2, 46, 5), plastic, move(0, seat - 12.2, 0));

  // ---- hinges, armrests and levers ----
  for (const d of SIDES) {
    put(drum(4.7, 3.4, 4.5, 32), plastic, move(d * 27, seat - 1, -27), rz(-d * PI / 2)); put(drum(3.3, 1, 3.1, 28), soft, move(d * 28.9, seat - 1, -27), rz(-d * PI / 2));
    put(Shape.box(1.9, 7, 20, 0.7, 2), plastic, move(d * 25, seat - 6.8, -19));
    put(Shape.box(13.5, 1.8, 7, 0.5, 2), plastic, move(d * 23.5, seat - 13, -3)); put(Shape.box(3.2, 18, 5.6, 0.6, 2), soft, move(d * 28.6, seat - 5, -3));
    put(Shape.loft([[-1.4, 3.8, 6.2], [-0.9, 4.4, 7], [8, 4.5, 7.4], [14, 4.6, 8.4], [17.8, 4.9, 10], [18.4, 4.5, 9.6]].map(([y, w, l]) => ({ o: [d * 28.6, seat + y, -3], w, d: l, e: 6 })), undefined, undefined, 28), plastic);
    put(Shape.box(0.9, 2.6, 2.4, 0.3, 2), soft, move(d * 30.8, seat + 13, -3)); put(Shape.box(7, 1.7, 15, 0.6, 2), plastic, move(d * 29.4, seat + 18.9, -1.5));
    put(Shape.loft([[-1.6, 8, 23.6], [-1.3, 9.3, 25.2], [-0.3, 10, 26], [0.5, 9.9, 25.9], [1.1, 9.2, 25], [1.45, 7.4, 22.6], [1.6, 4, 17]].map(([y, w, l]) => ({ o: [0, y, 0], w, d: l, e: 2.7 }))), soft, move(d * 30, seat + 21, -0.5), ry(rad(d * -4)));
    put(drum(0.65, 14, 0.65, 10), plastic, move(d * 13.5, seat - 15, 5), rz(PI / 2));
    put(Shape.loft([[18.8, -14.9, 1.4], [21, -15.3, 3.2], [23.5, -16.8, 4.8], [25.4, -19.2, 5.2], [26.2, -21, 4.6], [26.5, -21.7, 3]].map(([x, y, w]) => ({ o: [d * x, seat + y, 5], a: [0, 0, 1], b: [d * 0.7, 0.7, 0], w, d: 1.1, e: 3 })), undefined, undefined, 16), plastic);
  }
  put(Shape.box(1.4, 2.3, 13, 0.5, 2), plastic, move(-26.4, seat - 5.2, -13), rx(rad(-7)));
  put(Shape.slab(38, 1.4, 32, 4), plastic, move(0, seat - 13.2, 0));
  put(Shape.loft([[-19, 10, 15], [-18.4, 12, 18], [-15, 15, 23], [-13.2, 17, 26]].map(([y, w, l]) => ({ o: [0, seat + y, 1], w, d: l, e: 5 })), undefined, undefined, 32), plastic);
  put(drum(3.1, 6.5, 3.4, 20), soft, move(0, seat - 17.4, 14), rx(rad(62)));

  // ---- gas column, five-star base and wheels ----
  const rise = seat - 17; put(drum(2.75, rise - 23), soft, move(0, (rise + 23) / 2, 0)); put(drum(3.4, 6.6, 3.15), plastic, move(0, 21.4, 0)); put(drum(4.1, 7.4, 3.7), plastic, move(0, 15.8, 0)); put(drum(5, 5.2, 4.4, 32), alu, move(0, 10.6, 0));
  const arm = kit.mesh(Shape.loft([[1.5, 6, 4.4, 10.9], [9, 4.9, 3.8, 10.8], [18, 4.2, 3, 10], [27, 3.7, 2.4, 9.2], [31.8, 3.4, 2.1, 8.7], [33.2, 2.4, 1.5, 8.6]].map(([x, w, d, y]) => ({ o: [x, y, 0], a: [0, 0, 1], b: [0, 1, 0], w, d, e: 3.4 })), undefined, undefined, 24));
  const tire = kit.mesh(drum(3, 2)), stem = kit.mesh(drum(0.8, 4, 0.8, 10)), fork = kit.mesh(Shape.box(1.3, 4.4, 4.2, 0.5, 2)), hood = kit.mesh(Shape.loft(steps(-1.3, 1.1, 9).map(t => ({ o: [0, 3 + 3.3 * cos(t), 3.3 * sin(t)], a: [1, 0, 0], b: [0, cos(t), sin(t)], w: 5.3, d: 0.5, e: 4 })), undefined, undefined, 12));
  [25, 140, 62, 205, 310].forEach((turn, i) => {
    const a = rad(90 + 72 * i), at = chain(move(31 * cos(a), 0, 31 * sin(a)), ry(rad(turn))), low = mul(at, move(0, 0, -1.4));
    put(arm, alu, ry(-a)); put(stem, plastic, at, move(0, 6.9, 0)); put(fork, plastic, low, move(0, 4.1, 0.2)); put(hood, plastic, low);
    for (const d of SIDES) put(tire, soft, low, move(d * 1.6, 3, 0), rz(PI / 2));
  });
  kit.label("Secretlab Omega 2020", 0, 130, -20);
};
