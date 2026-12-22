// A small 3D engine: shapes, soft light, shadows and glow. Plain WebGL2, no libraries. Lengths are centimeters.
"use strict";
const Mat = {
  mul(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; },
  id: () => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]),
  move: (x, y, z) => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]),
  size: (x, y, z) => new Float32Array([x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0, 0, 0, 0, 1]),
  rx(a) { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]); },
  ry(a) { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]); },
  rz(a) { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]); },
  chain: (...all) => all.reduce(Mat.mul),
  lens(fov, aspect, near, far) { const f = 1 / Math.tan(fov / 2); return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]); },
  box(l, r, b, t, n, f) { return new Float32Array([2 / (r - l), 0, 0, 0, 0, 2 / (t - b), 0, 0, 0, 0, -2 / (f - n), 0, -(r + l) / (r - l), -(t + b) / (t - b), -(f + n) / (f - n), 1]); },
  look(eye, at, up = [0, 1, 0]) { const z = V.norm(V.sub(eye, at)), x = V.norm(V.cross(up, z)); return Mat.view([x, V.cross(z, x), z], eye); },
  view: ([x, y, z], eye) => new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -V.dot(x, eye), -V.dot(y, eye), -V.dot(z, eye), 1]),
  pose([x, y, z], [a, b, c, d] = [0, 0, 0, 1]) { // a place and a direction (quaternion)
    return new Float32Array([1 - 2 * (b * b + c * c), 2 * (a * b + c * d), 2 * (a * c - b * d), 0, 2 * (a * b - c * d), 1 - 2 * (a * a + c * c), 2 * (b * c + a * d), 0, 2 * (a * c + b * d), 2 * (b * c - a * d), 1 - 2 * (a * a + b * b), 0, x, y, z, 1]); },
  turned: a => [0, Math.sin(a / 2), 0, Math.cos(a / 2)], // the quaternion of standing upright, turned by this angle
  angle: ([a, b, c, d]) => Math.atan2(2 * (a * c + b * d), 1 - 2 * (a * a + b * b)), // and back: which way its front points
  at: (m, p) => [0, 1, 2, 3].map(r => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r]),
};
const V = {
  sub: (a, b) => a.map((v, i) => v - b[i]), dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  norm(a) { const l = Math.hypot(...a) || 1; return a.map(v => v / l); },
};

// ---- shapes: {p: places, n: directions, u: place on a picture, i: triangles} ----
const Shape = {
  box(w, h, d, r = 0.3, steps = 4, cuts = 0) { // with rounded edges; cuts: extra slices along x, so it can bend
    const half = [w / 2, h / 2, d / 2], out = { p: [], n: [], u: [], i: [] }; r = Math.min(r, ...half);
    const marks = a => { const l = []; for (let k = 0; k <= steps; k++) l.push(-half[a] + r * (1 - Math.cos(k / steps * Math.PI / 2))); const more = []; if (a === 0) for (let k = 1; k <= cuts; k++) more.push((-half[a] + r) + (2 * half[a] - 2 * r) * k / (cuts + 1)); return [...l, ...more, ...l.map(v => -v).reverse()]; };
    for (let a = 0; a < 3; a++) for (const side of [-1, 1]) {
      const b = (a + 1) % 3, c = (a + 2) % 3, B = marks(b), C = marks(c), first = out.p.length / 3;
      for (const x of B) for (const y of C) {
        const q = []; q[a] = side * half[a]; q[b] = x; q[c] = y;
        const inner = q.map((v, k) => Math.max(-half[k] + r, Math.min(half[k] - r, v))), n = V.norm(V.sub(q, inner));
        out.p.push(...inner.map((v, k) => v + n[k] * r)); out.n.push(...n); out.u.push(0, 0);
      }
      for (let i = 0; i < B.length - 1; i++) for (let j = 0; j < C.length - 1; j++) {
        const k = first + i * C.length + j, l = k + C.length; out.i.push(...(side > 0 ? [k, l, k + 1, l, l + 1, k + 1] : [k, k + 1, l, l, k + 1, l + 1]));
      }
    }
    return out;
  },
  // A skin over a row of outlines. Each: {o: middle, w, d, e: 2 = oval, higher = squarer}; a and b are the two directions of the outline
  loft(rings, a = [1, 0, 0], b = [0, 0, 1], around = 40) {
    const all = [{ ...rings[0], w: 0.001, d: 0.001 }, rings[0], ...rings, rings[rings.length - 1], { ...rings[rings.length - 1], w: 0.001, d: 0.001 }], out = { p: [], n: [], u: [], i: [] };
    for (const g of all) for (let k = 0; k < around; k++) {
      const t = k / around * 2 * Math.PI, c = Math.cos(t), s = Math.sin(t), e = 2 / (g.e || 2), A = g.a || a, B = g.b || b;
      const x = Math.sign(c) * Math.abs(c) ** e * g.w / 2, y = Math.sign(s) * Math.abs(s) ** e * g.d / 2;
      out.p.push(...g.o.map((v, j) => v + A[j] * x + B[j] * y)); out.u.push(0, 0);
    }
    for (let r = 0; r < all.length - 1; r++) for (let k = 0; k < around; k++) { const q = r * around + k, n = r * around + (k + 1) % around; out.i.push(q, n, q + around, n, n + around, q + around); }
    return Shape.smooth(out);
  },
  smooth(s) { // directions from the triangles, pointing outwards
    const n = new Array(s.p.length).fill(0), P = i => s.p.slice(3 * i, 3 * i + 3); let volume = 0;
    for (let t = 0; t < s.i.length; t += 3) {
      const [a, b, c] = [P(s.i[t]), P(s.i[t + 1]), P(s.i[t + 2])], f = V.cross(V.sub(b, a), V.sub(c, a)); volume += V.dot(a, V.cross(b, c));
      for (let k = 0; k < 3; k++) for (let j = 0; j < 3; j++) n[3 * s.i[t + k] + j] += f[j];
    }
    const way = volume < 0 ? -1 : 1; s.n = []; for (let i = 0; i < n.length; i += 3) s.n.push(...V.norm(n.slice(i, i + 3)).map(v => v * way));
    if (way < 0) for (let t = 0; t < s.i.length; t += 3) [s.i[t], s.i[t + 1]] = [s.i[t + 1], s.i[t]];
    return s;
  },
  tube(r, h, r2 = r, e = 2) { const b = Math.min(0.25, h / 4, r / 3); return Shape.loft([[-h / 2, r - b], [-h / 2 + b, r], [h / 2 - b, r2], [h / 2, r2 - b]].map(([y, q]) => ({ o: [0, y, 0], w: 2 * q, d: 2 * q, e }))); },
  ball(w, h, d) { const l = []; for (let k = 1; k < 16; k++) { const a = k / 16 * Math.PI, s = Math.sin(a); l.push({ o: [0, -Math.cos(a) * h / 2, 0], w: w * s, d: d * s }); } return Shape.loft(l); },
  slab(w, h, d, r) { // a flat plate with rounded corners, like a desk top
    const out = [], c = 10, pts = []; for (const [sx, sz, from] of [[1, 1, 0], [-1, 1, 1], [-1, -1, 2], [1, -1, 3]]) for (let k = 0; k <= c; k++) { const t = (from + k / c) * Math.PI / 2; pts.push([sx * (w / 2 - r) + Math.cos(t) * r, sz * (d / 2 - r) + Math.sin(t) * r]); }
    const s = { p: [], n: [], u: [], i: [] }, N = pts.length;
    for (const y of [h / 2, -h / 2]) { const first = s.p.length / 3; s.p.push(0, y, 0); s.n.push(0, Math.sign(y), 0); s.u.push(0, 0); for (const [x, z] of pts) { s.p.push(x, y, z); s.n.push(0, Math.sign(y), 0); s.u.push(0, 0); }
      for (let k = 0; k < N; k++) { const a = first + 1 + k, b = first + 1 + (k + 1) % N; s.i.push(first, ...(y > 0 ? [b, a] : [a, b])); } }
    const first = s.p.length / 3; pts.forEach(([x, z], k) => { const q = Math.floor(k / (c + 1)), t = (q + k % (c + 1) / c) * Math.PI / 2; for (const y of [h / 2, -h / 2]) { s.p.push(x, y, z); s.n.push(Math.cos(t), 0, Math.sin(t)); s.u.push(0, 0); } });
    for (let k = 0; k < N; k++) { const a = first + 2 * k, b = first + 2 * ((k + 1) % N); s.i.push(a, b, a + 1, b, b + 1, a + 1); }
    return s;
  },
  bend(s, R) { // curve it around you: the sides come towards +z
    for (let i = 0; i < s.p.length; i += 3) { const t = s.p[i] / R, c = Math.cos(t), n = Math.sin(t), z = s.p[i + 2], a = s.n[i], b = s.n[i + 2]; s.p[i] = (R - z) * n; s.p[i + 2] = R - (R - z) * c; s.n[i] = a * c - b * n; s.n[i + 2] = a * n + b * c; } return s;
  },
  round(points, r, steps = 6) { // the same outline with round corners
    const out = [], N = points.length; points.forEach((p, i) => { const a = points[(i + N - 1) % N], b = points[(i + 1) % N], u = [a[0] - p[0], a[1] - p[1]], v = [b[0] - p[0], b[1] - p[1]], U = Math.hypot(...u), W = Math.hypot(...v), k = Math.min(r, U / 2.05, W / 2.05);
      const A = [p[0] + u[0] / U * k, p[1] + u[1] / U * k], B = [p[0] + v[0] / W * k, p[1] + v[1] / W * k]; for (let j = 0; j <= steps; j++) { const t = j / steps, q = 1 - t; out.push([0, 1].map(m => q * q * A[m] + 2 * q * t * p[m] + t * t * B[m])); } }); return out;
  },
  extrude(points, h, r = 0, bevel = 0.1) { // an outline [[x, z], ...] raised from y = 0 to h; the outline must be visible from its middle
    const o = r ? Shape.round(points, r) : points, N = o.length, mid = [0, 1].map(m => o.reduce((a, p) => a + p[m], 0) / N), size = Math.min(...o.map(p => Math.hypot(p[0] - mid[0], p[1] - mid[1]))), k = Math.max(0, 1 - bevel / size), s = { p: [], n: [], u: [], i: [] };
    const ring = (y, f) => { for (const p of o) { s.p.push(mid[0] + (p[0] - mid[0]) * f, y, mid[1] + (p[1] - mid[1]) * f); s.u.push(0, 0); } };
    [[0, 0], [0, k], [0, k], [bevel, 1], [h - bevel, 1], [h, k], [h, k], [h, 0]].forEach(([y, f]) => ring(y, f)); for (let q = 0; q < 7; q++) for (let j = 0; j < N; j++) { const a = q * N + j, b = q * N + (j + 1) % N; s.i.push(a, b, a + N, b, b + N, a + N); } return Shape.smooth(s);
  },
  sheet: (w, h) => ({ p: [-w / 2, -h / 2, 0, w / 2, -h / 2, 0, w / 2, h / 2, 0, -w / 2, h / 2, 0], n: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], u: [0, 1, 1, 1, 1, 0, 0, 0], i: [0, 1, 2, 0, 2, 3] }),
  arc(R, r, from, to, flat = 1) { // part of a ring, lying down
    const l = []; for (let k = 0; k <= 28; k++) { const t = from + (to - from) * k / 28, c = Math.cos(t), s = Math.sin(t); l.push({ o: [R * c, 0, R * s], a: [c, 0, s], b: [0, 1, 0], w: 2 * r * flat, d: 2 * r, e: 3 }); } return Shape.loft(l, undefined, undefined, 20);
  },
};

// ---- drawing ----
const VERT = `#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec2 u; layout(location=3) in float slot;
uniform mat4 model, eye; uniform sampler2D looks; out vec3 P, N, G; out vec2 U; flat out int K;
void main(){ K=int(slot+.5); G=texelFetch(looks,ivec2(K&1023,(K>>10)*2+1),0).rgb; vec4 w = model*vec4(p,1.); P=w.xyz; N=mat3(transpose(inverse(model)))*n; U=u; gl_Position=eye*w; }`;
const FRAG = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 P, N, G; in vec2 U; flat in int K; out vec4 color;
uniform mat4 sun; uniform vec3 camera, sunDir, sunColor, skyColor, groundColor, lampColor, daylight; uniform vec4 pane; uniform float floorY, soft, through, expose, emit;
uniform int picture, count; uniform sampler2D looks, image, deep; uniform sampler2DShadow shade; uniform vec3 at[24], light[24]; uniform vec4 aim[24]; vec3 base, glow; float rough, metal;
float inside(vec2 q, float e){ vec2 a=smoothstep(pane.xz-e,pane.xz+e,q)*(1.-smoothstep(pane.yw-e,pane.yw+e,q)); return a.x*a.y; } // the window behind the curtains: pane = low, high, near the wall, far from it
vec3 room(vec3 d, float free){ // what a shiny thing sees around it
  vec3 c=mix(groundColor,skyColor*1.3,smoothstep(-.3,.6,d.y)); float w=smoothstep(.55,.9,dot(d,normalize(vec3(-.45,.62,.64)))); c+=(lampColor*.9+skyColor*(1.-through))*w*w;
  if(d.x<-.02){ float t=max(0.,(-114.-P.x)/d.x); vec2 q=P.yz+d.yz*t; c+=daylight*.4*free*inside(q,8.+rough*t*.7)*(.8+.2*cos(q.y*.3927)*(1.-rough)); } return c; }
// How much of the light of the curtains reaches this place: a glowing rectangle, exactly
float window(vec3 n){
  vec3 a=normalize(vec3(-114.,pane.x,pane.z)-P), b=normalize(vec3(-114.,pane.x,pane.w)-P), c=normalize(vec3(-114.,pane.y,pane.w)-P), d=normalize(vec3(-114.,pane.y,pane.z)-P);
  #define SIDE(a,b) cross(a,b)*(acos(clamp(dot(a,b),-.9999,.9999))/sqrt(max(1.-dot(a,b)*dot(a,b),.0001)))
  vec3 f=(SIDE(a,b)+SIDE(b,c)+SIDE(c,d)+SIDE(d,a))/6.2832; float l=length(f), z=dot(f,n)*sign(dot(f,vec3(-1,0,0))); return max(0.,(l*l+z)/(l+1.))*smoothstep(-114.,-108.,P.x); }
// Shadow: sharp where things touch, softer further away. The places looked at stay in the plane of the surface, so nothing shades itself
float shadow(vec3 n){
  float up=max(dot(n,sunDir),0.); vec3 s=(sun*vec4(P+n*(.12+.3*(1.-up)),1.)).xyz*.5+.5; if(s.x<0.||s.x>1.||s.y<0.||s.y>1.||s.z>1.) return 1.;
  vec3 R=vec3(sun[0].x,sun[1].x,sun[2].x)*190., T=vec3(sun[0].y,sun[1].y,sun[2].y)*150.; vec2 slope=clamp(vec2(dot(n,R),dot(n,T))/max(up,.15),-5.,5.)/690., cm=1./vec2(380.,300.);
  uvec2 h=uvec2(gl_FragCoord.xy)*uvec2(1597334677u,3812015801u); uint m=(h.x^h.y)*1597334677u; m^=m>>15; float turn=float(m&65535u)/65536.*6.2832, wide=min(soft*75.,14.), near=0., hits=0., lit=0.; s.z-=.0005;
  for(int i=0;i<16;i++){ float t=turn+float(i)*2.4; vec2 e=vec2(cos(t),sin(t))*wide*sqrt((float(i)+.5)/16.); float z=texture(deep,s.xy+e*cm).r; if(z<s.z+dot(e,slope)-.0004){ near+=z; hits++; } }
  if(hits==0.) return 1.; float r=clamp((s.z-near/hits)*690.*soft,.3,wide);
  for(int i=0;i<36;i++){ float t=turn+float(i)*2.4; vec2 e=vec2(cos(t),sin(t))*r*sqrt((float(i)+.5)/36.); lit+=texture(shade,vec3(s.xy+e*cm,s.z+dot(e,slope))); } return lit/36.; }
vec3 shine(vec3 L, vec3 V_, vec3 n, vec3 c, vec3 f0, vec3 power){
  vec3 H=normalize(L+V_); float nl=max(dot(n,L),0.), nv=max(dot(n,V_),.001), nh=max(dot(n,H),0.), a=rough*rough, a2=a*a, k=(rough+1.)*(rough+1.)/8.;
  float d=nh*nh*(a2-1.)+1.; vec3 F=f0+(1.-f0)*pow(1.-max(dot(H,V_),0.),5.);
  vec3 s=F*a2/(3.1416*d*d)/(4.*(nl*(1.-k)+k)*(nv*(1.-k)+k)+.0001)*nl*1.;
  return ((1.-F)*(1.-metal)*c/3.1416*nl + min(s,vec3(6.)))*power; }
void main(){ vec4 A=texelFetch(looks,ivec2(K&1023,(K>>10)*2),0); base=A.rgb; rough=A.a; glow=G; metal=texelFetch(looks,ivec2(K&1023,(K>>10)*2+1),0).a;
  vec4 t = picture>0 ? texture(image,U) : vec4(1.); if(picture==2 && t.a<.02) discard; bool cloth=picture==3;
  vec3 c=base*(picture==1||cloth?t.rgb:vec3(1.)), n=normalize(N), v=normalize(camera-P), f0=mix(vec3(.04),c,metal); if(dot(n,v)<0.) n=-n;
  float lit=shadow(n); float free=mix(1.,.4+.6*lit,through); vec3 day=daylight*(cloth?0.:window(n))*free;
  vec3 o = c*(1.-metal*.6)*(mix(groundColor,skyColor,n.y*.5+.5)+day) + shine(sunDir,v,n,c,f0,sunColor*lit*(cloth?1.-through:1.));
  { float g=1.-rough, fr=pow(1.-max(dot(n,v),0.),5.); o += (f0+(max(vec3(g),f0)-f0)*fr)*mix(mix(groundColor,skyColor,n.y*.5+.5)+day,room(reflect(-v,n),cloth?0.:free),g)*(.35+g*g*1.6); }
  if(cloth){ // the day shines through: less where the cloth is folded away from the window, more towards the sun
    float open=.36+.64*inside(P.yz,18.)*(1.-.35*exp(-pow((P.z-(pane.z+pane.w)*.5)/4.5,2.))); vec3 weave=mix(vec3(1.),t.rgb/vec3(.25,.22,.18),.55);
    o+=daylight*.3*open*weave*vec3(1.,.93,.82)*(.3+.7*n.x*n.x)*(.8+1.3*through*pow(max(dot(-v,sunDir),0.),4.)); }
  else { float slit=exp(-max(P.x+113.,0.)/5.)*(n.z>.7?exp(-abs(P.z+2.)/3.)*inside(vec2(P.y,(pane.z+pane.w)*.5),14.):n.y>.7?.6*exp(-abs(P.y-floorY)/3.):0.); o+=c*daylight*slit*1.2; } // and a little slips past the edges
  for(int i=0;i<count;i++){ vec3 d=at[i]-P; float q=dot(d,d); vec3 L=d*inversesqrt(q); float w=aim[i].w>0.?pow(max(dot(-L,aim[i].xyz),0.),aim[i].w):1.; o+=shine(L,v,n,c,f0,light[i]*w/(q+12.)); }
  color=vec4((o+glow*emit*(picture>0?t.rgb:vec3(1.)))*expose,picture==2?t.a:1.); }`;
const FULL = `#version 300 es
out vec2 U; void main(){ U=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(U*2.-1.,0,1); }`;
const BLUR = `#version 300 es
precision highp float; in vec2 U; out vec4 color; uniform sampler2D image; uniform vec2 way; uniform float cut;
void main(){ vec3 o=vec3(0); float s=0.; for(int i=-8;i<=8;i++){ float w=exp(-float(i*i)/28.); vec3 c=texture(image,U+way*float(i)).rgb; c*=smoothstep(cut,cut*2.+.001,max(c.r,max(c.g,c.b))); o+=min(c,vec3(8.))*w; s+=w; } color=vec4(o/s,1.); }`;
const CREASE = `#version 300 es
precision highp float; in vec2 U; flat in mat4 back; out vec4 color; uniform sampler2D deep; uniform vec2 zoom;
vec3 spot(vec2 u){ vec4 p=back*vec4(vec3(u,texture(deep,u).r)*2.-1.,1.); return p.xyz/p.w; }
void main(){ vec2 full=vec2(textureSize(deep,0)), U0=(floor(U*full)+.5)/full; float z=texture(deep,U0).r; if(z>.99999){ color=vec4(1); return; } vec3 P=spot(U0); vec2 px=1./full; vec3 a=spot(U0+vec2(px.x,0))-P, b=P-spot(U0-vec2(px.x,0)), c=spot(U0+vec2(0,px.y))-P, d=P-spot(U0-vec2(0,px.y));
  vec3 n=normalize(cross(dot(a,a)<dot(b,b)?a:b,dot(c,c)<dot(d,d)?c:d)); vec4 w=inverse(back)*vec4(P,1.); float R=11., o=0.; ivec2 cell=ivec2(gl_FragCoord.xy)&3; float turn=float((cell.x*5+cell.y*7+cell.x*cell.y*3)&15)/16.*6.283;
  for(int i=0;i<14;i++){ float k=(float(i)+.5)/14., t=turn+float(i)*2.4; vec2 e=U0+vec2(cos(t),sin(t))*k*R*zoom/w.w; vec3 q=spot((floor(e*full)+.5)/full)-P; float l=dot(q,q); o+=max(0.,dot(q,n)-.12)/(l+.6)*pow(max(0.,1.-l/(R*R)),2.); }
  color=vec4(vec3(max(0.,1.-o*.62)),1.); }`;
const FULLBACK = `#version 300 es
uniform mat4 eye; out vec2 U; flat out mat4 back; void main(){ back=inverse(eye); U=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(U*2.-1.,0,1); }`;
const LAST = `#version 300 es
precision highp float; in vec2 U; out vec4 color; uniform sampler2D image, soft, wide, crease; vec3 film(vec3 c){ return (c*(2.51*c+.03))/(c*(2.43*c+.59)+.14); }
void main(){ vec3 c=texture(image,U).rgb; float o=0.; ivec2 e=textureSize(crease,0), m=ivec2(floor(U*vec2(e)-.5)); for(int i=-1;i<3;i++) for(int j=-1;j<3;j++) o+=texelFetch(crease,clamp(m+ivec2(i,j),ivec2(0),e-1),0).r; o/=16.; c*=mix(o,1.,smoothstep(.7,1.6,max(c.r,max(c.g,c.b)))); c+=texture(soft,U).rgb*.35+texture(wide,U).rgb*.45; float top=max(c.r,max(c.g,c.b)); c=mix(film(c),c/max(top,.0001)*film(vec3(top)),.45); c=pow(clamp(c,0.,1.),vec3(1./2.2));
  color=vec4(c+(fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)-.5)/255.,1.); }`;

class Stage {
  constructor(canvas) {
    const g = this.g = canvas.getContext("webgl2", { antialias: false }); if (!g) throw Error("This PC can't show 3D here.");
    this.canvas = canvas; g.getExtension("EXT_color_buffer_float"); g.getExtension("OES_texture_float_linear");
    this.main = this.program(VERT, FRAG); this.dark = this.program(VERT, "#version 300 es\nprecision highp float; flat in int K; in vec3 P, N, G; in vec2 U; void main(){}"); this.blur = this.program(FULL, BLUR); this.last = this.program(FULL, LAST); this.crease = this.program(FULLBACK, CREASE); this.looks = g.createTexture(); this.objects = []; this.slots = 0; this.rows = 8; this.data = new Float32Array(1024 * this.rows * 8); this.grown = true;
    this.lights = []; this.empty = g.createVertexArray();
    this.shade = g.createTexture(); g.bindTexture(g.TEXTURE_2D, this.shade); g.texStorage2D(g.TEXTURE_2D, 1, g.DEPTH_COMPONENT24, 2048, 2048);
    for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_COMPARE_MODE, g.COMPARE_REF_TO_TEXTURE], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, k, v);
    this.shadeFrame = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, this.shadeFrame); g.framebufferTexture2D(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.TEXTURE_2D, this.shade, 0);
    this.plain = g.createSampler(); g.samplerParameteri(this.plain, g.TEXTURE_MIN_FILTER, g.NEAREST); g.samplerParameteri(this.plain, g.TEXTURE_MAG_FILTER, g.NEAREST); // reads the same shadow picture as distances
    this.stale = true;
  }
  program(vert, frag) {
    const g = this.g, p = g.createProgram(); for (const [kind, text] of [[g.VERTEX_SHADER, vert], [g.FRAGMENT_SHADER, frag]]) { const s = g.createShader(kind); g.shaderSource(s, text); g.compileShader(s); if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(s)); g.attachShader(p, s); }
    g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) throw Error(g.getProgramInfoLog(p));
    const names = {}; for (let i = 0; i < g.getProgramParameter(p, g.ACTIVE_UNIFORMS); i++) { const n = g.getActiveUniform(p, i).name; names[n.replace("[0]", "")] = g.getUniformLocation(p, n); } return { p, u: names };
  }
  mesh(s) {
    const g = this.g, v = g.createVertexArray(); g.bindVertexArray(v);
    [[s.p, 3], [s.n, 3], [s.u, 2]].forEach(([data, size], i) => { g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array(data), g.STATIC_DRAW); g.enableVertexAttribArray(i); g.vertexAttribPointer(i, size, g.FLOAT, false, 0, 0); });
    g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ELEMENT_ARRAY_BUFFER, new Uint32Array(s.i), g.STATIC_DRAW); return { v, count: s.i.length, shape: s };
  }
  picture(w, h, draw) {
    const g = this.g, c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h); const t = g.createTexture(); g.bindTexture(g.TEXTURE_2D, t);
    g.texImage2D(g.TEXTURE_2D, 0, g.SRGB8_ALPHA8, g.RGBA, g.UNSIGNED_BYTE, c); g.generateMipmap(g.TEXTURE_2D); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR_MIPMAP_LINEAR); return t;
  }
  // An object is one product you can move: {matrix, things, hidden, off: names of its sets that are hidden}.
  // Joins its parts into a few big ones. A part keeps its own number, so its color can still change
  add(object) {
    const g = this.g, sets = new Map(); object.batches = []; object.off ||= {};
    for (const t of object.things) {
      t.slot = this.slots; this.slots += t.leds ? t.leds.count : 1; while (this.slots > 1024 * this.rows) { const more = new Float32Array(this.data.length * 2); more.set(this.data); this.data = more; this.rows *= 2; this.grown = true; }
      this.look(t); t.alone = !!(t.picture || t.cut || t.hidden); if (t.alone) { object.batches.push(t); continue; }
      const key = (t.set || "") + "|" + !!t.noShadow; if (!sets.has(key)) sets.set(key, []); sets.get(key).push(t);
    }
    for (const list of sets.values()) {
      const points = list.reduce((a, t) => a + t.mesh.shape.p.length / 3, 0), p = new Float32Array(points * 3), n = new Float32Array(points * 3), k = new Float32Array(points), order = new Uint32Array(list.reduce((a, t) => a + t.mesh.count, 0)); let v = 0, o = 0;
      for (const t of list) { const s = t.mesh.shape, m = t.model, c = [[1, 2], [2, 0], [0, 1]].map(([a, b]) => V.cross([m[a * 4], m[a * 4 + 1], m[a * 4 + 2]], [m[b * 4], m[b * 4 + 1], m[b * 4 + 2]])), first = v;
        for (let i = 0; i < s.p.length; i += 3, v++) { const x = s.p[i], y = s.p[i + 1], z = s.p[i + 2], a = s.n[i], b = s.n[i + 1], e = s.n[i + 2]; for (let r = 0; r < 3; r++) { p[v * 3 + r] = m[r] * x + m[4 + r] * y + m[8 + r] * z + m[12 + r]; n[v * 3 + r] = c[0][r] * a + c[1][r] * b + c[2][r] * e; } k[v] = t.slot + (t.leds ? t.leds.map[i / 3] : 0); }
        for (const i of s.i) order[o++] = first + i; }
      const vao = g.createVertexArray(), buffers = []; g.bindVertexArray(vao); [[p, 3, 0], [n, 3, 1], [k, 1, 3]].forEach(([data, size, at]) => { buffers.push(g.createBuffer()); g.bindBuffer(g.ARRAY_BUFFER, buffers.at(-1)); g.bufferData(g.ARRAY_BUFFER, data, g.STATIC_DRAW); g.enableVertexAttribArray(at); g.vertexAttribPointer(at, size, g.FLOAT, false, 0, 0); });
      buffers.push(g.createBuffer()); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, buffers.at(-1)); g.bufferData(g.ELEMENT_ARRAY_BUFFER, order, g.STATIC_DRAW); object.batches.push({ mesh: { v: vao, count: order.length }, noShadow: !!list[0].noShadow, set: list[0].set, buffers, vao });
    }
    this.objects.push(object); this.stale = true; return object;
  }
  remove(object) { const g = this.g; for (const b of object.batches) if (b.vao) { g.deleteVertexArray(b.vao); b.buffers.forEach(x => g.deleteBuffer(x)); } this.objects = this.objects.filter(o => o !== object); this.stale = true; }
  look(t) { const n = t.leds ? t.leds.count : 1; for (let i = 0; i < n; i++) { this.color(t.slot + i, t.glow); const at = this.place(t.slot + i); this.data.set(t.base, at); this.data[at + 3] = t.rough; this.data[at + 4096 + 3] = t.metal; } } // after changing its base, rough, metal or glow
  place(slot) { return ((slot >> 10) * 2 * 1024 + (slot & 1023)) * 4; }
  color(slot, c) { const at = this.place(slot) + 4096; this.data[at] = c[0]; this.data[at + 1] = c[1]; this.data[at + 2] = c[2]; }
  // The room and the desk were added first and are drawn last: what is hidden behind the rest costs nothing
  each(draw) { for (const o of [...this.objects].reverse()) if (!o.hidden) for (const b of o.batches) if (!b.hidden && !(b.set && o.off[b.set])) draw(b, b.alone ? Mat.mul(o.matrix, b.model) : o.matrix); }
  frames(w, h) {
    const g = this.g; this.w = w; this.h = h; const depth = g.createRenderbuffer(), many = g.createRenderbuffer(), n = Math.min(4, g.getParameter(g.MAX_SAMPLES));
    this.big = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, this.big);
    g.bindRenderbuffer(g.RENDERBUFFER, many); g.renderbufferStorageMultisample(g.RENDERBUFFER, n, g.RGBA16F, w, h); g.framebufferRenderbuffer(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.RENDERBUFFER, many);
    g.bindRenderbuffer(g.RENDERBUFFER, depth); g.renderbufferStorageMultisample(g.RENDERBUFFER, n, g.DEPTH_COMPONENT24, w, h); g.framebufferRenderbuffer(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.RENDERBUFFER, depth);
    const flat = (w, h) => { const t = g.createTexture(), f = g.createFramebuffer(); g.bindTexture(g.TEXTURE_2D, t); g.texStorage2D(g.TEXTURE_2D, 1, g.RGBA16F, w, h); for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, k, v);
      g.bindFramebuffer(g.FRAMEBUFFER, f); g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, t, 0); return { t, f, w, h }; };
    const s = k => [Math.max(1, w >> k), Math.max(1, h >> k)]; this.half = flat(...s(1)); this.deep = g.createTexture(); g.bindTexture(g.TEXTURE_2D, this.deep); g.texStorage2D(g.TEXTURE_2D, 1, g.DEPTH_COMPONENT24, w, h); for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.NEAREST], [g.TEXTURE_MAG_FILTER, g.NEAREST], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, k, v);
    this.deepFrame = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, this.deepFrame); g.framebufferTexture2D(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.TEXTURE_2D, this.deep, 0); this.one = flat(w, h); this.a = flat(...s(2)); this.b = flat(...s(2)); this.c = flat(...s(4)); this.d = flat(...s(4));
  }
  // sky: {sun, sunDir, up, down} and, from Sky: lamp (color of the lamp in reflections), day (light of the curtains), pane and floor (where the window is),
  // soft (size of the light), through (1 when the light comes through the curtains), expose, emit (strength of screens and LEDs), back (behind the room)
  draw(eye, camera, sky) {
    const g = this.g, ratio = Math.min(2, devicePixelRatio || 1), w = Math.round(this.canvas.clientWidth * ratio), h = Math.round(this.canvas.clientHeight * ratio); if (!w || !h) return;
    if (this.w !== w || this.h !== h) { this.canvas.width = w; this.canvas.height = h; this.frames(w, h); }
    const sun = Mat.mul(Mat.box(-190, 190, -150, 150, 10, 700), Mat.look(sky.sunDir.map((v, i) => v * 330 + [10, -20, 80][i]), [10, -20, 80]));
    g.enable(g.DEPTH_TEST); g.disable(g.BLEND);
    if (this.stale) { this.stale = false; g.bindFramebuffer(g.FRAMEBUFFER, this.shadeFrame); g.viewport(0, 0, 2048, 2048); g.clear(g.DEPTH_BUFFER_BIT); g.useProgram(this.dark.p); g.uniformMatrix4fv(this.dark.u.eye, false, sun);
      this.each((t, model) => { if (t.noShadow) return; g.uniformMatrix4fv(this.dark.u.model, false, model); g.bindVertexArray(t.mesh.v); g.drawElements(g.TRIANGLES, t.mesh.count, g.UNSIGNED_INT, 0); }); }
    g.bindFramebuffer(g.FRAMEBUFFER, this.big); g.viewport(0, 0, w, h); const expose = sky.expose ?? 1, emit = sky.emit ?? 1, back = sky.back || [0.004, 0.004, 0.005]; g.clearColor(...back.map(v => v * expose), 1); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT);
    const { p, u } = this.main; g.useProgram(p); g.uniformMatrix4fv(u.eye, false, eye); g.uniformMatrix4fv(u.sun, false, sun);
    for (const [n, v] of [["camera", camera], ["sunDir", sky.sunDir], ["sunColor", sky.sun], ["skyColor", sky.up], ["groundColor", sky.down], ["lampColor", sky.lamp || sky.sun], ["daylight", sky.day || [0, 0, 0]]]) g.uniform3fv(u[n], v);
    for (const [n, v] of [["floorY", sky.floor ?? -75], ["soft", sky.soft ?? 0.05], ["through", sky.through ?? 0], ["expose", expose], ["emit", emit]]) g.uniform1f(u[n], v); g.uniform4fv(u.pane, sky.pane || [-20, 140, 24, 205]);
    g.activeTexture(g.TEXTURE1); g.bindTexture(g.TEXTURE_2D, this.shade); g.uniform1i(u.shade, 1); g.activeTexture(g.TEXTURE3); g.bindTexture(g.TEXTURE_2D, this.shade); g.bindSampler(3, this.plain); g.uniform1i(u.deep, 3); g.uniform1i(u.image, 0); g.activeTexture(g.TEXTURE0);
    g.activeTexture(g.TEXTURE2); g.bindTexture(g.TEXTURE_2D, this.looks);
    if (this.grown) { this.grown = false; g.texImage2D(g.TEXTURE_2D, 0, g.RGBA32F, 1024, this.rows * 2, 0, g.RGBA, g.FLOAT, this.data); for (const k of [g.TEXTURE_MIN_FILTER, g.TEXTURE_MAG_FILTER]) g.texParameteri(g.TEXTURE_2D, k, g.NEAREST); } else g.texSubImage2D(g.TEXTURE_2D, 0, 0, 0, 1024, this.rows * 2, g.RGBA, g.FLOAT, this.data);
    g.uniform1i(u.looks, 2); g.activeTexture(g.TEXTURE0);
    const L = this.lights.slice(0, 24); g.uniform1i(u.count, L.length); if (L.length) { g.uniform3fv(u.at, L.flatMap(l => l.at)); g.uniform3fv(u.light, L.flatMap(l => l.color.map(v => v * emit))); g.uniform4fv(u.aim, L.flatMap(l => l.aim || [0, 0, 0, 0])); }
    this.each((t, model) => { g.uniformMatrix4fv(u.model, false, model); if (t.alone) g.vertexAttrib1f(3, t.slot);
      g.uniform1i(u.picture, t.picture ? t.cloth ? 3 : t.cut ? 2 : 1 : 0); g[t.picture && t.cut ? "enable" : "disable"](g.SAMPLE_ALPHA_TO_COVERAGE); if (t.picture) g.bindTexture(g.TEXTURE_2D, t.picture); g.bindVertexArray(t.mesh.v); g.drawElements(g.TRIANGLES, t.mesh.count, g.UNSIGNED_INT, 0); });
    g.disable(g.SAMPLE_ALPHA_TO_COVERAGE); g.bindFramebuffer(g.READ_FRAMEBUFFER, this.big); g.bindFramebuffer(g.DRAW_FRAMEBUFFER, this.one.f); g.blitFramebuffer(0, 0, w, h, 0, 0, w, h, g.COLOR_BUFFER_BIT, g.NEAREST); g.bindFramebuffer(g.DRAW_FRAMEBUFFER, this.deepFrame); g.blitFramebuffer(0, 0, w, h, 0, 0, w, h, g.DEPTH_BUFFER_BIT, g.NEAREST);
    g.bindSampler(3, null); g.disable(g.DEPTH_TEST); g.bindVertexArray(this.empty); g.useProgram(this.crease.p); g.bindFramebuffer(g.FRAMEBUFFER, this.half.f); g.viewport(0, 0, this.half.w, this.half.h); g.bindTexture(g.TEXTURE_2D, this.deep); g.uniform1i(this.crease.u.deep, 0); g.uniformMatrix4fv(this.crease.u.eye, false, eye); g.uniform2f(this.crease.u.zoom, sky.zoom / (w / h) * 0.5, sky.zoom * 0.5); g.drawArrays(g.TRIANGLES, 0, 3);
    g.useProgram(this.blur.p);
    const pass = (from, to, x, y, cut) => { g.bindFramebuffer(g.FRAMEBUFFER, to.f); g.viewport(0, 0, to.w, to.h); g.bindTexture(g.TEXTURE_2D, from.t); g.uniform2f(this.blur.u.way, x / to.w, y / to.h); g.uniform1f(this.blur.u.cut, cut); g.drawArrays(g.TRIANGLES, 0, 3); };
    pass(this.one, this.a, 1, 0, 0.9); pass(this.a, this.b, 0, 1, 0); pass(this.b, this.d, 1, 0, 0); pass(this.d, this.c, 0, 1, 0);
    g.bindFramebuffer(g.FRAMEBUFFER, null); g.viewport(0, 0, w, h); g.useProgram(this.last.p);
    [["image", this.one], ["soft", this.b], ["wide", this.c], ["crease", this.half]].forEach(([n, x], i) => { g.activeTexture(g.TEXTURE0 + i); g.bindTexture(g.TEXTURE_2D, x.t); g.uniform1i(this.last.u[n], i); }); g.drawArrays(g.TRIANGLES, 0, 3); g.activeTexture(g.TEXTURE0);
  }
}
