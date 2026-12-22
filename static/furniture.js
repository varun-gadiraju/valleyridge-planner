// Furniture built in code from each piece's exact footprint, facing and material. No downloaded models: every piece is
// drawn to the size stored in the plan (or the size read from a product link), so the 3D always matches the plan.
// Local frame: inches, width along x, depth along y, the back (or headboard) toward +y, floor at z = 0.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const S = 0.0254;
const mats = {};
function fabric(color) { const k = 'f' + color; return mats[k] || (mats[k] = new THREE.MeshPhysicalMaterial({ color, roughness: 0.92, sheen: 0.6, sheenRoughness: 0.8, sheenColor: new THREE.Color(color).offsetHSL(0, 0, 0.15) })); }
function wood(color) { const k = 'w' + color; return mats[k] || (mats[k] = new THREE.MeshStandardMaterial({ color, roughness: 0.5 })); }
function std(color, roughness = 0.6, metalness = 0) { const k = `s${color}${roughness}${metalness}`; return mats[k] || (mats[k] = new THREE.MeshStandardMaterial({ color, roughness, metalness })); }
const PORCELAIN = () => std('#f7f7f5', 0.12), BLACK_METAL = () => std('#2b2b2b', 0.4, 0.6), STEEL = () => std('#c9cbcd', 0.3, 0.8);

function box(g, w, d, h, x, y, z, mat, r = 0) { // z = bottom
  const geo = r > 0 ? new RoundedBoxGeometry(w, d, h, 3, Math.min(r, w / 2, d / 2, h / 2)) : new THREE.BoxGeometry(w, d, h);
  const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z + h / 2); g.add(m); return m;
}
function cyl(g, r, h, x, y, z, mat, r2 = r, seg = 32) { const m = new THREE.Mesh(new THREE.CylinderGeometry(r2, r, h, seg), mat); m.rotation.x = Math.PI / 2; m.position.set(x, y, z + h / 2); g.add(m); return m; }
function legs(g, w, d, h, inset, size, mat, round = false) {
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) { const x = sx * (w / 2 - inset), y = sy * (d / 2 - inset); round ? cyl(g, size / 2, h, x, y, 0, mat, size / 2 * 0.7, 12) : box(g, size, size, h, x, y, 0, mat); }
}

// ---------- pieces ----------
function sofa(g, w, d, c, opts = {}) {
  const F = fabric(c), arm = opts.arms === false ? 0 : Math.min(7, w * 0.12), backD = Math.min(9, d * 0.28);
  legs(g, w, d, 4, 3, 2, wood('#3b2a1e'), true);
  box(g, w, d, 10, 0, 0, 4, F, 1.5);                                      // frame
  box(g, w, backD, 20, 0, d / 2 - backD / 2, 13, F, 2.5);                  // back
  if (arm) for (const s of [-1, 1]) box(g, arm, d, 13, s * (w / 2 - arm / 2), 0, 13, F, 2.5); // arms
  const n = Math.max(1, Math.round((w - 2 * arm) / 30)), cw = (w - 2 * arm) / n;
  for (let i = 0; i < n; i++) {
    const x = -w / 2 + arm + cw * (i + 0.5);
    box(g, cw - 0.8, d - backD - 1, 6, x, -backD / 2, 14, F, 2.8);         // seat cushion
    box(g, cw - 1.2, 7, 16, x, d / 2 - backD - 3, 19, F, 3.2).rotation.x = -0.12; // back cushion
  }
}
function armchair(g, w, d, c) { sofa(g, w, d, c); }
function bed(g, w, d, c) {
  const frame = fabric('#cbbfae'), linen = fabric(c || '#f4f1ec');
  box(g, w, d - 3, 12, 0, -1.5, 2, frame, 1.5);                           // upholstered base
  box(g, w - 2, d - 6, 9, 0, -2, 14, fabric('#fbfaf7'), 3);               // mattress
  box(g, w + 0.6, (d - 6) * 0.72, 2.5, 0, -2 - (d - 6) * 0.14, 21.5, linen, 1.2); // duvet
  box(g, w + 1, 4, (d - 6) * 0.02 + 1, 0, -2 - (d - 6) / 2 + 1, 4, linen, 0.5); // duvet drape at the foot
  const pw = Math.min(26, (w - 6) / 2);
  for (const s of [-1, 1]) box(g, pw, 15, 6, s * (pw / 2 + 1), d / 2 - 14, 22.5, fabric('#ffffff'), 3).rotation.x = 0.25; // pillows
  box(g, w + 4, 4, 50, 0, d / 2 - 1.5, 0, frame, 1.5);                    // headboard
}
function nightstand(g, w, d, c) {
  const W = wood(c); legs(g, w, d, 6, 1.5, 1.4, W); box(g, w, d, 18, 0, 0, 6, W, 0.6);
  box(g, w - 3, 0.4, 6, 0, -d / 2 - 0.1, 15, std('#2d2218', 0.6));       // drawer front line
  cyl(g, 2.5, 1, 0, 1, 24, std('#c8b79a', 0.5)); cyl(g, 0.5, 11, 0, 1, 25, std('#b49a6a', 0.3, 0.6));
  const shade = cyl(g, 5.5, 8, 0, 1, 34, new THREE.MeshStandardMaterial({ color: '#f3ede2', roughness: 0.9, emissive: '#f6e6c8', emissiveIntensity: 0.25 }), 4);
}
function table(g, w, d, c, seats) {
  const W = wood(c); box(g, w, d, 1.6, 0, 0, 28.4, W, 0.4); legs(g, w, d, 28.4, 3, 2.6, W);
  const chair = (x, y, rot) => { const ch = new THREE.Group(); chairAt(ch, 18, 18, '#d9c9ae'); ch.position.set(x, y, 0); ch.rotation.z = rot; g.add(ch); };
  // same seat layout as the Presentation drawing: pairs along the long sides, one at each end
  const per = Math.floor(((seats || 6) - 2) / 2);
  for (let i = 0; i < per; i++) { const y = -d / 2 + d * (i + 0.5) / per; chair(-w / 2 - 9, y, Math.PI / 2); chair(w / 2 + 9, y, -Math.PI / 2); }
  chair(0, -d / 2 - 9, Math.PI); chair(0, d / 2 + 9, 0);
}
function chairAt(g, w, d, c) { // back toward +y
  const F = fabric(c), L = wood('#4a3626'); legs(g, w, d, 17, 1.5, 1.4, L, true);
  box(g, w, d, 3, 0, 0, 17, F, 1.2); box(g, w, 2, 17, 0, d / 2 - 1, 20, F, 1).rotation.x = -0.1;
}
function roundTable(g, r, c) {
  const W = wood(c), low = r > 14, h = low ? 17 : 29;
  cyl(g, r, 1.6, 0, 0, h - 1.6, W, r, 48); cyl(g, low ? r * 0.55 : 2, h - 1.6, 0, 0, 0, W, low ? r * 0.6 : 2, 32);
  if (!low) cyl(g, 9, 1, 0, 0, 0, W);
}
function stool(g, r, c) { const W = wood(c || '#7a5a3a'); cyl(g, r, 2, 0, 0, 28, W, r, 32); for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + Math.PI / 4; const l = cyl(g, 0.6, 28, Math.cos(a) * r * 0.7, Math.sin(a) * r * 0.7, 0, BLACK_METAL(), 0.6, 8); } cyl(g, r * 0.75, 0.5, 0, 0, 10, BLACK_METAL(), r * 0.75, 24); }
function officeChair(g, r, c) { const F = fabric(c || '#3b3b3b'); cyl(g, 1, 16, 0, 0, 2, BLACK_METAL()); for (let i = 0; i < 5; i++) { const a = i * 2 * Math.PI / 5; box(g, 1.2, r, 1.2, Math.cos(a) * r / 2, Math.sin(a) * r / 2, 1, BLACK_METAL()).rotation.z = a + Math.PI / 2; }
  cyl(g, r * 0.85, 3, 0, 0, 18, F, r * 0.85); box(g, r * 1.5, 2.5, 16, 0, r * 0.75, 22, F, 1.2); }
function desk(g, w, d, c) { const W = wood(c); box(g, w, d, 1.4, 0, 0, 28.6, W, 0.3); for (const s of [-1, 1]) box(g, 1.4, d - 2, 28.6, s * (w / 2 - 1.5), 0, 0, W); box(g, w - 3, 1, 10, 0, d / 2 - 2, 18, W); }
// pedestal desk, e.g. Arhaus Polanco: oyster-cut wood top with a raised ledge, a center drawer, and two
// weathered-steel pedestals with push-to-open doors. Built from the stored style, at the product's exact size.
function pedestalDesk(g, w, d, it, color) {
  const top = it.top === 'oyster_burl' ? new THREE.MeshStandardMaterial({ map: oysterTexture(it.id, w, d), roughness: 0.45 }) : wood(color);
  const steel = it.base === 'weathered_steel' ? new THREE.MeshStandardMaterial({ map: steelTexture(), roughness: 0.75, metalness: 0.45 }) : wood(color);
  const seam = std('#1f1c19', 0.8), H = it.height_in || 30, T = 1.75, pw = Math.min(20, w * 0.27), ph = H - T;
  box(g, w, d, T, 0, 0, H - T, top, 0.3);                                          // top
  for (const [x, y, ww, dd] of [[0, d / 2 - 0.4, w, 0.8], [0, -d / 2 + 0.4, w, 0.8], [w / 2 - 0.4, 0, 0.8, d], [-w / 2 + 0.4, 0, 0.8, d]]) box(g, ww, dd, 0.6, x, y, H, top); // ledge
  for (const s of [-1, 1]) { const x = s * (w / 2 - pw / 2 - 1);
    box(g, pw, d - 3, ph, x, 0, 0, steel, 0.2);                                     // pedestal
    box(g, pw - 1.5, 0.3, ph - 3, x, -d / 2 + 1.35, 1.5, seam);                     // door seam (push-to-open, no knob)
    box(g, pw - 2.2, 0.4, ph - 3.8, x, -d / 2 + 1.25, 1.9, steel); }
  const cw = w - 2 * pw - 2.5; box(g, cw, d - 4, 3, 0, 0, ph - 3, steel);           // center drawer box
  box(g, cw - 1, 0.3, 2.4, 0, -d / 2 + 1.85, ph - 2.7, seam);
}
function oysterTexture(seedStr, w, d) { // oyster-cut rounds: overlapping end-grain discs with growth rings, plus burl
  const N = 1024, c = document.createElement('canvas'); c.width = N; c.height = Math.round(N * d / w); const g = c.getContext('2d');
  let seed = [...seedStr].reduce((a, ch) => a * 37 + ch.charCodeAt(0), 5) >>> 0; const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
  g.fillStyle = '#6e5238'; g.fillRect(0, 0, c.width, c.height);
  const tones = ['#9b7350', '#8a6442', '#a8805a', '#7a5638', '#b48a60', '#6d4b30', '#c09870'];
  for (let i = 0; i < 620; i++) {
    const x = rnd() * c.width, y = rnd() * c.height, r = 10 + rnd() * 26, rot = rnd() * Math.PI, ex = 0.65 + rnd() * 0.35;
    g.save(); g.translate(x, y); g.rotate(rot); g.scale(1, ex);
    g.fillStyle = tones[Math.floor(rnd() * tones.length)]; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill();
    g.strokeStyle = 'rgba(60,38,20,0.22)'; for (let k = r; k > 3; k -= 2.5 + rnd() * 2.5) { g.lineWidth = 0.6 + rnd(); g.beginPath(); g.arc(0, 0, k, 0, 7); g.stroke(); }
    g.strokeStyle = 'rgba(35,22,10,0.75)'; g.lineWidth = 1.6; g.beginPath(); g.arc(0, 0, r, 0, 7); g.stroke();
    g.restore();
  }
  for (let i = 0; i < 2500; i++) { g.fillStyle = `rgba(45,28,14,${0.15 + rnd() * 0.3})`; g.fillRect(rnd() * c.width, rnd() * c.height, 1 + rnd() * 2.5, 1 + rnd() * 2.5); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
let _steel = null;
function steelTexture() { // steel left out to weather: dark iron with rust-brown blooms and speckles
  if (_steel) return _steel; const N = 512, c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d');
  g.fillStyle = '#4a4440'; g.fillRect(0, 0, N, N);
  for (let i = 0; i < 160; i++) { const x = Math.random() * N, y = Math.random() * N, r = 4 + Math.random() * 16, gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, `rgba(${100 + Math.random() * 30},${68 + Math.random() * 15},${48},0.22)`); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
  for (let i = 0; i < 6000; i++) { g.fillStyle = Math.random() < 0.5 ? 'rgba(25,22,20,0.5)' : 'rgba(150,120,95,0.35)'; g.fillRect(Math.random() * N, Math.random() * N, 1.2, 1.2); }
  _steel = new THREE.CanvasTexture(c); _steel.colorSpace = THREE.SRGBColorSpace; _steel.wrapS = _steel.wrapT = THREE.RepeatWrapping; return _steel;
}
function tv(g, w, d) { box(g, w, 1.6, w * 0.57, 0, 0, 38, std('#111214', 0.18, 0.4), 0.3); }
function plant(g, w, d) {
  const r = Math.min(w, d) / 2; cyl(g, r * 0.62, 14, 0, 0, 0, std('#e9e4da', 0.7), r * 0.75, 24);
  const leaf = std('#4f6b3d', 0.8), leaf2 = std('#5f7d48', 0.8);
  for (let i = 0; i < 9; i++) { const a = i * 2.4, rr = r * (0.2 + 0.5 * (i % 3) / 2), m = new THREE.Mesh(new THREE.IcosahedronGeometry(r * (0.55 - i * 0.02), 1), i % 2 ? leaf : leaf2); m.position.set(Math.cos(a) * rr, Math.sin(a) * rr, 22 + i * 3.2); m.scale.z = 1.3; g.add(m); }
}
function rug(g, w, d, c) { box(g, w, d, 0.5, 0, 0, 0, fabric(c), 0.2); }
function poolTable(g, w, d) {
  const W = wood('#5a3b28'), felt = new THREE.MeshPhysicalMaterial({ color: '#2f5d4a', roughness: 1, sheen: 1, sheenColor: new THREE.Color('#4f8a6f') });
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) cyl(g, 3.2, 22, sx * (w / 2 - 9), sy * (d / 2 - 8), 0, W, 2.4, 16);
  box(g, w - 6, d - 6, 8, 0, 0, 21, W, 1); box(g, w - 12, d - 12, 1, 0, 0, 29.5, felt);
  for (const [x, y, ww, dd] of [[0, d / 2 - 3, w, 6], [0, -d / 2 + 3, w, 6], [w / 2 - 3, 0, 6, d - 12], [-w / 2 + 3, 0, 6, d - 12]]) box(g, ww, dd, 3, x, y, 29, W, 0.8);
  for (const [x, y] of [[-1, -1], [1, -1], [-1, 1], [1, 1], [0, -1], [0, 1]]) cyl(g, 2, 0.4, x * (w / 2 - 6), y * (d / 2 - 6), 30.6, std('#111', 0.9));
}
function car(g, w, d, c) { // long axis along y
  const paint = std(c, 0.25, 0.5), glass = std('#1d2a33', 0.1, 0.3);
  box(g, w, d, 22, 0, 0, 10, paint, 6); box(g, w * 0.86, d * 0.5, 16, 0, -d * 0.03, 30, glass, 5);
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) { const t = new THREE.Mesh(new THREE.CylinderGeometry(13, 13, 8, 24), std('#1b1b1b', 0.8)); t.rotation.z = Math.PI / 2; t.position.set(sx * (w / 2 - 4), sy * d * 0.32, 13); g.add(t); }
}
function toilet(g, w, d) { const P = PORCELAIN(); box(g, w * 0.9, 7, 15, 0, d / 2 - 4, 15, P, 2); const b = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), P); b.scale.set(w * 0.42, d * 0.36, 8); b.position.set(0, -d * 0.12, 9); g.add(b); cyl(g, w * 0.3, 9, 0, -d * 0.05, 0, P, w * 0.25); cyl(g, w * 0.4, 1, 0, -d * 0.12, 16, std('#fbfbfa', 0.2), w * 0.42); }
function tub(g, w, d) { const P = PORCELAIN(); box(g, w, d, 21, 0, 0, 0, P, Math.min(w, d) * 0.25); box(g, w - 5, d - 5, 0.4, 0, 0, 21.05, std('#e9eef0', 0.05), Math.min(w, d) * 0.22); }
function sink(g, w, d) { box(g, w, d, 1, 0, 0, 35.5, PORCELAIN(), 1.5); box(g, w - 3, d - 3, 0.3, 0, 0, 36.55, std('#e4e7e8', 0.08), 1.2); cyl(g, 0.6, 8, 0, d / 2 - 1.5, 36, STEEL()); }
function washer(g, w, d) { box(g, w, d, 38, 0, 0, 0, std('#f2f2f0', 0.35), 1.5); cyl(g, w * 0.3, 0.8, 0, -d / 2, 14, std('#9aa3a8', 0.1, 0.4)).rotation.x = 0; }
function fridge(g, w, d) { box(g, w, d, 84, 0, 0, 0, STEEL(), 0.8); box(g, 0.8, 1.5, 40, w * 0.1, -d / 2 - 0.5, 36, std('#9a9da0', 0.3, 0.8)); }
function range(g, w, d) { box(g, w, d, 35, 0, 0, 0, STEEL(), 0.5); box(g, w, d, 1, 0, 0, 35, std('#101010', 0.2, 0.2), 0.3); }

// Built-in wall of shelving like the owner's reference photo: open bookcases at both ends, painted base cabinets
// across the whole wall, a vertical-groove panel with a brass picture light in the middle, a crown cap at the top.
// Shelf styling (books, vases, a plant, framed art) is placed the same way every time from the piece's id.
function bookcaseWall(g, w, d, it, color) {
  const P = std(color, 0.55), dark = std(new THREE.Color(color).offsetHSL(0, 0, -0.06).getStyle(), 0.6), brass = std('#c9a35b', 0.3, 0.9);
  const H = it.height_in || 108, T = it.tower_in || 36, B = it.base_in || 34, sd = it.shelf_depth_in || 14, back = d / 2;
  let seed = [...it.id].reduce((a, ch) => a * 31 + ch.charCodeAt(0), 7) >>> 0; const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
  // base cabinets with toe kick, door panels, pulls, painted top
  box(g, w, d - 3, 4, 0, 1.5, 0, std('#1d2229', 0.8));
  box(g, w, d, B - 5.25, 0, 0, 4, P, 0.3);
  const sections = [[-w / 2, -w / 2 + T], [-w / 2 + T, w / 2 - T], [w / 2 - T, w / 2]];
  for (const [a, b] of sections) {
    const middle = a > -w / 2 + 1 && b < w / 2 - 1;
    const n = middle && it.center_doors ? it.center_doors : Math.max(1, Math.round((b - a) / 20)), dw = (b - a) / n;
    for (let i = 0; i < n; i++) { const x = a + dw * (i + 0.5);
      box(g, dw - 0.6, 0.6, B - 7, x, -d / 2 - 0.2, 5, P, 0.2);                     // door
      box(g, dw - 5, 0.3, B - 12, x, -d / 2 - 0.45, 7.5, dark);                    // recessed center panel
      // round knob on the recessed panel, never on the stile (the house's slim-shaker hardware rule)
      const kx = x + (i % 2 ? -1 : 1) * (dw / 2 - 5); const kn = new THREE.Mesh(new THREE.SphereGeometry(0.75, 16, 12), brass); kn.position.set(kx, -d / 2 - 1.1, B - 10); g.add(kn); }
    if (b - a > 8) box(g, 0.4, 0.4, B - 5, b, -d / 2 - 0.3, 4, dark);              // section seam
  }
  box(g, w + 0.5, d + 0.5, 1.25, 0, 0, B - 1.25, P, 0.2);                           // top
  // end bookcases
  for (const [a, b] of [sections[0], sections[2]]) {
    const cx = (a + b) / 2, y = back - sd / 2, h = H - B - 4;
    box(g, b - a, 0.75, h, cx, back - 0.4, B, dark);                                // back panel
    for (const x of [a + 0.5, b - 0.5]) box(g, 1, sd, h, x, y, B, P);               // sides
    const n = Math.round(h / 15);
    for (let k = 1; k < n; k++) {
      const z = B + (h / n) * k; box(g, b - a - 1, sd, 1, cx, y, z, P);             // shelf
      // styling: a run of books, a vase or a small plant on each shelf
      const kind = rnd();
      if (kind < 0.5) { let x = a + 3 + rnd() * 6; const nb = 4 + Math.floor(rnd() * 6);
        for (let j = 0; j < nb && x < b - 4; j++) { const bw = 1 + rnd() * 1.2, bh = 8 + rnd() * 3.5;
          box(g, bw, 8, bh, x + bw / 2, y + 1, z + 1, std(['#e6dfd2', '#b9a88f', '#6f6a63', '#cfc4b0', '#8a7b66'][Math.floor(rnd() * 5)], 0.85)); x += bw + 0.1; }
        if (rnd() < 0.6) cyl(g, 2.2, 6 + rnd() * 4, b - 7, y, z + 1, std('#f1eee8', 0.3), 1.6, 20); }
      else if (kind < 0.8) { cyl(g, 3, 7 + rnd() * 5, cx - 4, y, z + 1, std('#f1eee8', 0.3), 2.2, 24); for (let j = 0; j < 3; j++) box(g, 7, 6, 1.2, cx + 6, y, z + 1 + j * 1.3, std(['#e6dfd2', '#cfc4b0', '#a89880'][j], 0.8)); }
      else { cyl(g, 3, 5, cx, y, z + 1, std('#e9e4da', 0.6), 3.5, 20); const m = new THREE.Mesh(new THREE.IcosahedronGeometry(4.5, 1), std('#5d7a46', 0.8)); m.position.set(cx, y, z + 10); m.scale.z = 0.9; g.add(m); }
    }
  }
  // center panel with vertical grooves, picture light and framed art
  const cw = w - 2 * T, ch = H - B - 4;
  box(g, cw, 0.75, ch, 0, back - 0.4, B, P);
  for (let x = -cw / 2 + 5; x < cw / 2 - 1; x += 5) box(g, 0.3, 0.3, ch, x, back - 0.9, B, dark);
  if (it.art) { // one framed painting sized to the panel, with a picture light just above it
    const A = it.art, z0 = B + (A.bottom ?? 10), fw = A.w, fh = A.h, f = 1.75;
    box(g, fw, 1.2, fh, 0, back - 1.5, z0, std('#a07c55', 0.45));                                // frame
    const art = new THREE.Mesh(new THREE.PlaneGeometry(fw - 2 * f, fh - 2 * f), new THREE.MeshStandardMaterial({ map: paintingTexture(it.id), roughness: 0.85 }));
    art.rotation.x = Math.PI / 2; art.position.set(0, back - 2.15, z0 + fh / 2); g.add(art);
    const lw = Math.round(fw * 0.65), lz = z0 + fh + 3;
    box(g, lw, 1.4, 1.4, 0, back - 5, lz, brass); box(g, 1, 4, 1, 0, back - 3, lz + 0.2, brass); box(g, 3, 0.5, 2.5, 0, back - 1, lz - 0.5, brass);
  } else {
  box(g, 16, 1, 1, 0, back - 4, B + ch * 0.62, brass); box(g, 1, 4, 1, 0, back - 2, B + ch * 0.62 + 0.5, brass);
  for (const [z, fw, fh] of [[B + ch * 0.36, 17, 21], [B + 6, 15, 12]]) {
    box(g, fw, 1, fh, 0, back - 1.4, z, std('#a2805a', 0.5)); box(g, fw - 3, 1, fh - 3, 0, back - 1.6, z + 1.5, std('#e9e1cf', 0.8)); box(g, fw - 6, 1, fh - 6, 0, back - 1.8, z + 3, std(['#8b8576', '#9c8a6c'][fw > 16 ? 0 : 1], 0.8)); }
  }
  box(g, w, sd + 1, 4, 0, back - (sd + 1) / 2, H - 4, P, 0.3);                         // crown cap
}

// a quiet landscape painting (sky, distant hills, a field), drawn in code; the same piece every time
function paintingTexture(seedStr) {
  const W = 320, H = 400, c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
  let seed = [...seedStr].reduce((a, ch) => a * 33 + ch.charCodeAt(0), 11) >>> 0; const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
  const sky = g.createLinearGradient(0, 0, 0, H * 0.6); sky.addColorStop(0, '#c9c3b2'); sky.addColorStop(1, '#e4dccb'); g.fillStyle = sky; g.fillRect(0, 0, W, H);
  const ridge = (y0, amp, col) => { g.fillStyle = col; g.beginPath(); g.moveTo(0, H); for (let x = 0; x <= W; x += 8) g.lineTo(x, y0 + Math.sin(x * 0.018 + rnd() * 0.3) * amp + Math.sin(x * 0.05) * amp * 0.3); g.lineTo(W, H); g.fill(); };
  ridge(H * 0.52, 10, '#a3a08c'); ridge(H * 0.6, 8, '#7f7d66'); ridge(H * 0.7, 6, '#8e7f5c');
  for (let i = 0; i < 1800; i++) { g.fillStyle = `rgba(${rnd() < 0.5 ? '70,60,40' : '235,225,200'},${0.05 + rnd() * 0.06})`; g.fillRect(rnd() * W, H * 0.62 + rnd() * H * 0.38, 2 + rnd() * 6, 1 + rnd() * 2); }
  for (let i = 0; i < 3; i++) { const x = 40 + rnd() * (W - 80), y = H * 0.6 + rnd() * 20; g.fillStyle = '#4f4b3a'; g.beginPath(); g.ellipse(x, y - 18, 10 + rnd() * 8, 20, 0, 0, 7); g.fill(); g.fillRect(x - 1.5, y, 3, 10); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

// facing: which side the back is on -> rotation of the local +y axis
const ROT = { n: 0, w: Math.PI / 2, s: Math.PI, e: -Math.PI / 2 };

export function buildFurniture(it, color, M) {
  const k = it.kind;
  let cx, cy, W, D, back = it.back || it.head;
  if (it.center) { cx = it.center[0]; cy = it.center[1]; W = D = it.r * 2; }
  else { const xs = it.poly.map((p) => p[0]), ys = it.poly.map((p) => p[1]); cx = (Math.min(...xs) + Math.max(...xs)) / 2; cy = (Math.min(...ys) + Math.max(...ys)) / 2; W = Math.max(...xs) - Math.min(...xs); D = Math.max(...ys) - Math.min(...ys); }
  if (!back) back = k === 'car' || k === 'tv' ? (W > D ? (k === 'car' ? 'e' : 'n') : (k === 'car' ? 'n' : 'e')) : 'n';
  const rot = ROT[back] ?? 0, swap = back === 'e' || back === 'w';
  const w = swap ? D : W, d = swap ? W : D, g = new THREE.Group();
  switch (k) {
    case 'sofa': sofa(g, w, d, color, { arms: it.arms }); break;
    case 'armchair': armchair(g, w, d, color); break;
    case 'bed': bed(g, w, d, color); break;
    case 'nightstand': nightstand(g, w, d, color); break;
    case 'table': table(g, W, D, color, it.seats); g.rotation.z = 0; break;
    case 'round_table': roundTable(g, it.r, color); break;
    case 'stool': stool(g, it.r || Math.min(w, d) / 2, color); break;
    case 'round_chair': officeChair(g, it.r || Math.min(w, d) / 2, color); break;
    case 'desk': it.style === 'pedestal' ? pedestalDesk(g, w, d, it, color) : desk(g, w, d, color); break;
    case 'tv': tv(g, Math.max(w, d), Math.min(w, d)); break;
    case 'plant': plant(g, w, d); break;
    case 'rug': rug(g, w, d, color); break;
    case 'pool_table': poolTable(g, W >= D ? W : D, W >= D ? D : W); if (D > W) g.rotation.z = Math.PI / 2; break;
    case 'car': car(g, Math.min(w, d), Math.max(w, d), color); break;
    case 'toilet': toilet(g, w, d); break;
    case 'tub': tub(g, w, d); break;
    case 'sink': sink(g, w, d); break;
    case 'washer': washer(g, w, d); break;
    case 'fridge': fridge(g, w, d); break;
    case 'range': range(g, w, d); break;
    case 'bookcase_wall': bookcaseWall(g, w, d, it, color); break;
    default: return null;
  }
  // a product link's height stretches the piece to the real height (footprint already comes from the plan)
  const NOMINAL = { sofa: 34, armchair: 34, bed: 50, nightstand: 24, table: 30, desk: 30, stool: 30, pool_table: 32, round_table: it.r > 14 ? 18 : 30 };
  if (it.height_in && NOMINAL[k]) g.scale.z = it.height_in / NOMINAL[k];
  const outer = new THREE.Group(); outer.add(g);
  if (k !== 'table' && k !== 'pool_table' && k !== 'round_table' && k !== 'tv' && k !== 'car') g.rotation.z = rot;
  if (k === 'tv' && W < D) g.rotation.z = Math.PI / 2;
  if (k === 'car' && D < W) g.rotation.z = Math.PI / 2;
  outer.position.set(cx * S, cy * S, 0); outer.scale.setScalar(S);
  outer.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.userData.furniture = true; } });
  return outer;
}
