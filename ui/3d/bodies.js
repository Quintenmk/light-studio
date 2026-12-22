// What every product weighs, how it slides and the few solid shapes it is made of, measured from the models in products/.
// Bodies[product](options, device) gives {mass (kg), friction, bounce, lives, tip, shapes}, in the product's own coordinates in cm.
// Cables are not solid. check-bodies.js compares all of it with the models.
"use strict";
const Bodies = (() => {
  const box = ([x0, x1], [y0, y1], [z0, z1]) => ({ type: "box", size: [x1 - x0, y1 - y0, z1 - z0], at: [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2] });
  const turned = (size, at, turn) => ({ type: "box", size, at, turn });
  const round = (r, [y0, y1], x = 0, z = 0) => ({ type: "round", r, h: y1 - y0, at: [x, (y0 + y1) / 2, z] });
  const body = (mass, friction, shapes, more) => ({ mass, friction, bounce: 0.1, lives: "desk", tip: false, shapes, ...more }), fixed = () => ({ fixed: true, shapes: [] });

  // Other devices by kind: height in cm, weight in kg, friction
  const KINDS = {
    keyboard: [3.4, 0.9, 0.7], keypad: [3.2, 0.3, 0.7], mouse: [4, 0.1, 0.12], "mouse mat": [0.35, 0.3, 0.8], "headset stand": [26, 0.6, 0.7], headset: [4, 0.33, 0.5], speaker: [17.8, 1.4, 0.6],
    microphone: [19.5, 0.5, 0.6], gamepad: [5.5, 0.28, 0.4], light: [8.8, 0.4, 0.5], "led strip": [0.4, 0.05, 0.6], "graphics card": [5, 1.2, 0.4], motherboard: [4, 1, 0.4], memory: [4, 0.05, 0.4],
    cooler: [7.8, 0.9, 0.4], case: [37.3, 9, 0.6], drive: [2.5, 0.4, 0.5], other: [3.1, 0.4, 0.5],
  };

  return {
    room: fixed, desk: fixed,

    monitor(options = {}) { // AOC 27G1G4: two crossing legs, their hub, the upright, the block behind the panel, and the curved panel in three
      const bottom = options.bottom ?? 15.2, top = bottom + 36.7, mid = bottom + 18.35, tall = Math.max(40, mid + 3.9), back = -11, s = Math.sin(rad(48)), c = Math.cos(rad(48));
      const leg = side => turned([2.8, 1.2, 35.2], [side * 10.3 * s, 0.6, back + 10.3 * c], side * 48), wing = side => turned([19.8, 36.7, 2.2], [side * 20.93, mid, 0.39], side * -6.64);
      return body(6.1, 0.7, [leg(1), leg(-1), round(4.7, [0, 1.55], 0, back), box([-3.2, 3.2], [1.5, tall], [-12.3, -9.7]), box([-12, 12], [mid - 9, mid + 9.5], [-6, -2.2]), box([-11.1, 11.1], [bottom, top], [-2.2, 0]), wing(1), wing(-1)],
        { tip: true, ledge: { y: top, width: 61.2 } });
    },
    camera: () => body(0.15, 0.6, [ // Logitech StreamCam: y = 0 is the edge it sits on, between the lip in front and the foot behind
      box([-2.5, 2.5], [0, 1], [-3, 0.4]), box([-1.7, 1.7], [1, 2.2], [-1.8, -0.3]), box([-2.8, 2.8], [1.8, 6.4], [-3.1, 1.7]), box([-2.5, 2.5], [-1.2, 0], [0.02, 0.45]), box([-2.3, 2.3], [-4, 0], [-3.05, -2.5])], { clip: true }),
    hue: () => body(0.35, 0.6, [round(3.6, [0, 0.5]), box([-1, 1], [0.5, 1.6], [-1.3, 1.3]), box([-1.8, 1.8], [1.6, 26.8], [-2.1, 2.2])], { tip: true }), // Hue Play on its round foot
    keyboard: () => body(0.97, 0.8, [box([-17.7, 17.7], [0, 3.8], [-6.9, -0.5]), box([-17.7, 17.7], [0, 3.3], [-0.5, 6.95]), box([-17.7, 17.7], [0, 1.7], [6.95, 15.9])]), // Apex Pro TKL: back rows, front rows, wrist rest
    mouse: () => body(0.101, 0.12, [box([-2.6, 3.6], [0, 2], [-6.3, 6.1]), box([-3.6, -2.6], [0, 1.2], [-2.2, 3.4]), box([-2.1, 3], [2, 3.9], [-3.6, 3.8])]), // Basilisk V3: the body, the thumb rest, the hump
    mic: () => body(0.26, 0.5, [box([-6.4, 6], [0, 1.5], [-1.5, 1.5]), { type: "round", r: 2.3, h: 13, at: [-0.1, 2.4, 0], lying: "x" }, box([-8.7, -6.6], [1.6, 2.8], [-0.4, 0.4])]), // SoloCast on a flat strip, so it stays where it lies

    stand({ wide = 6, z = -6, cutBack = true } = {}) { // Corsair ST100: the base with cut corners, the upright and its hook
      return body(0.7, 0.7, [box([-7.5, 7.5], [0, 2.4], [cutBack ? -5.5 : -9.5, 5.5]), box([-4.5, 4.5], [0, 2.4], [cutBack ? -9.5 : 5.5, 9.5]),
        box([-wide / 2, wide / 2], [2.4, 23.6], [z - 1, z + 0.9]), box([-wide / 2, wide / 2], [23.6, 25], [z + 0.3, z + 7.1])], { tip: true });
    },
    pc: () => body(11, 0.7, [box([-10.5, 10.8], [2.3, 48], [-20.9, 21.2]), box([-10.3, 10.3], [0, 2.3], [-20.4, -17.8]), box([-10.3, 10.3], [0, 2.3], [17.8, 20.2])], { lives: "floor", tip: true }), // Corsair 110R with its magnets, on two pairs of feet
    chair(options = {}) { // Secretlab Omega on casters: the star's outline, the column, the seat, the leaning back in three and the armrests
      const seat = options.seat ?? 46, lean = rad(options.recline ?? 14), s = Math.sin(lean), c = Math.cos(lean);
      const back = (from, to, half, front, rear, reach) => { // a piece of the backrest, measured upright; reach: how much of its lean the box takes in behind
        const y = (from + to) / 2 - 4, z = [(rear + 3) * c - (to - from) * s * reach, (front + 3) * c].map(v => v - 27 - y * s), mid = seat - 1 + y * c + (front + rear + 6) / 2 * s, high = (to - from) * c / 2;
        return box([-half, half], [mid - high, mid + high], z);
      };
      const arm = side => box(side < 0 ? [-34.6, -25.4] : [25.4, 34.6], [seat - 13, seat + 22.4], [-12.5, 11.5]);
      return body(28, 0.08, [round(33.4, [0, 9]), round(4, [9, seat - 13]), box([-25.4, 25.4], [seat - 13, seat + 1], [-25, 26]), back(0, 28, 24, 4, -8, 0.25), back(28, 57, 26.5, 3.5, -8.7, 0.25), back(57, 85, 17.4, 8, -6.6, 0.4), arm(1), arm(-1)], { lives: "floor", bounce: 0.05 });
    },
    beanbag() { // 75 long and 52 across, on the slant; softer towards the top
      const x = Math.cos(rad(54)), z = Math.sin(rad(54)), pair = (r, high, far) => [round(r, high, far * x, far * z), round(r, high, -far * x, -far * z)];
      return body(5, 0.8, [...pair(24.7, [0, 28], 12), turned([24, 28, 49], [0, 14, 0], -54), ...pair(22, [28, 36], 8), round(17.5, [36, 42.6])], { lives: "floor", bounce: 0 });
    },
    device(options, device = {}) {
      const kind = KINDS[device.kind] ? device.kind : "other", [w, d] = (device.size || [4, 4]).map(v => v * KEY), [usual, mass, friction] = KINDS[kind], h = { bar: 26.8, bowl: 4.8, strip: 0.6 }[device.style] || usual;
      const block = (y0 = 0, y1 = h, wide = 1, deep = 1) => box([-w / 2 * wide, w / 2 * wide], [y0, y1], [-d / 2 * deep, d / 2 * deep]);
      const shapes = { "headset stand": () => [block(0, 2), block(2, h, 0.3, 0.15)], microphone: () => [block(0, h, 1, 0.65)] }[kind]?.() || [block()];
      return body(mass, friction, shapes, { lives: kind === "case" ? "floor" : "desk", tip: h > 10 });
    },
  };
})();
