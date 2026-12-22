// node ui/3d/try.js <product> [json options]: builds one product without a screen and reports its size, or what is wrong
const fs = require("fs"), vm = require("vm"), name = process.argv[2], any = () => new Proxy(function () {}, { get: (t, k) => k === "measureText" ? () => ({ width: 10 }) : k === Symbol.toPrimitive ? () => 0 : any(), apply: () => any(), set: () => true });
const stage = { mesh: s => ({ v: 1, count: s.i.length, shape: s }), picture: (w, h, d) => { d(any(), w, h); return 1; } }, options = JSON.parse(process.argv[3] || "{}");
const read = f => fs.existsSync(f) ? fs.readFileSync(f, "utf8").replace(/^"use strict";/m, "") : "";
vm.runInThisContext(["engine.js", "kit.js", "screens.js", "products/" + name + ".js"].map(f => read(__dirname + "/" + f)).join("\n") + "\n" + read(__dirname + "/../../data/pictures.js") + "\n;globalThis.run=(s,o,a)=>Products['" + name + "'](new Kit(s,o),a);globalThis.M=Mat;");
const object = { id: name, product: name, matrix: M.id(), things: [], lit: [], lights: [], names: [], options, device: options.device || null };
run(stage, object, options); const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; let tri = 0, bad = 0;
for (const t of object.things) { const s = t.mesh.shape; tri += s.i.length / 3; for (let i = 0; i < s.p.length; i += 3) { const q = M.at(t.model, s.p.slice(i, i + 3)); for (let k = 0; k < 3; k++) { if (!Number.isFinite(q[k])) bad++; lo[k] = Math.min(lo[k], q[k]); hi[k] = Math.max(hi[k], q[k]); } } }
console.log(name, "x", lo[0].toFixed(1), hi[0].toFixed(1), "y", lo[1].toFixed(1), hi[1].toFixed(1), "z", lo[2].toFixed(1), hi[2].toFixed(1), "|", object.things.length, "parts", tri, "triangles", object.lit.length, "lit", bad ? "BROKEN NUMBERS " + bad : "ok");
