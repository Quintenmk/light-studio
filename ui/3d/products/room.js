"use strict";
// The room around the desk: wall, skirting board, floor and the curtains on the left. Same origin as the desk.
Products.room = (kit, options = {}) => {
  const floor = options.floor ?? -75, white = [1, 1, 1], turn = 2 * Math.PI;
  let seed = 5; const some = (from, to) => from + (to - from) * ((seed = seed * 16807 % 2147483647) / 2147483647); // chance, but the same every time
  kit.add(Shape.sheet(480, 250), move(50, floor + 125, -2), { base: hex("#a8997c"), rough: 0.95, noShadow: true });
  kit.add(Shape.box(480, 8, 1.3, 0.35), move(50, floor + 4, -1.5), { base: hex("#d8d3c6"), rough: 0.5, noShadow: true });
  kit.add(Shape.sheet(480, 420), chain(move(50, floor, 208), rx(rad(-90))), { base: hex("#63615c"), rough: 0.88, noShadow: true });

  // the curtains: one skin of heavy linen in deep waves, a little uneven, from the wall towards you
  const wave = 16, long = 230, high = 248, columns = Math.round(long / wave * 20), rows = 14, skin = { p: [], n: [], u: [], i: [] };
  for (let c = 0; c <= columns; c++) for (let r = 0; r <= rows; r++) {
    const s = c / columns * long, down = r / rows, a = turn * s / wave + 0.55 * Math.sin(s * 0.043 + 1) + 0.3 * Math.sin(s * 0.117) + down * (0.45 * Math.sin(s * 0.071 + 2) + 0.2 * Math.sin(s * 0.19));
    const deep = 5.3 * (0.9 + 0.1 * Math.sin(s * 0.093 + 0.4)) * (0.92 + 0.16 * down);
    skin.p.push(-118 + deep * Math.cos(a) + 0.8 * down * Math.sin(s * 0.05 + 3 * down), floor + 1.4 + (1 - down) * (high - 1.4), -1.2 + s + 1.05 * Math.sin(2 * a)); skin.u.push(a / turn / 4, down);
    if (c < columns && r < rows) { const q = c * (rows + 1) + r, n = q + rows + 1; skin.i.push(q, n, q + 1, n, n + 1, q + 1); }
  }
  const linen = kit.text(1024, 1024, (g, w, h) => { // four waves wide and the whole height
    g.fillStyle = "#8b8479"; g.fillRect(0, 0, w, h);
    const tint = (k, most) => k > 0 ? `rgba(198,190,176,${(k * most).toFixed(3)})` : `rgba(56,51,44,${(-k * most).toFixed(3)})`;
    for (let x = 0; x < w; x++) { g.fillStyle = tint(some(-1, 1), 0.16); g.fillRect(x, 0, 1, h); }
    for (let y = 0; y < h; y++) { g.fillStyle = tint(some(-1, 1), 0.03); g.fillRect(0, y, w, 1); }
    for (let k = 0; k < 3200; k++) { g.fillStyle = tint(k % 2 ? 1 : -1, some(0.05, 0.2)); g.fillRect(some(0, w), some(0, h), some(1, 2.2), some(8, 60)); }
    g.fillStyle = "rgba(40,36,30,.45)"; g.fillRect(0, h * (1 - 9 / high), w, 1.6); // the hem
    for (let k = 0; k < 4; k++) { const x = 128 + 256 * k, d = g.createLinearGradient(x - 112, 0, x + 112, 0); d.addColorStop(0, "rgba(26,22,18,0)"); d.addColorStop(0.5, "rgba(26,22,18,.58)"); d.addColorStop(1, "rgba(26,22,18,0)"); g.fillStyle = d; g.fillRect(x - 112, 0, 224, h); } // little light gets into the folds
  });
  kit.add(Shape.smooth(skin), Mat.id(), { base: white, picture: linen, cloth: true, rough: 0.95, noShadow: true });
};
