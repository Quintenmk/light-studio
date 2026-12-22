"use strict";
// Logitech StreamCam in graphite, clipped on a monitor. The origin is the monitor's top edge, in the middle of its front.
// options.drop: how far its cable hangs down behind the monitor, in cm
Products.camera = (kit, options = {}) => {
  const C = chain(move(0, 4.2, -0.8), rx(rad(5))), here = Mat.id(), drop = options.drop ?? 12; // it looks a little down
  const black = { base: hex("#2a2a2e"), rough: 0.5 }, soft = { base: hex("#27272b"), rough: 0.6 };
  const skin = (rings, e, around = 56) => Shape.loft(rings.map(([z, w, h]) => ({ o: [0, 0, z], w: h, d: w, e })), [0, -1, 0], [1, 0, 0], around); // outlines start at the bottom, so their seam is hidden

  // a picture around a skin: `turns` times around, one every `tile` cm along it
  const wrap = (s, around, turns, tile) => {
    const P = (r, k) => s.p.slice(3 * (r * around + k), 3 * (r * around + k) + 3), far = (a, b) => Math.hypot(...V.sub(a, b)); let v = 0;
    for (let r = 0; r < s.p.length / 3 / around; r++) {
      const l = [0]; for (let k = 1; k <= around; k++) l.push(l[k - 1] + far(P(r, k - 1), P(r, k % around)));
      if (r) v += far(P(r, around / 4), P(r - 1, around / 4));
      for (let k = 0; k < around; k++) { s.u[2 * (r * around + k)] = l[k] / l[around] * turns; s.u[2 * (r * around + k) + 1] = v / tile; }
    }
    return s;
  };
  const cable = (pts, r, n = 8) => { // a round cable through these points
    const P = i => pts[Math.max(0, Math.min(pts.length - 1, i))], q = []; let side = [0, 1, 0];
    for (let i = 0; i < pts.length - 1; i++) for (let k = i ? 1 : 0; k <= n; k++) {
      const t = k / n, [a, b, c, d] = [P(i - 1), P(i), P(i + 1), P(i + 2)];
      q.push([0, 1, 2].map(j => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t * t * t)));
    }
    return Shape.loft(q.map((o, i) => { const t = V.norm(V.sub(q[Math.min(i + 1, q.length - 1)], q[Math.max(i - 1, 0)])); side = V.norm(V.sub(side, t.map(v => v * V.dot(side, t)))); return { o, a: side, b: V.cross(t, side), w: 2 * r, d: 2 * r }; }), undefined, undefined, 12);
  };

  // body: widest at the front, narrower to the back, covered in a fabric-like matte skin
  const cloth = kit.text(64, 64, g => {
    g.fillStyle = "#29292d"; g.fillRect(0, 0, 64, 64);
    g.fillStyle = "#414147"; for (const [x, y] of [[0, 0], [32, 32]]) g.fillRect(x + 3, y + 5, 26, 22);
    g.fillStyle = "#36363b"; for (const [x, y] of [[32, 0], [0, 32]]) g.fillRect(x + 5, y + 3, 22, 26);
  });
  const body = skin([[-2.4, 3, 2.9], [-2.34, 3.5, 3.45], [-2.15, 3.9, 3.85], [-1.8, 4.15, 4.08], [-0.8, 4.45, 4.25], [0.4, 4.9, 4.42], [1.3, 5.4, 4.62], [1.8, 5.7, 4.76], [2.05, 5.8, 4.8], [2.2, 5.75, 4.75], [2.29, 5.6, 4.6], [2.32, 5.25, 4.25]], 4.2);
  kit.add(wrap(body, 56, 96, 0.19), C, { base: [1, 1, 1], picture: cloth, rough: 0.92 });

  // glossy glass face
  kit.add(skin([[2.1, 5.3, 4.3], [2.36, 5.3, 4.3], [2.42, 5.17, 4.17], [2.45, 4.9, 3.9], [2.46, 3.4, 2.7]], 4.2), C, { base: hex("#18181c"), rough: 0.12 });

  // round lens in the middle, with its rings
  for (const [r, z, color, rough, metal] of [[1.42, 2.49, "#36363c", 0.32, 0.35], [1.31, 2.51, "#131317", 0.14, 0], [0.98, 2.53, "#404047", 0.3, 0.5], [0.89, 2.55, "#101014", 0.12, 0], [0.6, 2.57, "#262a34", 0.25, 0.3]])
    kit.add(Shape.tube(r, 0.2), chain(C, move(0, 0, z - 0.1), rx(rad(90))), { base: hex(color), rough, metal });
  kit.add(Shape.ball(0.96, 0.96, 0.22), chain(C, move(0, 0, 2.56)), { base: hex("#1c2745"), rough: 0.08, metal: 0.3 });
  kit.add(Shape.ball(0.15, 0.15, 0.08), chain(C, move(0, 1.75, 2.45)), { base: [0.8, 0.8, 0.8], glow: [1.3, 1.4, 1.5], noShadow: true }); // tiny white light

  // smooth band of the holder around the body, the neck and its tilting joint
  kit.add(skin([[-0.78, 4.5, 4.28], [-0.7, 4.86, 4.66], [0.16, 5.16, 4.74], [0.24, 4.85, 4.44]], 4.2), C, { base: hex("#2d2d32"), rough: 0.38 });
  kit.add(Shape.box(3.4, 1.4, 1.5, 0.35), move(0, 1.4, -1.05), black);
  kit.add(Shape.tube(0.52, 3.8), chain(move(0, 1.38, -1.05), rz(rad(90))), black);

  // clip: plate on top, lip over the front, hinged foot with a rubber pad behind
  kit.add(Shape.box(5, 1, 3.4, 0.35), move(0, 0.5, -1.2), black);
  kit.add(Shape.box(5, 2.2, 0.44, 0.2), move(0, -0.1, 0.23), black);
  kit.add(Shape.tube(0.45, 4.7), chain(move(0, 0.44, -2.8), rz(rad(90))), black);
  kit.add(Shape.box(4.6, 4.3, 0.5, 0.22), move(0, -1.85, -2.8), black);
  kit.add(Shape.box(3.8, 1.5, 0.12, 0.05), move(0, -3, -2.56), { base: hex("#232326"), rough: 0.95 });

  // cable out of its left side, bending down behind the monitor
  kit.add(Shape.loft([[-1.9, 0.74], [-2.3, 0.7], [-2.62, 0.42]].map(([x, w]) => ({ o: [x, 4, -2.1], w, d: w })), [0, 1, 0], [0, 0, 1], 24), here, soft);
  kit.add(cable([[-2.45, 4, -2.1], [-2.8, 3.9, -2.25], [-3, 3.25, -2.85], [-2.95, 1.7, -3.65], [-2.8, -0.8, -4.1], [-2.6, -4.5, -4.3], [-2.5, -Math.max(6, drop), -4.5]], 0.17), here, soft);

  kit.label("Logitech StreamCam", 0, 9.5, 0);
};
