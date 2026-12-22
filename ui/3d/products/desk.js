"use strict";
// The desk: IKEA BEKANT, 160 x 80, black-stained ash on black steel legs, with the black cloth mouse mat.
// It starts at the middle of the back edge; y = 0 is the top surface, the floor is at options.floor.
Products.desk = (kit, options = {}) => {
  const floor = options.floor ?? -75, thick = 2.3, white = [1, 1, 1], steel = { base: hex("#2b2b2f"), rough: 0.42 };
  let seed = 11; const some = (from, to) => from + (to - from) * ((seed = seed * 16807 % 2147483647) / 2147483647); // chance, but the same every time

  // A plate with round corners and softened edges, its top at y = 0: [the top face, the edge with the underside]. tile: how many cm a picture covers; band: a border on top that belongs to the edge
  const plate = (w, d, h, r, soft, tile = [w, d], band = 0) => {
    const face = { p: [0, 0, 0], n: [0, 1, 0], u: [w / 2 / tile[0], d / 2 / tile[1]], i: [] }, edge = { p: [], n: [], u: [], i: [] }, line = [], bow = band ? [[soft + band, 0, 0, 1]] : [];
    for (let q = 0; q < 4; q++) for (let k = 0; k <= 14; k++) { const t = (q + k / 14) * Math.PI / 2, c = Math.cos(t), s = Math.sin(t); line.push([(q % 3 ? -1 : 1) * (w / 2 - r) + c * r, (q < 2 ? 1 : -1) * (d / 2 - r) + s * r, c, s]); }
    for (const low of [0, 4]) for (let k = low; k <= low + 4; k++) { const out = Math.sin(k / 8 * Math.PI), up = Math.cos(k / 8 * Math.PI); bow.push([soft * (1 - out), low ? soft * (1 + up) - h : soft * (up - 1), out, up]); }
    const N = line.length, B = bow.length; let way = 0; line.push(line[0]);
    line.forEach(([x, z, c, s], k) => {
      const X = x - c * (soft + band), Z = z - s * (soft + band); if (k) way += Math.hypot(x - line[k - 1][0], z - line[k - 1][1]);
      if (k < N) { face.p.push(X, 0, Z); face.n.push(0, 1, 0); face.u.push((X + w / 2) / tile[0], (Z + d / 2) / tile[1]); face.i.push(0, 1 + (k + 1) % N, 1 + k); }
      bow.forEach(([inset, y, out, up], j) => { edge.p.push(x - c * inset, y, z - s * inset); edge.n.push(c * out, up, s * out); edge.u.push(way / 1.6, j / (B - 1)); });
    });
    for (let k = 0; k < N; k++) for (let j = 0; j < B - 1; j++) { const a = k * B + j, b = a + B; edge.i.push(a, b, a + 1, b, b + 1, a + 1); }
    const mid = edge.p.length / 3; edge.p.push(0, -h, 0); edge.n.push(0, -1, 0); edge.u.push(0, 0); for (let k = 0; k < N; k++) edge.i.push(mid, k * B + B - 1, (k + 1) * B + B - 1);
    return [face, edge];
  };

  // the top: ash veneer, the grain runs along the desk
  const wood = kit.text(2048, 1024, (g, w, h) => {
    const sway = (x, y) => y + 8 * Math.sin(x / 610 + y * 0.006) + 3.5 * Math.sin(x / 205 + y * 0.02 + 2) + Math.sin(x / 58 + y * 0.09);
    const run = (x, y, long, step) => { g.moveTo(x, sway(x, y)); for (let q = step; q < long + step; q += step) { const X = x + Math.min(q, long); g.lineTo(X, sway(X, y)); } };
    g.fillStyle = "#2b282b"; g.fillRect(0, 0, w, h);
    for (let k = 0; k < 130; k++) { g.beginPath(); g.lineWidth = some(4, 26); g.strokeStyle = k % 2 ? "rgba(16,14,17,.09)" : "rgba(84,77,75,.055)"; run(-20, some(-20, h + 20), w + 40, 64); g.stroke(); }
    const years = []; for (let y = -12; y < h + 12; y += some(4, 13)) years.push(y); // pores: short dashes, closest together where a year of growth begins
    for (const [color, width, count, short, long] of [["rgba(15,13,16,.5)", 1.1, 5600, 10, 60], ["rgba(69,64,63,.55)", 0.9, 9500, 6, 40], ["rgba(69,64,63,.95)", 1.1, 4600, 8, 50]]) {
      g.beginPath(); g.lineWidth = width; g.strokeStyle = color; for (let k = 0; k < count; k++) run(some(-40, w), years[Math.floor(some(0, years.length))] + some(0, 1) ** 2 * 8, some(short, long), 24); g.stroke();
    }
  });
  const [top, rim] = plate(160, 80, thick, 11, 0.35);
  kit.add(top, move(0, 0, 40), { base: white, picture: wood, rough: 0.5 });
  kit.add(rim, move(0, 0, 40), { base: hex("#29262a"), rough: 0.42 });

  // the legs: as in the photos, the wide tube hangs from the top and the thinner one comes out below it
  const step = floor + 24, leg = [...plate(7, 68, 2.5, 3.5, 0.7).map(s => [s, floor + 2.5]), [Shape.tube(3, step - floor), (step + floor) / 2 + 1.2], [Shape.tube(3.6, -thick - 2.6 - step), (step - thick - 2.6) / 2],
    [Shape.tube(3.72, 1), step + 0.5], [Shape.tube(4.8, 0.7), -thick - 3.1], [Shape.box(6, 2.9, 58, 0.5), -thick - 1.4]].map(([s, y]) => [kit.mesh(s), y]);
  for (const x of [-67, 67]) for (const [s, y] of leg) kit.add(s, move(x, y, 40), steel);
  kit.add(Shape.box(134, 2.9, 5, 0.4), move(0, -thick - 1.45, 40), steel);

  // the mouse mat: cloth with a stitched edge
  const cloth = kit.text(256, 256, (g, w, h) => {
    g.fillStyle = "#232327"; g.fillRect(0, 0, w, h); g.fillStyle = "rgba(0,0,0,.2)"; for (let k = 0; k < w; k += 4) { g.fillRect(k, 0, 1, h); g.fillRect(0, k, w, 1); }
    for (let k = 0; k < 2600; k++) { g.fillStyle = k % 2 ? "rgba(92,92,100,.16)" : "rgba(0,0,0,.2)"; g.fillRect(some(0, w), some(0, h), some(1, 3), 1); }
  });
  const thread = kit.text(128, 8, (g, w, h) => { g.fillStyle = "#19191c"; g.fillRect(0, 0, w, h); for (let k = 0; k < w; k += 16) { g.fillStyle = "#34343a"; g.fillRect(k + 2, 0, 11, h); g.fillStyle = "#404047"; g.fillRect(k + 5, 0, 5, h); } });
  const [mat, seam] = plate(92, 40, 0.4, 2.5, 0.16, [10, 10], 0.3);
  kit.add(mat, move(8, 0.35, 58), { base: white, picture: cloth, rough: 0.98, noShadow: true });
  kit.add(seam, move(8, 0.35, 58), { base: white, picture: thread, rough: 0.9, noShadow: true });
  kit.label("IKEA BEKANT", -60, 4, 76);
};
