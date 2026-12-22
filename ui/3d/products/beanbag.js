"use strict";
// A big dark brown bean bag, sagging as in the photo.
Products.beanbag = kit => {
  const white = [1, 1, 1], turn = 2 * Math.PI;
  let seed = 5; const some = (from, to) => from + (to - from) * ((seed = seed * 16807 % 2147483647) / 2147483647); // chance, but the same every time
  // the bean bag: 75 long, 52 across and about 43 high, slumped towards you. Six panels meet in a point; the seams and the outline follow the photo
  const L = [Math.cos(rad(54)), Math.sin(rad(54))], P = V.norm([12.4, 22.3, 24.2]), raw = [-9.8, 7.6, -21.1], A = V.norm(raw.map((v, i) => v - V.dot(raw, P) * P[i])), S = V.cross(P, A);
  const spots = [0, 0.022, 0.055, 0.11, 0.2, 0.34, 0.5, 0.66, 0.8, 0.89, 0.945, 0.978], around = 6 * spots.length, down = 44, bag = { p: [], n: [], u: [], i: [] };
  const reach = ([x, y, z]) => { const e = y > 0 ? 2.5 : 4; return ((Math.abs((x * L[0] + z * L[1]) / 37) ** 2.2 + Math.abs((x * L[1] - z * L[0]) / 25.6) ** 2.2) ** (e / 2.2) + Math.abs(y / (y > 0 ? 28.6 : 14)) ** e) ** (-1 / e); };
  for (let r = 0; r <= down; r++) for (let c = 0; c <= around; c++) {
    const t = r / down * Math.PI, panel = Math.floor(c / spots.length), f = c === around ? 0 : spots[c % spots.length], a = (panel + f) * turn / 6, d = P.map((v, i) => v * Math.cos(t) + (A[i] * Math.cos(a) + S[i] * Math.sin(a)) * Math.sin(t));
    const near = 2 * Math.min(f, 1 - f), open = Math.min(1, Math.sin(t) * 2.6), way = Math.atan2(d[2], d[0]), flat = Math.hypot(d[0], d[2]);
    const puff = open * (0.3 * (2 * near - near * near) - 0.32 * Math.exp(-((near / 0.07) ** 2))) + flat * (0.8 * Math.sin(2 * way + 0.6) + 0.6 * Math.sin(3 * way + 2.2 + 2 * d[1])) + flat * 0.5 * Math.sin(9 * way + 1) * Math.exp(-(((d[1] + 0.25) / 0.3) ** 2));
    const q = d.map(v => v * (reach(d) + puff)); bag.p.push(q[0], Math.max(0.05, 14 + q[1]), q[2]); bag.u.push(c / around, r / down);
    if (r < down && c < around) { const k = r * (around + 1) + c, n = k + around + 1; bag.i.push(k, k + 1, n, k + 1, n + 1, n); }
  }
  Shape.smooth(bag);
  for (let r = 0; r <= down; r++) { // where the skin closes, and in both points, the directions must agree
    const first = r * (around + 1), all = r % down ? [0, around] : [...Array(around + 1).keys()], n = V.norm([0, 1, 2].map(j => all.reduce((sum, c) => sum + bag.n[3 * (first + c) + j], 0)));
    for (const c of all) for (let j = 0; j < 3; j++) bag.n[3 * (first + c) + j] = n[j];
  }
  const canvas = kit.text(1024, 512, (g, w, h) => {
    g.fillStyle = "#3c2d26"; g.fillRect(0, 0, w, h);
    for (let k = 0; k < 6000; k++) { g.fillStyle = k % 2 ? "rgba(112,88,74,.13)" : "rgba(14,9,7,.15)"; g.fillRect(some(0, w), some(0, h), some(1, 5), some(1, 2.5)); }
    for (let y = 0; y < h; y++) { const wide = Math.min(60, 0.17 * w / (turn * 27 * Math.sin((y + 0.5) / h * Math.PI))); for (let k = 0; k <= 6; k++) { g.fillStyle = "rgba(15,10,8,.85)"; g.fillRect(k * w / 6 - wide, y, 2 * wide, 1); } }
  });
  kit.add(bag, Mat.id(), { base: white, picture: canvas, rough: 0.92 });
};
