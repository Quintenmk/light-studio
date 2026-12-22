// What the monitors show in 3D: calm pictures, never what is really on them.
"use strict";
const SCREENS = {
  light: { left: [0.035, 0.039, 0.075], middle: [0.2, 0.23, 0.3], right: [0.22, 0.26, 0.35] }, // the average color of each picture, as light
  left(g, w, h) { const l = g.createLinearGradient(0, 0, w, h); l.addColorStop(0, "#232743"); l.addColorStop(1, "#151829"); g.fillStyle = l; g.fillRect(0, 0, w, h); taskbar(g, w, h, "#d5daea"); },
  middle(g, w, h) { const l = g.createLinearGradient(0, 0, 0, h * 0.56); l.addColorStop(0, "#3f6ea8"); l.addColorStop(0.6, "#8fb2d6"); l.addColorStop(1, "#e2b08c"); g.fillStyle = l; g.fillRect(0, 0, w, h);
    const ridge = (y, high, color, seed) => { g.fillStyle = color; g.beginPath(); g.moveTo(0, h); for (let x = 0; x <= w; x += 6) g.lineTo(x, y - high * (0.5 + 0.28 * Math.sin(x / w * 9 + seed) + 0.15 * Math.sin(x / w * 23 + seed * 3) + 0.07 * Math.sin(x / w * 61 + seed))); g.lineTo(w, h); g.fill(); };
    ridge(h * 0.6, h * 0.17, "#8d6a63", 1); ridge(h * 0.62, h * 0.1, "#5d4545", 4); const m = g.createLinearGradient(0, h * 0.6, 0, h); m.addColorStop(0, "#c99a84"); m.addColorStop(0.35, "#6f8fb4"); m.addColorStop(1, "#22406a"); g.fillStyle = m; g.fillRect(0, h * 0.61, w, h); taskbar(g, w, h, "#e8edf6"); },
  right(g, w, h) { const l = g.createLinearGradient(0, 0, w, h); l.addColorStop(0, "#8f98ab"); l.addColorStop(1, "#6d7689"); g.fillStyle = l; g.fillRect(0, 0, w, h); taskbar(g, w, h, "#dfe4ee"); },
};
function taskbar(g, w, h, color) { g.fillStyle = color; g.fillRect(0, h * 0.962, w, h); }
