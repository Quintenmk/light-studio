// SteelSeries Apex Pro TKL with its magnetic wrist rest. The origin is the middle of the keyboard itself, without the rest.
"use strict";
Products.keyboard = (kit, options = {}) => {
  const U = 1.905, W = 35.5, D = 13.9, TOP = 2.32, GAP = 0.28, LIE = -Math.PI / 2, F = -4.83, black = { base: hex("#2a2a2e"), rough: 0.5 };
  const plate = chain(move(0, TOP, 0), rx(rad(4))), on = (x, y, z) => chain(plate, move(x, y, z)); // everything on the plate leans 4 degrees with it

  // A soft block of stacked outlines with round corners. Each: [narrower, shorter, corner, height at x and z, further back]
  const block = (w, d, rings) => {
    const s = { p: [], n: [], u: [], i: [] }, N = 20, end = rings.length - 1, put = (x, y, z) => { s.p.push(x, y, z); s.u.push(0, 0); };
    for (const [nx, nz, r, y, back = 0] of rings) for (let q = 0; q < 4; q++) for (let k = 0; k < 5; k++) { // 4 points for each corner, 1 for each side
      const a = w / 2 - nx, b = d / 2 - nz, t = (q + Math.min(k, 3) / 3) * Math.PI / 2, c = Math.cos(t), n = Math.sin(t);
      const x = k < 4 ? [1, -1, -1, 1][q] * (a - r) + c * r : c * a, z = k < 4 ? [1, 1, -1, -1][q] * (b - r) + n * r : n * b; put(x, y(x, z), z - back);
    }
    put(0, rings[end][3](0, 0), -(rings[end][4] || 0));
    for (let g = 0; g <= end; g++) for (let j = 0; j < N; j++) { const a = g * N + j, b = g * N + (j + 1) % N; if (g < end) s.i.push(a, b, a + N, b, b + N, a + N); else s.i.push(a, b, N * (end + 1)); }
    return Shape.smooth(s);
  };
  const flat = (w, d, r, h) => block(w, d, [[0, 0, r, () => 0], [0, 0, r, () => h]]);

  // ---- the case, the metal plate and the wrist rest ----
  const shell = Shape.box(W - 0.2, 2, D - 0.2, 0.3, 3); // thicker at the back, a little narrower at the bottom
  for (let k = 0; k < shell.p.length; k += 3) { const t = (shell.p[k + 1] + 1) / 2; shell.p[k] *= 0.98 + 0.02 * t; shell.p[k + 1] = 0.1 + t * (TOP - 0.25 - shell.p[k + 2] * Math.tan(rad(4))); }
  kit.add(shell, Mat.id(), { base: hex("#28282c"), rough: 0.55 });
  for (const z of [-5.6, 5.6]) kit.add(Shape.box(30, 0.2, 0.9, 0.08, 1), move(0, 0.1, z), { base: hex("#26262a"), rough: 0.9 });
  kit.add(Shape.box(W, 0.3, D, 0.1, 3), on(0, -0.15, 0), { base: hex("#4a4a51"), rough: 0.4, metal: 0.6 });
  const pad = Shape.box(W - 0.1, 1.7, 8.94, 0.4, 5); // soft, and slowly down to the front
  for (let k = 0; k < pad.p.length; k += 3) pad.p[k + 1] = 0.1 + (pad.p[k + 1] + 0.85) / 1.7 * (1.7 - (pad.p[k + 2] + 4.47) * 0.03);
  kit.add(pad, move(0, 0, 11.42), { base: hex("#2e2e32"), rough: 0.92 });
  kit.add(Shape.box(W, 0.3, 9, 0.1, 2), move(0, 0.15, 11.42), { base: hex("#323237"), rough: 0.35 });

  // ---- the keys ----
  const sign = (g, x, y, r) => { // like the round SteelSeries sign: an open ring that curls around a dot
    g.lineWidth = r * 0.36; g.lineCap = "round"; g.beginPath(); g.arc(x, y, r * 0.82, -0.5, 4.1); g.stroke(); g.beginPath(); g.arc(x + r * 0.1, y - r * 0.08, r * 0.32, 0, 7); g.fill();
  };
  const legend = text => kit.text(64, 64, g => {
    g.fillStyle = g.strokeStyle = "#fff"; g.textAlign = "center"; g.textBaseline = "middle";
    const write = (t, y, px) => { g.font = `600 ${px}px Bahnschrift, "Segoe UI", Arial, sans-serif`; g.fillText(t, 32, y, 60); }, arrow = "▲▶▼◀".indexOf(text);
    if (text === "WIN") for (const [x, y] of [[22, 11], [33, 11], [22, 22], [33, 22]]) g.fillRect(x, y, 9, 9);
    else if (text === "SIGN") sign(g, 32, 21, 13);
    else if (arrow >= 0) { g.translate(32, 27); g.rotate(arrow * Math.PI / 2); g.beginPath(); g.moveTo(0, -9); g.lineTo(10, 7); g.lineTo(-10, 7); g.closePath(); g.fill(); }
    else { const [main, second] = text.split(" "); write(main, 18, main.length > 3 ? 20 : main.length > 1 ? 24 : 28); if (second) write(second, 46, second.length > 1 ? 16 : 21); }
  });
  const cap = (u, high, lean) => { // tapered with a hollow top; only the space bar is a little round
    const w = u * U - 0.15, half = w / 2 - 0.26, slope = Math.tan(rad(lean));
    const top = (x, z) => high - z * slope - (u > 3 ? 0.07 * (z / 0.68) ** 2 : 0.055 * (1 - Math.min(1, Math.abs(x) / half) ** 2));
    return kit.mesh(block(w, U - 0.15, [[0, 0, 0.16, () => 0], [0.2, 0.15, 0.2, (x, z) => top(x, z) - 0.07, 0.04], [0.26, 0.2, 0.2, top, 0.05], [0.5, 0.44, 0.14, top, 0.05]]));
  };
  const rows = [ // place, height and lean of each row. A number is an open space, [text, width] a wide key
    [F, 0.92, 8, ["ESC", 1, "F1", "F2", "F3", "F4", 0.5, "F5", "F6", "F7", "F8", 0.5, "F9", "F10", "F11", "F12"]],
    [-2.47, 0.92, 8, ["` ~", "1 !", "2 @", "3 #", "4 $", "5 %", "6 ^", "7 &", "8 *", "9 (", "0 )", "- _", "= +", ["←", 2], 0.25, "M1 INS", "M2 HOME", "M3 PGUP"]],
    [-0.565, 0.86, 4, [["TAB", 1.5], ..."QWERTYUIOP", "[ {", "] }", ["\\ |", 1.5], 0.25, "DEL", "END", "PGDN"]],
    [1.34, 0.82, 0, [["CAPS", 1.75], ..."ASDFGHJKL", "; :", "' \"", ["ENTER", 2.25]]],
    [3.245, 0.82, -4, [["SHIFT", 2.25], ..."ZXCVBNM", ", <", ". >", "/ ?", ["SHIFT", 2.75], 1.25, "▲"]],
    [5.15, 0.84, -6, [["CTRL", 1.25], ["WIN", 1.25], ["ALT", 1.25], ["", 6.25], ["ALT", 1.25], ["WIN", 1.25], ["SIGN", 1.25], ["CTRL", 1.25], 0.25, "◀", "▼", "▶"]],
  ];
  const caps = {}, tiles = {}, pictures = {}, sheet = kit.mesh(Shape.sheet(1.2, 1.2)), one = flat(1.4, 1.4, 0.1, 0.5), switches = { p: [], n: [], u: [], i: [] };
  for (const [z, high, lean, keys] of rows) {
    let x = -9.125 * U; // 18.25 units in all
    for (const key of keys) {
      if (typeof key === "number") { x += key * U; continue; }
      const [text, u] = Array.isArray(key) ? key : [key, 1], mid = x + u * U / 2, first = switches.p.length / 3; x += u * U;
      switches.p.push(...one.p.map((v, k) => v + [mid, 0, z][k % 3])); switches.n.push(...one.n); switches.u.push(...one.u); switches.i.push(...one.i.map(v => v + first));
      kit.glow(tiles[u] ||= kit.mesh(flat(u * U - 0.05, U - 0.05, 0.15, 0.08)), on(mid, 0, z), 0.6);
      kit.add(caps[[u, high, lean]] ||= cap(u, high, lean), on(mid, GAP, z), black);
      if (text) kit.glow(sheet, chain(on(mid, GAP + high + 0.006, z - 0.05), rx(rad(lean) + LIE)), 1.3, { picture: pictures[text] ||= legend(text), cut: true });
    }
  }
  kit.add(switches, plate, { base: hex("#26262a"), rough: 0.5 }); // all switches in one piece

  // ---- the small screen, the metal roller and the button ----
  const screen = kit.text(208, 80, g => { g.fillStyle = "#0b0b0e"; g.fillRect(0, 0, 208, 80); g.fillStyle = g.strokeStyle = "#fff"; sign(g, 40, 40, 23); });
  kit.add(Shape.box(3.7, 0.42, 1.8, 0.1, 3), on(13.54, 0.1, F), { base: hex("#26262a"), rough: 0.25 });
  kit.add(Shape.sheet(2.6, 1), chain(on(13.54, 0.318, F), rx(LIE)), { base: [1, 1, 1], rough: 0.12, picture: screen, glow: [0.9, 0.9, 0.95] });
  const ridges = Array.from({ length: 48 }, (_, k) => { const r = k % 2 ? 0.5 : 0.46, t = k / 24 * Math.PI; return [r * Math.cos(t), r * Math.sin(t)]; });
  kit.add(Shape.box(1.25, 0.12, 1.1, 0.05, 1), on(16.43, 0.02, -5.32), { base: hex("#26262a"), rough: 0.4 });
  kit.add(Shape.extrude(ridges, 1, 0, 0.06), chain(on(16.93, 0.12, -5.32), rz(rad(90))), { base: hex("#8d8d94"), rough: 0.3, metal: 0.9 });
  kit.add(Shape.box(1.1, 0.4, 0.72, 0.12, 3), on(16.43, 0.13, -4.28), black);
  kit.add(Shape.sheet(0.5, 0.13), chain(on(16.43, 0.336, -4.28), rx(LIE)), { base: [0.5, 0.5, 0.5], glow: [0.6, 0.6, 0.62], noShadow: true });

  // ---- the plug and the start of the braided cable, back left ----
  kit.add(Shape.box(1.35, 0.8, 1.9, 0.2, 3), move(-14.55, 1.2, -7.6), black);
  const bow = [[-14.55, 1.2, -8.3], [-14.55, 1.2, -10.2], [-14.7, 0.21, -10.2], [-15.8, 0.21, -12.4]], spot = t => [0, 1, 2].map(i => (1 - t) ** 3 * bow[0][i] + 3 * t * (1 - t) ** 2 * bow[1][i] + 3 * t * t * (1 - t) * bow[2][i] + t ** 3 * bow[3][i]);
  const cord = Array.from({ length: 41 }, (_, k) => { const way = V.norm(V.sub(spot(k / 40 + 0.01), spot(k / 40 - 0.01))), a = V.norm(V.cross(way, [0, 1, 0])), thick = k % 2 ? 0.42 : 0.37; return { o: spot(k / 40), w: thick, d: thick, a, b: V.cross(a, way) }; });
  kit.add(Shape.loft(cord, undefined, undefined, 10), Mat.id(), { base: hex("#2c2c30"), rough: 0.9 });

  for (const x of [-9, 9]) kit.lamp([x, 8, 0], 60);
  kit.label("SteelSeries Apex Pro TKL", 0, 6, 0);
};
