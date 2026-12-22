// node ui/3d/check-physics.js: moves everything in a made-up room around without a screen, and says what does not behave. Exit code 1 when something fails.
"use strict";
const fs = require("fs"), vm = require("vm"), read = f => fs.readFileSync(__dirname + "/" + f, "utf8").replace(/^"use strict";/m, "");
vm.runInThisContext(["vendor/cannon-es.js", "engine.js", "kit.js", "bodies.js", "physics.js"].map(read).join("\n") + "\n;Object.assign(globalThis, { Physics, Bodies, Mat, V });");
const FLOOR = -80, EYE = [10, 75, 190], turned = d => Mat.turned(d * Math.PI / 180), side = { id: "side", kind: "speaker", size: [6, 7] };
const ROOM = [
  ["desk", "desk", [0, 0, 0], 0], ["left", "monitor", [-50, 0, 40], 42], ["middle", "monitor", [4, 0, 24], 0], ["right", "monitor", [63, 0, 41], -38], ["camera", "camera", [2, 51.9, 24], 0], ["mic", "mic", [-24, 0.35, 50], 20],
  ["keyboard", "keyboard", [8, 0.35, 58], 0], ["mouse", "mouse", [42, 0.35, 66], -20], ["stand", "stand", [-66, 0, 70], 30], ["hue 1", "hue", [-24, 0, 14], 0], ["hue 2", "hue", [33, 0, 14], 0], ["speaker", "device", [70, 0, 70], 0, {}, side],
  ["pc", "pc", [-40, FLOOR, 46], 3], ["chair", "chair", [20, FLOOR, 130], 170, { seat: 48, recline: 11 }], ["bean bag", "beanbag", [100, FLOOR, 160], 0],
];
const room = (list = ROOM) => { const p = new Physics({ floor: FLOOR }); for (const [id, product, at, angle, options, device] of list) p.add(id, Bodies[product](options, device), at, turned(angle)); return p; };
const ids = list => list.filter(o => o[1] !== "desk").map(o => o[0]), far = (a, b) => Math.hypot(...a.map((v, i) => v - b[i])), angle = q => Mat.angle(q) * 180 / Math.PI, lean = q => 2 * Math.asin(Math.min(1, Math.hypot(q[0], q[2]))) * 180 / Math.PI;
const line = (p, to) => p.drag(EYE, V.sub(to, EYE)), run = (p, s, each) => { for (let k = 0; k < s * 60; k++) { p.step(1 / 60); each?.(k / 60); } }, all = p => Object.fromEntries([...p.things.keys()].map(id => [id, p.pose(id)]));
const top = (p, id) => { const t = p.things.get(id), { at } = p.pose(id); return [at[0], at[1] + t.high, at[2]]; };
const awake = p => [...p.things.values()].filter(t => t.b.sleepState !== 2).map(t => t.id);
const quiet = (p, most) => { let s = 0; do { p.step(1 / 60); s += 1 / 60; } while (awake(p).length && s < most + 1); return s; }; // seconds until nothing moves
let bad = 0; const test = (name, work) => { const wrong = []; let note = ""; try { note = work((ok, text) => { if (!ok && wrong.length < 4) wrong.push(text); }) || ""; } catch (e) { wrong.push(e.stack.split("\n").slice(0, 3).join(" ")); } if (wrong.length) bad++; console.log(wrong.length ? "FAIL" : "ok  ", name + (wrong.length ? ": " + wrong.join("; ") : note && " (" + note + ")")); };

// What may never happen, checked at every step
function watch(p, check, name) {
  const last = all(p); let time = p.world.time;
  return () => {
    const h = p.world.time - time || 1; time = p.world.time;
    for (const [id, t] of p.things) {
      const { at, q } = p.pose(id), low = t.floor ? FLOOR : 0, foot = t.foot.map(v => Mat.at(Mat.pose(at, q), [v[0], 0, v[1]])), v = far(at, last[id].at) / h; last[id].at = at;
      check([...at, ...q].every(Number.isFinite), `${name}: ${id} has no place any more`); check(at[1] + t.lo > low - 1, `${name}: ${id} sinks to ${(at[1] + t.lo - low).toFixed(1)}`); check(at[1] < low + 90, `${name}: ${id} flies up to ${at[1].toFixed(0)}`);
      check(v < 400, `${name}: ${id} goes ${v.toFixed(0)} cm/s`); check(lean(q) < 12, `${name}: ${id} leans ${lean(q).toFixed(0)} degrees`);
      if (!t.floor && !t.on) check(foot.every(f => Math.abs(f[0]) < 81.5 && f[2] > -1.5 && f[2] < 81.5), `${name}: ${id} is over the edge of the desk at ${at.map(v => v.toFixed(0))}`);
      if (t.floor) check(t.all.every(a => { const f = Mat.at(Mat.pose(at, q), [a[0], 0, a[1]]); return f[2] > -2.5 && f[0] > -113; }), `${name}: ${id} is in the wall or the curtain`);
      if (t.floor && !t.goal?.ghost) for (const s of [-67, 67]) check(Math.hypot(at[0] - s, at[2] - 40) > 12, `${name}: ${id} is inside a leg`);
    }
  };
}

test("at rest it stays at rest, and costs nothing", check => {
  const p = room(), was = all(p); let calls = 0; run(p, 5, () => { calls += p.step(1 / 60).length; }); check(!calls, "something moved without a reason"); check(Object.keys(was).every(id => far(p.pose(id).at, was[id].at) === 0), "something moved");
  const begin = performance.now(); for (let k = 0; k < 1000; k++) p.step(1 / 60); const ms = (performance.now() - begin) / 1000; check(ms < 0.05, `a step at rest takes ${ms.toFixed(3)} ms`);
});
test("pick finds what you point at, and the desk hides what is below it", check => {
  const p = room(ROOM.filter(o => o[1] !== "chair")), eye = [4, 47, 177], at = to => p.pick(eye, V.sub(to, eye)), world = (id, v) => { const { at, q } = p.pose(id); return Mat.at(Mat.pose(at, q), v).slice(0, 3); };
  const skin = (id, w) => { const { at, q } = p.pose(id), t = p.things.get(id), v = new CANNON.Quaternion(...q).inverse().vmult(new CANNON.Vec3(...V.sub(w, at))); return Math.min(...t.b.shapes.map((s, i) => { const l = v.vsub(t.mid).vsub(t.b.shapeOffsets[i]), c = t.b.shapeOrientations[i].inverse().vmult(l); return Math.abs(Math.max(...s.faceNormals ? s.faces.map((f, k) => s.faceNormals[k].dot(c.vsub(s.vertices[f[0]]))) : ["x", "y", "z"].map(k => Math.abs(c[k]) - s.halfExtents[k]))); })); };
  const try1 = (id, name = id) => { const s = p.things.get(id).body.shapes.at(id === "keyboard" ? 1 : id === "camera" ? 2 : -1), to = world(id, s.at), r = at(to); check(r?.id === id, `pointing at ${name} finds ${r?.id}`); if (r?.id !== id) return; check(skin(id, r.point) < 0.1, `the point on ${name} is ${skin(id, r.point).toFixed(1)} cm off its surface`); check(Math.abs(far(eye, r.point) - r.far) < 0.01, "far is wrong for " + name); };
  for (const id of ["left", "middle", "right", "camera", "mic", "keyboard", "mouse", "stand", "hue 1", "hue 2", "speaker"]) if (!id.startsWith("hue")) try1(id); else { const q = room(ROOM.filter(o => !["monitor", "camera", "chair"].includes(o[1]))), r = q.pick(eye, V.sub([q.pose(id).at[0], 20, 14], eye)); check(r?.id === id, `pointing at ${id} finds ${r?.id}`); }
  for (const id of ["middle", "keyboard"]) { const t = p.things.get(id); t.lean = [0.06, 0.15]; p.stand(t); p.place(t); try1(id, id + ", tilted"); }
  check(p.pick([4, 150, 120], V.sub([-40, FLOOR + 47, 46], [4, 150, 120])) === null, "the PC is found through the desk"); check(p.pick([-40, -40, 200], [0, 0, -1])?.id === "pc", "the PC is not found below the desk"); check(at([-15, 0, 74]) === null, "an empty spot on the desk is something");
});
test("woken all at once, everything stands still for 5 seconds", check => {
  const p = room(), was = all(p); let most = 0, slept = 0; for (const t of p.things.values()) if (!t.on) p.wake(t);
  run(p, 5, s => { for (const id in was) most = Math.max(most, far(p.pose(id).at, was[id].at)); if (awake(p).length) slept = s; }); check(most < 0.2, `something moved ${most.toFixed(2)} cm`); check(slept < 3, `awake after ${slept.toFixed(1)} s: ${awake(p)}`); return `at most ${most.toFixed(3)} cm, asleep after ${slept.toFixed(1)} s`;
});
test("everything can be dragged wildly, and nothing leaves its place", check => {
  let slow = 0; const jumps = [[60, 0, 70], [-75, 0, 10], [0, 0, 200], [400, 0, -300], [-60, 0, 75], [75, 0, 5], [-10, 0, 45], [-300, 0, 300], [30, 0, 60], [5, 40, -1]];
  for (const id of ids(ROOM)) {
    const p = room(), look = watch(p, check, "dragging " + id); check(p.grab(id, top(p, id)), "cannot grab " + id); const low = p.things.get(id).floor ? FLOOR : 0;
    for (const [x, y, z] of jumps) { line(p, [x, y + low, z]); run(p, 0.45, look); }
    for (let k = 0; k < 90; k++) { line(p, [70 * Math.sin(k / 7), low, 40 + 60 * Math.sin(k / 4)]); if (k % 9 === 0) p.turn(0.5); p.step(1 / 60); look(); }
    p.release(null); check(p.held === null, "still held"); const s = quiet(p, 4); slow = Math.max(slow, s); look(); check(s < 3, `${id} and the others are awake after ${s.toFixed(1)} s: ${awake(p)}`); for (const o in all(p)) check(lean(p.pose(o).q) < 0.1, `${o} does not stand up after dragging ${id}`);
  }
  return `asleep within ${slow.toFixed(1)} s`;
});
test("it follows your hand: light things quickly, heavy things slowly and low", check => {
  const lag = {}, up = {};
  for (const [id, to] of [["mouse", [0, 0.35, 70]], ["middle", [4, 0, 45]], ["chair", [-20, FLOOR, 150]]]) {
    const p = room(), q = p.pose(id).at, hand = [q[0], q[1] + 2, q[2]]; p.grab(id, hand); line(p, hand); run(p, 0.4); up[id] = p.pose(id).at[1] - q[1]; const from = p.pose(id).at, way = Math.hypot(to[0] - q[0], to[2] - q[2]);
    line(p, [to[0], hand[1], to[2]]); lag[id] = 9; run(p, 2, s => { const a = p.pose(id).at, gone = Math.hypot(a[0] - from[0], a[2] - from[2]); check(gone < way + 3, `${id} shoots past`); if (gone > way * 0.9) lag[id] = Math.min(lag[id], s); }); const a = p.pose(id).at; check(Math.hypot(a[0] - to[0], a[2] - to[2]) < 0.6, `${id} ends ${Math.hypot(a[0] - to[0], a[2] - to[2]).toFixed(1)} cm from your hand`);
  }
  check(lag.mouse < 0.5 && lag.middle < 1.2 && lag.chair < 1.6, "too slow: " + JSON.stringify(lag)); check(up.mouse > 2 && up.middle > 0.7 && up.middle < up.mouse, "lifts wrong: " + JSON.stringify(up)); return `90% of the way after ${lag.mouse.toFixed(2)}, ${lag.middle.toFixed(2)} and ${lag.chair.toFixed(2)} s`;
});
test("pointing at the horizon or the sky flings nothing away", check => {
  for (const id of ["mouse", "middle", "chair"]) for (const eye of [[10, 75, 190], [10, top(room(), id)[1] + 4, 180], [10, top(room(), id)[1] - 5, 180]]) {
    const p = room(), look = watch(p, check, "horizon with " + id), a = top(p, id); p.grab(id, a); p.drag(eye, V.sub(a, eye)); run(p, 0.5); const b = p.pose(id).at; check(Math.hypot(b[0] - a[0], b[2] - a[2]) < 0.5, `${id} moves before your hand does`);
    p.drag(eye, V.sub([a[0], a[1] + 2, a[2]], eye)); run(p, 0.5, look); const c = p.pose(id).at; check(eye[1] === 75 || far(b, c) < 22, `${id} jumps ${far(b, c).toFixed(0)} cm for 2 cm of your hand`); for (const d of [[0, 0, -1], [0, 1, -0.2], [1, 0.001, 0], [0, -0.001, -1]]) { p.drag(eye, d); run(p, 0.5, look); }
  }
});
test("let go with a target: it lands exactly there, upright", check => {
  let slow = 0;
  for (const [id, x, z, turn] of [["mouse", 44, 50, 10], ["mic", -20, 66, 45], ["middle", 6, 27, -5], ["stand", -64, 69, 60], ["hue 1", -20, 10, 30], ["pc", -30, 50, 0], ["chair", 30, 140, 180], ["bean bag", 105, 150, 20]]) {
    const p = room(), a = top(p, id), y = p.pose(id).at[1]; p.grab(id, a); line(p, a); run(p, 0.2); line(p, [x + 3, a[1], z + 3]); run(p, 0.8); p.release({ x, z, angle: turn * Math.PI / 180 }); let s = 0; const look = watch(p, check, "landing " + id);
    run(p, 1.5, k => { look(); const c = p.pose(id); if (Math.hypot(c.at[0] - x, c.at[2] - z) > 0.3) s = k; }); slow = Math.max(slow, s); quiet(p, 2); const { at, q } = p.pose(id), off = Math.hypot(at[0] - x, at[2] - z), wrong = Math.abs((angle(q) - turn + 540) % 360 - 180);
    check(off < 0.1, `${id} lands ${off.toFixed(2)} cm away`); check(wrong < 0.5, `${id} is turned ${wrong.toFixed(1)} degrees wrong`); check(lean(q) < 0.1, `${id} leans`); check(Math.abs(at[1] - y) < 0.36, `${id} hangs at ${at[1]}`); check(s < 0.6, `${id} takes ${s.toFixed(2)} s`);
  }
  return `there after ${slow.toFixed(2)} s at most`;
});
test("a heavy thing let go too early still goes where your hand was", check => {
  const p = room([["m", "monitor", [-30, 0, 40], 0], ["k", "keyboard", [30, 0.35, 65], 0]]), a = top(p, "m"); check(far(p.aimed("k").at, p.pose("k").at) === 0 && p.aimed("k").angle === 0, "aimed is not the pose of a thing you do not hold"); p.grab("m", a); line(p, a); p.step(1 / 60);
  for (let k = 1; k <= 6; k++) { line(p, [a[0] + 5 * k, a[1], a[2]]); p.step(1 / 60); } const { at, angle } = p.aimed("m"), was = p.pose("m").at[0]; check(Math.hypot(at[0], at[2] - 40) < 3 && at[1] === p.pose("m").at[1], `your hand is at 0, 40, not at ${at.map(v => v.toFixed(1))}`);
  p.release({ x: at[0], z: at[2], angle }); const s = quiet(p, 3), b = p.pose("m").at; check(Math.hypot(b[0] - at[0], b[2] - at[2]) < 0.1 && b[1] < 0.36, `it ends at ${b.map(v => v.toFixed(1))}`); check(s < 1.5, `it takes ${s.toFixed(1)} s`); return `let go ${(at[0] - was).toFixed(0)} cm early, at rest after ${s.toFixed(1)} s`;
});
test("it also gets to a place at the other side of the room", check => {
  for (const [id, x, z] of [["left", 48, 40], ["mouse", -70, 30], ["chair", -70, 140]]) for (const way of ["nudge", "release"]) { const p = room(ROOM.filter(o => ["desk", id].includes(o[0]))), a = top(p, id); if (way === "nudge") p.nudge(id, x, z, 0.3); else { p.grab(id, a); p.release({ x, z, angle: 0.3 }); } quiet(p, 3); const { at, q } = p.pose(id); check(Math.hypot(at[0] - x, at[2] - z) < 0.1 && Math.abs(Mat.angle(q) - 0.3) < 0.01, `${id} ends at ${at.map(v => v.toFixed(1))} with ${way}`); }
});
test("a thing that stood over the edge or against a leg can go back there", check => {
  const p = room([["s", "stand", [-74, 0, 70], 30], ["b", "beanbag", [37, FLOOR, 44], 0]]), was = all(p);
  for (const id of ["s", "b"]) for (const back of ["nudge", "release"]) { const a = top(p, id), { at, q } = was[id]; p.grab(id, a); line(p, a); run(p, 0.2); line(p, [a[0] + (id === "s" ? 25 : -30), a[1], a[2] - 10]); run(p, 0.6); if (back === "nudge") p.nudge(id, at[0], at[2], Mat.angle(q)); else p.release({ x: at[0], z: at[2], angle: Mat.angle(q) }); quiet(p, 3); if (id === "s" || back === "nudge") check(far(p.pose(id).at, at) < 0.1, `${id} ends ${far(p.pose(id).at, at).toFixed(1)} cm away with ${back}`); }
});
test("grab and let go without moving: it is back where it was", check => {
  for (const id of ids(ROOM)) for (const wait of [0, 0.3]) { const p = room(), a = p.pose(id); p.grab(id, top(p, id)); run(p, wait); p.release(null); quiet(p, 3); const b = p.pose(id); check(far(a.at, b.at) < 0.3 && Math.abs(angle(a.q) - angle(b.q)) < 0.5, `${id} moved ${far(a.at, b.at).toFixed(2)} cm`); check(id !== "camera" || p.things.get(id).on, "the camera fell off"); }
});
test("nudge glides there and leaves the neighbors alone", check => {
  const p = room(), was = all(p), look = watch(p, check, "nudge"); p.nudge("keyboard", 9, 60, 0.1); p.nudge("middle", 8, 26, 0); p.nudge("pc", -36, 46, 0); let up = 0; run(p, 1.5, () => { look(); up = Math.max(up, p.pose("keyboard").at[1]); });
  check(far(p.pose("keyboard").at, [9, 0.35, 60]) < 0.1 && far(p.pose("middle").at, [8, 0, 26]) < 0.1 && far(p.pose("pc").at, [-36, FLOOR, 46]) < 0.1, "not where it had to go"); check(up < 1.2, "it lifts too much"); check(!awake(p).length, "still awake");
  for (const id in was) if (!["keyboard", "middle", "pc", "camera"].includes(id)) check(far(was[id].at, p.pose(id).at) < 0.01, id + " was shoved"); check(far(p.pose("camera").at, [6, 51.9, 26]) < 0.1, "the camera stays behind");
});
test("the camera moves and turns with its monitor, comes off, and clips back on", check => {
  const p = room(), cam = p.things.get("camera"), a = top(p, "middle"); check(cam.on, "not clipped at the start"); p.grab("middle", a); line(p, a); run(p, 0.2); line(p, [a[0] - 5, a[1], a[2] + 12]); p.turn(0.3); let gap = 0;
  run(p, 1, () => { const m = p.pose("middle"), e = Mat.at(Mat.pose(m.at, m.q), [-2, 51.9, 0]); gap = Math.max(gap, far(e.slice(0, 3), p.pose("camera").at)); }); check(gap < 0.01, `it is ${gap.toFixed(2)} cm off its monitor`); check(Math.abs(angle(p.pose("camera").q) - angle(p.pose("middle").q)) < 0.1, "it does not turn along"); p.release(null); quiet(p, 3); check(cam.on, "it let go");
  const look = watch(p, check, "camera"); p.grab("camera", top(p, "camera")); line(p, [30, 0, 72]); run(p, 1, look); p.release(null); quiet(p, 3); let c = p.pose("camera").at; check(!cam.on && Math.abs(c[1] + cam.lo - 0.35) < 0.1 && Math.hypot(c[0] - 30, c[2] - 72) < 8, `it does not lie where you point, but at ${c.map(v => v.toFixed(1))}`);
  const m = p.pose("right"), e = Mat.at(Mat.pose(m.at, m.q), [8, 53, 0]).slice(0, 3); p.grab("camera", top(p, "camera")); line(p, e); run(p, 1, look); p.release(null); quiet(p, 3); check(cam.on?.m.id === "right", "it does not clip on the other monitor"); c = p.pose("camera"); check(Math.abs(angle(c.q) - angle(m.q)) < 0.1 && far(c.at, e) < 4, "it sits wrong on the other monitor");
  p.grab("camera", top(p, "camera")); p.remove("right"); run(p, 0.3, look); p.release(null); quiet(p, 3); check(!cam.on && p.pose("camera").at[1] < 6, "it floats when its monitor is gone");
});
test("pushed neighbors move by weight and stay upright", check => {
  const push = (id, other, from, to, turn = 0, gap = 36) => { const list = [["a", ...id, from, 0], ["b", ...other, [from[0] + gap, from[1], from[2]], turn]], p = room(list), look = watch(p, check, id + " against " + other), h = [from[0], from[1] + 2, from[2]]; p.grab("a", h); line(p, h); run(p, 0.2); for (let k = 0; k < 40; k++) { line(p, [from[0] + to * k / 40, h[1], h[2]]); p.step(1 / 60); look(); } run(p, 0.6, look); const w = p.pose("b").at[0] - from[0] - gap, a = p.pose("a").at[0] - from[0]; p.release(null); const s = quiet(p, 3); check(s < 3, "awake too long"); check(lean(p.pose("b").q) < 0.1, other + " does not stand up"); return [w, a]; };
  const [hue] = push(["monitor"], ["hue"], [-40, 0, 40], 40), [heavy, light] = push(["mouse"], ["monitor"], [-40, 0, 30], 60, 90), [pc] = push(["chair"], ["pc"], [-20, FLOOR, 160], 45, 0, 50), [chair] = push(["pc"], ["chair"], [-20, FLOOR, 160], 60, 0, 50);
  check(hue > 15, `a monitor pushes a Hue bar only ${hue.toFixed(1)} cm`); check(heavy < 0.5, `a mouse pushes a monitor ${heavy.toFixed(1)} cm`); check(light < 58, `the mouse goes through the monitor to ${light.toFixed(1)}`); check(pc > 5, `the chair pushes the PC only ${pc.toFixed(1)} cm`); check(chair > 10, `the PC pushes the chair only ${chair.toFixed(1)} cm`);
  return `Hue ${hue.toFixed(0)}, monitor ${heavy.toFixed(1)}, PC ${pc.toFixed(0)}, chair ${chair.toFixed(0)} cm`;
});
test("a monitor pushed at the top tips a little and stands up again", check => {
  const p = room([["m", "monitor", [0, 0, 40], 0]]), t = p.things.get("m"); p.wake(t); let most = 0, up = 0; for (let k = 0; k < 12; k++) { t.shove[1] = -40; p.step(1 / 60); } run(p, 2, s => { const l = lean(p.pose("m").q); most = Math.max(most, l); if (l > 0.3) up = s; }); check(most > 1 && most < 12, `it tips ${most.toFixed(1)} degrees`); check(up < 1.2, `it needs ${up.toFixed(1)} s to stand up`); return `${most.toFixed(1)} degrees, up after ${up.toFixed(1)} s`;
});
test("the mouse is lifted over the keyboard and put down beside it", check => {
  const p = room(), k = p.pose("keyboard").at, a = [42, 2, 66]; p.grab("mouse", a); line(p, a); run(p, 0.2); let high = 0; for (let i = 0; i <= 60; i++) { line(p, [42 - i * 1.1, 2, 60]); p.step(1 / 60); const c = p.pose("mouse").at; if (Math.abs(c[0] - 8) < 12) high = Math.max(high, c[1]); }
  check(high > 3.5, `it is only ${high.toFixed(1)} high above the keys`); check(far(p.pose("keyboard").at, k) < 3, `the keyboard is pushed ${far(p.pose("keyboard").at, k).toFixed(1)} cm`); line(p, [20, 2, 66]); run(p, 0.8); p.release(null); const s = quiet(p, 3), { at, q } = p.pose("mouse"); check(s < 3 && lean(q) < 0.1, "it does not come to rest"); return `${high.toFixed(1)} cm up, rests at ${at.map(v => v.toFixed(1))}`;
});
test("things that stand in each other, or over the edge, stay so and slide apart slowly when woken", check => {
  const list = [["a", "monitor", [0, 0, 30], 0], ["b", "monitor", [20, 0, 32], 10], ["c", "hue", [2, 0, 26], 0], ["d", "keyboard", [70, 0, 78], 0], ["e", "device", [95, 0, 40], 0, {}, side], ["f", "mouse", [66, 0, 74], 0], ["g", "device", [97, 0, 42], 0, {}, side]], p = room(list), was = all(p);
  run(p, 2); for (const id in was) check(far(p.pose(id).at, was[id].at) === 0, id + " moved by itself"); let most = 0; const last = all(p); for (const t of p.things.values()) p.wake(t);
  run(p, 4, () => { for (const id in was) { const at = p.pose(id).at; most = Math.max(most, far(at, last[id].at) * 60); last[id].at = at; } }); check(most < 25, `launched with ${most.toFixed(0)} cm/s`); check(!awake(p).length, "never comes to rest: " + awake(p)); for (const id in was) check(far(p.pose(id).at, was[id].at) < 14, `${id} goes ${far(p.pose(id).at, was[id].at).toFixed(1)} cm`); return `at most ${most.toFixed(0)} cm/s`;
});
test("90 careless moves in a row break nothing", check => {
  let seed = 7, slow = 0; const some = (a, b) => a + (b - a) * ((seed = seed * 16807 % 2147483647) / 2147483647), p = room(), look = watch(p, check, "moving around"), list = ids(ROOM);
  for (let k = 0; k < 90; k++) {
    const id = list[Math.floor(some(0, list.length))], t = p.things.get(id), low = t.floor ? FLOOR : 0, a = top(p, id), eye = [some(-90, 110), some(20, 120), some(150, 230)], to = () => [some(-90, 90), low + some(0, 20), some(-10, t.floor ? 220 : 90)]; if (some(0, 1) < 0.15) { const [x, , z] = to(); p.nudge(id, x, z, some(-3, 3)); run(p, 0.3, look); continue; }
    p.grab(id, [a[0], some(p.pose(id).at[1], a[1]), a[2]]); for (let j = 0; j < 4; j++) { const from = to(), end = to(), n = Math.floor(some(1, 30)); for (let i = 0; i <= n; i++) { p.drag(eye, V.sub(from.map((v, q) => v + (end[q] - v) * i / n), eye)); if (some(0, 1) < 0.1) p.turn(some(-0.6, 0.6)); p.step(some(0.004, 0.04)); look(); } }
    const [x, , z] = to(); p.release(some(0, 1) < 0.4 ? { x, z, angle: some(-3, 3) } : null); if (some(0, 1) < 0.5) { const s = quiet(p, 4); slow = Math.max(slow, s); check(s < 3, `after ${s.toFixed(1)} s still awake: ${awake(p)}`); for (const o in all(p)) check(lean(p.pose(o).q) < 0.1, `${o} does not stand up`); }
  }
  return `asleep within ${slow.toFixed(1)} s`;
});
test("a landing is heard, once", check => { const p = room(), heard = []; p.onland = (id, speed) => heard.push([id, speed]); p.grab("mouse", [42, 2, 66]); line(p, [42, 2, 66]); run(p, 0.5); p.release(null); quiet(p, 3); check(heard.length >= 1 && heard.length < 4 && heard.every(([id, v]) => id === "mouse" && v > 12), JSON.stringify(heard)); });
test("a step takes less than 2 ms with 15 things in the room", check => {
  const p = room(); let sum = 0, n = 0, worst = 0; const time = [];
  for (const id of ["mouse", "left", "keyboard", "chair", "middle", "pc"]) { const low = p.things.get(id).floor ? FLOOR : 0; p.grab(id, top(p, id)); for (let k = 0; k < 200; k++) { line(p, [60 * Math.sin(k / 15), low, 40 + 35 * Math.cos(k / 11)]); const b = performance.now(); p.step(1 / 60); const d = performance.now() - b; sum += d; n++; time.push(d); } p.release(null); run(p, 1); }
  time.sort((a, b) => a - b); worst = time[Math.floor(n * 0.99)]; check(sum / n < 2, `it takes ${(sum / n).toFixed(2)} ms`); return `${(sum / n).toFixed(2)} ms on average, 99% under ${worst.toFixed(2)} ms`;
});
console.log(bad ? bad + " failed" : "all fine"); process.exitCode = bad ? 1 : 0;
