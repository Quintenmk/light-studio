"use strict";
// Razer Basilisk V3, wired, black. The body is one skin; every button, panel and shell is a thin plate that follows it.
Products.mouse = (kit, options = {}) => {
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)), mix = (a, b, k) => a + (b - a) * k, ease = (a, b, v) => { const k = clamp((v - a) / (b - a)); return k * k * (3 - 2 * k); };
  const curve = keys => { // a smooth line through [z, value] points, never past them
    const n = keys.length, d = keys.slice(1).map((k, i) => (k[1] - keys[i][1]) / (k[0] - keys[i][0])), m = keys.map((k, i) => i === 0 ? d[0] : i === n - 1 ? d[n - 2] : d[i - 1] * d[i] <= 0 ? 0 : 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]));
    return z => { z = clamp(z, keys[0][0], keys[n - 1][0]); let i = 0; while (i < n - 2 && z > keys[i + 1][0]) i++; const h = keys[i + 1][0] - keys[i][0], t = (z - keys[i][0]) / h, u = 1 - t;
      return keys[i][1] * u * u * (1 + 2 * t) + keys[i + 1][1] * t * t * (3 - 2 * t) + h * t * u * (m[i] * u - m[i + 1] * t); };
  };
  const bez = (p, q, r, s, t) => { const u = 1 - t; return [0, 1].map(i => u * u * u * p[i] + 3 * u * u * t * q[i] + 3 * u * t * t * r[i] + t * t * t * s[i]); };

  // ---- the shape of the hand rest, from the nose (-z) to the palm (+z) ----
  const LOW = 0.08, MID = 0.28;
  const right = curve([[-6.6, 2.8], [-5.2, 3.15], [-3, 3.2], [-1, 3.12], [1, 3.36], [3, 3.68], [4.6, 3.72], [6.4, 3.6]]);
  const left = curve([[-6.6, -2.3], [-5.2, -2.65], [-3, -2.6], [-1, -2.38], [0.8, -2.42], [3, -2.75], [4.6, -2.85], [6.4, -2.75]]);
  const wing = curve([[-4.2, 0], [-3, 0.16], [-1.8, 0.68], [-0.4, 1.08], [0.8, 1.2], [2.2, 1.02], [3.6, 0.58], [5, 0.16], [6.4, 0]]);
  const high = curve([[-6.6, 1.75], [-5.5, 2.15], [-4, 2.75], [-2, 3.45], [0, 3.94], [1.3, 4.07], [2.6, 3.95], [4, 3.42], [5.2, 2.57], [6, 1.7], [6.4, 0.98]]);
  const edge = curve([[-6.6, 1.1], [-4, 1.62], [-2, 1.95], [0, 2.15], [2, 2.08], [4, 1.55], [5.5, 0.98], [6.4, 0.7]]); // where the side turns into the top
  const skin = (a, z, free) => { // a: 0 low on the right, 0.22 to 0.72 over the top, 1 low on the left; free: without the round nose
    const R = right(z), L = left(z), c = (R + L) / 2, mid = ease(-6, -3, z) * (1 - ease(3.4, 5.8, z)), e = edge(z), eL = e + 0.25 * mid; let x, y;
    if (a < 0.22) { const s = 1 - a / 0.22; y = mix(e, LOW, s); x = R - 0.2 * mid * (1 - Math.cos(2 * Math.PI * s)) / 2 + 0.04 * s * s; }
    else if (a < 0.72) {
      const t = (a - 0.22) / 0.5 * Math.PI, k = Math.cos(t), up = Math.max(0, Math.sin(t)), q = Math.sign(k) * Math.abs(k) ** 0.86, low = mix(e, eL, (1 - k) / 2);
      x = c + (R - L) / 2 * q; y = low + (high(z) - low) * up ** 0.86 - 0.2 * q * up - 0.1 * Math.exp(-(((Math.abs(q) - 0.55) / 0.24) ** 2)) * (1 - ease(-4, 0, z)); // a little lower on the right, and hollow under the fingers
    } else {
      const s = (a - 0.72) / 0.28, w = wing(z), l = L + 0.24 * mid, o = 0.1 * clamp(w / 0.6), y1 = mix(LOW, eL, 0.55), y2 = mix(LOW, eL, 0.3);
      [x, y] = s < 0.45 ? bez([L, eL], [L, mix(eL, y1, 0.5)], [l, mix(eL, y1, 0.6)], [l, y1], s / 0.45)
        : s < 0.85 ? bez([l, y1], [l, mix(y1, y2, 0.75)], [mix(l, L - w, 0.5), y2 + 0.1], [L - w, y2], (s - 0.45) / 0.4)
          : bez([L - w, y2], [L - w - o, y2 - 0.04], [L - w - o * 0.9, mix(LOW, y2, 0.4)], [L - w - o * 0.4, LOW], (s - 0.85) / 0.15);
    }
    const f = (free ? 1 : (1 - clamp((-4.9 - z) / 1.5) ** 3.2) ** (1 / 3.2)) * (1 - clamp((z - 1.8) / 4.6) ** 2.4) ** (1 / 2.4);
    return [c + (x - c) * f, y, free ? z : z + 0.5 * ease(-4.6, -6.3, z) * (1 - clamp(y / 1.7))];
  };
  const out = (a, z, free) => { z = Math.min(z, 6.3); return V.norm(V.cross(V.sub(skin(clamp(a + 0.004), z, free), skin(clamp(a - 0.004), z, free)), V.sub(skin(a, z + 0.02, free), skin(a, z - 0.02, free)))); };
  const over = (x, z) => { let a = 0.22, b = 0.72; for (let k = 0; k < 16; k++) { const m = (a + b) / 2; if (skin(m, z, true)[0] > x) a = m; else b = m; } return (a + b) / 2; }; // the place on top above x, z
  const raised = (a, z, h, free) => { const n = out(a, z, free); return skin(a, z, free).map((v, i) => v + n[i] * h); };

  // ---- a plate on the skin. where(s, t) with s and t from -1 to 1 gives its place; hs and ht are half its size in cm ----
  const plate = (where, hs, ht, { lift = 0.14, deep = 0.12, corner = [0.2, 0.2], roll = 0.06, inner = 7, free = false } = {}) => {
    const spots = [[1, 1, 1], [-1, 1, 1], [-1, -1, 0], [1, -1, 0]].map(([x, y, end], q) => { const rs = Math.min(0.95, corner[end] / hs), rt = Math.min(0.95, corner[end] / ht); return [0, 1, 2, 3, 4, 5].map(k => { const t = (q + k / 5) * Math.PI / 2; return [x * (1 - rs) + Math.cos(t) * rs, y * (1 - rt) + Math.sin(t) * rt]; }); }), o = [];
    spots.forEach((c, q) => { o.push(...c); const A = c[5], B = spots[(q + 1) % 4][0], n = Math.max(3, Math.round((q % 2 ? ht : hs) * 2 / 0.34)); for (let k = 1; k < n; k++) o.push([mix(A[0], B[0], k / n), mix(A[1], B[1], k / n)]); });
    const rows = [[0, -deep, 0], [0, -deep, 1], [0, lift - roll, 1], [0.3 * roll, lift - 0.3 * roll, 1], [roll, lift, 1], [2.2 * roll, lift, 1]], s = { p: [], n: [], u: [], i: [] }, N = o.length; for (let k = 1; k <= inner; k++) rows.push([2.2 * roll, lift, 1 - k / inner]);
    for (const [inset, h, g] of rows) for (const q of o) { const x = q[0] * (1 - inset / hs) * g, y = q[1] * (1 - inset / ht) * g; s.p.push(...raised(...where(x, y), h, free)); s.u.push((x + 1) / 2, (y + 1) / 2); }
    for (let r = 0; r < rows.length - 1; r++) for (let k = 0; k < N; k++) { const a = r * N + k, b = r * N + (k + 1) % N; s.i.push(a, b, a + N, b, b + N, a + N); }
    return Shape.smooth(s);
  };

  const under = { base: hex("#19191c"), rough: 0.6 }, shell = { base: hex("#2d2d32"), rough: 0.5 }, satin = { base: hex("#323238"), rough: 0.32 }, gloss = { base: hex("#2a2a2f"), rough: 0.12 }, here = Mat.id();

  // ---- the body, its feet and the light around it ----
  const steps = 76, around = 64, zs = [...Array(steps + 1).keys()].map(k => -6.4 * Math.cos(k / steps * Math.PI)), body = { p: [], n: [], u: [], i: [] };
  for (const z of zs) for (let k = 0; k <= around; k++) { body.p.push(...skin(k / around, z)); body.u.push(0, 0); }
  for (let r = 0; r < steps; r++) for (let k = 0; k <= around; k++) { const N = around + 1, a = r * N + k, b = r * N + (k + 1) % N; body.i.push(a, b, a + N, b, b + N, a + N); }
  kit.add(Shape.smooth(body), here, under);
  for (const [w, d, x, z] of [[3, 0.9, 0.3, -4.7], [3.6, 1.1, 0.35, 4.5]]) kit.add(Shape.slab(w, 0.1, d, 0.4), move(x, 0.05, z), { base: hex("#8f8f92"), rough: 0.4 });
  const line = [...zs.map(z => skin(0, z)), ...zs.slice(1, -1).reverse().map(z => skin(1, z))], N = line.length, band = { p: [], n: [], u: [], i: [] };
  line.forEach((p, k) => { const a = line[(k + N - 1) % N], b = line[(k + 1) % N], l = Math.hypot(b[0] - a[0], b[2] - a[2]) || 1, n = [(b[2] - a[2]) / l, (a[0] - b[0]) / l]; for (const [o, y] of [[-0.12, 0], [0.04, 0], [0.075, 0.05], [0.075, 0.2], [0.04, 0.25], [-0.12, 0.25]]) { band.p.push(p[0] + n[0] * o, LOW + y, p[2] + n[1] * o); band.u.push(0, 0); } });
  for (let k = 0; k < N; k++) for (let j = 0; j < 6; j++) { const a = k * 6 + j, b = k * 6 + (j + 1) % 6, c = (k + 1) % N * 6; band.i.push(a, b, c + j, b, c + (j + 1) % 6, c + j); }
  kit.glow(Shape.smooth(band), here, 1.2); kit.lamp([4.6, 0.7, 0.6], 26); kit.lamp([-4.7, 0.7, 0.6], 26);

  // ---- the two big buttons and the palm; the glossy lines run under them and drop to the desk at the back ----
  const rim = (a, b, z) => { for (let k = 0; k < 14; k++) { const m = (a + b) / 2; if (skin(m, z)[1] < 0.42) a = m; else b = m; } return b; }; // just above the light
  const seam = x => -0.5 + 0.9 * clamp((Math.abs(x - MID) - 0.6) / 2.4) ** 1.5, dropR = z => mix(0.2, rim(0, 0.22, z), ease(0.6, 3.6, z)), dropL = z => mix(0.737, rim(1, 0.72, z), ease(2.2, 5, z));
  for (const side of [1, -1]) kit.add(plate((s, t) => { const k = (s + 1) / 2, far = side > 0 ? 0.205 : 0.737, z = mix(-6.49 + 0.4 * k * k, seam(skin(mix(over(MID + side * 0.6, 0), far, k), 0, true)[0]), (t + 1) / 2); return [mix(over(MID + side * 0.6, z), far, k), z]; }, 1.55, 3.05, { deep: 0.3, corner: [0.6, 0.14], free: true }), here, shell);
  kit.add(plate((s, t) => { const k = (s + 1) / 2, z = mix(seam(skin(mix(0.2, 0.737, k), 0)[0]) + 0.08, 6.4, (t + 1) / 2); return [mix(dropR(z), dropL(z), k), z]; }, 4.1, 3.4, { corner: [0.14, 0.01], inner: 11 }), here, shell);
  const ribbon = (a, from, to) => Shape.loft([...Array(49).keys()].map(k => { const z = mix(from, to, k / 48), n = out(a(z), z), p = raised(a(z), z, 0.05), q = raised(a(z + 0.03), z + 0.03, 0.05); return { o: p, a: n, b: V.norm(V.cross(V.sub(q, p), n)), w: 0.16, d: 0.17, e: 3 }; }), undefined, undefined, 12);
  kit.add(ribbon(z => dropR(z) - 0.014, -5.3, 3.5), here, gloss); kit.add(ribbon(z => dropL(z) + 0.01, -5.3, 4.9), here, gloss);

  // ---- the rubber sides ----
  const grip = (w, l) => kit.text(Math.round(w * 72), Math.round(l * 72), (g, W, H) => { g.fillStyle = "#8c8c8c"; g.fillRect(0, 0, W, H); g.fillStyle = "#fff"; const d = 15; for (let r = 0; r * d * 0.8 < H + d; r++) for (let x = r % 2 * d / 2; x < W + d; x += d) { const y = r * d * 0.8; g.beginPath(); g.moveTo(x - 5, y + 4); g.lineTo(x, y - 5); g.lineTo(x + 5, y + 4); g.closePath(); g.fill(); } });
  const side = (lo, hi, z0, z1) => (s, t) => { const z = mix(z0, z1, (t + 1) / 2), a = lo(z); return [mix(a, Math.max(a + 0.012, hi(z)), (s + 1) / 2), z]; };
  kit.add(plate(side(() => 0.05, z => Math.min(0.168, dropR(z) - 0.035), -5.2, 2.3), 0.55, 3.75, { lift: 0.07, corner: [0.4, 0.2], roll: 0.04 }), here, { base: hex("#3a3a40"), rough: 0.9, picture: grip(1.1, 7.5) });
  kit.add(plate(side(z => Math.min(0.94, Math.max(0.828, dropL(z) + 0.03)), () => 0.952, -3.1, 3.9), 0.95, 3.5, { lift: 0.06, corner: [0.5, 0.25], roll: 0.04 }), here, { base: hex("#3a3a40"), rough: 0.9, picture: grip(1.9, 7) });

  // ---- two thumb buttons and the paddle in front of them ----
  for (const [a, b] of [[-2.2, 0.02], [0.16, 2.35]]) kit.add(plate(side(() => 0.756, () => 0.82, a, b), 0.27, (b - a) / 2, { lift: 0.2, corner: [0.2, 0.2], roll: 0.09, inner: 4 }), here, satin);
  const foot = skin(0.8, -3.5), n = out(0.8, -3.5), up = V.norm(V.cross(n, [0, 0, 1]));
  kit.add(Shape.loft([[-0.2, 1.25, 0.5, 0], [0.22, 1.25, 0.48, 0], [0.42, 1.05, 0.4, -0.06], [0.52, 0.75, 0.26, -0.1]].map(([h, w, d, z]) => ({ o: foot.map((v, i) => v + n[i] * h + (i === 2 ? z : 0)), w, d, e: 3 })), [0, 0, 1], up, 24), here, satin);

  // ---- the middle: a strip, the wheel in its slot with two lit rings, and the small button behind it ----
  const middle = (w, z0, z1) => (s, t) => { const z = mix(z0, z1, (t + 1) / 2); return [over(MID + s * w, z), z]; };
  kit.add(plate(middle(0.56, -6.05, -0.44), 0.56, 2.8, { lift: 0.03, corner: [0.3, 0.05], roll: 0.02, free: true }), here, { base: hex("#26262a"), rough: 0.35 });
  kit.add(plate(middle(0.46, -4.7, -1.95), 0.46, 1.4, { lift: 0.05, corner: [0.2, 0.2], roll: 0.015, free: true }), here, { base: hex("#0d0d0f"), rough: 0.7 });
  kit.add(plate(middle(0.3, -1.72, -0.72), 0.3, 0.5, { lift: 0.17, corner: [0.16, 0.16], roll: 0.07, inner: 3, free: true }), here, satin);
  const wheel = chain(move(MID, skin(over(MID, -3.35), -3.35, true)[1] + 0.55 - 1.2, -3.35), rz(rad(90))), teeth = [...Array(128).keys()].map(k => { const t = k / 128 * 2 * Math.PI, r = k % 4 < 2 ? 1.2 : 1.13; return [Math.cos(t) * r, Math.sin(t) * r]; });
  kit.add(Shape.tube(1.13, 0.74), wheel, satin); kit.add(Shape.extrude(teeth, 0.42, 0, 0.04), chain(wheel, move(0, -0.21, 0)), { base: hex("#85858c"), rough: 0.36, metal: 0.8 });
  const ring = kit.mesh(Shape.arc(1.155, 0.05, 0, 2 * Math.PI)); for (const y of [-0.265, 0.265]) kit.glow(ring, chain(wheel, move(0, y, 0)), 1.2);

  // ---- the three snakes on the palm: a picture on a sheet that follows the curve, just above it ----
  const snakes = kit.text(256, 256, g => {
    g.translate(128, 134); g.lineJoin = "round";
    for (let k = 0; k < 3; k++) {
      const snake = () => { g.beginPath(); g.moveTo(-6, 14); g.bezierCurveTo(-60, 4, -64, -66, -16, -90); g.bezierCurveTo(8, -100, 36, -94, 46, -76); g.lineTo(76, -68); g.lineTo(50, -57); g.lineTo(63, -41); g.bezierCurveTo(42, -40, 26, -50, 13, -61); g.bezierCurveTo(-24, -54, -28, -20, 12, 0); g.closePath(); };
      g.save(); g.rotate(k * 2 * Math.PI / 3); g.globalCompositeOperation = "destination-out"; g.lineWidth = 13; snake(); g.stroke(); g.globalCompositeOperation = "source-over"; g.fillStyle = "#fff"; snake(); g.fill();
      g.globalCompositeOperation = "destination-out"; g.beginPath(); g.moveTo(12, -81); g.lineTo(32, -76); g.lineTo(17, -69); g.closePath(); g.fill(); g.restore();
    }
  });
  const decal = { p: [], n: [], u: [], i: [] }, G = 14; for (let j = 0; j <= G; j++) for (let k = 0; k <= G; k++) { const z = 3.35 + (j / G - 0.5) * 2.2, a = over(0.36 + (k / G - 0.5) * 2.5, z); decal.p.push(...raised(a, z, 0.165)); decal.n.push(...out(a, z)); decal.u.push(k / G, j / G); if (j < G && k < G) { const q = j * (G + 1) + k; decal.i.push(q, q + G + 1, q + 1, q + 1, q + G + 1, q + G + 2); } }
  kit.glow(decal, here, 1.3, { picture: snakes, cut: true });

  // ---- the cable ----
  const way = t => [MID + 0.5 * Math.sin(t * Math.PI) - 1.8 * t * t, mix(0.78, 0.18, ease(0, 0.42, t)), -5.8 - 12.1 * t], rope = (from, to, r, r2, steps) => Shape.loft([...Array(steps + 1).keys()].map(k => { const t = mix(from, to, k / steps), T = V.norm(V.sub(way(t + 0.01), way(t - 0.01))), a = V.norm(V.cross([0, 1, 0], T)), d = 2 * mix(r, r2, k / steps); return { o: way(t), a, b: V.cross(T, a), w: d, d }; }), undefined, undefined, 12);
  kit.add(rope(0, 1, 0.16, 0.16, 36), here, { base: hex("#2b2b2f"), rough: 0.9 }); kit.add(rope(0, 0.1, 0.32, 0.21, 6), here, { base: hex("#2a2a2e"), rough: 0.6 });
  kit.label("Razer Basilisk V3", 0, 6.5, 0);
};
