"use strict";
// Any light or device without a model of its own: a real looking one of its kind, with every LED at its own place.
Products.device = (kit, { device }) => {
  const { kind, style } = device, [W, D] = device.size.map(v => v * KEY), L = kit.leds, every = L.map((_, i) => i), here = Mat.id(), ROUND = 2 * Math.PI, UP = [0, 1, 0];
  const body = { base: hex("#2d2d32"), rough: 0.5 }, dark = { base: hex("#19191c"), rough: 0.6 }, satin = { base: hex("#37373d"), rough: 0.32 }, gloss = { base: hex("#101012"), rough: 0.14 },
    rubber = { base: hex("#26262a"), rough: 0.92 }, steel = { base: hex("#8d8d94"), rough: 0.32, metal: 0.85 }, gold = { base: hex("#d9a441"), rough: 0.35, metal: 0.7 }, glowing = { base: [0.01, 0.01, 0.01], noShadow: true }, milky = { base: hex("#7c7c78"), rough: 0.4 };

  // ---- shapes ----
  // A solid with round corners, from rows of [how much narrower, height]. A height can also be a function of x and z
  const block = (w, d, r, rows, n = 5) => {
    const s = { p: [], n: [], u: [], i: [] }, N = 4 * (n + 1), all = [rows[0], ...rows, rows.at(-1)], put = (x, y, z) => { s.p.push(x, typeof y === "number" ? y : y(x, z), z); s.u.push(0, 0); }; r = Math.min(r, w / 2, d / 2);
    for (const [inset, y] of all) for (let q = 0; q < 4; q++) for (let k = 0; k <= n; k++) { const R = Math.max(0.001, r - inset), t = (q + (n ? k / n : 0.5)) * Math.PI / 2; put([1, -1, -1, 1][q] * (w / 2 - inset - R) + Math.cos(t) * R, y, [1, 1, -1, -1][q] * (d / 2 - inset - R) + Math.sin(t) * R); }
    put(0, rows[0][1], 0); put(0, rows.at(-1)[1], 0);
    for (let g = 0; g < all.length; g++) for (let j = 0; j < N; j++) { const a = g * N + j, b = g * N + (j + 1) % N; if (g === 0) s.i.push(b, a, all.length * N); if (g === all.length - 1) s.i.push(a, b, all.length * N + 1); else s.i.push(a, b, a + N, b, b + N, a + N); }
    return Shape.smooth(s);
  };
  const solid = (w, h, d, r = 0.4, soft = 0.12, n = 5) => block(w, d, r, [[soft, 0], [soft * 0.3, soft * 0.3], [0, soft], [0, h - soft], [soft * 0.3, h - soft * 0.3], [soft, h]], n);
  const plain = (w, h, d) => block(w, d, 0, [[0, 0], [0, h]], 0), disc = (r, h, soft = 0.1, n = 9) => solid(2 * r, h, 2 * r, r, soft, n);
  const facing = (x, y, z) => chain(move(x, y, z), rx(rad(90))); // what is up in a shape points to you
  const curve = (points, n, closed) => { // a smooth line through these points, with n steps from each to the next
    const N = points.length, P = i => closed ? points[(i + N) % N] : points[Math.max(0, Math.min(N - 1, i))], out = [];
    for (let i = 0; i < N - (closed ? 0 : 1); i++) for (let k = 0; k < n; k++) { const t = k / n, [a, b, c, d] = [P(i - 1), P(i), P(i + 1), P(i + 2)]; out.push(b.map((v, j) => 0.5 * (2 * v + (c[j] - a[j]) * t + (2 * a[j] - 5 * v + 4 * c[j] - d[j]) * t * t + (3 * v - a[j] - 3 * c[j] + d[j]) * t ** 3))); }
    return [...out, closed ? out[0] : points[N - 1]];
  };
  // A band or cord along a line. side: the direction of its width; ups: or which way is up at each point
  const band = (points, w, h = w, { side, ups, around = 10, e = 2 } = {}) => { let a = [1, 0.01, 0.02]; const N = points.length, loop = N > 3 && Math.hypot(...V.sub(points[0], points[N - 1])) < 1e-6;
    return Shape.loft(points.map((o, i) => { const t = V.norm(V.sub(points[i < N - 1 ? i + 1 : loop ? 1 : i], points[i ? i - 1 : loop ? N - 2 : 0])); a = side || V.norm(ups ? V.cross(ups[i], t) : V.sub(a, t.map(v => v * V.dot(a, t)))); return { o, a, b: V.cross(t, a), w, d: h, e }; }), undefined, undefined, around); };
  const join = shapes => { const s = { p: [], n: [], u: [], i: [] }; for (const q of shapes) { const first = s.p.length / 3; s.p = s.p.concat(q.p); s.n = s.n.concat(q.n); s.u = s.u.concat(q.u); s.i = s.i.concat(q.i.map(v => v + first)); } return s; };
  const put = (shape, x, y, z) => { for (let i = 0; i < shape.p.length; i += 3) { shape.p[i] += x; shape.p[i + 1] += y; shape.p[i + 2] += z; } return shape; };

  // ---- light: each LED at its own place, on the surface there ----
  const nearest = (x, z, among) => among.reduce((b, i) => Math.hypot(L[i][0] - x, L[i][1] - z) < Math.hypot(L[b][0] - x, L[b][1] - z) ? i : b, among[0]), far = (a, b) => Math.hypot(L[a][0] - L[b][0], L[a][1] - L[b][1]);
  const show = (thing, power, map) => { thing.leds = { count: L.length, map }; kit.object.lit.push({ thing, power, leds: every }); };
  const lit = (shape, m, power, flat = q => [q[0], q[2]], among = every) => { const t = kit.add(shape, m, glowing), p = t.mesh.shape.p, map = []; for (let i = 0; i < p.length; i += 3) map.push(nearest(...flat(Mat.at(m, p.slice(i, i + 3))), among)); show(t, power, map); };
  let ground; const over = (x, z) => { // the height of what was built before the first time you ask
    ground ||= kit.object.things.flatMap(t => { const s = t.mesh.shape, q = [], out = []; for (let i = 0; i < s.p.length; i += 3) q.push(Mat.at(t.model, s.p.slice(i, i + 3))); for (let i = 0; i < s.i.length; i += 3) out.push([q[s.i[i]], q[s.i[i + 1]], q[s.i[i + 2]]]); return out; });
    let y = 0; for (const [a, b, c] of ground) { const all = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2]); if (Math.abs(all) < 1e-9) continue;
      const u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / all, v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / all; if (u >= 0 && v >= 0 && u + v <= 1) y = Math.max(y, a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])); } return y; };
  const top = (x, z) => { const slope = (a, b) => Math.abs(a - b) < 0.35 ? a - b : 0; return { at: [x, over(x, z), z], up: V.norm(V.cross([0, slope(over(x, z + 0.15), over(x, z - 0.15)), 0.3], [0.3, slope(over(x + 0.15, z), over(x - 0.15, z)), 0])) }; };
  const front = (high, z) => (x, down) => ({ at: [x, high * (0.5 - down / D), z], up: [0, 0, 1] }); // for what is drawn from the front: the depth on the map is its height
  const trail = (flat, among, spot, { wide = 0.4, high = 0.2, power = 1.2, bed = true, cover = {} } = {}) => { // one line of light
    const at = flat.map(([x, z]) => spot(x, z)), line = at.map(q => q.at), ups = at.map(q => q.up), n = 8; if (bed) kit.add(band(line, wide + 0.26, high * 0.6, { ups, around: n, e: 4 }), here, gloss);
    const t = kit.add(band(line, wide, high, { ups, around: n, e: 3 }), here, { ...glowing, ...cover }), of = flat.map(([x, z]) => nearest(x, z, among)); show(t, power, Array.from({ length: t.mesh.shape.p.length / 3 }, (_, i) => of[Math.max(0, Math.min(flat.length - 1, Math.floor(i / n) - 2))]));
  };
  const lens = (i, spot, r, n) => { const { at, up } = spot(...L[i]), a = Math.abs(up[2]) > 0.99 ? [1, 0, 0] : V.norm(V.cross(up, [0, 0, 1])), b = V.cross(a, up), m = new Float32Array([...a, 0, ...up, 0, ...b, 0, ...at, 1]);
    kit.add(block(2 * r + 0.3, 2 * r + 0.3, 9, [[0, -0.1], [0, 0.07], [0.06, 0.1]], n), m, gloss); lit(block(2 * r, 2 * r, 9, [[0, 0], [0, 0.12], [r * 0.25, 0.17], [r * 0.6, 0.2]], n), m, 1.2, () => L[i]); };
  const lights = (spot, among = every, { r = 0.3, ...look } = {}) => { // LEDs in a row are one line of light, the others a small round one each
    const rows = [], alone = []; let row = [], step = 0;
    for (const i of among) { if (!device.lights[i][4]) { alone.push(i); row = []; continue; }
      const gap = row.length ? far(i, row.at(-1)) : 0; if (!row.length || (row.length > 1 && gap > 2 * step) || (/headset$|speaker/.test(kind) && L[i][0] * L[row[0]][0] < 0)) rows.push(row = []); row.push(i); step = gap; }
    for (const q of rows) { if (q.length < 2) { alone.push(...q); continue; } const gap = far(q[0], q[1]); trail(curve(q.map(i => L[i]), Math.max(1, Math.min(Math.floor(400 / q.length), Math.max(4, Math.ceil(gap / 0.4)))), q.length > 3 && far(q[0], q.at(-1)) < 1.7 * gap), q, spot, look); }
    for (const i of alone) lens(i, spot, r, alone.length > 24 ? 1 : 5);
  };
  const fan = (m, r, blades = 9) => { // lies in its hole; its middle is the origin of m
    const s = { p: [], n: [], u: [], i: [] }; for (let b = 0; b < blades; b++) for (let i = 0; i < 6; i++) for (let j = 0; j < 4; j++) { const q = 0.26 + 0.66 * i / 5, t = ROUND * (b / blades) + 0.55 * (i / 5) ** 1.3 + j / 3 * ROUND / blades * 0.86, k = s.p.length / 3; s.p.push(q * r * Math.cos(t), 0.08 + 0.42 * (1 - j / 3), q * r * Math.sin(t)); s.u.push(0, 0); if (i < 5 && j < 3) s.i.push(k, k + 4, k + 1, k + 1, k + 4, k + 5); }
    kit.add(disc(r, 0.04, 0.01), m, { base: hex("#070708"), rough: 0.8 }); kit.add(Shape.smooth(s), m, { base: hex("#34343a"), rough: 0.4 }); kit.add(disc(r * 0.3, 0.58, 0.1), m, satin); kit.add(Shape.arc(r, 0.16, 0, ROUND, 0.8), chain(m, move(0, 0.42, 0)), satin); };

  // ---- everything it can be ----
  const make = {
    keyboard() {
      const layout = [], row = (y, x, text, w = 1, h = 1) => { for (const t of text.split(" ")) { layout.push([x + w / 2, y + h / 2, w, h, t]); x += w; } };
      row(0, 0, "Esc"); row(0, 2, "F1 F2 F3 F4"); row(0, 6.5, "F5 F6 F7 F8"); row(0, 11, "F9 F10 F11 F12"); row(0, 15.25, "Prt Scr Pau"); row(1.25, 0, "` 1 2 3 4 5 6 7 8 9 0 - ="); row(1.25, 13, "←", 2); row(1.25, 15.25, "Ins Home PgUp");
      row(2.25, 0, "Tab", 1.5); row(2.25, 1.5, "Q W E R T Y U I O P [ ]"); row(2.25, 13.5, "\\", 1.5); row(2.25, 15.25, "Del End PgDn"); row(3.25, 0, "Caps", 1.75); row(3.25, 1.75, "A S D F G H J K L ; '"); row(3.25, 12.75, "Enter", 2.25);
      row(4.25, 0, "Shift", 2.25); row(4.25, 2.25, "Z X C V B N M , . /"); row(4.25, 12.25, "Shift", 2.75); row(4.25, 16.25, "▲"); row(5.25, 0, "Ctrl Win Alt", 1.25); row(5.25, 3.75, "", 6.25); row(5.25, 10, "Alt Win Fn Ctrl", 1.25); row(5.25, 15.25, "◀ ▼ ▶");
      row(1.25, 18.5, "Num / * -"); row(2.25, 18.5, "7 8 9"); row(3.25, 18.5, "4 5 6"); row(4.25, 18.5, "1 2 3"); row(2.25, 21.5, "+", 1, 2); row(4.25, 21.5, "↵", 1, 2); row(5.25, 18.5, "0", 2); row(5.25, 20.5, ".");
      const isKey = ([, , w, h, inRow]) => w ? h > 0.4 : !inRow, pad = kind === "keypad"; let keys, rest = every;
      if (device.grid) { // the keys it has. Where a standard one is, its name is known
        const seen = new Set(), own = device.lights.filter(isKey).filter(l => { const at = l[0] + " " + l[1]; return !seen.has(at) && seen.add(at); }).map(([x, y, w, h]) => [x, y, w ? w + 0.12 : 1, h ? h + 0.12 : 1]);
        const left = Math.min(...own.map(k => k[0] - k[2] / 2)), low = Math.max(...own.map(k => k[1] + k[3] / 2)), named = [...layout, [0.625, 4.75, 1.25, 1, "Shift"], [1.75, 4.75, 1, 1, "\\"], [13.25, 3.75, 1, 1, "#"], [14.25, 3.25, 1.5, 2, "↵"]], from = pad ? 18.5 : 0, sure = device.lights.some(l => l[2]);
        keys = own.map(([x, y, w, h]) => [x, y, w, h, sure && named.find(n => Math.abs(n[0] - from - x + left) < 0.05 && Math.abs(n[1] - 6.25 - y + low) < 0.05 && Math.abs(n[2] - w) < 0.05)?.[4]]); rest = every.filter(i => !isKey(device.lights[i]));
      } else if (pad) keys = layout.filter(k => k[0] > 18.4).map(([x, y, ...k]) => [x - 20.5, y - 4.1, ...k]);
      else { const wide = W / KEY > 21 ? 22.5 : W / KEY > 17 ? 18.25 : 15, high = D / KEY > 6 ? 0 : 1.25; keys = layout.filter(k => k[0] < wide && k[1] > high).map(([x, y, ...k]) => [x - wide / 2, y - (6.25 + high) / 2, ...k]); rest = []; }

      const lean = Math.tan(rad(4)), H = 2.1, y = (x, z) => H - z * lean, on = (x, h, z) => chain(move(0, H, 0), rx(rad(4)), move(x, h, z)), wide = Math.max(...keys.map(k => Math.abs(k[0]) + k[2] / 2)) * KEY, back = Math.min(...keys.map(k => k[1] - k[3] / 2)) * KEY, near = Math.max(...keys.map(k => k[1] + k[3] / 2)) * KEY;
      kit.add(block(W - 0.1, D - 0.1, 0.8, [[0.35, 0.1], [0, 0.6], [0, (x, z) => y(x, z) - 0.25], [0.07, (x, z) => y(x, z) - 0.07], [0.25, y]]), here, body); for (const z of [-0.36, 0.36]) kit.add(Shape.box(W * 0.8, 0.24, 0.9, 0.08, 1), move(0, 0.12, D * z), rubber);
      kit.add(solid(2 * wide + 0.2, 0.05, near - back + 0.2, 0.3, 0.01), on(0, 0, (near + back) / 2), { base: hex("#3a3a40"), rough: 0.4, metal: 0.5 });
      const caps = {}, tiles = {}, words = {}, sheet = kit.mesh(Shape.sheet(1.25, 1.25)), cap = (w, d) => caps[w + " " + d] ||= kit.mesh(block(w * KEY - 0.15, d * KEY - 0.15, 0.18, [[0, 0], [0.2, 0.68], [0.27, 0.8], [0.52, 0.76]], 2));
      const word = t => kit.text(64, 64, g => { g.fillStyle = "#fff"; g.textAlign = "center"; g.textBaseline = "middle"; if (t === "Win") { for (const [x, y] of [[22, 22], [33, 22], [22, 33], [33, 33]]) g.fillRect(x, y, 9, 9); return; } g.font = `600 ${t.length > 3 ? 20 : t.length > 1 ? 24 : 32}px Bahnschrift, "Segoe UI", Arial, sans-serif`; g.fillText(t, 32, 33, 60); });
      for (const [kx, kz, w, h, text] of keys) { const x = kx * KEY, z = kz * KEY;
        kit.glow(tiles[w + " " + h] ||= kit.mesh(Shape.sheet(w * KEY - 0.04, h * KEY - 0.04)), chain(on(x, 0.07, z), rx(-Math.PI / 2)), 0.75);
        if (w > 1.4 && w < 1.6 && h > 1.5) { kit.add(cap(1.5, 1), on(x, 0.3, z - KEY / 2), body); kit.add(cap(1.25, 2), on(x + KEY / 8, 0.29, z), body); } else kit.add(cap(w, h), on(x, 0.3, z), body); // the Enter key of a European keyboard has a corner
        if (text) kit.glow(sheet, chain(on(x, 1.075, z), rx(-Math.PI / 2)), 1.3, { picture: words[text] ||= word(text), cut: true }); }
      if (rest.length) lights(top, rest); return 4;
    },
    mouse() {
      const X = W / 2 - 0.5, Z = D / 2 - 0.35, LOW = 0.2, wide = t => X * (1 - Math.abs(t) ** 3.2) ** (1 / 2.3) * (1 - 0.1 * Math.exp(-(((t + 0.15) / 0.38) ** 2))), high = t => t < 0.18 ? 4 - 2 * ((0.18 - t) / 1.18) ** 1.8 : 4 * (1 - ((t - 0.18) / 0.82) ** 2.3) ** 0.62 + 0.3 * (t - 0.18), ts = [...Array(45).keys()].map(k => -Math.cos(k / 44 * Math.PI) * 0.9999);
      const skin = Shape.loft(ts.map(t => ({ o: [0, LOW, t * Z], w: 2 * wide(t), d: 2 * (high(t) - LOW), e: 2.7 })), [1, 0, 0], UP, 48); for (let i = 1; i < skin.p.length; i += 3) skin.p[i] = Math.max(LOW, skin.p[i]);
      kit.add(Shape.smooth(skin), here, body); for (const z of [-0.6, 0.6]) kit.add(solid(X * 1.1, 0.22, 1.1, 0.5, 0.04), move(0, 0, z * Z), { base: hex("#8f8f92"), rough: 0.4 });
      const strip = every.filter(i => device.lights[i][4]), single = every.filter(i => !device.lights[i][4]), wheel = single.find(i => Math.abs(L[i][0]) < 1 && L[i][1] < -0.15 * D), z = wheel === undefined ? -0.62 * D / 2 : L[wheel][1], follow = p => { const at = p.map(([x, z]) => top(x, z)); return [at.map(q => q.at), { ups: at.map(q => q.up), around: 8 }]; };
      const seam = (p, w) => { const [line, look] = follow(curve(p, 14)); kit.add(band(line, w, 0.09, look), here, gloss); }, edge = t => X * 0.9 * wide(t) / X;
      seam([[0, -Z * 0.97], [0, -Z * 0.5], [0, 0]], 0.12); seam([[-edge(0), 0.6], [-X * 0.5, 0.15], [0, 0], [X * 0.5, 0.15], [edge(0), 0.6]], 0.1);
      for (const [a, b] of [[-0.36, -0.03], [0.02, 0.33]]) { const p = curve([a, (a + b) / 2, b].map(t => [-wide(t) * 0.9, high(t) * 0.62, t * Z]), 5); kit.add(band(p, 0.42, 0.72, { ups: p.map(() => UP), around: 16, e: 4 }), here, satin); }
      const hub = chain(move(0, over(0, z) - 0.62, z), rz(rad(90))), lie = band(...(([l, o]) => [l, 1.2, 0.08, { ...o, e: 5 }])(follow(curve([[0, z - 1.35], [0, z], [0, z + 1.35]], 8)))); kit.add(lie, here, dark);
      kit.add(Shape.tube(1.05, 0.7), hub, rubber); for (const y of [-0.22, 0, 0.22]) kit.add(Shape.arc(1.05, 0.06, 0, ROUND), chain(hub, move(0, y, 0)), dark); if (wheel !== undefined) for (const y of [-0.33, 0.33]) lit(Shape.arc(1.02, 0.07, 0, ROUND), chain(hub, move(0, y, 0)), 1.2, () => L[wheel]);
      const small = top(0, z + 1.95); kit.add(solid(0.6, 0.22, 0.9, 0.25, 0.08), move(0, small.at[1] - 0.05, z + 1.95), satin);
      if (strip.length) { const ring = [...ts.map(t => [wide(t) + 0.06, t * Z]), ...ts.slice(1, -1).reverse().map(t => [-wide(t) - 0.06, t * Z])]; trail([...ring, ring[0]], strip, (x, z) => ({ at: [x, 0.38, z], up: UP }), { wide: 0.26, high: 0.3, bed: false }); }
      lights(top, single.filter(i => i !== wheel), { r: 0.62 }); return 1;
    },
    "mouse mat"() {
      const c = 1.4, round = (x, z) => { const o = []; for (let q = 0; q < 4; q++) for (let k = 0; k <= 6; k++) { const t = (q + k / 6) * Math.PI / 2; o.push([[1, -1, -1, 1][q] * (x - c) + Math.cos(t) * c, [1, 1, -1, -1][q] * (z - c) + Math.sin(t) * c]); } return [...o, o[0]]; }, edge = round(W / 2 - 0.2, D / 2 - 0.2), line = [];
      edge.slice(1).forEach((b, i) => { const a = edge[i], n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.8)); for (let k = 0; k < n; k++) line.push([0, 1].map(j => a[j] + (b[j] - a[j]) * k / n)); }); line.push(line[0]);
      const weave = kit.text(64, 64, g => { g.fillStyle = "#d8d8d8"; g.fillRect(0, 0, 64, 64); for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) { g.fillStyle = (x + y) % 2 ? "#ffffff" : "#a8a8a8"; g.fillRect(x * 4, y * 4, 3, 3); } }), cloth = block(W - 0.5, D - 0.5, c, [[0, 0], [0, 0.26], [0.1, 0.34]]); for (let i = 0; i < cloth.p.length / 3; i++) { cloth.u[2 * i] = cloth.p[3 * i] / 1.6; cloth.u[2 * i + 1] = cloth.p[3 * i + 2] / 1.6; }
      kit.add(cloth, here, { base: hex("#1f1f23"), rough: 0.96, picture: weave }); const row = every.filter(i => device.lights[i][4]), single = every.filter(i => !device.lights[i][4]);
      trail(line, row.length ? row : every, (x, z) => ({ at: [x, 0.2, z], up: UP }), { wide: 0.3, high: 0.3, bed: false });
      kit.add(block(5.6, 1.9, 0.5, [[0, 0], [0, 0.75], [0.1, 0.95], [0.3, 1.02]]), move(-W / 2 + 5, 0.1, -D / 2 + 1), satin); if (row.length) lights(top, single, { r: 0.4 }); return -1;
    },
    headset() {
      const X = 0.33 * W, Z = 0.12 * D, cup = (w, d, rows) => block(w, d, 9, rows, 9);
      for (const s of [-1, 1]) { const at = move(s * X, 0, Z);
        kit.add(cup(5, 6.8, [[0.7, 0], [0.12, 0.25], [0, 0.8], [0.1, 1.4], [0.6, 1.75]]), at, rubber); kit.add(cup(4.9, 6.7, [[0.5, 1.6], [0.1, 1.75], [0, 2.2], [0, 3.1], [0.1, 3.5], [0.28, 3.74], [0.5, 3.8]]), at, body); // the cushion and the shell
        kit.add(cup(2.9, 4.7, [[0, 3.7], [0, 3.84], [0.15, 3.9]]), at, dark); kit.add(cup(2.3, 4.1, [[0, 3.86], [0, 3.94], [0.2, 4]]), at, steel);
        const arm = curve([[s * (X + 0.15), 2.7, Z - 1.6], [s * (X + 0.15), 2.5, Z - 3.6], [s * (X - 0.15), 1.9, Z - 4.9]], 8); kit.add(band(arm, 1.3, 0.5, { ups: arm.map(() => UP), around: 14, e: 5 }), here, steel); }
      const wide = X - 0.1, end = Z - 4, high = end + D / 2 - 0.7, bow = (k, n) => Array.from({ length: n + 1 }, (_, i) => { const t = Math.PI * i / n; return [Math.cos(t) * (wide - k), 1.75, end - Math.sin(t) ** 0.85 * (high - k)]; });
      kit.add(band(bow(0, 40), 3.1, 0.7, { side: UP, around: 18, e: 5 }), here, satin); kit.add(band(bow(0.75, 40).slice(6, 35), 2.7, 1, { side: UP, around: 16, e: 3 }), here, rubber); // the band lies on its side, with a soft inside
      const boom = curve([[-X + 0.4, 1.7, Z + 3], [-X + 1.6, 1.6, Z + 4.4], [-X * 0.55, 1.3, D * 0.44], [-1.3, 1.1, D * 0.46]], 10); kit.add(band(boom, 0.42), here, dark); kit.add(Shape.ball(1.7, 1, 1.05), move(-1, 1.05, D * 0.46), rubber);
      const flat = every.filter(i => Math.abs(L[i][0]) > 1); if (flat.length) lights((x, z) => ({ at: [x, 3.72, z], up: UP }), flat); if (flat.length < L.length) for (const s of [-1, 1]) lit(band(curve([...Array(12).keys()].map(k => [s * X + 1.75 * Math.cos(k / 12 * ROUND), 3.9, Z + 2.65 * Math.sin(k / 12 * ROUND)]), 4, true), 0.3, 0.2, { ups: Array(49).fill(UP), around: 8 }), here, 1.2, undefined, every.filter(i => !flat.includes(i)));
      return 4;
    },
    "headset stand"() {
      const R = Math.min(W, D) / 2 - 0.15, z = -R + 1.6; kit.add(disc(R - 0.4, 0.3), here, rubber); kit.add(block(2 * R, 2 * R, R, [[0.3, 0.2], [0, 0.45], [0, 1.5], [0.12, 1.8], [0.4, 1.95]], 12), here, body); lights(top, every, { r: 0.5 });
      const path = curve([[0, 1.6, z], [0, 9, z - 0.25], [0, 19, z - 0.5], [0, 23.2, z + 0.4], [0, 25, z + 3.2], [0, 24.6, z + 6.2], [0, 25.3, z + 7.4]], 9);
      kit.add(band(path, 4.2, 0.75, { side: [1, 0, 0], around: 24, e: 6 }), here, { base: hex("#3b3b42"), rough: 0.36, metal: 0.35 }); kit.add(solid(5.2, 0.9, 2, 0.6, 0.2), move(0, 1.7, z), satin); const pad = path.slice(38, 48).map(([x, y, q]) => [x, y + 0.42, q]); kit.add(band(pad, 3.6, 0.3, { side: [1, 0, 0], around: 16, e: 5 }), here, rubber); return 2;
    },
    speaker() {
      const pair = W > D * 1.1, w = pair ? W * 0.44 : W - 0.2, deep = D - 1, H = 17.5, Y = 0.38 * H, r = Math.min(w * 0.4, 3.5), z = deep / 2, ry = 0.2 * H, rx0 = 0.15 * W;
      for (const x of pair ? [-W * 0.28, W * 0.28] : [0]) {
        for (const q of [-1, 1]) kit.add(Shape.box(w * 0.8, 0.4, 1, 0.1, 1), move(x, 0.2, q * deep * 0.36), rubber); kit.add(solid(w, H, deep, 1, 0.3), move(x, 0.3, 0), body); kit.add(solid(w - 0.7, 0.25, H - 0.9, 0.8, 0.12), facing(x, 0.3 + H / 2, z - 0.1), { base: hex("#232327"), rough: 0.35 });
        const cone = (y, r, look) => { const at = facing(x, y, z + 0.1); kit.add(Shape.arc(r, 0.24, 0, ROUND), chain(at, move(0, 0.06, 0)), satin); kit.add(block(2 * r, 2 * r, r, [[0, 0.02], [0, 0.08], [r * 0.12, 0.26], [r * 0.24, 0.1], [r * 0.6, 0.06]], 9), at, look); kit.add(Shape.ball(r * 0.72, r * 0.3, r * 0.72), chain(at, move(0, 0.1, 0)), satin); };
        cone(Y, r, { base: hex("#1a1a1d"), rough: 0.55 }); cone(0.76 * H, r * 0.48, { base: hex("#151517"), rough: 0.3 });
        const own = every.filter(i => !pair || L[i][0] * x > 0), ring = own.length === 1 || own.length && own.every(i => Math.abs(Math.hypot((L[i][0] - x) / rx0, (L[i][1] - 0.12 * D) / (0.2 * D)) - 1) < 0.25);
        if (ring) lit(band([...Array(65).keys()].map(k => [x + (r + 0.42) * Math.cos(k / 64 * ROUND), Y + (r + 0.42) * Math.sin(k / 64 * ROUND), z + 0.2]), 0.32, 0.26, { ups: Array(65).fill([0, 0, 1]), around: 8 }), here, 1.2, q => [x + (q[0] - x) / (r + 0.42) * rx0, (0.12 - (q[1] - Y) / (r + 0.42) * 0.2) * D], own); else if (own.length) lights((x, q) => front(H, z + 0.2)(x, q), own);
      }
      return H + 1;
    },
    microphone() {
      const R = Math.min(W, D) / 2 - 0.2, r = 2.55, low = 6.2, high = 19.5, span = Math.max(...L.map(l => Math.abs(l[0]))) || 1; // like most: a drum with a mesh head, in a fork on a round foot
      kit.add(disc(R, 0.25, 0.05), here, rubber); kit.add(block(2 * R, 2 * R, R, [[0.2, 0.15], [0, 0.35], [0, 0.8], [0.15, 1], [0.9, 1.15], [2.4, 1.3]], 10), here, body); kit.add(Shape.tube(0.6, 3.2), move(0, 2.6, 0), steel);
      const fork = curve([[-r - 0.62, 11.6, 0], [-r - 0.62, 6.6, 0], [-r + 0.5, 4.5, 0], [0, 4, 0], [r - 0.5, 4.5, 0], [r + 0.62, 6.6, 0], [r + 0.62, 11.6, 0]], 7); kit.add(band(fork, 1.5, 0.42, { side: [0, 0, 1], around: 16, e: 5 }), here, satin); for (const s of [-1, 1]) kit.add(Shape.tube(0.85, 0.8), chain(move(s * (r + 0.75), 11, 0), rz(rad(90))), steel);
      const drum = rows => block(2 * r, 2 * r, r, rows, 11); kit.add(drum([[0.9, low], [0.25, low + 0.25], [0, low + 0.9], [0, 12.4], [0.06, 12.5]]), here, body); kit.add(drum([[0.02, 13.1], [-0.05, 13.2], [-0.05, 13.45], [0.02, 13.55]]), here, steel);
      const mesh = kit.text(64, 64, g => { g.fillStyle = "#0b0b0d"; g.fillRect(0, 0, 64, 64); g.strokeStyle = "#8b8b92"; g.lineWidth = 9; for (const a of [-64, 0, 64]) { g.beginPath(); g.moveTo(a, 0); g.lineTo(a + 64, 64); g.moveTo(a + 64, 0); g.lineTo(a, 64); g.stroke(); } });
      const head = Shape.loft([[13.5, 1], [15, 1], [17, 1], ...[0, 15, 30, 45, 60, 75, 87].map(a => [17 + (high - 17) * Math.sin(rad(a)), Math.cos(rad(a)) ** 0.8])].map(([y, k]) => ({ o: [0, y, 0], w: 2 * r * k, d: 2 * r * k })), undefined, undefined, 48); for (let i = 0; i < head.p.length / 3; i++) { const k = i % 48; head.u[2 * i] = (k < 25 ? k : 48 - k) / 48 * 44; head.u[2 * i + 1] = head.p[3 * i + 1] * 2.6; }
      kit.add(head, here, { base: hex("#c8c8ce"), rough: 0.42, metal: 0.5, picture: mesh }); lit(band([...Array(65).keys()].map(k => [(r - 0.02) * Math.sin(k / 64 * ROUND), 12.8, (r - 0.02) * Math.cos(k / 64 * ROUND)]), 0.62, 0.24, { side: UP, around: 8, e: 4 }), here, 1.25, q => [q[0] / r * span, L[0][1]]);
      const plug = disc(0.35, 0.2, 0.06); kit.add(plug, facing(0, 8.6, r - 0.06), steel); return 14;
    },
    gamepad() {
      const a = W / 2 - 0.1, b = D / 2, mix = (list, x) => { let i = 0; while (i < list.length - 2 && x > list[i + 1][0]) i++; const [p, q] = [list[i], list[i + 1]], t = Math.max(0, Math.min(1, (x - p[0]) / (q[0] - p[0]))), s = t * t * (3 - 2 * t); return p[1] + (q[1] - p[1]) * s; };
      const soft = (x, y, mid) => mid + (y - mid) * Math.sqrt(1 - Math.max(0, (x - 0.7) / 0.3) ** 2), back = x => b * soft(x, mix([[0, -0.8], [0.7, -0.84]], x), 0.1), near = x => b * soft(x, mix([[0, 0.32], [0.18, 0.34], [0.7, 0.97]], x), 0.1), up = x => soft(x, mix([[0, 4.1], [0.7, 3.9]], x), 2), low = x => soft(x, mix([[0, 1.5], [0.3, 1.3], [0.7, 0]], x), 2); // the grips end round
      const xs = [...Array(61).keys()].map(k => -Math.cos(k / 60 * Math.PI)); kit.add(Shape.loft(xs.map(k => { const x = Math.min(0.998, Math.abs(k)); return { o: [k * a, (up(x) + low(x)) / 2, (back(x) + near(x)) / 2], w: Math.max(0.1, near(x) - back(x)), d: Math.max(0.1, up(x) - low(x)), e: 2.7 }; }), [0, 0, 1], UP, 40), here, body);
      const at = (x, z) => over(x, z), stick = (x, z) => { const y = at(x, z); kit.add(disc(1.35, 0.3, 0.1), move(x, y - 0.18, z), gloss); kit.add(Shape.tube(0.55, 1), move(x, y + 0.35, z), dark); kit.add(block(1.9, 1.9, 1, [[0.25, 0], [0, 0.18], [0, 0.35], [0.14, 0.42], [0.35, 0.34]], 8), move(x, y + 0.72, z), rubber); };
      stick(-a * 0.3, b * 0.1); stick(a * 0.3, b * 0.1); const px = -a * 0.6, pz = -b * 0.32, y = at(px, pz); kit.add(disc(1.3, 0.14, 0.05), move(px, y - 0.05, pz), gloss); for (const [w, d] of [[2, 0.68], [0.68, 2]]) kit.add(solid(w, 0.35, d, 0.14, 0.08, 3), move(px, y + 0.04, pz), satin);
      [[0, -0.78], [0.78, 0], [0, 0.78], [-0.78, 0]].forEach(([x, z]) => { const q = [a * 0.6 + x, pz + z]; kit.add(disc(0.42, 0.34, 0.1, 5), move(q[0], at(...q) - 0.06, q[1]), gloss); }); for (const x of [-0.85, 0.85]) kit.add(solid(0.9, 0.2, 0.42, 0.2, 0.06, 3), move(x, at(x, -b * 0.22) - 0.05, -b * 0.22), satin);
      for (const s of [-1, 1]) { const bump = curve([[s * a * 0.28, 3.3, -b * 0.84], [s * a * 0.55, 3.3, -b * 0.86], [s * a * 0.8, 3, -b * 0.66]], 6); kit.add(band(bump, 1, 0.75, { ups: bump.map(() => UP), around: 14, e: 4 }), here, satin); kit.add(solid(2.6, 1.5, 1.4, 0.6, 0.3), move(s * a * 0.56, 1.35, -b * 0.8), dark); }
      lights(top); return 5;
    },
    "graphics card"() {
      const w = W - 0.6, d = D - 0.4, H = 4.4; kit.add(solid(w, 0.35, d, 0.3, 0.08), move(0.2, 0, 0), satin); kit.add(plain(w - 0.6, 0.16, d - 0.1), move(0.2, 0.5, 0.1), { base: hex("#141416"), rough: 0.4 });
      kit.add(join([...Array(46).keys()].map(k => put(plain(0.12, 1.9, d - 1), -w / 2 + 1 + k * (w - 1.6) / 45, 0.6, -0.1))), here, { base: hex("#77777d"), rough: 0.4, metal: 0.8 }); for (const z of [-1.6, 0.2, 2]) kit.add(Shape.tube(0.3, w - 1.2), chain(move(0.2, 1.4, z), rz(rad(90))), { base: hex("#a8653a"), rough: 0.3, metal: 0.8 });
      kit.add(block(w, d, 0.9, [[0.2, 2.2], [0, 2.4], [0, 3.6], [0.08, 3.82], [0.2, 3.9]]), move(0.2, 0, 0), body); for (const i of [-1, 0, 1]) fan(move(0.2 + i * w * 0.315, 3.9, 0.45), Math.min(w * 0.148, d * 0.39), 11);
      kit.add(plain(0.16, H, d + 0.5), move(-W / 2 + 0.1, 0, 0), steel); for (const y of [0.7, 2.3]) for (const z of [-2.6, 0, 2.6]) kit.add(plain(0.2, 0.75, 1.7), move(-W / 2 + 0.08, y, z), dark); kit.add(plain(w * 0.4, 0.12, 0.8), move(-w * 0.1, 0.52, d / 2 + 0.2), gold);
      lights(top); return 5;
    },
    motherboard() {
      const Y = 0.75, on = (shape, x, z, look, y = Y) => kit.add(shape, move(x * W, y, z * D), look), slot = (w, d, look, x, z, h = 1.1) => { on(solid(w, h, d, 0.12, 0.05, 2), x, z, look); on(plain(w > d ? w - 0.7 : 0.16, 0.03, w > d ? 0.16 : d - 0.7), x, z, { base: hex("#050506") }, Y + h); };
      kit.add(solid(W - 0.3, 0.18, D - 0.3, 0.25, 0.03, 3), move(0, Y - 0.18, 0), { base: hex("#17181b"), rough: 0.42 }); for (const x of [-1, 0, 1]) for (const z of [-1, 1]) { const at = [x * (W / 2 - 1), z * (D / 2 - 1)]; kit.add(disc(0.35, 0.7, 0.05, 3), move(at[0], 0, at[1]), steel); kit.add(disc(0.42, 0.14, 0.05, 4), move(at[0], Y, at[1]), steel); }
      on(solid(W * 0.15, 3.2, D * 0.4, 0.4, 0.25), -0.4, -0.255, satin); on(solid(W * 0.09, 0.05, D * 0.3, 0.3, 0.02), -0.4, -0.255, gloss, Y + 3.2); for (let k = 0; k < 4; k++) on(plain(0.3, 1.1, 1.5), -0.478, -0.4 + k * 0.095, steel, Y + 0.4);
      on(join([...Array(9).keys()].map(k => put(plain(0.4, 2.2, D * 0.06), (k - 4) * 0.68, 0, 0))), -0.06, -0.42, steel); on(solid(W * 0.3, 0.5, D * 0.075, 0.2, 0.08), -0.06, -0.42, satin); on(join([...Array(8).keys()].map(k => put(plain(D * 0.05, 2, 0.4), 0, 0, (k - 3.5) * 0.7))), -0.265, -0.21, steel);
      on(solid(W * 0.23, 0.35, D * 0.24, 0.2, 0.08), -0.06, -0.21, dark); on(solid(W * 0.18, 0.28, D * 0.18, 0.2, 0.06), -0.06, -0.21, steel, Y + 0.3); on(solid(W * 0.13, 0.12, D * 0.13, 0.25, 0.05), -0.06, -0.21, { base: hex("#b9b9be"), rough: 0.28, metal: 0.8 }, Y + 0.56);
      for (let k = 0; k < 4; k++) slot(0.62, D * 0.4, k % 2 ? satin : dark, 0.2 + k * 0.05, -0.25); slot(0.9, D * 0.24, dark, 0.44, -0.3); for (const [z, w] of [[0.13, 0.56], [0.27, 0.56], [0.41, 0.4]]) slot(W * w, 0.8, z < 0.3 ? { base: hex("#5a5a61"), rough: 0.35, metal: 0.6 } : dark, -0.42 + w / 2, z);
      on(solid(W * 0.52, 0.45, D * 0.055, 0.2, 0.1), -0.13, 0.2, satin); on(solid(W * 0.23, 0.9, D * 0.24, 0.5, 0.2), 0.32, 0.27, satin); on(solid(W * 0.16, 0.05, D * 0.16, 0.4, 0.02), 0.32, 0.27, gloss, Y + 0.88); for (let k = 0; k < 3; k++) on(solid(1.2, 0.9, 1.5, 0.1, 0.05, 1), 0.45, 0.06 + k * 0.045, dark);
      for (let k = 0; k < 6; k++) on(disc(0.28, 0.75, 0.06, 3), -0.44 + k * 0.03, 0.42, k % 2 ? steel : dark); lights(top); return 5;
    },
    memory() {
      const xs = [...new Set(L.map(l => l[0]))], w = Math.min(0.75, W / (xs.length + 0.2)), H = 4.3; // one stick for every row of lights
      for (const x of xs) { kit.add(plain(0.14, 1, D - 0.4), move(x, 0, 0), { base: hex("#16171a"), rough: 0.4 }); for (const [z, d] of [[-0.22, 0.46], [0.25, 0.4]]) kit.add(plain(0.17, 0.4, D * d), move(x, 0.02, z * D), gold);
        kit.add(solid(w, H - 1.4, D - 0.3, 0.12, 0.05, 2), move(x, 0.7, 0), satin); for (const s of [-1, 1]) { kit.add(solid(0.06, 1.5, D - 2.6, 0.03, 0.02, 1), move(x + s * w / 2, 1.2, 0), dark); for (const y of [1.55, 1.95, 2.35]) kit.add(plain(0.05, 0.08, D - 4), move(x + s * (w / 2 + 0.03), y, 0), steel); }
        const own = every.filter(i => L[i][0] === x), n = 48; trail([...Array(n + 1).keys()].map(k => [x, (k / n - 0.5) * (D - 0.6)]), own, (x, z) => ({ at: [x, H - 0.45, z], up: UP }), { wide: w - 0.06, high: 0.95, bed: false }); }
      return H;
    },
    cooler() {
      const R = Math.min(W, D) / 2 - 0.1, H = 7; kit.add(solid(R * 0.9, 0.5, R * 0.9, 0.2, 0.05), here, { base: hex("#a8653a"), rough: 0.25, metal: 0.85 }); kit.add(join([...Array(24).keys()].map(k => put(plain(0.12, 3.5, 2 * Math.sqrt(1 - ((k - 11.5) / 12.6) ** 2) * (R - 0.6)), (k - 11.5) / 11.5 * (R - 1), 0.5, 0))), here, { base: hex("#8a8a90"), rough: 0.35, metal: 0.85 });
      kit.add(block(2 * R, 2 * R, 1.6, [[0.4, 3.9], [0, 4.2], [0, H - 0.25], [0.08, H - 0.07], [0.25, H]], 7), here, body); fan(move(0, H, 0), R * 0.72, 9); for (const x of [-1, 1]) for (const z of [-1, 1]) kit.add(disc(0.32, 0.1, 0.03, 4), move(x * R * 0.8, H, z * R * 0.8), steel);
      lights(top, every, { wide: 0.7 }); return H;
    },
    case() {
      const w = W - 0.4, d = D - 0.8, H = 36, z = d / 2, Y = 1.2; for (const x of [-1, 1]) for (const q of [-1, 1]) kit.add(Shape.tube(1.1, 1.2, 0.95), move(x * (w / 2 - 2), 0.6, q * (d / 2 - 2.6)), rubber);
      kit.add(solid(w, H, d, 0.5, 0.2), move(0, Y, 0), body); kit.add(solid(w - 0.5, 0.5, H - 0.7, 0.5, 0.2), facing(0, Y + H / 2, z - 0.12), { base: hex("#323238"), rough: 0.72 }); kit.add(solid(w - 2.6, 0.06, H * 0.72, 0.5, 0.02), facing(0, Y + H * 0.61, z + 0.36), { base: hex("#0c0c0e"), rough: 0.7 });
      const r = Math.min(w * 0.35, H * 0.165); for (const y of [0.79, 0.44]) fan(facing(0, Y + H * y, z + 0.4), r, 9);
      kit.add(solid(0.06, H - 3, d - 2, 0.03, 0.02, 1), move(w / 2 + 0.01, Y + 1.5, 0), { base: hex("#08090b"), rough: 0.08 }); for (const y of [2, H - 2]) for (const q of [-1, 1]) kit.add(disc(0.4, 0.3, 0.06, 5), chain(move(w / 2 + 0.02, Y + y, q * (d / 2 - 1.5)), rz(rad(-90))), steel); // the glass side
      kit.add(disc(0.7, 0.18, 0.05), move(w / 2 - 2, Y + H - 0.03, z - 2.2), steel); for (const x of [0, 1.8]) kit.add(plain(1.2, 0.05, 0.5), move(x, Y + H - 0.02, z - 2.2), gloss); kit.add(solid(w - 4, 0.12, d - 8, 0.4, 0.04), move(0, Y + H - 0.03, -2), dark);
      lights((x, q) => ({ at: [x, Y + H * (0.5 - q / D * 1.28), z + 0.4], up: [0, 0, 1] }), every, { wide: 0.5, r: 0.45 }); return H + 2;
    },
    drive() {
      const H = 1.7; for (const x of [-1, 1]) for (const z of [-1, 1]) kit.add(disc(0.45, 0.2, 0.05, 4), move(x * (W / 2 - 1), 0, z * (D / 2 - 1)), rubber); kit.add(block(W - 0.2, D - 0.2, 0.9, [[0.25, 0.12], [0, 0.35], [0, H - 0.3], [0.1, H - 0.08], [0.3, H]]), here, body);
      kit.add(join([...Array(7).keys()].map(k => put(solid(W * 0.62, 0.08, 0.16, 0.07, 0.03, 2), 0, H - 0.03, -D * 0.33 + k * 0.5))), here, dark); kit.add(plain(0.95, 0.4, 0.1), move(0, 0.65, -D / 2 + 0.09), gloss); lights(top); return H;
    },
    other() {
      const H = 2.8; kit.add(solid(W - 1, 0.3, D - 1, 0.9), here, rubber); kit.add(block(W - 0.2, D - 0.2, 1.3, [[0.3, 0.2], [0, 0.5], [0, H - 0.5], [0.15, H - 0.15], [0.5, H]], 7), here, body); kit.add(block(W - 1.7, D - 1.7, 0.8, [[0, H - 0.05], [0, H + 0.02], [0.05, H + 0.05]]), here, gloss); kit.add(block(W - 1.95, D - 1.95, 0.7, [[0, H - 0.05], [0, H + 0.05], [0.08, H + 0.1]]), here, satin);
      lights(top, every, { r: 0.42 }); return H;
    },
    strip() {
      const points = L.length > 1 ? L : [[-KEY, 0], [KEY, 0]], gap = Math.hypot(points[1][0] - points[0][0], points[1][1] - points[0][1]), more = (a, b) => { const l = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1; return a.map((v, j) => v + (v - b[j]) / l * KEY * 0.42); }, N = points.length;
      const line = [more(points[0], points[1]), ...curve(points, Math.max(1, Math.min(8, Math.floor(300 / N)))), more(points[N - 1], points[N - 2])], at = y => line.map(([x, z]) => [x, y, z]), ups = line.map(() => UP);
      if (kind === "light") { kit.add(band(at(0.25), 1.3, 0.5, { ups, around: 10, e: 5 }), here, dark); trail(line, every, (x, z) => ({ at: [x, 0.45, z], up: UP }), { wide: 1.05, high: 0.7, power: 1.25, bed: false, cover: milky }); }
      else { // one small light for every LED, on a thin ribbon with copper pads between them
        kit.add(band(at(0.09), 1.05, 0.18, { ups, around: 8, e: 8 }), here, { base: hex("#1e1e22"), rough: 0.45 }); const chip = Math.min(0.52, gap * 0.62), marks = [], pads = [];
        L.forEach(([x, z], i) => { const a = points[Math.min(N - 1, i + 1)], b = points[Math.max(0, i - 1)], t = Math.atan2(a[1] - b[1], a[0] - b[0]), turned = (s, along) => { for (let k = 0; k < s.p.length; k += 3) { const p = s.p[k] + along, q = s.p[k + 2]; s.p[k] = x + p * Math.cos(t) - q * Math.sin(t); s.p[k + 2] = z + p * Math.sin(t) + q * Math.cos(t); } return Shape.smooth(s); };
          marks.push(turned(block(chip, 0.52, 0, [[0, 0.16], [0, 0.3], [chip * 0.12, 0.34]], 0), 0)); if (gap > 0.7) for (const s of [-1, 1]) pads.push(turned(put(plain(0.14, 0.02, 0.2), 0, 0.175, s * 0.28), gap / 2)); });
        const each = marks[0].p.length / 3; show(kit.add(join(marks), here, { ...glowing, base: hex("#77777a") }), 1.3, Array.from({ length: each * L.length }, (_, i) => Math.floor(i / each))); if (pads.length) kit.add(join(pads), here, gold);
      }
      const [end, next] = line, turn = Math.atan2(next[1] - end[1], next[0] - end[0]); kit.add(solid(0.9, 0.55, 1.3, 0.12, 0.05, 2), chain(move(end[0], 0, end[1]), ry(-turn)), satin); return 0.5;
    },
    bulb() {
      const R = Math.min(W, D) / 2 + 0.3; kit.add(block(4.8, 4.8, 3, [[0.1, 0], [0, 0.15], [0, 0.8], [0.12, 1], [0.7, 1.15], [1.1, 1.6], [1.2, 2.2]], 9), here, body); kit.add(Shape.tube(1.42, 0.5), move(0, 2.3, 0), steel);
      kit.glow(Shape.loft([[-1, 0.42], ...[...Array(17).keys()].map(k => { const a = rad(-65 + k * 9.6); return [Math.sin(a), Math.cos(a)]; })].map(([y, k]) => ({ o: [0, 2.5 + R + y * R * 0.98, 0], w: 2 * R * k, d: 2 * R * k }))), here, 1.1, milky); return 2.5 + 2 * R;
    },
    bowl() {
      const R = Math.min(W, D) / 2, tilt = chain(move(0, R * 0.92 + 0.35, 0), rx(rad(24))), skin = Shape.loft([...Array(13).keys()].map(k => { const a = rad(-84 + k * 7.2); return { o: [0, Math.sin(a) * R * 0.86, 0], w: 2 * R * Math.cos(a), d: 2 * R * Math.cos(a) }; }), undefined, undefined, 48); // a milky bowl on a small foot, its open side a little towards you
      kit.add(disc(R * 0.55, 0.5, 0.12), here, body); kit.add(Shape.tube(R * 0.24, 0.7), move(0, 0.6, 0), steel); kit.glow(skin, tilt, 0.5, milky); kit.add(Shape.arc(R * 0.99, 0.13, 0, ROUND), tilt, steel); kit.glow(block(1.94 * R, 1.94 * R, 9, [[0, -0.1], [0, 0], [R * 0.3, 0.12], [R * 0.7, 0.18]], 10), tilt, 1.25, milky); return 2 * R;
    },
    bar() {
      const tall = D / W > 4, w = tall ? 2 : Math.min(3.6, W), H = tall ? 52 : 25, high = tall ? 0.8 : 1.9, pill = (w, h, rows) => block(w, h, w / 2, rows, 9); // stands up, its lit side to the wall like products/hue.js
      if (tall) kit.add(solid(W + 0.8, 0.8, D - 1, 0.5, 0.2), here, body); else { kit.add(solid(W + 1.6, 0.55, D - 0.2, 3, 0.14, 9), here, satin); kit.add(solid(1.9, 2, 2.6, 0.5, 0.1), move(0, 0.4, 0), satin); }
      kit.add(pill(w, H, [[0.2, -1.7], [0, -1.5], [0, 1.6], [0.1, 1.9], [0.5, 2.1]]), facing(0, high + H / 2, 0), body); kit.glow(pill(w - 0.5, H - 0.5, [[0.5, -2.05], [0.15, -1.95], [0, -1.6]]), facing(0, high + H / 2, 0), 1.3); return high + H;
    },
  };
  make.keypad = make.keyboard;
  const look = kind === "led strip" || style === "strip" ? "strip" : kind === "light" ? (make[style] ? style : "bulb") : make[kind] ? kind : "other", high = make[look]();

  // ---- the light it throws around, and its name ----
  if (look === "bar") for (const y of [0.25, 0.75]) kit.lamp([0, high * y, -4], 2000, [0, 0, -1, 0.7]);
  else if (look === "bulb" || look === "bowl") kit.lamp([0, high * (look === "bowl" ? 0.4 : 0.6), 0], 1500); // inside, so it keeps its own color
  else if (kind === "light") for (const s of [-1, 1]) kit.lamp([s * W / 4, 4, -1], 700);
  else if (/speaker|microphone|case/.test(look)) for (const s of [-1, 1]) kit.lamp([s * W * 0.28, look === "microphone" ? 12.8 : 5, D / 2 + (look === "case" ? 7 : 3)], 40);
  else if (look === "graphics card") for (const s of [-1, 1]) kit.lamp([s * W / 4, 3, -D / 2 - 2], 40);
  else if (W < 18 && look !== "strip" && look !== "keypad" && look !== "keyboard") for (const s of [-1, 1]) kit.lamp([s * W * 0.3, 2.4, D * 0.1], 40); // small things: inside, so it shows on the desk around them
  else for (const s of [-1, 1]) kit.lamp([s * W / 4, Math.max(3, high + 3), 0], look === "strip" ? 26 : 40);
  kit.label(device.name, 0, Math.max(3, high + 3), 0);
};
