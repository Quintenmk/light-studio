// AOC 27 inch curved gaming monitor, 61.2 x 36.7 panel on its V stand. Origin: the desk point below the middle of the screen surface.
// options: bottom (lowest edge of the panel), picture (a name in screens.js), label
"use strict";
Products.monitor = (kit, options = {}) => {
  const R = 180, bottom = options.bottom ?? 15.2, mid = bottom + 18.35, up = move(0, mid, 0), back = -11, red = hex("#7a2a22");
  const shell = { base: hex("#2a2a2e"), rough: 0.55 }, plastic = { base: hex("#2d2d32"), rough: 0.5 }, frame = { base: hex("#26262a"), rough: 0.42 }, accent = { base: red, rough: 0.42 };

  // ---- helpers: flat pieces between four corners (bottom left, bottom right, top right, top left as you look at them) ----
  const patch = (a, b, c, d, nx = 1, ny = 1) => {
    const n = V.norm(V.cross(V.sub(c, a), V.sub(d, b))), s = { p: [], n: [], u: [], i: [] };
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
      const u = i / nx, t = j / ny, q = j * (nx + 1) + i; s.n.push(...n); s.u.push(u, 1 - t);
      s.p.push(...[0, 1, 2].map(k => (a[k] * (1 - u) + b[k] * u) * (1 - t) + (d[k] * (1 - u) + c[k] * u) * t));
      if (i < nx && j < ny) s.i.push(q, q + 1, q + nx + 2, q, q + nx + 2, q + nx + 1);
    }
    return s;
  };
  const join = list => { const o = { p: [], n: [], u: [], i: [] }; for (const s of list) { const f = o.p.length / 3; for (const k of ["p", "n", "u"]) for (const v of s[k]) o[k].push(v); for (const v of s.i) o.i.push(v + f); } return o; };
  const put = (s, x, y, z) => { for (let i = 0; i < s.p.length; i += 3) { s.p[i] += x; s.p[i + 1] += y; s.p[i + 2] += z; } return s; };
  const lerp = (a, b, f) => a.map((v, k) => v + (b[k] - v) * f);
  const facets = rings => { // a solid with crisp flat sides over outlines with the same number of points
    const all = [], N = rings[0].length, middle = r => r.reduce((m, p) => m.map((v, k) => v + p[k] / r.length), [0, 0, 0]), heart = middle(rings.map(middle));
    for (let r = 0; r < rings.length - 1; r++) for (let k = 0; k < N; k++) all.push(patch(rings[r][k], rings[r][(k + 1) % N], rings[r + 1][(k + 1) % N], rings[r + 1][k]));
    for (const r of [rings[0], rings[rings.length - 1]]) { const m = middle(r); r.forEach((p, k) => all.push(patch(m, p, r[(k + 1) % N], m))); }
    for (const s of all) if (V.dot(s.n, V.sub(s.p.slice(3, 6), heart)) < 0) s.n = s.n.map(v => -v);
    return join(all);
  };

  // ---- front: rim, thin frame, black border, curved picture, bottom bezel ----
  const buttons = [0, 1, 2, 3, 4].map(k => put(Shape.box(1.1, 0.4, 0.6, 0.1, 2), 18.6 + k * 1.7, -18.32, -0.6));
  kit.add(Shape.bend(join([put(Shape.box(61.2, 36.7, 1.44, 0.3, 3, 24), 0, 0, -0.78), ...buttons]), R), up, shell);
  kit.add(Shape.bend(join([
    put(Shape.box(61.2, 0.26, 0.5, 0.08, 2, 24), 0, 18.22, -0.12), put(Shape.box(0.26, 34.7, 0.5, 0.08, 2), -30.47, 0.9, -0.12), put(Shape.box(0.26, 34.7, 0.5, 0.08, 2), 30.47, 0.9, -0.12),
    put(Shape.box(61.2, 2, 0.6, 0.14, 3, 24), 0, -17.35, -0.1)]), R), up, frame);
  const curved = (w, h, y, z) => Shape.bend(patch([-w / 2, y - h / 2, z], [w / 2, y - h / 2, z], [w / 2, y + h / 2, z], [-w / 2, y + h / 2, z], 32), R);
  kit.add(curved(60.9, 34.6, 0.9, -0.03), up, { base: hex("#121214"), rough: 0.3 });
  const calm = (g, w, h) => { // dusk over quiet hills
    const sky = g.createLinearGradient(0, 0, 0, h); [[0, "#0e1730"], [0.45, "#2f4270"], [0.72, "#a0788a"], [0.9, "#e0a582"]].forEach(([at, c]) => sky.addColorStop(at, c)); g.fillStyle = sky; g.fillRect(0, 0, w, h);
    g.fillStyle = "#f3e7d3"; g.beginPath(); g.arc(w * 0.7, h * 0.3, h * 0.045, 0, 7); g.fill();
    [["#5d5a80", 0.7, 0.06, 5], ["#39406a", 0.79, 0.05, 7.5], ["#1b2140", 0.89, 0.04, 6]].forEach(([c, y, a, f], k) => { g.fillStyle = c; g.beginPath(); g.moveTo(0, h); for (let i = 0; i <= 80; i++) g.lineTo(i / 80 * w, h * (y + a * Math.sin(i / 80 * f + k * 2) + a * 0.35 * Math.sin(i / 80 * f * 2.7 + k))); g.lineTo(w, h); g.fill(); });
  };
  kit.shine([0, mid + 1, 6], (SCREENS.light[options.picture] || [0.13, 0.12, 0.16]).map(v => v * 3600), [0, -0.2, 0.98, 1.2]); // the picture lights what is in front of it
  kit.add(curved(59.8, 34, 1, 0), up, { base: [0, 0, 0], rough: 0.4, glow: [0.75, 0.75, 0.75], noShadow: true, picture: kit.text(1280, 728, SCREENS[options.picture] || calm) });

  const letters = (g, w, h) => { // the AOC logo: an A without its bar, a square O and C
    g.scale(w / 283, h / 108); g.translate(4, 4); g.fillStyle = g.strokeStyle = "#fff"; g.lineWidth = 25;
    g.beginPath(); [[0, 100], [23, 9], [33, 0], [56, 0], [66, 9], [89, 100], [62, 100], [44.5, 30], [27, 100]].forEach(([x, y], k) => k ? g.lineTo(x, y) : g.moveTo(x, y)); g.fill();
    g.beginPath(); g.moveTo(139, 12.5); g.arcTo(168.5, 12.5, 168.5, 50, 24); g.arcTo(168.5, 87.5, 139, 87.5, 24); g.arcTo(109.5, 87.5, 109.5, 50, 24); g.arcTo(109.5, 12.5, 139, 12.5, 24); g.closePath(); g.stroke();
    g.beginPath(); g.moveTo(275, 12.5); g.arcTo(202.5, 12.5, 202.5, 50, 24); g.arcTo(202.5, 87.5, 240, 87.5, 24); g.lineTo(275, 87.5); g.stroke();
  }, logo = kit.text(566, 216, letters);
  kit.add(Shape.sheet(2.2, 0.84), chain(up, move(0, -17.35, 0.22)), { base: hex("#b9babf"), rough: 0.4, picture: logo, cut: true, noShadow: true });
  kit.add(Shape.bend(put(Shape.box(0.42, 0.13, 0.1, 0.04, 2), 16.4, -17.9, 0.2), R), up, { base: hex("#d8d8dc"), glow: [1.5, 1.5, 1.6], noShadow: true });

  // ---- back: four flat sides rising to a middle block, dark red lines along the folds ----
  const E = [30.3, 18.05, -1.45], B = [11.2, 8.5, -5.6], low = -8.1; // the edge, the block's corner, the block's lower side
  const corner = (x, y) => [x * E[0], y * E[1], E[2]], block = (x, y) => [x * B[0], y > 0 ? B[1] : low, B[2]], inner = (x, y) => [x * (B[0] - 0.78), (y > 0 ? B[1] : low) + y * 0.8, B[2] + (y > 0 ? 0.5 : 0.65)];
  const skin = [patch(block(1, -1), block(-1, -1), block(-1, 1), block(1, 1), 10), patch(inner(1, 1), inner(-1, 1), corner(-1, 1), corner(1, 1), 24, 3), patch(corner(1, -1), corner(-1, -1), inner(-1, -1), inner(1, -1), 24, 3),
    patch(block(1, 1), block(-1, 1), inner(-1, 1), inner(1, 1), 10), patch(inner(1, -1), inner(-1, -1), block(-1, -1), block(1, -1), 10),
    patch(corner(1, -1), block(1, -1), block(1, 1), corner(1, 1), 10, 3), patch(block(-1, -1), corner(-1, -1), corner(-1, 1), block(-1, 1), 10, 3)], lines = [];
  for (const x of [-1, 1]) for (const y of [-1, 1]) {
    const c = corner(x, y), a = f => lerp(c, block(x, y), f), b = f => lerp(c, inner(x, y), f), s = patch(a(0.2), a(1), b(1), b(0.2), 8), t = patch(c, a(0.2), b(0.2), c, 2);
    for (const q of [s, t]) if (q.n[2] > 0) q.n = q.n.map(v => -v); lines.push(s); skin.push(t);
  }
  kit.add(Shape.bend(join(skin), R), up, shell); kit.add(Shape.bend(join(lines), R), up, accent);
  const high = (y, off = 0.04) => { const a = inner(1, 1); return E[2] + (a[2] - E[2]) * (E[1] - y) / (E[1] - a[1]) - off; }; // how far back the upper side is at this height
  const deep = (y, off = 0.04) => { const a = inner(1, -1); return E[2] + (a[2] - E[2]) * (E[1] + y) / (E[1] + a[1]) - off; };
  const behind = (w, y0, y1, z, x = 0) => Shape.bend(patch([x + w / 2, y0, z(y0)], [x - w / 2, y0, z(y0)], [x - w / 2, y1, z(y1)], [x + w / 2, y1, z(y1)], 8), R); // a picture you read from behind
  kit.add(behind(6.9, 13.25, 15.88, high), up, { base: hex("#85868b"), rough: 0.45, picture: logo, cut: true, noShadow: true });
  const vents = []; for (const side of [1, -1]) for (let k = 0; k < 20; k++) { // slats leaning away from the middle, like a V
    const x = 0.42 + k * 0.53, y0 = 9.55 + x * 0.025, y1 = y0 + 1.05, P = (v, y) => [side * v, y, high(y, 0.03)]; vents.push(patch(P(x - 0.02, y0), P(x + 0.26, y0), P(x + 0.72, y1), P(x + 0.44, y1)));
  }
  kit.add(Shape.bend(join(vents), R), up, { base: hex("#0c0c0e"), rough: 0.9, noShadow: true });
  kit.add(behind(8.6, -15.6, -11.6, deep, 0.2), up, { base: hex("#8f9095"), rough: 0.6, cut: true, noShadow: true, picture: kit.text(688, 320, (g, w) => { // the small print
    g.fillStyle = "#fff"; g.font = "bold 44px Arial"; g.fillText("AOC", 6, 48); g.fillText("HDMI", 190, 118); g.font = "bold 50px Arial"; g.fillText("CE", 190, 230);
    for (let k = 0; k < 7; k++) g.fillRect(350, 14 + k * 18, w - 380 - (k * 47) % 110, 6); for (let k = 0; k < 5; k++) g.fillRect(10, 100 + k * 20, 120 - (k * 31) % 50, 6);
  }) });
  kit.add(behind(4.1, -15.3, -13.4, y => deep(y, 0.07), -1.9), up, { base: hex("#d5d5d2"), rough: 0.6, noShadow: true, picture: kit.text(328, 152, (g, w, h) => { // the white sticker
    g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); g.fillStyle = "#222"; g.font = "bold 24px Arial"; g.fillText("AOC 27G1G4", 14, 32); for (let k = 0; k < 46; k++) g.fillRect(14 + k * 6.5, 50, 1.5 + (k * 7) % 4, 60); g.fillRect(14, 124, 200, 7);
  }) });
  kit.add(join([-6.4, -3.4, 0.2, 3.6].map(x => put(Shape.box(1.9, 0.6, 0.35, 0.08, 2), x, low - 0.42, -5.25))), up, { base: hex("#101012"), rough: 0.35, metal: 0.3 }); // sockets

  // ---- the arm, the upright and the foot ----
  const arm = mid + 0.7, tall = Math.max(40, arm + 3.2);
  kit.add(Shape.box(9.6, 15.2, 0.9, 0.25, 3), chain(up, move(0, 0.1, -5.55)), plastic); kit.add(Shape.box(1.7, 0.8, 0.6, 0.15, 3), chain(up, move(0, -6.3, -6.05)), frame);
  kit.add(facets([[-5.8, 7.4, 5.6], [-6.7, 7.2, 5.4], [-7.4, 4.7, 4.4], [-9.9, 4.7, 4.4]].map(([z, w, h]) => { const x = w / 2, y = h / 2, c = 1.1; return [[x, y - c], [x - c, y], [c - x, y], [-x, y - c], [-x, c - y], [c - x, -y], [x - c, -y], [x, c - y]].map(p => [p[0], arm + p[1], z]); })), Mat.id(), frame);
  // The upright, as in the photo from behind: a sunken face between two raised edges. m: half the width of that face, s: how much slimmer all of it is
  const cut = (y, m, s = 0) => [[2.55 - s, 1.3], [s - 2.55, 1.3], [s - 2.8, 1.05], [s - 3.2, s - 0.95], [s - 2.85, s - 1.3], [-m, -0.9], [m, -0.9], [2.85 - s, s - 1.3], [3.2 - s, s - 0.95], [2.8 - s, 1.05]].map(([x, z]) => [x, y, back + z]);
  kit.add(facets([cut(1.3, 2.35), cut(6.2, 2.35), cut(7.6, 0.95), cut(14.2, 0.95), cut(15.7, 2.35), cut(tall - 4.7, 2.35), cut(tall - 4.4, 2.35, 0.38), cut(tall - 0.25, 2.35, 0.38), cut(tall, 2.1, 0.6)]), Mat.id(), plastic);
  const edge = (side, y0, y1) => { const P = (f, y) => [side * (2.838 - 0.5 * f), y, back - 1.316 + 0.4 * f]; return patch(P(0.05, y0), P(0.95, y0), P(0.95, y1), P(0.05, y1)); }; // thin red lines on the inner slopes
  kit.add(join([-1, 1].flatMap(s => [edge(s, 1.5, 6.15), edge(s, 15.75, tall - 4.72)])), Mat.id(), accent);
  kit.add(Shape.tube(4.7, 1.55), move(0, 0.775, back), plastic); kit.add(Shape.arc(3.75, 0.08, 0, 2 * Math.PI), move(0, 1.55, back), accent);
  const leg = (turn, list) => { const s = Math.sin(rad(turn)), c = Math.cos(rad(turn)); return facets(list.map(([far, w, h]) => [[-0.5, 0], [-0.5, 0.5], [-0.16, 1], [0.16, 1], [0.5, 0.5], [0.5, 0]].map(([a, y]) => [s * far + c * a * w, y * h, back + c * far - s * a * w]))); };
  const long = [[2.5, 4.6, 1.48], [7, 3.7, 1.48], [27.7, 1.8, 0.85], [28.2, 1.4, 0.65]], short = [[2, 5.2, 1.48], [5, 4.8, 1.48], [7.3, 2.7, 0.95], [7.7, 2, 0.7]]; // from the middle of the upright, measured in two photos
  kit.add(join([leg(48, long), leg(-48, long), leg(132, short), leg(-132, short)]), Mat.id(), plastic);
  if (options.label !== false) kit.label("AOC 27G1G4", 0, bottom + 39.5, 0);
};
