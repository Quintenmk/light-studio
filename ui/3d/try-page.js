// Shows the owner's room without the program, with made-up colors: try.html?view=Room&hour=21&off=1. Used by shot.py.
"use strict";
const ask = new URLSearchParams(location.search), say = t => { document.getElementById("say").textContent += t + "\n"; };
addEventListener("error", e => say("ERROR " + e.message + " " + (e.filename || "") + ":" + e.lineno));
const RING = n => Array.from({ length: n }, (_, i) => { const a = i / n * 2 * Math.PI; return [3 * Math.cos(a), 3 * Math.sin(a), 0, 0, true]; });
const KEYS = []; for (let r = 0; r < 6; r++) for (let k = 0; k < 18; k++) KEYS.push([k - 8.6, r - 2.6, 1, 1, false]);
const DEVICES = { keyboard: { kind: "keyboard", grid: true, gamma: 1.15, lights: KEYS }, mouse: { kind: "mouse", gamma: 1.6, lights: [[0, 1.55], [0, -2.05], [-1.3, -2.55], [-1.6, -1.3], [-1.6, 0.05], [-1.55, 1.45], [-0.75, 2.95], [0.75, 2.95], [1.5, 0.9], [1.6, -0.75], [1.35, -2.4]] }, stand: { kind: "headset stand", gamma: 1.6, lights: [...RING(8), [0, 0.9]] }, hue: { kind: "light", hue: true, gamma: 1.6, lights: [[0, 0]] } };
var room, physics, sky; // for the console and for agents
(async () => {
  const file = await fetch("../../data/room.json").then(r => r.ok ? r.json() : null).catch(() => null) || { floor: -75, things: [], devices: [] }, colors = {};
  room = new Room3D(document.getElementById("c")); Object.assign(room.goal, VIEWS[ask.get("view")] || VIEWS.Front); for (const k of ["turn", "up", "far"]) if (ask.has(k)) room.goal[k] = +ask.get(k); if (ask.has("at")) room.goal.at = ask.get("at").split(",").map(Number); room.cam = { ...room.goal };
  for (const t of file.things) room.build(t.id, t.product, t.at, t.q, t.options);
  file.devices.forEach((d, i) => room.build(d.product + i, d.product, d.at, d.q, d.options, { id: d.product + i, ...DEVICES[d.product] }));
  const extra = ask.get("device"); if (extra) JSON.parse(extra).forEach((d, i) => room.build("extra" + i, "device", d.at || [0, 0, 30 + 20 * i], d.q || [0, 0, 0, 1], {}, { id: "extra" + i, gamma: 1.6, ...d }));
  if (typeof Sky !== "undefined") { sky = new Sky(room); sky.set(+(ask.get("hour") ?? 20)); }
  if (typeof tryMore === "function") tryMore(room, ask); // an agent's own test code, from a file it adds itself
  const paint = t => { const h = u => { u = (u % 1 + 1) % 1; return [0, 2, 4].map(k => { const v = Math.abs((u * 6 + k) % 6 - 3) - 1; return 255 * Math.max(0, Math.min(1, v)); }); };
    for (const o of room.objects.values()) if (o.device) colors[o.id] = o.device.lights.map(([x]) => ask.has("off") ? [0, 0, 0] : h((o.at[0] / KEY + x) / 90 - t / 20 + 0.75)); };
  let n = 0; const loop = () => { requestAnimationFrame(loop); paint(+(ask.get("t") ?? performance.now() / 1000)); if (sky?.step) sky.step(1 / 60); room.draw(colors); if (++n === 3) document.title = "ready"; }; loop();
})().catch(e => say("ERROR " + e.stack));
