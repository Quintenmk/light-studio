"use strict";
// HyperX SoloCast without its stand, lying on its side: the mesh head to the right, the cable plug to the left.
Products.mic = (kit, options = {}) => {
  const H = 4.7, D = 4.8, E = 2.2, here = Mat.id(), turn = rad(10); // its front looks a little up
  const up = [0, Math.cos(turn), -Math.sin(turn)], front = [0, Math.sin(turn), Math.cos(turn)], down = [0, -1, 0], out = [0, 0, 1]; // outlines start at the bottom, so their seam is hidden
  const thin = x => 0.955 + 0.045 * Math.min(1, (x + 6.75) / 6.6), axis = x => H * thin(x) / 2; // a little slimmer towards the plug
  const ring = (x, inset) => ({ o: [x, axis(x), 0], w: (H - 2 * inset) * thin(x), d: (D - 2 * inset) * thin(x), e: E });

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
  // a piece that lies on the smooth body, from x0 to x1 and from angle t0 (lower) to t1 (higher)
  const patch = (x0, x1, t0, t1, lift, slant = 0) => {
    const s = { p: [], n: [], u: [], i: [] }, nx = 3, nt = 14;
    for (let i = 0; i <= nx; i++) for (let j = 0; j <= nt; j++) {
      const f = j / nt, t = t0 + (t1 - t0) * f, c = Math.cos(t), q = Math.sin(t), x = x0 + (x1 - x0) * i / nx + slant * (0.5 - f);
      const y = -Math.sign(c) * Math.abs(c) ** (2 / E) * H * thin(x) / 2, z = Math.sign(q) * Math.abs(q) ** (2 / E) * D * thin(x) / 2, g = 1 + lift / Math.hypot(y, z);
      s.p.push(x, axis(x) + y * g, z * g); s.u.push(1 - f, 1 - i / nx);
    }
    for (let i = 0; i < nx; i++) for (let j = 0; j < nt; j++) { const a = i * (nt + 1) + j, b = a + nt + 1; s.i.push(a, b, a + 1, b, b + 1, a + 1); }
    return Shape.smooth(s);
  };
  const cable = (pts, r, n = 8) => { // a round cable through these points, never lower than the desk
    const P = i => pts[Math.max(0, Math.min(pts.length - 1, i))], q = []; let side = [0, 1, 0];
    for (let i = 0; i < pts.length - 1; i++) for (let k = i ? 1 : 0; k <= n; k++) {
      const t = k / n, [a, b, c, d] = [P(i - 1), P(i), P(i + 1), P(i + 2)];
      const o = [0, 1, 2].map(j => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t * t * t)); o[1] = Math.max(r, o[1]); q.push(o);
    }
    return Shape.loft(q.map((o, i) => { const t = V.norm(V.sub(q[Math.min(i + 1, q.length - 1)], q[Math.max(i - 1, 0)])); side = V.norm(V.sub(side, t.map(v => v * V.dot(side, t)))); return { o, a: side, b: V.cross(t, side), w: 2 * r, d: 2 * r }; }), undefined, undefined, 12);
  };

  // smooth matte half, with a rounded left end
  const body = []; for (let k = 0; k <= 6; k++) { const t = k / 6 * Math.PI / 2; body.push(ring(-6.75 + 0.8 * (1 - Math.cos(t)), 0.8 * (1 - Math.sin(t)))); }
  body.push(ring(-3, 0), ring(0.1, 0)); kit.add(Shape.loft(body, down, out, 56), here, { base: hex("#2a2a2e"), rough: 0.5 });

  // thin smooth ring between the halves
  kit.add(Shape.loft([[-0.14, 4.68], [-0.1, 4.78], [0.16, 4.78], [0.2, 4.68]].map(([x, w]) => ({ o: [x, w / 2, 0], w, d: w + 0.1, e: E })), down, out, 56), here, { base: hex("#3c3c42"), rough: 0.28, metal: 0.4 });

  // woven mesh head with a round end
  const weave = kit.text(128, 128, g => {
    g.fillStyle = "#121215"; g.fillRect(0, 0, 128, 128);
    const thread = (x, y, w, h, flat) => { const c = flat ? g.createLinearGradient(0, y, 0, y + h) : g.createLinearGradient(x, 0, x + w, 0); [[0, "#222226"], [0.45, "#63636a"], [1, "#1f1f23"]].forEach(([a, b]) => c.addColorStop(a, b)); g.fillStyle = c; g.fillRect(x, y, w, h); };
    for (const y of [12, 76]) thread(0, y, 128, 40, true);
    for (const x of [12, 76]) thread(x, 0, 40, 128, false);
    thread(6, 76, 52, 40, true); thread(70, 12, 52, 40, true); // over and under
  });
  const head = [[0.12, 1], [2, 1], [3.9, 1]]; for (let k = 1; k <= 11; k++) { const t = k / 11 * rad(87); head.push([3.9 + 2.85 * Math.sin(t) ** 0.87, Math.cos(t) ** 0.87]); }
  kit.add(wrap(Shape.loft(head.map(([x, f]) => ({ o: [x, H / 2, 0], w: H * f, d: D * f, e: E })), down, out, 64), 64, 38, 0.4), here, { base: [1, 1, 1], picture: weave, rough: 0.5, metal: 0.45 });

  // status light in its slot, slanted like the logo; it is red on its own
  const mid = Math.PI / 2 + turn;
  kit.add(patch(-0.63, -0.25, mid - rad(13.5), mid + rad(13.5), 0.012, 0.14), here, { base: hex("#131316"), rough: 0.3, noShadow: true });
  kit.add(patch(-0.565, -0.315, mid - rad(12), mid + rad(12), 0.032, 0.14), here, { base: [0.2, 0.01, 0.01], glow: [5, 0.5, 0.2], rough: 0.4, noShadow: true });

  // HX mark, upright when the microphone stands
  const mark = kit.text(320, 192, g => {
    const piece = pts => { g.beginPath(); pts.forEach(([x, y], i) => i ? g.lineTo(x + (172 - y) * 0.24, y) : g.moveTo(x + (172 - y) * 0.24, y)); g.closePath(); g.fill(); }; g.fillStyle = "#fff";
    piece([[18, 20], [52, 20], [52, 80], [98, 80], [98, 20], [132, 20], [132, 172], [98, 172], [98, 110], [52, 110], [52, 172], [18, 172]]);
    piece([[142, 20], [182, 20], [270, 172], [230, 172]]); piece([[230, 20], [270, 20], [182, 172], [142, 172]]);
  });
  kit.add(patch(-4.5, -3.3, mid - rad(22), mid + rad(22), 0.02), here, { base: hex("#6e6e75"), picture: mark, cut: true, rough: 0.45, noShadow: true });

  // USB-C port, the golden metal of the plug, its black grip and the cable
  const y = axis(-6.75), plug = (list, e, look) => kit.add(Shape.loft(list.map(([x, w, d]) => ({ o: [x, y, 0], w, d, e })), up, front, 28), here, look), black = { base: hex("#26262a"), rough: 0.55 };
  plug([[-6.7, 1.3, 0.7], [-6.77, 1.3, 0.7]], 4, { base: hex("#141417"), rough: 0.3 });
  plug([[-6.6, 1.05, 0.46], [-7.24, 1.05, 0.46]], 4, { base: hex("#e6a23a"), rough: 0.32, metal: 0.55 });
  plug([[-7.16, 1.04, 0.58], [-7.23, 1.2, 0.74], [-8.3, 1.2, 0.74], [-8.62, 1, 0.66], [-8.74, 0.7, 0.52]], 3.5, black);
  plug([[-8.65, 0.58, 0.52], [-9.05, 0.5, 0.46], [-9.4, 0.4, 0.4]], 2, black);
  kit.add(cable([[-9.2, y, 0], [-10.4, 1.95, -0.1], [-11.6, 1, -0.8], [-12.3, 0.22, -2.4], [-12.1, 0.19, -4.8], [-11.2, 0.19, -7.6], [-10.5, 0.19, -10.8]], 0.19), here, { base: hex("#27272b"), rough: 0.6 });

  kit.label("HyperX SoloCast", 0, 7, 0);
};
