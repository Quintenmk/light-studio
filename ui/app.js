// The screens: Menu, Your lights (first check) and one environment, with Effects and Settings below the desk.
"use strict";

const SECRET = new URLSearchParams(location.search).get("key"), PAGE = Math.random().toString(36).slice(2);
const $ = id => document.getElementById(id);
const MODES = { shot: ["Shot", "Fires across the desk"], surge: ["Surge", "A wave from side to side"], pulse: ["Pulse", "A ring from the middle"],
  screen: ["Screen", "The colors on your screen"], drift: ["Drift", "Soft bands of color"], breathe: ["Breathe", "Brighter and dimmer"],
  embers: ["Embers", "Keys that glow and fade"], tide: ["Tide", "Rolls over and back"] };
const GROUPS = { Lively: ["shot", "surge", "pulse", "screen"], Calm: ["drift", "breathe", "embers", "tide"] };
const OWN = { screen: "They come from your screen.", embers: "Embers has its own warm colors." };
const FOLLOWS = { screen: "Follows your main screen. Nothing is recorded or sent." };
const pct = v => Math.round(v * 100) + "%", sec = v => v.toFixed(1) + " s", num = n => v => v.toFixed(n);
const SLIDERS = {
  charge: ["Charge-up", sec], shot_speed: ["Bullet speed", v => v + " keys/s"], after: ["Pause after the hit", sec],
  curve: ["Acceleration", num(2)], tail_keys: ["Tail length", v => v + (v === 1 ? " key" : " keys")], shot_rows: ["Width", v => v + " rows"],
  surge_speed: ["Speed", v => v + " keys/s"], surge_curve: ["Acceleration", num(2)], surge_gap: ["Time between passes", v => v.toFixed(2) + " s"],
  pulse_step: ["Ring speed", v => (1 / v).toFixed(1) + " keys/s", true], pulse_interval: ["Time between pulses", sec], pulse_thickness: ["Ring thickness", v => v.toFixed(1) + " keys"],
  drift_speed: ["Speed", v => v ? v.toFixed(1) + " keys/s" : "Still"], drift_width: ["Band width", v => v + " keys"],
  breathe_time: ["One breath", v => v + " s"], breathe_depth: ["Depth", pct], embers_amount: ["Glowing keys", pct], embers_time: ["Glow time", v => v + " s"],
  tide_speed: ["Speed", v => v.toFixed(1) + " keys/s"], tide_width: ["Softness", v => v + " keys"],
  screen_calm: ["Smoothness", v => v ? v.toFixed(2) + " s" : "Off"], screen_boost: ["Color strength", pct],
  color_drift: ["Drift speed", num(3)], tail_shift: ["Tail color shift", num(2)], brightness: ["Brightness", pct], hue_brightness: ["Hue brightness", pct],
};
const FINE = ["drift_speed", "tide_speed"]; // most of the slider is for the slow end
const KIND = { "led strip": "LED strip", "drive": "Drive", "other": "Something else", "memory": "Memory (RAM)" };
const kindName = k => KIND[k] || k[0].toUpperCase() + k.slice(1);
const TOUR = [
  ["Put everything in its place", "Pick up each device and put it where it stands on your real desk. It glides onto the grid when you let go. Scroll while you hold it to turn it. Drag beside things to look around."],
  ["Check who is who", "Click a device and press Blink. The real one flashes, so you know it is the right one."],
  ["Pick an effect", "Choose one below and play with the sliders. The preview shows it right away."],
  ["Turn on the lights", "Press Start lights. You can keep changing everything while they run."],
];

let S = null, colors = {}, view = null, bar = "effects", part = "devices", detail = null, picked = null, tour = null;
let drag = null, cam = { k: 30, x: 9, y: 3 }, drawn = "", firstCheck = false;

// ---- small helpers ----
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "class") node.className = v;
    else if (k.startsWith("aria-")) node.setAttribute(k, String(v));
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.flat().filter(c => c !== null && c !== undefined && c !== false));
  return node;
}
const button = (text, onclick, cls = "", more = {}) => el("button", { type: "button", class: cls, onclick, ...more }, text);
async function act(action, args = {}) {
  let answer;
  try {
    const reply = await fetch("/do", { method: "POST", headers: { "X-Key": SECRET }, body: JSON.stringify({ action, ...args }) });
    answer = await reply.json();
  } catch { answer = { error: "Light Studio does not answer." }; }
  if (answer.error) toast(answer.error);
  return !answer.error;
}
let toastTimer;
for (const kind of ["error", "unhandledrejection"]) // what goes wrong in this page is written down too
  addEventListener(kind, e => { const it = e.reason || e.error; act("note", { text: `${it?.message || e.message || it}\n${it?.stack || ""}` }); });
function toast(text) { $("toast").textContent = text; $("toast").hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { $("toast").hidden = true; }, 6000); }
const device = id => S.devices.find(d => d.id === id);
const onDesk = () => S.example.length ? S.example : S.devices.filter(d => d.on);
const lightsOf = d => d.lights.length + (d.lights.length === 1 ? " light" : " lights");

// ---- dialogs ----
function ask({ title, text, value, ok = "OK", type = "text", min, max }) {
  return new Promise(done => {
    const box = $("dialog"), input = value !== undefined && el("input", { type, value, min, max, maxlength: 40, "aria-label": title });
    box.className = "";
    box.replaceChildren(el("form", { method: "dialog" }, el("h2", {}, title), text && el("p", { class: "dim" }, text), input,
      el("div", { class: "row" }, button("Cancel", () => box.close(""), "quiet push"), el("button", { class: "primary", value: "ok" }, ok))));
    box.onclose = () => done(box.returnValue === "ok" ? (input ? input.value.trim() : true) : null);
    box.returnValue = ""; box.showModal(); if (input) input.select();
  });
}
function menu(at, items) {
  document.querySelector(".menu")?.remove();
  const spot = at.getBoundingClientRect(), box = el("div", { class: "menu", role: "menu" });
  for (const item of items) box.append(item ? button(item[0], () => { box.remove(); item[1](); }, "", { role: "menuitem" }) : el("hr"));
  box.style.left = spot.left + "px"; box.style.top = spot.bottom + 6 + "px"; document.body.append(box); box.querySelector("button")?.focus();
  setTimeout(() => addEventListener("pointerdown", e => { if (!box.contains(e.target)) box.remove(); }, { once: true }));
  box.addEventListener("keydown", e => { if (e.key === "Escape") { box.remove(); at.focus(); } });
}
async function newEnvironment() {
  const name = await ask({ title: "New environment", text: "It starts with the devices, places and effect you have now.", value: "", ok: "Create" });
  if (name !== null && await act("new", { name })) { show("env"); startTour(); }
}

// ---- screens ----
function show(name) {
  view = name; drawn = "";
  for (const id of ["home", "check", "env"]) $(id).hidden = id !== name;
  picked = null; if (name !== "env") tour = null;
  render();
}
function render() {
  if (!S || !view) return;
  if (view === "home") home(); else if (view === "check") check(); else environment();
}
// Rebuild a part only when what it shows has changed, so nothing you are using jumps away
function when(node, key, build) {
  const now = JSON.stringify(key);
  if (node.dataset.key === now && drawn === view) return;
  const spot = [...node.querySelectorAll("[data-scroll]")].map(n => n.scrollTop), top = node.scrollTop;
  node.replaceChildren(...build().flat().filter(Boolean)); node.dataset.key = now;
  node.querySelectorAll("[data-scroll]").forEach((n, i) => { n.scrollTop = spot[i] || 0; }); node.scrollTop = top;
}

function home() {
  when($("home"), [S.environments.map(e => e.name), S.current, S.older, S.devices.map(d => d.id), S.lit], () => [
    el("h1", {}, "Light Studio"),
    el("section", { class: "block" }, el("h2", {}, "Environments"), el("div", { class: "envs" },
      S.environments.map(e => el("button", { class: "envcard", onclick: async () => { if (await act("open", { name: e.name })) show("env"); } },
        el("canvas", { "data-env": e.name }), el("div", {}, el("h2", {}, e.name),
          el("p", { class: "dim" }, e.name === S.current && S.lit ? "Lights are on" : `${e.places.length} device${e.places.length === 1 ? "" : "s"}`)))),
      button("+ New environment", newEnvironment, "envcard new"))),
    el("section", { class: "block" }, el("h2", {}, "More"), el("div", { class: "later" }, ...[1, 2, 3].map(() => el("div", {}, "Coming later")))),
    el("footer", { class: "end" }, button("Check your lights", () => { firstCheck = false; show("check"); }, "link"),
      ...S.older.map(v => button(`Open version ${v}`, () => act("older", { version: v }), "link"))),
  ]);
  drawn = view;
}

function check() {
  const h = S.hue, busy = S.apps.filter(a => a.running);
  when($("check"), [S.devices.map(d => [d.id, d.name, d.kind, d.lights.length]), S.missing, S.searching, S.messages, h, busy, S.strips, firstCheck], () => [
    el("div", { class: "block" }, el("h1", {}, firstCheck ? "First, let's find your lights" : "Your lights"),
      el("p", { class: "dim" }, S.searching ? "Searching. This takes a few seconds." : S.devices.length ?
        "Press Blink to see which is which. Is something missing? Check its cable and search again." :
        "Nothing found yet. Plug in your devices or connect a Hue bridge, then search again.")),
    el("div", { class: "found" },
      S.devices.map(d => el("article", { class: "dev" }, el("canvas", { "data-dev": d.id }), el("div", {}, el("p", { class: "name" }, d.name),
        el("p", { class: "dim" }, `${kindName(d.kind)}, ${lightsOf(d)}`)),
        el("div", { class: "row" }, el("span", { class: "state" }, "Connected"), button("Blink", () => act("identify", { id: d.id }), "push")))),
      S.missing.map(m => el("article", { class: "dev" }, el("p", { class: "name" }, m.name), el("div", { class: "row" },
        el("span", { class: "state off" }, "Not found"), button("Forget", () => act("forget", { id: m.id }), "quiet push"))))),
    h && !h.connected && el("div", { class: "note" }, huePart()),
    h && h.connected && !h.ready && !S.searching && el("div", { class: "note" }, huePart()),
    S.messages.filter(m => !h || m !== h.message).map(m => el("div", { class: "note" }, el("div", {}, m))),
    busy.length > 0 && el("div", { class: "note" }, el("div", {}, el("h3", {}, "These apps may use the same lights"),
      busy.map(a => appRow(a)))),
    el("div", { class: "checkbar" }, button("Search again", () => act("search"), "", { disabled: S.searching }),
      S.strips.length > 0 && button("Add an LED strip", addStrip),
      firstCheck ? button(S.devices.length ? "Set up your desk" : "Continue without lights", async () => {
        await act("introduced"); show("env"); startTour(); }, "primary big push", { disabled: S.searching && !S.devices.length })
        : button("Done", () => show("home"), "primary big push")),
  ]);
  drawn = view;
}

async function addStrip() {
  const pick = async strip => {
    const count = await ask({ title: "How many LEDs does it have?", text: `${strip.name}. The strip lights up afterwards; if its end stays dark, enter a higher number.`,
      value: 30, type: "number", min: 1, max: strip.most, ok: "Add strip" });
    if (count) act("strip", { id: strip.id, count: Number(count) });
  };
  if (S.strips.length === 1) return pick(S.strips[0]);
  const box = $("dialog"); box.className = "";
  box.replaceChildren(el("form", { method: "dialog" }, el("h2", {}, "Where is the strip connected?"),
    ...S.strips.map(s => button(s.name.split(": ").pop(), () => { box.onclose = null; box.close(); pick(s); })), button("Cancel", () => box.close(), "quiet")));
  box.onclose = null; box.showModal();
}

function environment() {
  $("envName").textContent = S.current;
  const go = $("go"), status = $("status"), n = onDesk().length;
  go.textContent = S.starting ? "Starting..." : S.lit ? "Stop lights" : "Start lights";
  go.className = "primary go" + (S.lit ? " on" : "") + (tour === 3 && !S.lit ? " hint" : ""); go.disabled = S.starting;
  const wrong = S.messages[0] || (S.missing.length && `${S.missing.map(m => m.name).join(", ")} not found`);
  status.className = "status" + (wrong && !S.searching ? " warn" : "");
  status.textContent = S.searching ? "Looking for your lights..." : wrong || (S.example.length ? "Example desk: no lights are on it yet" :
    S.lit ? `On, ${n} device${n === 1 ? "" : "s"}` : "Preview only");
  for (const [id, name] of [["barEffects", "effects"], ["barSettings", "settings"]]) $(id).setAttribute("aria-selected", bar === name);
  bar === "effects" ? effectsPanel() : settingsPanel();
  syncRoom();
  if (picked && !onDesk().some(d => d.id === picked) && !(room3 && room3.objects.has(picked))) picked = null;
  room3 ? toolsRoom() : tools(); tourCard(); drawn = view;
}

// ---- effects ----
function slider(name) {
  const [label, text, back] = SLIDERS[name], [low, high, step] = S.specs[name], value = S.settings[name];
  const out = el("output", {}, text(value)), id = "s_" + name;
  const fine = FINE.includes(name), flip = v => back ? low + high - v : v; // flip: value to place on the slider, and back
  const place = v => fine ? low + (high - low) * Math.sqrt((v - low) / (high - low)) : flip(v);
  const read = p => fine ? Number((low + Math.round((high - low) * ((p - low) / (high - low)) ** 2 / step) * step).toFixed(6)) : flip(p);
  const input = el("input", { type: "range", id, min: low, max: high, step: fine ? "any" : step, value: place(value) });
  const paint = () => input.style.setProperty("--at", (input.value - low) / (high - low) * 100 + "%");
  input.addEventListener("input", () => { const v = read(Number(input.value)); out.textContent = text(v); paint(); S.settings[name] = v; act("set", { name, value: v }); });
  paint();
  return el("div", { class: "slider" }, el("label", { for: id }, label, out), input);
}
function effectsPanel() {
  const s = S.settings, own = s.palette === "custom";
  when($("panel"), ["effects", S.current, s.mode, s.palette, s.color_mode, own && s.custom_colors.length, tour === 2, S.live], () => {
    const names = Object.keys(S.specs).filter(n => S.specs[n][3] === MODES[s.mode][0]);
    const set = (name, value) => act("set", { name, value });
    const colorsChanged = list => set("custom_colors", list);
    return [el("div", { class: "effects" },
      el("div", { class: "modes" + (tour === 2 ? " hint" : ""), "data-scroll": "" }, Object.entries(GROUPS).map(([group, modes]) => el("div", {}, el("h3", {}, group), modes.map(m =>
        el("button", { type: "button", class: "mode", "aria-pressed": s.mode === m, onclick: () => set("mode", m) }, el("b", {}, MODES[m][0]), el("span", {}, MODES[m][1])))))),
      el("div", { "data-scroll": "" }, el("div", { class: "sliders" }, names.map(slider)), FOLLOWS[s.mode] && el("div", { class: "follows" },
        S.live && el("p", { class: "warn" }, S.live), el("p", { class: "dim" }, FOLLOWS[s.mode]))),
      OWN[s.mode] ? el("div", { "data-scroll": "" }, el("div", { class: "stack" }, el("h3", {}, "Colors"), el("p", { class: "dim" }, OWN[s.mode]), levels(), resetLink())) :
      el("div", { "data-scroll": "" }, el("h3", {}, "Colors"),
        el("div", { class: "palettes" }, [...Object.entries(S.palettes), ["custom", s.custom_colors]].map(([name, stops]) => {
          const strip = el("i"); strip.style.background = stops.length > 1 ? `linear-gradient(to right, ${stops.join(",")})` : stops[0];
          return el("button", { type: "button", class: "palette", "aria-pressed": s.palette === name, onclick: () => set("palette", name) }, strip, name === "custom" ? "Your own" : name[0].toUpperCase() + name.slice(1));
        })),
        own && el("div", { class: "own" }, s.custom_colors.map((c, i) => el("input", { type: "color", value: c, "aria-label": `Color ${i + 1}`,
          onchange: e => { const list = [...S.settings.custom_colors]; list[i] = e.target.value; colorsChanged(list); } })),
          button("+", () => colorsChanged([...S.settings.custom_colors, "#ffffff"]), "", { "aria-label": "Add a color" }),
          s.custom_colors.length > 1 && button("\u2212", () => colorsChanged(S.settings.custom_colors.slice(0, -1)), "", { "aria-label": "Remove the last color" })),
        !GROUPS.Calm.includes(s.mode) && el("div", { class: "two" }, [["drift", "Drift slowly"], ["alternate", "Take turns"]].map(([m, name]) =>
          button(name, () => set("color_mode", m), "", { "aria-pressed": s.color_mode === m }))),
        el("div", { class: "stack" }, s.color_mode === "drift" && !GROUPS.Calm.includes(s.mode) && [slider("color_drift"), ["shot", "surge"].includes(s.mode) && slider("tail_shift")], levels()), resetLink())),
    ];
  });
}
const levels = () => [slider("brightness"), S.devices.some(d => d.hue) && slider("hue_brightness")];
const resetLink = () => el("p", {}, button("Reset effects", async () => {
  if (await ask({ title: "Reset effects and colors?", text: "Your devices stay where they are.", ok: "Reset" })) { await act("reset"); $("panel").dataset.key = ""; } }, "link"));
// ---- settings ----
function settingsPanel() {
  if (detail && !device(detail)) detail = null;
  const d = detail && device(detail), content = { devices: () => d ? detailPart(d) : devicesPart(), route: routePart, hue: () => [huePart()], apps: appsPart, general: generalPart }[part];
  const key = { devices: d ? [d.id, d.name, d.kind, d.shape, d.lights, d.on, d.turn, d.changed] : [S.devices.map(x => [x.id, x.name, x.on, x.kind, x.new, x.turn]), S.missing, S.strips, S.searching],
    route: [S.route, onDesk().map(x => [x.id, x.name])], hue: S.hue, apps: S.apps, general: [S.stay, S.along] }[part];
  when($("panel"), ["settings", part, !!S.hue, key], () => [el("div", { class: "settings" },
    el("nav", {}, [["devices", "Devices"], ["route", "Route"], S.hue && ["hue", "Philips Hue"], ["apps", "Other apps"], ["general", "General"]].filter(Boolean).map(([id, name]) =>
      button(name, () => { part = id; detail = null; render(); }, "", { "aria-current": part === id }))),
    el("div", { "data-scroll": "" }, content()))]);
}
function toggle(d) {
  return el("button", { type: "button", class: "switch push", role: "switch", "aria-checked": d.on, "aria-label": `Use ${d.name}`, onclick: () => act("on", { id: d.id, on: !d.on }) });
}
function devicesPart() {
  return [el("div", { class: "row" }, el("h2", {}, "Devices"), button("Search again", () => act("search"), "push", { disabled: S.searching }),
    S.strips.length > 0 && button("Add an LED strip", addStrip),
    button("Arrange for me", async () => { if (await ask({ title: "Arrange everything again?", text: "Everything goes back to its usual place.", ok: "Arrange" })) { if (!room3) remember(); act("arrange"); } })),
  S.devices.length ? null : el("p", { class: "dim" }, S.searching ? "Searching..." : "No lights found."),
  el("div", { class: "devs" }, S.devices.map(d => el("article", { class: "dev" + (d.on ? "" : " isoff") }, el("canvas", { "data-dev": d.id }),
    button("", () => { detail = picked = d.id; render(); }, "open", { "aria-label": `Open ${d.name}` }),
    el("div", { class: "row" }, el("div", {}, el("p", { class: "name" }, d.name), el("p", { class: "dim" }, d.new ? "New" : lightsOf(d))), toggle(d)))),
  S.missing.map(m => el("article", { class: "dev" }, el("p", { class: "name" }, m.name), el("span", { class: "state off" }, "Not found"), button("Forget", () => act("forget", { id: m.id }), "quiet"))))];
}
function detailPart(d) {
  const kinds = el("select", { onchange: e => act("kind", { id: d.id, kind: e.target.value }) }, S.kinds.map(k => el("option", { value: k, selected: k === d.kind }, kindName(k))));
  return [el("div", { class: "detail" }, el("div", {}, button("\u2039 All devices", () => { detail = null; render(); }, "quiet"), el("canvas", { "data-dev": d.id })),
    el("div", { class: "fields" }, el("div", { class: "row" }, el("h2", {}, d.name), toggle(d)),
      el("label", {}, "Type", kinds),
      el("div", {}, el("h3", {}, "Shape and lights"), el("p", { class: "dim" }, `${d.shape}. ${lightsOf(d)}.`)),
      el("div", { class: "row" }, button("Blink", () => act("identify", { id: d.id })), button("Turn", () => turn(d.id)),
        d.lights.length > 1 && !d.grid && button("Lights in the wrong place?", () => pointOut(d)),
        d.resizable && button("Number of LEDs", async () => { const n = await ask({ title: "How many LEDs does it have?", value: d.lights.length, type: "number", min: 1, max: d.resizable }); if (n) act("strip", { id: d.id, count: Number(n) }); })),
      d.changed && button("Go back to what was detected", async () => { await act("kind", { id: d.id, kind: null }); }, "link")))];
}
function routePart() {
  const desk = S.example.length ? [] : onDesk(), name = id => (desk.find(d => d.id === id) || {}).name, r = S.route;
  const pick = (key, label, auto) => el("label", {}, label, el("select", { onchange: e => act("route", { [key]: e.target.value || null }) },
    el("option", { value: "" }, auto), desk.map(d => el("option", { value: d.id, selected: r[key] === d.id }, d.name))));
  return [el("div", { class: "fields" }, el("h2", {}, "Route"),
    el("p", { class: "dim" }, r.start || r.end ? "You chose where Shot and Surge start or end." : "Follows your desk: from the leftmost device to the rightmost. Move a device and the route moves along."),
    r.from && el("p", {}, r.from === r.to ? `Across ${name(r.from)}` : `${name(r.from)} \u2192 ${name(r.to)}`),
    pick("start", "Starts at", "Leftmost device"), pick("end", "Ends at", "Rightmost device"), pick("center", "Pulse starts at", "Keyboard, or the middle"))];
}
function huePart() {
  const h = S.hue, link = h.link, box = el("div", { class: "stack" }, el("h2", {}, "Philips Hue"));
  if (link) {
    box.append(el("p", {}, link.text));
    if (link.bridges) box.append(...link.bridges.map(b => button(`${b.name} (${b.address})`, () => act("hue_choose", { address: b.address }))));
    box.append(el("div", { class: "row" }, link.step === "none" && button("Try again", () => act("hue_find"), "primary"),
      link.step === "none" && button("Enter its address", async () => { const address = await ask({ title: "Address of your bridge", text: "In the Hue app: Settings, Bridges, then the i button.", value: "", ok: "Connect" }); if (address) act("hue_find", { address }); }),
      button("Cancel", () => act("hue_cancel"), "quiet")));
    return box;
  }
  box.append(el("p", { class: "dim" }, h.message || (h.connected ? (h.ready ? "Connected." : "Connecting...") : "Have Hue lamps? Connect your bridge to add them.")));
  if (h.areas.length > 0 && !h.message) box.append(el("div", { class: "fields" }, el("label", {}, "Entertainment area", el("select", { onchange: e => act("hue_area", { id: e.target.value }) },
    h.areas.map(([id, name]) => el("option", { value: id, selected: id === h.area }, name))))));
  box.append(el("div", {}, button(h.connected ? "Connect another bridge" : "Connect a bridge", () => act("hue_find"))));
  return box;
}
function choice(on, title, about, onclick) {
  return el("div", { class: "app" }, el("button", { type: "button", class: "switch", role: "switch", "aria-checked": on, "aria-label": title, onclick }),
    el("div", {}, el("p", {}, title), about && el("p", { class: "dim" }, about)));
}
const appRow = a => choice(a.close, `Close ${a.name} when I start the lights`, a.about && a.about[0].toUpperCase() + a.about.slice(1) + ".", () => act("app", { name: a.name, close: !a.close }));
function generalPart() {
  return [el("h2", {}, "General"),
    choice(S.stay, "Keep the lights on when I close the window", "Light Studio stays next to the clock, perhaps behind the ^ arrow. Click its icon to open it, or right-click to stop the lights or quit.", () => act("stay", { on: !S.stay })),
    S.demo ? null : choice(S.along, "Turn on my lights when Windows starts", "With the environment you used last. No window opens.", () => act("along", { on: !S.along }))];
}
function appsPart() {
  return [el("h2", {}, "Other lighting apps"), el("p", { class: "dim" }, S.apps.length ? "Two apps on the same lights make them flicker." : "No other lighting apps are running."), ...S.apps.map(appRow)];
}

// ---- pointing out where each light is ----
async function pointOut(d) {
  if (!await act("probe", { id: d.id, light: 0 })) return;
  const box = $("dialog"), canvas = el("canvas"), text = el("p"), spots = [];
  let at = 0, k = 1;
  const probe = () => act("probe", { id: d.id, light: at });
  const next = () => { at++; if (at >= d.lights.length) { act("spots", { id: d.id, spots }); box.close(); } else { probe(); paint(); } };
  const paint = () => {
    text.textContent = `Light ${at + 1} of ${d.lights.length} is on now, on the real device. Click where you see it.`;
    const now = { ...d, lights: d.lights.map((l, i) => i < at ? [spots[i][0], spots[i][1], ...l.slice(2)] : l) };
    k = portrait(canvas, now, d.lights.map((_, i) => i < at ? [255, 255, 255] : i === at ? [255, 190, 60] : [0, 0, 0]), 0, 0.78);
  };
  canvas.addEventListener("click", e => { const r = canvas.getBoundingClientRect(); spots[at] = [(e.clientX - r.left - r.width / 2) / k, (e.clientY - r.top - r.height / 2) / k]; next(); });
  box.className = "wide";
  box.replaceChildren(el("form", { method: "dialog" }, el("h2", {}, "Show where the lights are"), text, canvas, el("div", { class: "row" },
    button("Back one", () => { if (at) { at--; probe(); paint(); } }), button("This one is right", () => { spots[at] = d.lights[at].slice(0, 2); next(); }), button("Cancel", () => box.close(), "quiet push"))));
  const alive = setInterval(probe, 2000);
  box.onclose = () => { clearInterval(alive); act("probe"); };
  box.showModal(); paint();
}

// ---- guided setup ----
function startTour() { tour = 0; bar = "effects"; $("tour").dataset.key = ""; render(); }
function tourCard() {
  const card = $("tour"); card.hidden = tour === null;
  if (tour === null || card.dataset.key === String(tour)) return;
  card.dataset.key = String(tour);
  const [title, text] = TOUR[tour], last = tour === TOUR.length - 1;
  const go = n => { tour = n; card.dataset.key = ""; if (n === 2) bar = "effects"; render(); };
  card.replaceChildren(el("p", { class: "count" }, `Step ${tour + 1} of ${TOUR.length}`), el("h3", {}, title), el("p", {}, text),
    el("div", { class: "row" }, button(tour ? "Back" : "Skip", () => tour ? go(tour - 1) : go(null), "quiet"), button(last ? "Done" : "Next", () => go(last ? null : tour + 1), "push")));
}

// ---- the desk ----
const deskCanvas = $("desk");
function half(d) { const c = Math.abs(Math.cos(d.turn * Math.PI / 2)), s = Math.abs(Math.sin(d.turn * Math.PI / 2)), [w, h] = d.size; return [(w * c + h * s) / 2, (w * s + h * c) / 2]; }
function bounds(list) {
  let b = [Infinity, Infinity, -Infinity, -Infinity];
  for (const d of list) { const [w, h] = half(d); b = [Math.min(b[0], d.x - w), Math.min(b[1], d.y - h), Math.max(b[2], d.x + w), Math.max(b[3], d.y + h)]; }
  return list.length ? b : [0, 0, 18, 6];
}
function fit(w, h, list, room = [1.6, 1.4, 1.6, 2.0]) {
  const b = bounds(list), bw = b[2] - b[0] + room[0] + room[2], bh = b[3] - b[1] + room[1] + room[3];
  const k = Math.min(w / bw, h / bh, 42);
  return { k, x: (b[0] - room[0] + b[2] + room[2]) / 2, y: (b[1] - room[1] + b[3] + room[3]) / 2 };
}
const layer = d => d.kind === "mouse mat" ? 0 : d.kind === "led strip" || d.kind === "light" ? 1 : 2;
function paintDesk(canvas, list, view, colorsOf, names) {
  const ratio = devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) { canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio); }
  const c = canvas.getContext("2d"), { k } = view;
  c.setTransform(ratio, 0, 0, ratio, 0, 0); c.clearRect(0, 0, w, h);
  c.translate(w / 2, h / 2); c.scale(k, k); c.translate(-view.x, -view.y);
  if (names) grid(c, view, w, h, list);
  const order = [...list].sort((a, b) => layer(a) - layer(b));
  for (const d of order) { // light that falls on the desk, below everything
    const cs = colorsOf(d); if (!cs) continue;
    const step = Math.max(1, Math.floor(cs.length / 14));
    c.save(); c.translate(d.x, d.y); c.rotate(d.turn * Math.PI / 2);
    for (let i = 0; i < cs.length; i += step) glow(c, d.lights[i][0], d.lights[i][1], 4.2, cs[i], 0.16);
    c.restore();
  }
  for (const d of order) {
    c.save(); c.translate(d.x, d.y); c.rotate(d.turn * Math.PI / 2); drawDevice(c, d, colorsOf(d)); c.restore();
    if (!names) continue;
    const [hw, hh] = half(d), chosen = d.id === picked;
    if (chosen) { c.beginPath(); c.roundRect(d.x - hw - 0.35, d.y - hh - 0.35, 2 * hw + 0.7, 2 * hh + 0.7, 0.7); c.strokeStyle = "#ffffffb0"; c.lineWidth = 1.5 / k; c.stroke(); }
  }
  if (names) guides(c, k, list);
  if (names && (tour === 0 || tour === 1 || bar === "settings")) for (const d of order) { // lamps stand behind the rest, so their name goes above
    if (d.id === picked) continue;
    const [, hh] = half(d), above = layer(d) === 1;
    c.fillStyle = "#a3a5ab"; c.font = `${12.5 / k}px "Segoe UI"`; c.textAlign = "center"; c.fillText(d.name, d.x, above ? d.y - hh - 8 / k : d.y + hh + 20 / k);
  }
  if (names && bar === "settings" && part === "route") routeLine(c, k);
}
// The desk is a grid of one key per square; every device is a whole number of squares
const moving = () => drag && drag.moved ? drag.id : nudged && performance.now() - nudged.at < 1200 ? nudged.id : null;
function grid(c, { k, x, y }, w, h, list) {
  const [left, right, top, bottom] = [x - w / 2 / k, x + w / 2 / k, y - h / 2 / k, y + h / 2 / k], d = list.find(o => o.id === moving());
  c.lineWidth = 1 / k; c.strokeStyle = d ? "#ffffff24" : "#ffffff0e"; c.beginPath();
  for (let i = Math.ceil(left); i <= right; i++) { c.moveTo(i, top); c.lineTo(i, bottom); }
  for (let i = Math.ceil(top); i <= bottom; i++) { c.moveTo(left, i); c.lineTo(right, i); }
  c.stroke();
  if (!d) return;
  const [a, b] = half(d); c.fillStyle = "#ffffff1c"; c.fillRect(d.x - a, d.y - b, 2 * a, 2 * b);
}
const lines = (at, reach) => [at - reach, at, at + reach]; // the two edges and the middle, in one direction
function snap(d, x, y) { // to the grid, or level with another device if that is nearer
  const size = half(d), others = onDesk().filter(o => o.id !== d.id);
  return [x, y].map((v, i) => {
    const spots = [Math.round(v - size[i]) + size[i]];
    for (const o of others) lines(i ? o.y : o.x, half(o)[i]).forEach((line, n) => spots.push(line + size[i] * (1 - n)));
    return spots.reduce((best, s) => Math.abs(s - v) < Math.abs(best - v) - 0.01 ? s : best);
  });
}
function guides(c, k, list) { // shows what the device you move is level with
  const d = list.find(o => o.id === moving()); if (!d) return;
  c.strokeStyle = "#5cc8ff"; c.lineWidth = 1.5 / k; c.beginPath();
  for (const o of list) if (o !== d) for (const i of [0, 1]) {
    const [p, q] = i ? ["y", "x"] : ["x", "y"], mine = lines(d[p], half(d)[i]), his = lines(o[p], half(o)[i]), j = 1 - i;
    const from = Math.min(d[q] - half(d)[j], o[q] - half(o)[j]) - 0.5, to = Math.max(d[q] + half(d)[j], o[q] + half(o)[j]) + 0.5;
    mine.forEach((line, n) => { if (Math.abs(line - his[n]) > 0.01) return; if (i) { c.moveTo(from, line); c.lineTo(to, line); } else { c.moveTo(line, from); c.lineTo(line, to); } });
  }
  c.stroke();
}
function routeLine(c, k) {
  const a = device(S.route.from), b = device(S.route.to); if (!a || !b || a === b) return;
  const way = b.x < a.x ? -1 : 1, x0 = a.x, x1 = b.x;
  c.strokeStyle = c.fillStyle = "#fff"; c.lineWidth = 2 / k; c.setLineDash([7 / k, 6 / k]); c.beginPath(); c.moveTo(x0, a.y); c.lineTo(x1, b.y); c.stroke(); c.setLineDash([]);
  for (const [x, y] of [[x0, a.y], [x1, b.y]]) { c.beginPath(); c.arc(x, y, 5 / k, 0, TAU); c.fill(); }
  c.beginPath(); c.moveTo(x1 - way * 6 / k, b.y); c.lineTo(x1 - way * 20 / k, b.y - 8 / k); c.lineTo(x1 - way * 20 / k, b.y + 8 / k); c.fill();
}
function at(e) {
  const r = deskCanvas.getBoundingClientRect(), x = (e.clientX - r.left - r.width / 2) / cam.k + cam.x, y = (e.clientY - r.top - r.height / 2) / cam.k + cam.y;
  const hit = S.example.length ? null : onDesk().sort((a, b) => layer(b) - layer(a)).find(d => { const [w, h] = half(d); return Math.abs(x - d.x) < w + 0.3 && Math.abs(y - d.y) < h + 0.3; });
  return { x, y, hit };
}
// Undo for moving and turning: where everything stood, newest last
const before = [];
let nudged = null; // where the arrow keys have put a device; what Light Studio reports is a moment behind
function remember() { before.push([S.current, onDesk().map(d => [d.id, d.x, d.y, d.turn])]); if (before.length > 50) before.shift(); }
function undo() {
  nudged = null;
  while (before.length) { const [name, places] = before.pop(); if (name === S.current) return act("place", { places }); }
}
const turn = id => { if (room3) return nudgeRoom(id, 0, 0, rad(-45)); remember(); act("turn", { id }); };
addEventListener("keydown", e => {
  if (!S || view !== "env" || $("dialog").open || S.example.length || /INPUT|SELECT/.test(e.target.tagName)) return;
  if (room3) { if (!document.querySelector(".menu") && keyRoom(e)) e.preventDefault(); return; }
  if (e.ctrlKey && e.key.toLowerCase() === "z") { e.preventDefault(); undo(); return; }
  const way = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], d = picked && device(picked);
  if (!way || !d || document.querySelector(".menu")) return;
  e.preventDefault();
  const now = performance.now(), step = e.shiftKey ? 0.5 : 1;
  if (!nudged || nudged.id !== d.id || now - nudged.at > 800) { remember(); nudged = { id: d.id, x: d.x, y: d.y }; } // a row of small steps is undone at once
  nudged.at = now; nudged.x += way[0] * step; nudged.y += way[1] * step;
  d.x = nudged.x; d.y = nudged.y; act("move", { id: d.id, x: d.x, y: d.y });
});
deskCanvas.addEventListener("pointerdown", e => {
  if (/INPUT|SELECT/.test(document.activeElement?.tagName)) document.activeElement.blur(); // so the arrow keys move the device
  nudged = null;
  const p = at(e); picked = p.hit ? p.hit.id : null; if (bar === "settings" && part === "devices" && detail && picked) detail = picked;
  if (p.hit) { drag = { id: p.hit.id, dx: p.hit.x - p.x, dy: p.hit.y - p.y, moved: false, x: p.hit.x, y: p.hit.y, sent: 0 }; deskCanvas.setPointerCapture(e.pointerId); }
  render();
});
deskCanvas.addEventListener("pointermove", e => {
  const p = at(e); deskCanvas.style.cursor = drag ? "grabbing" : p.hit ? "grab" : "default";
  if (!drag) return;
  let x = p.x + drag.dx, y = p.y + drag.dy;
  if (!drag.moved && Math.hypot(x - drag.x, y - drag.y) * cam.k < 4) return;
  [x, y] = snap(device(drag.id), x, y);
  if (!drag.moved) remember();
  Object.assign(drag, { moved: true, x, y }); $("tools").hidden = true;
  if (performance.now() - drag.sent > 40) { drag.sent = performance.now(); act("move", { id: drag.id, x, y }); }
});
function drop() { if (drag && drag.moved) { const { id, x, y } = drag, d = device(id); if (d) { d.x = x; d.y = y; } act("move", { id, x, y }); } drag = null; if (S) render(); }
deskCanvas.addEventListener("pointerup", drop); deskCanvas.addEventListener("pointercancel", drop);
function tools() {
  const box = $("tools"), d = picked && !drag && device(picked);
  box.hidden = !d; if (!d) return;
  if (box.dataset.id !== d.id) {
    box.dataset.id = d.id;
    box.replaceChildren(button("Blink", () => act("identify", { id: d.id })), button("Turn", () => turn(d.id)), button("Settings", () => { bar = "settings"; part = "devices"; detail = d.id; render(); }));
  }
  const [, hh] = half(d), w = deskCanvas.clientWidth, h = deskCanvas.clientHeight;
  box.style.left = Math.min(w - 120, Math.max(120, (d.x - cam.x) * cam.k + w / 2)) + "px";
  box.style.top = Math.min(h - 46, (d.y + hh + 0.6 - cam.y) * cam.k + h / 2) + "px";
}

// ---- every frame ----
function frame(now) {
  requestAnimationFrame(frame);
  if (!S) return;
  if (view === "env" && room3) frameRoom(now);
  else if (view === "env") {
    const list = onDesk().map(d => drag && drag.moved && d.id === drag.id ? { ...d, x: drag.x, y: drag.y } : d);
    if (!drag) { // glide to a view of everything; stand still while something is dragged
      const aside = tour === null ? 0 : 330, goal = fit(deskCanvas.clientWidth - aside, deskCanvas.clientHeight, list); goal.x -= aside / 2 / goal.k; // room for the steps
      const k = cam.fresh ? 0.18 : 1; cam.fresh = true;
      for (const v of ["k", "x", "y"]) cam[v] += (goal[v] - cam[v]) * k; tools();
    }
    paintDesk(deskCanvas, list, cam, d => colors[d.id], true);
  } else cam.fresh = false;
  document.querySelectorAll("canvas[data-dev]").forEach(c => { if (c.closest(".screen")?.hidden) return; const d = device(c.dataset.dev); if (d) portrait(c, d, (view === "check" ? null : colors[d.id]) || null, d.turn); });
  if (view === "home") document.querySelectorAll("canvas[data-env]").forEach(c => {
    const env = S.environments.find(e => e.name === c.dataset.env); if (!env) return;
    const list = env.places.map(([id, x, y, turn]) => device(id) && { ...device(id), x, y, turn }).filter(Boolean);
    paintDesk(c, list, fit(c.clientWidth, c.clientHeight, list, [1.5, 1, 1.5, 1]), d => env.name === S.current ? colors[d.id] : null, false);
  });
}

// ---- talking to Light Studio ----
$("back").addEventListener("click", () => show("home"));
$("barEffects").addEventListener("click", () => { bar = "effects"; render(); });
$("barSettings").addEventListener("click", () => { bar = "settings"; render(); });
$("go").addEventListener("click", () => act(S.lit ? "stop" : "start"));
$("envName").addEventListener("click", () => menu($("envName"), [
  ...S.environments.filter(e => e.name !== S.current).map(e => [e.name, () => act("open", { name: e.name })]), S.environments.length > 1 && null,
  ["New environment", newEnvironment],
  ["Rename", async () => { const name = await ask({ title: "Rename environment", value: S.current, ok: "Rename" }); if (name !== null) act("rename", { name }); }],
  ["Show the setup steps again", startTour],
  S.environments.length > 1 && ["Delete", async () => { if (await ask({ title: `Delete ${S.current}?`, text: "This can't be undone.", ok: "Delete" })) act("delete"); }],
].filter(x => x !== false)));

const cover = text => { $("gone").hidden = !text; if (text) $("gone").firstElementChild.textContent = text; };
const CLOSED = "Light Studio is closed.";
const stream = new EventSource(`/events?key=${encodeURIComponent(SECRET)}&page=${PAGE}`);
stream.addEventListener("state", e => {
  S = JSON.parse(e.data);
  cover("");
  if (!view) { firstCheck = !S.introduced; show(S.introduced ? "home" : "check"); } else render();
});
stream.onmessage = e => {
  const [version, which, hex] = e.data.split(" "); if (!S || Number(version) !== S.version) return;
  const list = which === "example" ? S.example : S.order.map(device), out = {}; let i = 0;
  for (const d of list) { if (!d) return; out[d.id] = d.lights.map(() => { const v = parseInt(hex.substr(6 * i++, 6), 16); return [v >> 16, v >> 8 & 255, v & 255]; }); }
  colors = out;
};
let lost;
stream.onerror = () => { lost = lost || setTimeout(() => { cover(CLOSED); stream.close(); window.close(); }, 3000); };
const watch = () => act("watch", { page: PAGE, on: !document.hidden }); // minimized or covered: no need to send colors
stream.onopen = () => { clearTimeout(lost); lost = null; if (document.hidden) watch(); };
stream.addEventListener("bye", () => { stream.close(); cover(CLOSED); window.close(); });
stream.addEventListener("trouble", e => cover(JSON.parse(e.data)));
document.addEventListener("visibilitychange", watch);
addEventListener("load", () => requestAnimationFrame(frame)); // desk3d.js comes after this file
