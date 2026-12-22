// The 3D desk in the window: it keeps the room, the physics and Light Studio in step, and lets you move things.
"use strict";
let room3 = null; // null: not started yet, false: this PC can't show it, then the flat desk of app.js takes over
const made = new Map(), dirty = new Set(), past = []; // what each object was made from; what still has to be saved; where things stood, for undo
const r3 = { moved: null, env: null, last: 0, sent: 0, press: null, grid: null, guides: [], fresh: true, hourAt: 0, hourSent: 0, full: false };
const upright = angle => Mat.turned(angle), degrees = a => a * 180 / Math.PI;
const holding = () => room3 && r3.physics.held;

function startRoom() {
  if (room3 !== null) return;
  try {
    room3 = new Room3D($("room")); r3.physics = new Physics({ floor: S.room.floor }); r3.sky = new Sky(room3); r3.sky.set(hourNow()); r3.sky.step(60);
    const lines = room3.stage.picture(2048, 1024, (g, w, h) => { g.clearRect(0, 0, w, h); const k = w / 160; g.beginPath(); g.roundRect(k, k, w - 2 * k, h - 2 * k, 10 * k); g.clip(); g.fillStyle = "#fff"; for (let x = (ZERO[0] + 80) % KEY; x < 160; x += KEY) g.fillRect(x * k - 0.8, 0, 1.6, h); for (let z = ZERO[1] % KEY; z < 80; z += KEY) g.fillRect(0, z * k - 0.8, w, 1.6); });
    r3.grid = overlay(k => k.add(Shape.sheet(160, 80), chain(move(0, 0.42, 40), rx(rad(-90))), { base: [0, 0, 0], glow: [0.055, 0.065, 0.08], picture: lines, cut: true, noShadow: true }));
    r3.guides = [[0.16, 79], [159, 0.16]].map(([w, d]) => overlay(k => k.add(Shape.box(w, 0.06, d, 0.02, 1), move(0, 0.5, 0), { base: [0, 0, 0], glow: [0.1, 0.75, 1.5], noShadow: true })));
    $("desk").hidden = true; for (const id of ["room", "views", "sky"]) $(id).hidden = false; viewButtons(); skyBar();
  } catch (error) { room3 = false; act("note", { text: `The 3D desk can't be shown: ${error.message}\n${error.stack}` }); $("desk").hidden = false; for (const id of ["room", "views", "sky"]) $(id).hidden = true; }
}
const ZERO = [-8, 53.43]; // where the effects' (0, 0) is, as in room.py
function overlay(build) { const o = { product: "overlay", matrix: Mat.id(), things: [], lit: [], lights: [], names: [], hidden: true }; build(new Kit(room3.stage, o)); return room3.stage.add(o); }

// ---- the same things as Light Studio knows ----
function syncRoom() {
  startRoom(); if (!room3) return;
  const want = new Map(), again = r3.moved !== S.room.moved || r3.env !== S.current; r3.moved = S.room.moved; r3.env = S.current;
  for (const t of S.room.things) want.set(t.id, { product: t.product, at: t.at, q: t.q, options: t.options || {}, device: null });
  for (const d of onDesk()) want.set(d.id, { product: d.product, at: d.at, q: d.q, options: d.options || {}, device: d });
  for (const [id, w] of want) { w.sign = JSON.stringify([w.product, w.options, w.device && [w.device.kind, w.device.style, w.device.size, w.device.lights, w.device.name]]); const [x, y, z] = w.at; if (y >= 0 && y < 0.35 && x > -38 && x < 54 && z > 38 && z < 78) w.at = [x, 0.35, z]; } // on the mouse mat
  for (const id of [...room3.objects.keys()]) if (made.get(id) !== want.get(id)?.sign) { room3.remove(id); if (r3.physics.has(id)) r3.physics.remove(id); made.delete(id); dirty.delete(id); }
  for (const [id, w] of want) {
    const o = room3.objects.get(id);
    if (!o) {
      room3.build(id, w.product, w.at, w.q, w.options, w.device); made.set(id, w.sign);
      const body = (Bodies[w.product] || Bodies.device)(w.options, w.device); if (body.lives === "floor" && w.at[1] > -5) { w.at = [w.at[0], S.room.floor, w.at[2]]; room3.pose(id, w.at, w.q); }
      if (!body.fixed) r3.physics.add(id, body, w.at, w.q);
    } else if (again && r3.physics.has(id) && r3.physics.held !== id) { r3.physics.put(id, w.at, w.q); room3.pose(id, w.at, w.q); dirty.delete(id); }
    if (o) o.device = w.device;
  }
  if (again) past.length = 0;
  r3.fresh = true; showHour();
}
const poseOf = id => r3.physics.pose(id);
function rememberRoom() { past.push([...room3.objects.keys()].filter(id => r3.physics.has(id)).map(id => { const p = poseOf(id); return [id, [...p.at], [...p.q]]; })); if (past.length > 50) past.shift(); }
function undoRoom() {
  const then = past.pop(); if (!then) return;
  for (const [id, at, q] of then) { if (!r3.physics.has(id)) continue; const now = poseOf(id), same = now.at.every((v, i) => Math.abs(v - at[i]) < 0.05) && Math.abs(now.q.reduce((s, v, i) => s + v * q[i], 0)) > 0.99999; if (same) continue;
    if (Math.abs(now.at[1] - at[1]) < 0.5 && 1 - 2 * (now.q[0] ** 2 + now.q[2] ** 2) > 0.99) r3.physics.nudge(id, at[0], at[2], Mat.angle(q)); else { r3.physics.put(id, at, q); room3.pose(id, at, q); dirty.add(id); } }
}
function nudgeRoom(id, x, z, angle, note = true) { if (note) rememberRoom(); const p = poseOf(id); r3.physics.nudge(id, p.at[0] + x, p.at[2] + z, Mat.angle(p.q) + angle); }

// ---- the grid: things you let go glide to it, or level with something else if that is close ----
function target(id) {
  const { at: [x, , z], angle: now } = r3.physics.aimed(id), o = room3.objects.get(id); // where your hand is, also when something heavy lags behind if (["pc", "chair", "beanbag"].includes(o.product) || o.at[1] < -5) return null;
  const deg = degrees(now), square = Math.round(deg / 90) * 90, angle = rad(Math.abs(deg - square) < 10 ? square : Math.round(deg / 5) * 5), out = { angle, level: [null, null] };
  [["x", x, 0, ZERO[0]], ["z", z, 2, ZERO[1]]].forEach(([k, v, i, zero], n) => {
    let best = zero + Math.round((v - zero) / (KEY / 2)) * KEY / 2, least = 1.3;
    for (const [other, p] of room3.objects) if (other !== id && r3.physics.has(other) && p.at[1] > -5 && p.product !== "camera") { const far = Math.abs(p.at[i] - v); if (far < least) { least = far; best = p.at[i]; out.level[n] = best; } }
    out[k] = best;
  });
  return out;
}

// ---- looking around and moving ----
const canvas3 = $("room"), spotOf = e => { const r = canvas3.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
canvas3.addEventListener("pointerdown", e => {
  if (!room3?.from || r3.press) return; if (/INPUT|SELECT/.test(document.activeElement?.tagName)) document.activeElement.blur(); document.querySelector(".menu")?.remove();
  const [x, y] = spotOf(e), hit = e.button === 0 && !e.shiftKey && !S.example.length ? r3.physics.pick(...room3.ray(x, y)) : null;
  r3.press = { x, y, hit, moved: false, pan: e.button !== 0 || e.shiftKey, free: e.altKey }; try { canvas3.setPointerCapture(e.pointerId); } catch { /* a made-up event */ }
});
canvas3.addEventListener("pointermove", e => {
  if (!room3?.from) return; // not drawn yet
  const [x, y] = spotOf(e), p = r3.press;
  if (!p) { canvas3.style.cursor = !S.example.length && r3.physics.pick(...room3.ray(x, y)) ? "grab" : "default"; return; }
  const dx = x - p.x, dy = y - p.y; if (!p.moved && Math.hypot(dx, dy) < 4) return;
  if (!p.moved && p.hit) { rememberRoom(); r3.physics.grab(p.hit.id, p.hit.point); picked = null; $("tools").hidden = true; }
  p.moved = true; canvas3.style.cursor = p.hit ? "grabbing" : "move"; r3.fresh = true;
  if (p.hit) { p.ray = room3.ray(x, y); p.free = e.altKey; return; }
  p.x = x; p.y = y; const g = room3.goal;
  if (p.pan) { const a = rad(g.turn), k = g.far / 900; g.at = [Math.max(-150, Math.min(150, g.at[0] - (dx * Math.cos(a) + dy * Math.sin(a)) * k)), g.at[1], Math.max(-20, Math.min(200, g.at[2] + (dx * Math.sin(a) - dy * Math.cos(a)) * k))]; }
  else { g.turn -= dx * 0.3; g.up = Math.max(-4, Math.min(88, g.up + dy * 0.3)); }
  mark(null);
});
function letGo(cancel) {
  const p = r3.press; r3.press = null; if (!p || !room3) return; canvas3.style.cursor = "default";
  if (r3.physics.held) { const id = r3.physics.held; if (p.ray) r3.physics.drag(...p.ray); r3.physics.release(p.free || cancel ? null : target(id)); picked = id; }
  else if (!p.moved) { picked = p.hit ? p.hit.id : null; if (bar === "settings" && part === "devices" && detail && picked && device(picked)) detail = picked; }
  r3.fresh = true; render();
}
canvas3.addEventListener("pointerup", () => letGo(false)); canvas3.addEventListener("pointercancel", () => letGo(true)); canvas3.addEventListener("contextmenu", e => e.preventDefault());
canvas3.addEventListener("wheel", e => {
  e.preventDefault(); if (!room3) return; r3.fresh = true;
  if (r3.physics.held) return r3.physics.turn(-Math.sign(e.deltaY) * rad(15));
  room3.goal.far = Math.max(26, Math.min(330, room3.goal.far * Math.exp(e.deltaY * 0.001))); mark(null);
}, { passive: false });
function keyRoom(e) { // true if the 3D desk used this key
  if (!room3 || S.example.length) return false;
  if (e.ctrlKey && e.key.toLowerCase() === "z") { undoRoom(); return true; }
  const way = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (!way || !picked || !r3.physics.has(picked) || r3.physics.held) return false;
  const now = performance.now(), step = KEY * (e.shiftKey ? 0.5 : 1); nudgeRoom(picked, way[0] * step, way[1] * step, 0, !(now - r3.keyAt < 800)); r3.keyAt = now; return true; // a row of small steps is undone at once
}

// ---- buttons over the picture ----
function mark(name) { document.querySelectorAll("#views [data-view]").forEach(b => b.setAttribute("aria-pressed", b.dataset.view === name)); }
function viewButtons() {
  $("views").replaceChildren(...Object.keys(VIEWS).map(name => button(name, () => { const g = room3.goal, v = VIEWS[name]; Object.assign(g, v, { at: [...v.at] }); room3.cam.turn += Math.round((v.turn - room3.cam.turn) / 360) * 360; mark(name); r3.fresh = true; }, "", { "data-view": name })),
    button("Bigger", e => { r3.full = !r3.full; $("env").classList.toggle("full", r3.full); e.target.textContent = r3.full ? "Smaller" : "Bigger"; r3.fresh = true; }, "size"));
  mark("Front");
}
const hourNow = () => { if (S.room.hour !== null) return S.room.hour; const d = new Date(); return d.getHours() + d.getMinutes() / 60; };
const clock = h => `${String(Math.floor(h + 1 / 120) % 24).padStart(2, "0")}:${String(Math.floor((h + 1 / 120) % 1 * 60)).padStart(2, "0")}`;
function skyBar() {
  const input = el("input", { type: "range", min: 0, max: 24, step: 0.05, "aria-label": "Time of day in the room" });
  input.style.setProperty("--day", `linear-gradient(to right, ${Array.from({ length: 25 }, (_, h) => Sky.color(h % 24)).join(",")})`);
  input.addEventListener("input", () => { const hour = Math.min(23.99, Number(input.value)); S.room.hour = hour; r3.sky.set(hour); showHour(); const now = performance.now(); clearTimeout(r3.hourTimer); r3.hourTimer = setTimeout(() => act("hour", { hour }), now - r3.hourSent > 200 ? 0 : 200); r3.hourSent = now; });
  $("sky").replaceChildren(el("span", { id: "skyWords" }), input, button("Now", () => { S.room.hour = null; act("hour", { hour: null }); r3.sky.set(hourNow()); showHour(); }, "", { id: "skyNow", title: "Follow the clock of this PC" }));
  showHour();
}
function showHour() {
  const box = $("sky"), input = box.querySelector("input"); if (!input) return; const h = hourNow();
  if (document.activeElement !== input || S.room.hour === null) input.value = h; $("skyWords").textContent = `${Sky.words(h)}, ${clock(h)}`; $("skyNow").setAttribute("aria-pressed", S.room.hour === null); r3.sky.set(h); r3.fresh = true;
}
function toolsRoom() {
  const box = $("tools"), o = picked && !holding() && room3.objects.get(picked), d = o && device(picked); box.hidden = !o || !r3.physics.has(picked); if (box.hidden) { box.dataset.id = ""; return; }
  if (box.dataset.id !== picked) { box.dataset.id = picked; const id = picked;
    box.replaceChildren(...[d ? button("Blink", () => act("identify", { id })) : el("span", {}, o.names[0]?.text || id[0].toUpperCase() + id.slice(1)), button("Turn", () => nudgeRoom(id, 0, 0, rad(-45))), d && button("Settings", () => { bar = "settings"; part = "devices"; detail = id; if (r3.full) $("views").querySelector(".size").click(); render(); })].filter(Boolean)); }
  const p = room3.spot([o.at[0], o.at[1], o.at[2]]), w = canvas3.clientWidth, h = canvas3.clientHeight; box.hidden = !p; if (!p) return;
  box.style.left = Math.min(w - 120, Math.max(120, p[0])) + "px"; box.style.top = Math.max(60, Math.min(h - 96, p[1] + 34)) + "px";
}
function namesRoom() {
  const box = $("names"), on = tour === 0 || tour === 1 || bar === "settings"; box.hidden = !on; if (!on) return;
  const list = onDesk().filter(d => d.id !== picked && room3.objects.has(d.id)); while (box.children.length < list.length) box.append(el("span")); while (box.children.length > list.length) box.lastChild.remove();
  list.forEach((d, i) => { const o = room3.objects.get(d.id), p = room3.spot([o.at[0], o.at[1] + 1, o.at[2]]), s = box.children[i]; s.hidden = !p; if (!p) return; if (s.textContent !== d.name) s.textContent = d.name; s.style.left = p[0] + "px"; s.style.top = p[1] + "px"; });
}

// ---- every frame ----
function frameRoom(now) {
  const seconds = Math.min(0.15, (now - r3.last) / 1000), p = r3.press; r3.last = now; let busy = false;
  if (p?.ray && r3.physics.held) r3.physics.drag(...p.ray);
  for (const id of r3.physics.step(seconds)) { const { at, q } = poseOf(id); room3.pose(id, at, q); dirty.add(id); busy = true; }
  if (dirty.size && now - r3.sent > (busy ? 90 : 0)) { r3.sent = now; act("put", { poses: [...dirty].map(id => { const { at, q } = poseOf(id); return [id, at, q]; }) }); dirty.clear(); }
  if (S.room.hour === null && now - r3.hourAt > 20000) { r3.hourAt = now; showHour(); }
  const held = holding(), to = held && !p?.free ? target(held) : null, set = (o, on) => { if (o.hidden === on) { o.hidden = !on; busy = true; } };
  set(r3.grid, !!to); r3.guides.forEach((g, i) => { const v = to?.level[i], on = v !== null && v !== undefined; set(g, on); if (on) g.matrix = i ? move(0, 0, v) : move(v, 0, 40); });
  const c = room3.cam, g = room3.goal, gliding = Math.abs(c.turn - g.turn) + Math.abs(c.up - g.up) + Math.abs(c.far - g.far) + Math.hypot(...V.sub(c.at, g.at)) > 0.05, light = r3.sky.step(seconds);
  if (!(busy || gliding || light || r3.fresh || held)) return; // nothing changed: leave the graphics card alone
  r3.fresh = false; room3.draw(colors, held); toolsRoom(); namesRoom();
}
stream.addEventListener("message", () => { r3.fresh = true; }); // new colors
