// Weight and touch for the things in the room, on top of cannon-es. Everything is in cm, kg, seconds and radians.
// Cannon does what happens when things touch: pushing, resting on each other, sliding to a stop. How far something leans is done
// here (lean), so nothing can topple by accident, and your hand is a spring that is only as strong as the thing is heavy (steer).
"use strict";
const Physics = (() => {
  const G = 981, LOW = 6.5, { sin, cos, min, max, abs, hypot, PI, SQRT1_2: S } = Math; // LOW: you lift something over a thing up to this high
  const fit = (v, lo, hi) => max(lo, min(hi, v)), wrap = a => a - 2 * PI * Math.round(a / 2 / PI), spin = ([x, z], a) => [x * cos(a) + z * sin(a), z * cos(a) - x * sin(a)];
  const vec = a => new CANNON.Vec3(...a), awake = b => b.sleepState !== CANNON.Body.SLEEPING, corner = (x, z) => [x * S, z * S, 69 * S + (z > 0 ? 69 : -11) * S + 11, "foot"];
  // Where things may be: [direction x, z, how far that way, what of the thing counts]. The first list is the desk with its round corners and the wall behind it
  const DESK = [[1, 0, 80, "foot"], [-1, 0, 80, "foot"], [0, 1, 80, "foot"], [0, -1, 0, "foot"], corner(1, 1), corner(-1, 1), corner(1, -1), corner(-1, -1), [0, -1, 1.9, "all"]];
  const FLOOR = [[1, 0, 190, "all"], [-1, 0, 111, "all"], [0, 1, 250, "all"], [0, -1, 0.8, "all"]];

  // One solid shape: seen from above (poly) with its height, and as cannon knows it
  const part = s => {
    const [x, y, z] = s.at, box = s.type === "box" || s.lying, turn = (s.turn || 0) * PI / 180, [w, h, d] = s.type === "box" ? s.size : s.lying ? [s.lying === "x" ? s.h : 2 * s.r, 2 * s.r, s.lying === "z" ? s.h : 2 * s.r] : [2 * s.r, s.h, 2 * s.r];
    const poly = box ? [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(([a, b]) => spin([a * w / 2, b * d / 2], turn)) : Array.from({ length: 8 }, (_, i) => [s.r * 1.04 * sin(i * PI / 4), s.r * 1.04 * cos(i * PI / 4)]);
    return { poly: poly.map(([a, b]) => [a + x, b + z]), lo: y - h / 2, hi: y + h / 2, size: w * h * d * (box ? 1 : PI / 4), solid: box ? new CANNON.Box(vec([w / 2, h / 2, d / 2])) : new CANNON.Cylinder(s.r * 1.04, s.r * 1.04, h, 8), at: vec(s.at), turn };
  };
  const laid = (p, yaw, x, z) => p.poly.map(v => { const [a, b] = spin(v, yaw); return [a + x, b + z]; });
  // How deep two outlines overlap and which way `a` gets out, or null when that is not more than `more` (below 0: how close they may come)
  const cross = (a, b, more) => {
    let best = null;
    for (const [p, q, way] of [[a, b, 1], [b, a, -1]]) for (let i = 0; i < p.length; i++) {
      const [x, z] = p[i], [X, Z] = p[(i + 1) % p.length], l = hypot(X - x, Z - z), nx = (Z - z) / l, nz = (x - X) / l; let pl = Infinity, ph = -Infinity, ql = Infinity, qh = -Infinity;
      for (const [u, v] of p) { const d = u * nx + v * nz; pl = min(pl, d); ph = max(ph, d); } for (const [u, v] of q) { const d = u * nx + v * nz; ql = min(ql, d); qh = max(qh, d); }
      const up = qh - pl, down = ph - ql, deep = min(up, down), k = up < down ? way : -way; if (deep <= more) return null; if (!best || deep < best.deep) best = { deep, x: nx * k, z: nz * k };
    }
    return best;
  };

  return class Physics {
    constructor({ floor = -75 } = {}) {
      const w = this.world = new CANNON.World({ gravity: new CANNON.Vec3(0, -G, 0) }), m = w.defaultContactMaterial;
      this.floor = floor; this.things = new Map(); this.held = null; this.onland = null; this.loose = false; this.idle = 0;
      w.solver.iterations = 15; m.contactEquationStiffness = m.frictionEquationStiffness = 1e8; m.contactEquationRelaxation = m.frictionEquationRelaxation = 3;
      w.narrowphase.enableFrictionReduction = true; w.narrowphase.createFrictionFromAverage = function (n) { // one friction for all points of a contact. Cannon's own mixes up the two sides, and its solver takes this force for a push per step
        const list = this.result.slice(-n), a = list[0].bi.thing, b = list[0].bj.thing, t = a || b; m.friction = a && b ? 0.7 * min(a.body.friction, b.body.friction) : t.goal ? 0 : t.slide;
        if (this.createFrictionEquationsFromContact(list[0], this.frictionResult)) for (const f of this.frictionResult.slice(-2)) { f.maxForce *= w.dt; f.minForce *= w.dt; for (const r of ["ri", "rj"]) { f[r].set(0, 0, 0); for (const c of list) f[r].vadd(c[r].scale(1 / n), f[r]); } }
      };
      w.broadphase.needBroadphaseCollision = (a, b) => this.meet(a, b);
      const still = (shape, at, only) => { const b = new CANNON.Body({ type: CANNON.Body.STATIC, shape, position: vec(at), material: new CANNON.Material({ restitution: 0 }) }); b.only = only; w.addBody(b); return b; };
      const level = (y, only) => still(new CANNON.Plane(), [0, y, 0], only).quaternion.setFromEuler(-PI / 2, 0, 0);
      level(floor, t => t.floor); level(0, t => !t.floor); level(0.35, t => t.mat);
      // the desk as the things on the floor meet it: the top, the frame below it, and two legs with a long foot
      const solid = t => t.floor && !t.skip.has(this.desk) && !t.goal?.ghost, legs = [-67, 67].flatMap(x => [[[7.4, -floor, 7.4], [x, floor / 2, 40]], [[7, 6, 68], [x, floor + 3, 40]]]);
      const boxes = [[[160, 2.3, 80], [0, -1.15, 40]], [[140, 2.9, 58], [0, -3.75, 40]], ...legs]; this.table = boxes.map(([s, at]) => still(new CANNON.Box(vec(s.map(v => v / 2))), at, solid));
      this.desk = { parts: boxes.map(([size, at]) => part({ type: "box", size, at })), p: new CANNON.Vec3(), yaw: 0, reach: 120, high: 0, m: Infinity, skip: new Set(), b: this.table[0] };
      w.addEventListener("preStep", () => { // after cannon worked out all speeds, before anything moves: nothing gets faster than sensible
        for (const t of this.things.values()) { const v = t.b.velocity, a = t.b.angularVelocity, flat = hypot(v.x, v.z), top = t.goal ? 280 : 110; if (flat > top) { v.x *= top / flat; v.z *= top / flat; } v.y = min(v.y, t.goal ? 120 : 60); a.y = fit(a.y, -9, 9); }
      });
    }

    // ---- what is in the room ----
    add(id, body, at, q = [0, 0, 0, 1]) {
      this.remove(id); if (body.fixed) return; // the desk and the walls are always there
      const m = body.mass, floor = body.lives === "floor", parts = body.shapes.map(part), lo = min(...parts.map(p => p.lo)), feet = parts.filter(p => p.lo < lo + 1), rolls = floor && body.friction < 0.2;
      const size = parts.reduce((s, p) => s + p.size, 0), mid = parts.reduce((s, p) => s.vadd(p.at.scale(p.size / size)), new CANNON.Vec3()); // the middle of its weight; p is the product's own origin
      const b = new CANNON.Body({ mass: m, material: new CANNON.Material({ restitution: body.bounce }), linearDamping: 0.35, angularDamping: 0.97, sleepSpeedLimit: Infinity });
      for (const p of parts) b.addShape(p.solid, p.at.vsub(mid), new CANNON.Quaternion().setFromEuler(0, p.turn, 0));
      const all = parts.flatMap(p => p.poly), foot = feet.flatMap(p => p.poly), wide = l => [0, 1].map(k => max(...l.map(p => p[k])) - min(...l.map(p => p[k]))), [w, d] = wide(all);
      b.invInertia.set(0, 12 / m / (w * w + d * d), 0); b.updateInertiaWorld(true); // pushes only turn it around its upright axis; leaning is done in lean()
      const t = {
        id, body, b, parts, floor, m, mid, all, foot, p: new CANNON.Vec3(), lo: body.clip ? lo : 0, high: max(...parts.map(p => p.hi)), base: min(...wide(foot)) / 2, reach: max(...all.map(p => hypot(...p))), slide: body.friction / feet.length,
        quick: fit(15 * m ** -0.28, 6.5, 26), might: fit(2600 * m ** -0.42, 600, 7000), speed: fit(200 * m ** -0.2, 95, 240), // how fast your hand moves it, and how strong
        lift: rolls ? 0 : floor ? fit(3 - 0.15 * m, 1, 3) : fit(3.4 - 0.35 * m, 1.2, 3.2), sway: rolls ? 0 : min(0.16, 0.11 * m ** -0.3),
        yaw: 0, lean: [0, 0], tilt: [0, 0], pull: [0, 0], shove: [0, 0], was: [0, 0, 0], skip: new Set(), slack: null, home: null, mat: false, on: null, goal: null, fall: 0, still: 0, spot: null, calm: 0, up: 0, heard: 0, fresh: false, shown: null,
      };
      b.thing = t; this.things.set(id, t); this.world.addBody(b); this.put(id, at, q);
    }
    remove(id) {
      const t = this.things.get(id); if (!t) return; if (this.held === id) this.held = null;
      this.world.removeBody(t.b); this.things.delete(id);
      for (const o of this.things.values()) { o.skip.delete(t); if (o.on?.m === t) { o.on = null; this.loose = true; } if (o.goal?.edge?.m === t) { if (this.held === o.id) o.goal.edge = null; else o.goal = null; } }
    }
    has(id) { return this.things.has(id); }
    put(id, at, q = [0, 0, 0, 1]) {
      const t = this.things.get(id); if (!t) return; if (this.held === id) this.held = null;
      for (const o of t.skip) o.skip.delete(t); t.skip.clear();
      t.p.set(...at); t.b.quaternion.set(...q); t.yaw = Mat.angle(q); t.goal = t.on = null; t.lean = [0, 0]; t.tilt = [0, 0]; t.slack = null; this.place(t); this.rest(t, false); t.shown = this.look(t); t.home = [...t.slack];
      for (const o of this.things.values()) if (o.on?.m === t) this.follow(o); else if (o.body.clip && !o.on && !awake(o.b)) this.cling(o);
      this.loose = true;
    }
    pose(id) { const t = this.things.get(id); return t ? { at: t.p.toArray(), q: t.b.quaternion.toArray() } : null; }
    aimed(id) { // where your hand wants the thing you hold, or where anything else is
      const t = this.things.get(id); if (!t) return null; const g = this.held === id ? t.goal : { x: t.p.x, z: t.p.z, yaw: t.yaw }; return { at: [g.x, t.p.y, g.z], angle: wrap(g.yaw) };
    }
    place(t) { t.b.quaternion.vmult(t.mid, t.b.position); t.b.position.vadd(t.p, t.b.position); }
    look(t) { return [...t.p.toArray(), ...t.b.quaternion.toArray().map(v => v * 50)]; }
    pick(from, dir) { const r = this.first(from, dir); return r?.t ? { id: r.t.id, point: r.point, far: r.far } : null; }
    first(from, dir, but = null) { // the first thing on this line, or the desk
      const l = hypot(...dir), ray = new CANNON.Ray(vec(from), vec(from.map((v, i) => v + dir[i] / l * 2000))), r = new CANNON.RaycastResult(); ray.skipBackfaces = true; ray.mode = CANNON.Ray.CLOSEST;
      ray.intersectBodies([...this.table, ...[...this.things.values()].filter(t => t !== but).map(t => t.b)], r);
      return r.hasHit ? { t: r.body.thing, point: r.hitPointWorld.toArray(), far: r.distance } : null;
    }

    // ---- your hand ----
    grab(id, point) {
      this.release(null); const t = this.things.get(id); if (!t) return false; const p = t.p, edge = t.on;
      const hold = t.b.quaternion.inverse().vmult(vec(point || [p.x, p.y + t.high, p.z]).vsub(p)); t.on = null; this.wake(t); this.held = id;
      t.goal = { x: p.x, z: p.z, yaw: t.yaw, hold, spot: null, level: null, far: 0, edge, y: edge ? p.y + 0.6 : null }; return true;
    }
    drag(from, dir) {
      const t = this.things.get(this.held); if (!t) return; const g = t.goal, d = V.norm(dir); if (t.body.clip && this.reachFor(t, from, d)) return;
      if (!g.level) { // seen almost from the side, a level plane would fling it away at the smallest move, so then the plane stands up a little
        const [a, b] = spin([g.hold.x, g.hold.z], g.yaw), at = [g.x + a, t.p.y + g.hold.y, g.z + b], s = V.norm(V.sub(at, from)), flat = hypot(s[0], s[2]) || 1, k = abs(s[1]) < 0.2 ? (0.2 + s[1]) / flat : 0;
        g.level = { at, n: [-s[0] / flat * k, 1, -s[2] / flat * k] };
      }
      const { n, at } = g.level, up = V.dot(V.sub(at, from), n), down = V.dot(d, n), far = up * down > 0 ? min(600, up / down) : 600, flat = far < 600 ? 1 : hypot(d[0], d[2]) || 1; // towards the horizon: far away, and the edge stops it
      g.spot = [from[0] + d[0] / flat * far, from[2] + d[2] / flat * far]; this.aim(t);
    }
    turn(angle) { const t = this.things.get(this.held); if (!t) return; t.goal.yaw += angle; this.aim(t); } // by this much, on top of what it was
    release(target) {
      const t = this.things.get(this.held); this.held = null; if (!t) return; const g = t.goal, v = t.b.velocity, k = min(1, 40 / (hypot(v.x, v.z) || 1));
      if (target) this.glide(t, target.x, target.z, target.angle ?? g.yaw);
      else if (g.edge) t.goal = { ...this.along(g.edge), edge: g.edge, time: 0 };
      else this.drop(t, k); // you put things down, you do not throw them
    }
    drop(t, k = 1) {
      const v = t.b.velocity, { x, z } = t.p; t.goal = null; v.x *= k; v.z *= k; this.mark(t); const [a, b] = this.free(t, x, z, t.yaw); if (a !== x || b !== z) t.goal = { x: a, z: b, yaw: t.yaw, time: 0, last: true };
    }
    nudge(id, x, z, angle) { const t = this.things.get(id); if (!t) return; if (this.held === id) this.held = null; t.on = null; this.wake(t); this.glide(t, x, z, angle ?? t.yaw, true); }

    // ---- where to ----
    glide(t, x, z, yaw, ghost = false) { // ghost: it passes the others without touching them
      const edge = t.body.clip && this.near(x, 0, z, 4, Infinity); if (edge) { t.goal = { ...this.along(edge), edge, ghost, time: 0 }; return; }
      const g = t.goal = { x, z, yaw, ghost, time: 0 }; [g.x, g.z] = this.inside(t, x, z, yaw); if (!ghost || t.floor && this.laps(t, this.desk, [g.x, this.floor, g.z], 3, yaw)) [g.x, g.z] = this.free(t, g.x, g.z, yaw);
    }
    aim(t) { const g = t.goal; if (!g.spot) { [g.x, g.z] = this.inside(t, g.x, g.z, g.yaw); return; } const [a, b] = spin([g.hold.x, g.hold.z], g.yaw); [g.x, g.z] = this.inside(t, g.spot[0] - a, g.spot[1] - b, g.yaw); }
    // The nearest place that keeps it on the desk or in the room. slack: what stood over the edge from the start may stay there. v: its speed, stopped at the edge
    inside(t, x, z, yaw, v = null) {
      const list = t.floor ? FLOOR : DESK, first = !t.slack, away = t.goal && this.held !== t.id, pts = { foot: t.foot.map(p => spin(p, yaw)), all: t.all.map(p => spin(p, yaw)) }; if (first) t.slack = list.map(() => 0); else if (away) t.slack = t.slack.map((s, i) => max(s, t.home[i])); // it may go back to where it stood
      for (let pass = 0; pass < (first ? 1 : 3); pass++) list.forEach(([nx, nz, far, what], i) => {
        let over = -Infinity; for (const p of pts[what]) over = max(over, (p[0] + x) * nx + (p[1] + z) * nz - far); if (first) { t.slack[i] = max(0, over); return; }
        if (v && !away) t.slack[i] = min(t.slack[i], max(0, over)); const o = over - t.slack[i]; if (o <= 0) return;
        x -= nx * o; z -= nz * o; if (v) { const out = v.x * nx + v.z * nz; if (out > 0) { v.x -= out * nx; v.z -= out * nz; } }
      });
      return [x, z];
    }
    ground(t, x = t.p.x, z = t.p.z) { return (t.floor ? this.floor : x > -38 && x < 54 && z > 38 && z < 78 ? 0.35 : 0) - t.lo; }
    others(t) { return [...this.things.values()].filter(o => o !== t && !o.on && o.floor === t.floor); }
    around(t) { return t.floor ? [...this.others(t), this.desk] : this.others(t); }
    // The deepest overlap of these two when `t` stands at x, y, z, or null
    laps(t, o, [x, y, z] = t.p.toArray(), more = 0.3, yaw = t.yaw) {
      const c = o.p; let best = null; if (hypot(c.x - x, c.z - z) > t.reach + o.reach + 1) return null;
      for (const p of t.parts) for (const q of o.parts) if (min(p.hi + y - q.lo - c.y, q.hi + c.y - p.lo - y) > max(0, more)) { const r = cross(laid(p, yaw, x, z), laid(q, o.yaw, c.x, c.z), more); if (r && (!best || r.deep > best.deep)) best = r; }
      return best;
    }
    over(t, x, z) { // how high it must be here to pass over the low things below it
      let y = -Infinity;
      for (const o of this.others(t)) {
        const c = o.p; if (o.high - o.lo > LOW || c.y > t.p.y + 1 || t.skip.has(o) || hypot(c.x - x, c.z - z) > t.reach + o.reach + 1) continue;
        for (const p of t.parts) for (const q of o.parts) { const need = c.y + q.hi - p.lo + 0.8; if (need > y && cross(laid(p, t.yaw, x, z), laid(q, o.yaw, c.x, c.z), -1)) y = need; }
      }
      return y;
    }
    // The nearest place where it can go down without standing in anything. Something small may lie on something low when it fits
    free(t, x, z, yaw) {
      const all = this.around(t).filter(o => !t.skip.has(o)), hits = (o, x, z, more) => this.laps(t, o, [x, this.ground(t, x, z), z], more, yaw), under = all.filter(o => hits(o, x, z, 0.3)), o = under[0]; if (!o) return [x, z];
      const dot = ([a, b]) => [[a, b], [a + 0.1, b], [a, b + 0.1]]; if (under.length === 1 && o.high < LOW && o.parts.some(q => laid({ poly: t.foot }, yaw, x, z).every(f => cross(dot(f), laid(q, o.yaw, o.p.x, o.p.z), 0)))) return [x, z];
      for (let r = 1; r < 160; r += r < 12 ? 1 : 4) for (let k = 0; k < 24; k++) { const to = [x + r * cos(k * PI / 12), z + r * sin(k * PI / 12)], [a, b] = this.inside(t, ...to, yaw); if (hypot(a - to[0], b - to[1]) < 0.01 && !all.some(o => hits(o, a, b, -0.3))) return to; }
      return [t.p.x, t.p.z]; // no room anywhere: it stays
    }

    // ---- the camera on its monitor ----
    near(x, y, z, side, tall) { // the monitor edge close to this place
      let best = null;
      for (const m of this.things.values()) {
        const e = m.body.ledge; if (!e) continue; const p = m.p, [a, b] = spin([x - p.x, z - p.z], -m.yaw), d = hypot(max(0, abs(a) - e.width / 2), b), most = e.width / 2 - 3;
        if (d < side && abs(y - p.y - e.y) < tall && (!best || d < best.d)) best = { m, d, at: vec([fit(a, -most, most), e.y, 0]), yaw: 0, exact: vec([a, y - p.y, b]) };
      }
      return best;
    }
    cling(t) { const p = t.p, e = this.near(p.x, p.y, p.z, 3, 2); if (e) t.on = { m: e.m, at: e.exact, yaw: wrap(t.yaw - e.m.yaw) }; return !!e; }
    along({ m, at, yaw }) { const p = m.b.quaternion.vmult(at).vadd(m.p); return { x: p.x, y: p.y, z: p.z, yaw: m.yaw + yaw }; }
    follow(t) { const { m, at, yaw } = t.on; m.b.quaternion.vmult(at, t.p); t.p.vadd(m.p, t.p); m.b.quaternion.mult(new CANNON.Quaternion().setFromEuler(0, yaw, 0), t.b.quaternion); t.yaw = m.yaw + yaw; this.place(t); t.fresh = true; }
    reachFor(t, from, d) { // it goes where you point: to the edge of a monitor, or else just in front of what is there
      const g = t.goal, h = g.hold; let best = null;
      for (const m of this.things.values()) {
        const e = m.body.ledge; if (!e) continue; const c = m.b.quaternion.vmult(vec([0, e.y + h.y, h.z])).vadd(m.p).toArray(), u = [cos(m.yaw), 0, -sin(m.yaw)], w = V.sub(c, from), k = V.dot(u, d), s = fit((k * V.dot(w, d) - V.dot(w, u)) / max(0.01, 1 - k * k), -e.width / 2, e.width / 2);
        const p = c.map((v, i) => v + u[i] * s), far = V.dot(V.sub(p, from), d), miss = hypot(...p.map((v, i) => v - from[i] - d[i] * far)), most = e.width / 2 - 3; if (far > 0 && miss < 7 && (!best || miss < best.miss)) best = { m, miss, at: vec([fit(s - h.x, -most, most), e.y, 0]), yaw: 0 };
      }
      g.edge = best; if (best) { Object.assign(g, this.along(best)); g.y += 0.6; return true; }
      const hit = this.first(from, d, t); g.far = hit ? hit.far - 3 : g.far || hypot(...V.sub(t.p.toArray(), from));
      g.spot = [from[0] + d[0] * g.far, from[2] + d[2] * g.far]; this.aim(t); g.y = fit(from[1] + d[1] * g.far - h.y, this.ground(t, g.x, g.z) + 1.5, 70); return true;
    }

    // ---- time ----
    step(seconds) {
      const all = [...this.things.values()]; if (!all.some(t => awake(t.b))) this.idle = 0;
      if (this.loose) { this.loose = false; for (const t of all) if (t.body.clip && !t.on && !t.goal && !awake(t.b) && !this.cling(t) && t.p.y > this.ground(t) + 8) this.wake(t); } // its monitor is gone
      if (seconds > 0 && all.some(t => awake(t.b))) { const n = fit(Math.round(seconds * 120), 1, 8), h = min(seconds, 0.067) / n; for (let k = 0; k < n; k++) this.tick(h, all); }
      const moved = []; for (const t of all) if (t.fresh) { t.fresh = false; const now = this.look(t); if (now.some((v, i) => abs(v - t.shown[i]) > 1e-3)) { t.shown = now; moved.push(t.id); } }
      return moved;
    }
    tick(h, all) {
      this.idle = all.some(t => t.goal) ? 0 : this.idle + h; // how long nobody moved anything
      for (const t of all) if (awake(t.b)) {
        const v = t.b.velocity, y = this.ground(t); t.fresh = true; t.mat = !t.floor && y + t.lo > 0.3; this.lean(t, h); t.was = [v.x, v.y, v.z]; if (t.goal) this.steer(t, h);
        const drop = y - t.p.y; if (drop <= 0 && v.y - G * h < drop / h) { t.fall = -v.y; v.y = drop / h + G * h - 1; } // it stops at the surface, not a little in it
      }
      this.world.step(h); for (const c of this.world.contacts) this.touch(c);
      for (const t of all) if (awake(t.b)) this.finish(t, h);
      for (const t of all) if (t.on?.m.fresh) this.follow(t);
    }
    // Your hand, or the way to its place: a spring that brakes in time, never stronger or faster than fits its weight
    steer(t, h) {
      const g = t.goal, v = t.b.velocity, w = t.b.angularVelocity, held = this.held === t.id, at = held ? g.hold : new CANNON.Vec3(), quick = held ? t.quick : 20, turn = min(quick, 14);
      const r = t.b.quaternion.vmult(at), s = t.b.quaternion.vmult(at.vsub(t.mid)), [a, c] = spin([at.x, at.z], g.yaw), ex = g.x + a - t.p.x - r.x, ez = g.z + c - t.p.z - r.z, e = hypot(ex, ez), far = min(1, 2 * (held ? t.speed : 260) / quick / (e || 1));
      const ax = quick * quick * ex * far - 2 * quick * (v.x + w.y * s.z + t.tilt[0] * s.y), az = quick * quick * ez * far - 2 * quick * (v.z - w.y * s.x + t.tilt[1] * s.y), k = min(1, (held ? t.might : max(2200, t.might)) / (hypot(ax, az) || 1));
      v.x += ax * k * h; v.z += az * k * h; w.y += fit(turn * turn * fit(wrap(g.yaw - t.yaw), -1.2, 1.2) - 2 * turn * w.y, -150, 150) * h;
      const ahead = g.ghost || t.floor || g.y != null ? -Infinity : max(this.over(t, t.p.x, t.p.z), this.over(t, t.p.x + v.x * 0.12, t.p.z + v.z * 0.12)), lift = held ? t.lift : g.ghost ? min(0.4, e) : min(t.lift, e / 2);
      const y = g.y ?? max(this.ground(t) + lift, this.ground(t, g.x, g.z) + lift, ahead); if (held || g.y != null || ahead > -Infinity || e > 1) v.y += (fit(324 * (y - t.p.y) - 36 * v.y, -1200, 2500) + G) * h;
      if (held) return; if (!g.time) g.most = 0.7 + e / 120; g.time += h; g.stuck = e > 0.3 && g.time > 0.1 && hypot(v.x, v.z) < 4 ? (g.stuck || 0) + h : 0; if (g.time > g.most || g.stuck > 0.25) { t.goal = null; if (g.last) this.mark(t); else this.drop(t); return; } // something is in the way
      if (e > 0.04 || abs(wrap(g.yaw - t.yaw)) > 0.002 || hypot(v.x, v.z) > 4 || g.y != null && abs(g.y - t.p.y) > 0.05) return;
      t.goal = null; if (g.ghost || t.body.clip) { this.mark(t); t.up = 9; } t.p.x = g.x; t.p.z = g.z; t.yaw = g.yaw; v.x = v.z = w.y = 0; this.stand(t); this.place(t);
      if (g.edge) { t.on = { m: g.edge.m, at: g.edge.at, yaw: g.edge.yaw }; this.rest(t); this.follow(t); }
    }
    // It swings a little under your hand, and stands up again by itself. shove: pushed high up, something tall tips a little
    lean(t, h) {
      const held = this.held === t.id, v = t.b.velocity, quick = held ? min(16, t.quick + 3) : 15, arm = t.b.quaternion.vmult((held ? t.goal.hold : new CANNON.Vec3()).vsub(t.mid)).y, k = 0.25 / G, most = held && !t.goal.edge ? min(1, t.sway / (hypot(...t.pull) * k || 1e-9)) * k : 0;
      for (const i of [0, 1]) {
        const old = t.tilt[i]; t.tilt[i] = fit(old + (quick * quick * (t.pull[i] * most - t.lean[i]) - 0.9 * quick * old + t.shove[i]) * h, -2.5, 2.5); t.lean[i] += t.tilt[i] * h; t.shove[i] = 0;
        v[i ? "z" : "x"] -= (t.tilt[i] - old) * arm; // around the point you hold, or its foot
      }
      const l = hypot(...t.lean); if (l > 0.2) for (const i of [0, 1]) { t.lean[i] *= 0.2 / l; t.tilt[i] *= 0.5; } if (l < 3e-4 && hypot(...t.tilt) < 6e-3) { t.lean = [0, 0]; t.tilt = [0, 0]; }
      t.b.angularVelocity.x = t.tilt[1]; t.b.angularVelocity.z = -t.tilt[0];
    }
    touch(c) {
      const f = c.multiplier, n = c.ni, s = c.bi.thing, u = c.bj.thing; if (!(f > 0) || !s || !u) return;
      if (abs(n.y) > 0.7) {
        const t = n.y > 0 ? u : s, o = t === u ? s : u, high = (t === u ? c.rj : c.ri).y + t.mid.y;
        if (!t.goal && !o.goal && high > t.lo + 1.5) { t.skip.add(o); o.skip.add(t); t.up = min(t.up, 1); o.up = min(o.up, 1); } // it does not lie on the other, but hangs on it with its screen or arm: it comes down beside it
      } else for (const [t, o, r, way] of [[s, u, c.rj, 1], [u, s, c.ri, -1]]) { // t pushes o
        if (t.goal || hypot(...t.was) > 15) o.calm = 0;
        if (!awake(o.b) && awake(t.b) && f > 0.8 * o.body.friction * o.m * G) { this.wake(o); const k = f * way * this.world.dt / t.m; t.b.velocity.x += n.x * k; t.b.velocity.z += n.z * k; } // hard enough to move it: the push itself comes in the next step
        if (o.body.tip && !o.goal && o.calm < 0.7) { const more = max(0, f * (r.y + o.mid.y) - o.m * G * o.base) * 3 / o.m / o.high ** 2; o.shove[0] += more * n.x * way; o.shove[1] += more * n.z * way; }
      }
      this.sound(this.held === u.id ? s : u, n.x * (s.was[0] - u.was[0]) + n.y * (s.was[1] - u.was[1]) + n.z * (s.was[2] - u.was[2]));
    }
    sound(t, speed) { if (speed > 12 && this.world.time - t.heard > 0.12) { t.heard = this.world.time; this.onland?.(t.id, speed); } }
    finish(t, h) {
      const p = t.p, v = t.b.velocity, w = t.b.angularVelocity; t.up += h;
      if (t.fall > 15) { v.y = max(v.y, min(0.4, 2.5 * t.body.bounce) * t.fall); this.sound(t, t.fall); } t.fall = 0;
      const g = min(1, 25 * h); t.pull[0] += ((v.x - t.was[0]) / h - t.pull[0]) * g; t.pull[1] += ((v.z - t.was[2]) / h - t.pull[1]) * g;
      t.yaw += w.y * h; this.stand(t); t.b.position.vsub(t.b.quaternion.vmult(t.mid), p);
      for (const o of t.skip) { // they stood in each other: when woken they slide apart, slowly
        const r = this.laps(t, o, undefined, 0); if (!r) { t.skip.delete(o); o.skip.delete(t); continue; } if (t.goal || o.goal || o.on || t.up > 1.5) continue;
        if (!awake(o.b)) { this.wake(o); o.up = t.up; } const by = min(r.deep + 0.02, 8 * h) / (1 + Math.sqrt(t.m / o.m)); p.x += r.x * by; p.z += r.z * by;
      }
      [p.x, p.z] = this.inside(t, p.x, p.z, t.yaw, v); p.y = max(p.y, this.ground(t) - 0.5); this.place(t);
      t.calm = t.goal || hypot(v.x, v.y, v.z) > 15 ? 0 : t.calm + h; // as good as still for a while; the longer it goes on, the less that has to be
      const s = t.spot, most = 1 + 5 * max(0, t.calm - 0.7); if (t.goal || !s || p.distanceTo(s.p) > 0.08 * most || abs(t.yaw - s.yaw) > 0.004 * most || hypot(...t.lean) > 0.004 * most) { t.spot = { p: p.clone(), yaw: t.yaw }; t.still = 0; } else t.still += h;
      if (t.still > 0.25 || this.idle > 1.7) this.rest(t); // also a pile that keeps trembling comes to rest
    }
    stand(t) { const [a, c] = t.lean, l = hypot(a, c), q = t.b.quaternion; q.setFromEuler(0, t.yaw, 0); if (l) { const k = sin(l / 2) / l; new CANNON.Quaternion(c * k, 0, -a * k, cos(l / 2)).mult(q, q); } }
    wake(t) { if (!awake(t.b)) t.up = 0; t.b.wakeUp(); t.spot = null; }
    rest(t, level = true) { // asleep. What stands in each other or over the edge stays as it was put, until something wakes it
      const p = t.p, y = this.ground(t); if (level) { t.lean = [0, 0]; t.tilt = [0, 0]; this.stand(t); if (abs(p.y - y) < 0.2) p.y = y; this.place(t); } t.b.sleep(); t.fresh = true; t.pull = [0, 0]; if (!t.slack) this.inside(t, p.x, p.z, t.yaw);
      if (!t.on && !(t.body.clip && this.near(p.x, p.y, p.z, 3, 2))) this.mark(t);
    }
    mark(t) { for (const o of this.around(t)) if (this.laps(t, o)) { t.skip.add(o); o.skip.add(t); } } // what stands in it now, and must not be thrown out
    meet(a, b) {
      const s = a.thing, u = b.thing; if (!(s && awake(a)) && !(u && awake(b))) return false; if (!s || !u) return s ? b.only(s) : a.only(u);
      return s.floor === u.floor && !s.on && !u.on && !s.goal?.ghost && !u.goal?.ghost && !s.skip.has(u) && !(s.goal && s.body.clip && u.body.ledge) && !(u.goal && u.body.clip && s.body.ledge);
    }
  };
})();
