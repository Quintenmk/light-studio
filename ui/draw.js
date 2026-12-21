// Draws each type of device, in keys, around its own middle. colors: one [r, g, b] per light, or null.
"use strict";

const TAU = Math.PI * 2;
const BODY = ["#565962", "#33353b"], EDGE = "#74777f", DARK = "#141518", MID = "#2b2d32", LINE = "#0d0e10";

function rr(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2)); }

function solid(c, h, top = BODY[0], bottom = BODY[1]) {
  const g = c.createLinearGradient(0, -h / 2, 0, h / 2);
  g.addColorStop(0, top); g.addColorStop(1, bottom);
  c.fillStyle = g; c.fill();
  c.strokeStyle = EDGE; c.lineWidth = 0.06; c.stroke();
}
function disc(c, x, y, r, fill, line) {
  c.beginPath(); c.arc(x, y, r, 0, TAU);
  if (fill) { c.fillStyle = fill; c.fill(); }
  if (line) { c.strokeStyle = line; c.lineWidth = 0.07; c.stroke(); }
}
function lineTo(c, points, color, width = 0.07) {
  c.beginPath(); points.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y));
  c.strokeStyle = color; c.lineWidth = width; c.lineCap = "round"; c.stroke();
}
function rgb(color, alpha = 1) { return `rgba(${color[0]},${color[1]},${color[2]},${alpha})`; }
function bright(color) { return Math.max(color[0], color[1], color[2]); }

function glow(c, x, y, r, color, power = 1) {
  const level = bright(color) / 255; if (level < 0.02) return;
  color = color.map(v => Math.round(v / level)); power *= level; // dim light is faint, not dark
  const g = c.createRadialGradient(x, y, 0, x, y, r);
  g.addColorStop(0, rgb(color, 0.9 * power)); g.addColorStop(0.35, rgb(color, 0.35 * power)); g.addColorStop(1, rgb(color, 0));
  c.save(); c.globalCompositeOperation = "lighter"; c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r); c.restore();
}
function lens(c, x, y, r, color) { // one visible light
  disc(c, x, y, r, "#0b0c0e", "#3d4047");
  if (color && bright(color) > 4) { disc(c, x, y, r * 0.86, rgb(color)); glow(c, x, y, r * 3.4, color, 0.8); }
}
function lenses(c, dev, colors, r) { dev.lights.forEach((l, i) => lens(c, l[0], l[1], r, colors && colors[i])); }

function fan(c, x, y, r, blades = 7) {
  disc(c, x, y, r, DARK, "#3d4047");
  c.save(); c.translate(x, y); c.fillStyle = "#33353b";
  for (let i = 0; i < blades; i++) {
    c.rotate(TAU / blades); c.beginPath(); c.moveTo(r * 0.2, 0);
    c.quadraticCurveTo(r * 0.5, -r * 0.5, r * 0.88, -r * 0.22); c.quadraticCurveTo(r * 0.6, r * 0.02, r * 0.2, r * 0.14); c.fill();
  }
  c.restore(); disc(c, x, y, r * 0.26, MID, "#4d5058");
}

function mouseBody(c, w, h) {
  const a = w / 2 - 0.3, b = h / 2 - 0.2;
  c.beginPath(); c.moveTo(-a * 0.55, -b);
  c.bezierCurveTo(-a * 0.2, -b * 1.04, a * 0.3, -b * 1.04, a * 0.62, -b * 0.98);
  c.bezierCurveTo(a * 0.98, -b * 0.8, a * 0.84, -b * 0.3, a * 0.88, 0);
  c.bezierCurveTo(a * 0.98, b * 0.35, a * 1.06, b * 0.98, 0, b);
  c.bezierCurveTo(-a * 1.08, b * 0.98, -a * 1.06, b * 0.45, -a * 0.98, b * 0.2);
  c.bezierCurveTo(-a * 0.82, -b * 0.15, -a * 0.98, -b * 0.8, -a * 0.55, -b); c.closePath();
}

const PAINT = {
  "keyboard"(c, d, colors) {
    const [w, h] = d.size;
    lineTo(c, [[-w * 0.2, -h / 2], [-w * 0.2, -h / 2 - 0.5]], "#2b2d32", 0.28);
    rr(c, -w / 2, -h / 2, w, h, 0.45); solid(c, h);
    rr(c, -w / 2 + 0.2, -h / 2 + 0.2, w - 0.4, h - 0.4, 0.3); c.fillStyle = LINE; c.fill();
    d.lights.forEach(([x, y, kw, kh], i) => {
      kw = kw || 0.86; kh = kh || 0.86;
      const color = colors && colors[i], on = color && bright(color) > 4;
      rr(c, x - kw / 2, y - kh / 2, kw, kh, 0.14); c.fillStyle = "#26282d"; c.fill();
      if (on) { c.fillStyle = rgb(color, 0.92); c.fill(); }
      rr(c, x - kw / 2 + 0.1, y - kh / 2 + 0.06, Math.max(0.1, kw - 0.2), Math.max(0.1, kh - 0.22), 0.1);
      c.fillStyle = on ? "rgba(255,255,255,0.13)" : "#303238"; c.fill();
    });
  },
  "mouse"(c, d, colors) {
    const [w, h] = d.size;
    lineTo(c, [[0, -h / 2 + 0.2], [0, -h / 2 - 0.6]], "#2b2d32", 0.22);
    d.lights.forEach((l, i) => { if (l[4] && colors) { glow(c, l[0], l[1], 1.5, colors[i], 1); } }); // the strip is underneath
    mouseBody(c, w, h);
    if (d.lights.some(l => l[4])) { c.save(); c.lineWidth = 0.34; c.strokeStyle = "#0b0c0e"; c.stroke(); c.restore(); }
    d.lights.forEach((l, i) => {
      if (!l[4]) return;
      const color = colors && colors[i];
      if (!color || bright(color) < 5) return;
      c.save(); c.beginPath(); c.arc(l[0], l[1], 1.05, 0, TAU); c.clip(); mouseBody(c, w, h); c.strokeStyle = rgb(color); c.lineWidth = 0.2; c.stroke(); c.restore();
    });
    c.save(); c.scale(0.93, 0.95); mouseBody(c, w, h); solid(c, h, "#5a5d66", "#303238"); c.restore();
    const b = h / 2;
    lineTo(c, [[0, -b * 0.88], [0, -b * 0.12]], LINE, 0.09);
    lineTo(c, [[-w * 0.36, -b * 0.06], [-w * 0.15, -b * 0.14], [w * 0.15, -b * 0.14], [w * 0.36, -b * 0.06]], LINE, 0.07);
    rr(c, -0.32, -b * 0.8, 0.64, 1.35, 0.3); c.fillStyle = LINE; c.fill();
    const wheel = d.lights.findIndex(l => !l[4] && l[1] < -h * 0.15 && Math.abs(l[0]) < 0.5);
    const wc = wheel >= 0 && colors && colors[wheel];
    rr(c, -0.2, -b * 0.76, 0.4, 1.12, 0.18); c.fillStyle = wc && bright(wc) > 4 ? rgb(wc) : "#4d5058"; c.fill();
    if (wc) glow(c, 0, -b * 0.6, 1.1, wc, 0.7);
    rr(c, -w * 0.37, -b * 0.02, 0.17, 1.0, 0.08); c.fillStyle = LINE; c.fill();
    rr(c, -w * 0.38, b * 0.32, 0.17, 0.85, 0.08); c.fill();
    d.lights.forEach((l, i) => { if (!l[4] && i !== wheel) lens(c, l[0], l[1], 0.42, colors && colors[i]); });
  },
  "headset stand"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 1.3); solid(c, h);
    rr(c, -w * 0.47, -h * 0.47, w * 0.94, h * 0.94, 1.15); c.strokeStyle = "#0b0c0e"; c.lineWidth = 0.5; c.stroke();
    d.lights.forEach((l, i) => { if (l[4]) lens(c, l[0], l[1], 0.3, colors && colors[i]); });
    // a headset resting on it: band across, a cup on either side
    c.beginPath(); c.moveTo(-w * 0.27, 0.1); c.quadraticCurveTo(0, -h * 0.34, w * 0.27, 0.1);
    c.strokeStyle = "#0f1012"; c.lineWidth = 0.75; c.lineCap = "round"; c.stroke(); c.strokeStyle = "#8a8d96"; c.lineWidth = 0.45; c.stroke();
    for (const side of [-1, 1]) { rr(c, side * w * 0.27 - 0.55, -0.35, 1.1, 1.9, 0.5); solid(c, 2, "#6a6d76", "#3d4047"); }
    d.lights.forEach((l, i) => { if (!l[4]) lens(c, l[0], l[1], 0.34, colors && colors[i]); });
  },
  "headset"(c, d, colors) {
    const [w, h] = d.size, r = w * 0.34;
    c.beginPath(); c.arc(0, 0.5, r, Math.PI, 0); c.strokeStyle = "#0f1012"; c.lineWidth = 1.05; c.stroke();
    c.strokeStyle = "#41434a"; c.lineWidth = 0.8; c.stroke();
    for (const side of [-1, 1]) { rr(c, side * 0.33 * w - 1.35, h * 0.12 - 1.8, 2.7, 3.6, 1.1); solid(c, 4); disc(c, side * 0.33 * w, h * 0.12, 0.75, DARK); }
    lineTo(c, [[-0.33 * w, h * 0.12 + 1.5], [-w * 0.2, h * 0.44], [-0.4, h * 0.46]], "#41434a", 0.2); disc(c, -0.2, h * 0.46, 0.28, "#2b2d32", EDGE);
    lenses(c, d, colors, 0.2);
  },
  "mouse mat"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 0.8); c.fillStyle = "#17181b"; c.fill(); c.strokeStyle = "#303238"; c.lineWidth = 0.25; c.stroke();
    d.lights.forEach((l, i) => { if (colors) glow(c, l[0], l[1], 1.6, colors[i], 0.9); });
    lenses(c, d, colors, 0.16);
  },
  "speaker"(c, d, colors) {
    const [w, h] = d.size, pair = w > h, bw = pair ? w * 0.44 : w;
    for (const x of pair ? [-w * 0.28, w * 0.28] : [0]) {
      rr(c, x - bw / 2, -h / 2, bw, h, 0.5); solid(c, h);
      disc(c, x, -h * 0.26, bw * 0.17, DARK, EDGE); disc(c, x, -h * 0.26, bw * 0.07, "#41434a");
      disc(c, x, h * 0.12, bw * 0.36, DARK, EDGE); disc(c, x, h * 0.12, bw * 0.24, "#26282d", "#3d4047"); disc(c, x, h * 0.12, bw * 0.1, "#41434a");
    }
    lenses(c, d, colors, 0.17);
  },
  "microphone"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w * 0.38, h * 0.42, w * 0.76, h * 0.08, 0.2); solid(c, 0.5);
    lineTo(c, [[0, h * 0.2], [0, h * 0.42]], "#41434a", 0.35);
    rr(c, -w * 0.27, -h / 2, w * 0.54, h * 0.72, w * 0.27); solid(c, h);
    for (let y = -h * 0.36; y < -h * 0.02; y += 0.32) lineTo(c, [[-w * 0.17, y], [w * 0.17, y]], LINE, 0.13);
    lenses(c, d, colors, 0.2);
  },
  "gamepad"(c, d, colors) {
    const [w, h] = d.size, a = w / 2, b = h / 2;
    c.beginPath(); c.moveTo(-a * 0.55, -b * 0.8); c.lineTo(a * 0.55, -b * 0.8);
    c.bezierCurveTo(a, -b * 0.8, a * 1.02, b * 0.9, a * 0.78, b * 0.95); c.bezierCurveTo(a * 0.55, b, a * 0.45, b * 0.3, a * 0.25, b * 0.3);
    c.lineTo(-a * 0.25, b * 0.3); c.bezierCurveTo(-a * 0.45, b * 0.3, -a * 0.55, b, -a * 0.78, b * 0.95);
    c.bezierCurveTo(-a * 1.02, b * 0.9, -a, -b * 0.8, -a * 0.55, -b * 0.8); c.closePath(); solid(c, h);
    disc(c, -a * 0.3, b * 0.02, 0.55, DARK, EDGE); disc(c, a * 0.3, b * 0.02, 0.55, DARK, EDGE);
    rr(c, -a * 0.72, -b * 0.42, 1.0, 0.32, 0.08); c.fillStyle = DARK; c.fill(); rr(c, -a * 0.72 + 0.34, -b * 0.42 - 0.34, 0.32, 1.0, 0.08); c.fill();
    [[0, -0.38], [0.38, 0], [0, 0.38], [-0.38, 0]].forEach(([x, y]) => disc(c, a * 0.6 + x, -b * 0.36 + y, 0.17, "#5a5d66"));
    lenses(c, d, colors, 0.17);
  },
  "graphics card"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2 - 0.25, -h / 2 - 0.2, 0.3, h + 0.5, 0.05); c.fillStyle = "#8a8d96"; c.fill();
    rr(c, -w * 0.3, h / 2 - 0.1, w * 0.4, 0.4, 0.05); c.fillStyle = "#a08a4a"; c.fill();
    rr(c, -w / 2, -h / 2, w, h, 0.4); solid(c, h);
    [-1, 0, 1].forEach(i => fan(c, i * w * 0.31, 0.25, h * 0.36, 9));
    lenses(c, d, colors, 0.15);
  },
  "motherboard"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 0.25); solid(c, h, "#26292e", "#1a1c20");
    rr(c, -w * 0.47, -h * 0.46, w * 0.15, h * 0.42, 0.15); solid(c, h, "#4a4d55", "#2b2d32");
    rr(c, -w * 0.2, -h * 0.34, w * 0.28, h * 0.26, 0.1); c.fillStyle = "#3d4047"; c.fill(); rr(c, -w * 0.15, -h * 0.29, w * 0.18, h * 0.16, 0.05); c.fillStyle = "#8a8d96"; c.fill();
    for (let i = 0; i < 4; i++) { rr(c, w * 0.18 + i * 0.6, -h * 0.42, 0.28, h * 0.44, 0.05); c.fillStyle = i % 2 ? "#41434a" : DARK; c.fill(); }
    [0.12, 0.26, 0.4].forEach(y => { rr(c, -w * 0.4, h * y, w * 0.56, 0.36, 0.05); c.fillStyle = "#41434a"; c.fill(); });
    lenses(c, d, colors, 0.2);
  },
  "memory"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 0.18); solid(c, h);
    d.lights.forEach((l, i) => { const k = colors && colors[i]; rr(c, l[0] - w * 0.28, l[1] - 0.34, w * 0.56, 0.68, 0.1); c.fillStyle = k && bright(k) > 4 ? rgb(k) : DARK; c.fill(); if (k) glow(c, l[0], l[1], 1.2, k, 0.6); });
  },
  "cooler"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 0.6); solid(c, h);
    [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([x, y]) => disc(c, x * w * 0.43, y * h * 0.43, 0.16, LINE));
    fan(c, 0, 0, w * 0.44, 9); lenses(c, d, colors, 0.24);
  },
  "case"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 0.3); solid(c, h);
    rr(c, -w * 0.42, -h * 0.43, w * 0.84, h * 0.78, 0.2); c.fillStyle = "#101114"; c.fill(); c.strokeStyle = "#3d4047"; c.stroke();
    [-0.24, 0.05].forEach(y => fan(c, 0, h * y, w * 0.18)); disc(c, w * 0.34, h * 0.42, 0.2, DARK, "#5a5d66");
    lenses(c, d, colors, 0.2);
  },
  "drive"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 0.35); solid(c, h);
    rr(c, -w * 0.3, -h * 0.3, w * 0.6, h * 0.28, 0.1); c.fillStyle = "#41434a"; c.fill();
    lenses(c, d, colors, 0.17);
  },
  "light"(c, d, colors) {
    const [w, h] = d.size, color = colors && colors[0], on = color && bright(color) > 4;
    if (d.style === "bar") { // a light bar standing up: a dark back with a lit front
      if (on) { glow(c, 0, -h * 0.2, h * 1.15, color, 0.75); glow(c, 0, h * 0.2, h * 1.05, color, 0.6); }
      rr(c, -w / 2, -h / 2, w, h, 0.42); solid(c, h);
      rr(c, -w * 0.32, -h * 0.44, w * 0.64, h * 0.82, 0.3); c.fillStyle = on ? rgb(color) : "#8a8d96"; c.fill();
      if (on) { const g = c.createLinearGradient(-w * 0.3, 0, w * 0.3, 0); g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(0.5, "rgba(255,255,255,0.35)"); g.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = g; c.fill(); }
      rr(c, -w * 0.62, h / 2 - 0.12, w * 1.24, 0.28, 0.1); solid(c, 0.3);
    } else if (d.style === "bowl") {
      if (on) glow(c, 0, 0, w * 1.6, color, 0.9);
      disc(c, 0, 0, w / 2, "#4a4d55", EDGE); disc(c, 0, 0, w * 0.4, on ? rgb(color) : "#8a8d96");
    } else { // a bulb
      const r = w * 0.42;
      if (on) glow(c, 0, -h * 0.08, w * 1.7, color, 0.9);
      rr(c, -r * 0.46, r * 0.62, r * 0.92, r * 0.95, 0.12); solid(c, 1, "#8a8d96", "#5a5d66");
      c.beginPath(); c.arc(0, -h * 0.08, r, Math.PI * 0.75, Math.PI * 0.25); c.quadraticCurveTo(r * 0.5, r * 0.7, r * 0.45, r * 0.85); c.lineTo(-r * 0.45, r * 0.85); c.quadraticCurveTo(-r * 0.5, r * 0.7, -r * 0.71, r * 0.62); c.closePath();
      c.fillStyle = on ? rgb(color) : "#b4b7bf"; c.fill();
      disc(c, -r * 0.35, -h * 0.08 - r * 0.35, r * 0.2, "rgba(255,255,255,0.35)");
    }
  },
  "led strip"(c, d, colors) {
    const xs = d.lights.map(l => l[0]), ys = d.lights.map(l => l[1]);
    const gap = d.lights.length > 1 ? Math.hypot(xs[1] - xs[0], ys[1] - ys[0]) : 1, r = Math.min(0.24, Math.max(0.09, gap * 0.4));
    d.lights.forEach((l, i) => { if (colors) glow(c, l[0], l[1], 1.7, colors[i], Math.min(1, gap)); });
    lineTo(c, d.lights.length > 1 ? d.lights : [[-1, 0], [1, 0]], "#3d4047", 0.72); lineTo(c, d.lights.length > 1 ? d.lights : [[-1, 0], [1, 0]], "#1b1c20", 0.6);
    d.lights.forEach((l, i) => { const k = colors && colors[i]; rr(c, l[0] - r, l[1] - r, 2 * r, 2 * r, 0.05); c.fillStyle = k && bright(k) > 4 ? rgb(k) : "#8a8d96"; c.fill(); });
  },
  "other"(c, d, colors) {
    const [w, h] = d.size;
    rr(c, -w / 2, -h / 2, w, h, 0.7); solid(c, h);
    rr(c, -w * 0.38, -h * 0.38, w * 0.76, h * 0.76, 0.4); c.strokeStyle = LINE; c.lineWidth = 0.1; c.stroke();
    lenses(c, d, colors, 0.24);
  },
};
PAINT.accessory = PAINT.other;
PAINT.keypad = (c, d, colors) => {
  if (d.grid) return PAINT.keyboard(c, d, colors);
  const [w, h] = d.size;
  rr(c, -w / 2, -h / 2, w, h, 0.4); solid(c, h);
  for (let y = 0; y < 5; y++) for (let x = 0; x < 4; x++) { rr(c, -2.1 + x * 1.06, -2.9 + y * 1.06, 0.92, 0.92, 0.14); c.fillStyle = "#303238"; c.fill(); }
  lenses(c, d, colors, 0.17);
};

function drawDevice(c, dev, colors) {
  if (dev.style === "strip") return PAINT["led strip"](c, dev, colors);
  (PAINT[dev.kind] || PAINT.other)(c, dev, colors);
}

// A picture of one device that fits a canvas
function portrait(canvas, dev, colors, turn = 0, room = 0.86) {
  const ratio = window.devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return 1;
  if (canvas.width !== Math.round(w * ratio)) { canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio); }
  const c = canvas.getContext("2d"), [dw, dh] = turn % 2 ? [dev.size[1], dev.size[0]] : dev.size;
  const k = Math.min(w * room / dw, h * room / dh, 44);
  c.setTransform(ratio, 0, 0, ratio, 0, 0); c.clearRect(0, 0, w, h);
  c.translate(w / 2, h / 2); c.scale(k, k); c.rotate(turn * Math.PI / 2);
  drawDevice(c, dev, colors);
  return k;
}
