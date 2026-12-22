// Simple 3D massing of the current model: walls extruded to the ceiling, window bands as glass, neutral materials.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { buildFurniture } from './furniture.js';

let renderer, scene, camera, controls, group, host, walkLight, headLamp, sun, ground, composer, ao;
const S = 0.0254; // inches -> meters

function shape(ring, holes = []) {
  const s = new THREE.Shape(ring.map(([x, y]) => new THREE.Vector2(x * S, y * S)));
  for (const h of holes) s.holes.push(new THREE.Path(h.map(([x, y]) => new THREE.Vector2(x * S, y * S))));
  return s;
}
function extrude(ring, holes, z0, z1, mat) {
  const g = new THREE.ExtrudeGeometry(shape(ring, holes), { depth: (z1 - z0) * S, bevelEnabled: false });
  const m = new THREE.Mesh(g, mat); m.position.z = z0 * S; return m;
}

export function show(el, plans, opts = {}) {
  if (!Array.isArray(plans)) plans = [{ plan: plans, z: 0 }];
  const plan = plans[0].plan;
  host = el;
  if (!renderer) {
    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio, matchMedia('(pointer: coarse)').matches ? 1.5 : 2));
    // camera-like color response and soft shadows
    renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.82; renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    el.appendChild(renderer.domElement);
    scene = new THREE.Scene(); scene.background = new THREE.Color(0xf4f3f0);
    camera = new THREE.PerspectiveCamera(45, 1, 0.1, 500); camera.up.set(0, 0, 1);
    controls = new OrbitControls(camera, renderer.domElement); controls.enableDamping = true;
    // soft light from every direction (an interior environment map) gives the gentle shading and faint reflections of a real room
    const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(renderer), 0.04).texture; scene.environmentIntensity = 0.32;
    scene.add(new THREE.HemisphereLight(0xf3f6ff, 0x9c907c, 0.2));
    sun = new THREE.DirectionalLight(0xfff1dc, 1.9); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02; sun.shadow.radius = 3;
    scene.add(sun); scene.add(sun.target);
    ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ color: 0xcfcab9, roughness: 1 })); ground.position.z = -8 * S; ground.receiveShadow = true; scene.add(ground);
    // indoors the sun can't reach under the ceilings: a soft light that travels with the viewer keeps rooms bright
    walkLight = new THREE.AmbientLight(0xffffff, 0); scene.add(walkLight);
    headLamp = new THREE.PointLight(0xfff6ea, 0, 0, 0); camera.add(headLamp); scene.add(camera);
    // ambient occlusion: the soft darkening where walls meet floors and furniture meets the ground
    composer = new EffectComposer(renderer); composer.addPass(new RenderPass(scene, camera));
    ao = new GTAOPass(scene, camera, 1, 1); ao.updateGtaoMaterial({ radius: 0.35, distanceExponent: 1.6, thickness: 1, scale: 1.1, samples: 16 }); ao.blendIntensity = 0.9; composer.addPass(ao);
    composer.addPass(new OutputPass());
    addEventListener('resize', resize);
    (function loop(t) { requestAnimationFrame(loop); if (photo.pt) { photoStep(); return; } if (walk.on) stepWalk(t); else controls.update(); if (composer) composer.render(); else renderer.render(scene, camera); })();
    wireWalk(renderer.domElement);
  }
  last = { el, plans, opts };
  if (root) scene.remove(root);
  root = new THREE.Group(); scene.add(root);
  for (const { plan: pl, z } of plans) {
    group = new THREE.Group(); group.position.z = z * S; root.add(group);
    buildFloor(pl, opts, z > 0);
  }
  const all = plans.map((p) => p.plan.bounds);
  const bx = [Math.min(...all.map((b) => b[0])), Math.min(...all.map((b) => b[1])), Math.max(...all.map((b) => b[2])), Math.max(...all.map((b) => b[3]))];
  if (!opts.walk) frame(bx, Math.max(...plans.map((p) => p.z))); else aimSun(bx);
  scene.background = new THREE.Color(opts.walk ? 0xdfe9f1 : 0xf4f3f0);
  root.traverse((o) => { if (o.isMesh) { const glass = o.material?.transparent; o.castShadow = !glass && !o.userData.flat; o.receiveShadow = true; } });
  resize();
}
let root = null, last = null;
function aimSun(b) { // afternoon sun from the south-west, its shadow box sized to the house
  const [x0, y0, x1, y1] = b; const cx = (x0 + x1) / 2 * S, cy = (y0 + y1) / 2 * S, span = Math.max(x1 - x0, y1 - y0) * S;
  sun.target.position.set(cx, cy, 0); sun.position.set(cx - span * 0.6, cy - span * 0.8, span * 0.9);
  const c = sun.shadow.camera; c.left = c.bottom = -span * 0.85; c.right = c.top = span * 0.85; c.near = 0.5; c.far = span * 3; c.updateProjectionMatrix();
}

// ---------- walkthrough: click a spot on the floor, stand there at eye level, drag to look around ----------
// No free walking: click another spot on the floor to glide there (like a house tour). Exit returns to the orbit view.
const EYE = 64; // inches
const walk = { on: false, picking: false, yaw: 0, pitch: 0, pos: null, from: null, to: null, t0: 0, saved: null, onState: () => {} };
const ray = new THREE.Raycaster();
function floorPointAt(cx, cy) {
  const r = renderer.domElement.getBoundingClientRect();
  ray.setFromCamera(new THREE.Vector2(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1), camera);
  for (const h of ray.intersectObjects(root.children, true)) {
    if (h.object.userData.wall || !h.face || h.object.type === 'LineSegments') { if (h.object.userData.wall) return null; continue; }
    const n = h.face.normal.clone().transformDirection(h.object.matrixWorld);
    if (n.z < 0.7 && !h.object.userData.furniture) return null; // clicking a piece of furniture stands you on the floor beside it
    // stand on the floor this surface belongs to (a hit on a bed or table top drops to the floor under it)
    const zIn = h.point.z / S, floors = last.plans.map((p) => p.z).filter((z) => z <= zIn + 1);
    if (!floors.length) return null;
    return { x: h.point.x / S, y: h.point.y / S, z: Math.max(...floors) };
  }
  return null;
}
function setLook() {
  const p = walk.pos, cp = Math.cos(walk.pitch);
  camera.position.set(p.x * S, p.y * S, (p.z + EYE) * S);
  camera.lookAt(camera.position.x + Math.cos(walk.yaw) * cp, camera.position.y + Math.sin(walk.yaw) * cp, camera.position.z + Math.sin(walk.pitch));
}
function stepWalk(t) {
  if (walk.to) { const k = Math.min(1, (t - walk.t0) / 550), e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
    walk.pos = { x: walk.from.x + (walk.to.x - walk.from.x) * e, y: walk.from.y + (walk.to.y - walk.from.y) * e, z: walk.from.z + (walk.to.z - walk.from.z) * e };
    if (k >= 1) walk.to = null; }
  setLook();
}
function enterAt(pt) {
  walk.saved = { pos: camera.position.clone(), target: controls.target.clone(), fov: camera.fov };
  walk.on = true; walk.picking = false; controls.enabled = false;
  // face into the house: toward the middle of the plan from where you stand
  const b = last.plans[0].plan.bounds, mx = (b[0] + b[2]) / 2, my = (b[1] + b[3]) / 2;
  walk.yaw = Math.hypot(mx - pt.x, my - pt.y) > 24 ? Math.atan2(my - pt.y, mx - pt.x) : Math.PI / 2; walk.pitch = -0.08;
  walk.pos = pt; walk.to = null; camera.fov = 70; camera.updateProjectionMatrix();
  walkLight.intensity = 0.12;
  show(last.el, last.plans, { ...last.opts, walk: true });
  walk.onState('walk');
}
export function startWalk(onState) { walk.onState = onState || (() => {}); walk.picking = true; walk.onState('pick'); }
export function cancelPick() { walk.picking = false; walk.onState('orbit'); }
export function exitWalk() {
  if (!walk.on) { cancelPick(); return; }
  walk.on = false; controls.enabled = true; walkLight.intensity = 0; headLamp.intensity = 0;
  show(last.el, last.plans, { ...last.opts, walk: false });
  if (walk.saved) { camera.position.copy(walk.saved.pos); controls.target.copy(walk.saved.target); camera.fov = walk.saved.fov; camera.updateProjectionMatrix(); }
  walk.onState('orbit');
}
export const walking = () => walk.on;
function wireWalk(dom) {
  let down = null;
  dom.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, yaw: walk.yaw, pitch: walk.pitch, moved: false }; if (walk.on) dom.setPointerCapture(e.pointerId); });
  dom.addEventListener('pointermove', (e) => {
    if (!down) return; const dx = e.clientX - down.x, dy = e.clientY - down.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) down.moved = true;
    if (walk.on && down.moved) { // grab the view and swivel it, like a 360 photo
      const k = (camera.fov * Math.PI / 180) / dom.clientHeight;
      walk.yaw = down.yaw + dx * k; walk.pitch = Math.max(-1.3, Math.min(1.3, down.pitch + dy * k)); }
  });
  dom.addEventListener('pointerup', (e) => {
    const d = down; down = null; if (!d || d.moved) return;
    if (!walk.on && !walk.picking) return;
    const pt = floorPointAt(e.clientX, e.clientY); if (!pt) return;
    if (!walk.on) enterAt(pt);
    else { walk.from = { ...walk.pos }; walk.to = pt; walk.t0 = performance.now(); }
  });
  dom.addEventListener('wheel', (e) => { if (!walk.on) return; e.preventDefault(); camera.fov = Math.max(35, Math.min(90, camera.fov + e.deltaY * 0.03)); camera.updateProjectionMatrix(); }, { passive: false });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && (walk.on || walk.picking)) exitWalk(); });
}
function frame(b, topZ) {
  const [x0, y0, x1, y1] = b; const cx = (x0 + x1) / 2 * S, cy = (y0 + y1) / 2 * S, span = Math.max(x1 - x0, y1 - y0) * S;
  aimSun(b);
  controls.target.set(cx, cy, 1.2 + topZ * S); camera.position.set(cx - span * 0.55, cy - span * 0.9, span * 0.85 + topZ * S);
}
function buildFloor(plan, opts, upper) {
  const wallMat = new THREE.MeshStandardMaterial({ color: 0xf7f5f0, roughness: 0.95 }); // matte white paint
  const floorMat = new THREE.MeshStandardMaterial({ color: 0xe9e6df, roughness: 1 });
  const extMat = new THREE.MeshStandardMaterial({ color: 0xd6d3cb, roughness: 1 });
  const glassMat = new THREE.MeshPhysicalMaterial({ color: 0xd9e6ee, transparent: true, opacity: opts.walk ? 0.14 : 0.3, roughness: 0.04, metalness: 0, envMapIntensity: 2, depthWrite: false });
  const H = opts.cutaway && !opts.walk ? 48 : (plan.ceiling_in || 120);
  const pres = plan.presentation;
  if (pres) addFinishesAndItems(plan, pres); else {
    for (const r of plan.outline) group.add(extrude(r, [], -4, 0, floorMat));
    for (const r of plan.deck || []) group.add(extrude(r, [], -6, -1, extMat));
  }
  for (const w of plan.walls) {
    const m = extrude(w.ring, w.holes, 0, H, wallMat); m.userData.wall = true; group.add(m);
    if (!opts.walk) { const e = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 30), new THREE.LineBasicMaterial({ color: 0xb9b6ad, transparent: true, opacity: 0.6 })); e.position.copy(m.position); group.add(e); }
  }
  for (const w of plan.windows) {
    const [a, b] = [w.a, w.b]; const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, n = [-dy / L * 4, dx / L * 4];
    const ring = [[a[0] + n[0], a[1] + n[1]], [b[0] + n[0], b[1] + n[1]], [b[0] - n[0], b[1] - n[1]], [a[0] - n[0], a[1] - n[1]]];
    if (!opts.cutaway || opts.walk) { const g = extrude(ring, [], 24, 96, glassMat); g.userData.wall = true; group.add(g); }
  }
  if (opts.walk) { const ceil = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, side: THREE.DoubleSide, emissive: 0xf4f1ea, emissiveIntensity: 0.55 }); for (const r of plan.outline) { const c = flat(r, H, ceil); c.userData.wall = true; group.add(c); } }
  if (upper) for (const r of plan.outline) group.add(extrude(r, [], -18, -0.2, new THREE.MeshStandardMaterial({ color: 0xe6e3dc, roughness: 1 })));
}
function resize() { if (!renderer || !host) return; const r = host.getBoundingClientRect(); renderer.setSize(r.width, r.height); if (composer) composer.setSize(r.width, r.height); camera.aspect = r.width / Math.max(r.height, 1); camera.updateProjectionMatrix(); }

// ---------- finishes + furniture (same data as the Presentation view) ----------
const texCache = {};
function plankTexture(color, vertical) {
  const key = color + vertical; if (texCache[key]) return texCache[key];
  // 7.5" wide planks of random lengths with wood grain; one texture tile covers 60" x 240"
  const W = 512, Hh = 2048, c = document.createElement('canvas'); c.width = W; c.height = Hh; const g = c.getContext('2d');
  const base = new THREE.Color(color), cols = 8, pw = W / cols, ppi = Hh / 240;
  for (let i = 0; i < cols; i++) {
    let y = -Math.random() * 60 * ppi;
    while (y < Hh) {
      const L = (36 + Math.random() * 48) * ppi, tone = base.clone().offsetHSL((Math.random() - 0.5) * 0.015, (Math.random() - 0.5) * 0.06, (Math.random() - 0.5) * 0.09);
      g.fillStyle = '#' + tone.getHexString(); g.fillRect(i * pw, y, pw, L);
      for (let k = 0; k < 14; k++) { // grain streaks along the plank
        g.strokeStyle = `rgba(${Math.random() < 0.5 ? '0,0,0' : '255,240,220'},${0.04 + Math.random() * 0.07})`; g.lineWidth = 0.6 + Math.random() * 1.6;
        const x = i * pw + Math.random() * pw; g.beginPath(); g.moveTo(x, y); for (let yy = y; yy < y + L; yy += 30) g.lineTo(x + Math.sin(yy * 0.01 + k) * 2.5, yy); g.stroke(); }
      g.fillStyle = 'rgba(0,0,0,0.28)'; g.fillRect(i * pw, y, pw, 1.5); y += L;
    }
    g.fillStyle = 'rgba(0,0,0,0.22)'; g.fillRect(i * pw, 0, 1.2, Hh);
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  const w = 60 * S, h = 240 * S; t.repeat.set(vertical ? 1 / w : 1 / h, vertical ? 1 / h : 1 / w); if (!vertical) t.rotation = Math.PI / 2;
  return (texCache[key] = t);
}
function finishMaterial(f) {
  if (!f) return new THREE.MeshStandardMaterial({ color: 0xdddddd, roughness: 0.9 });
  const key = JSON.stringify(f); if (matCache[key]) return matCache[key];
  const R = { plank: 0.55, checker: 0.45, bond: 0.6, herringbone: 0.6, mosaic: 0.35, penny: 0.35, concrete: 0.85, epoxy: 0.3, quartzite: 0.25 }[f.pattern] ?? 0.8;
  const map = f.pattern === 'plank' ? plankTexture(f.color, f.direction === 'vertical') : tileTexture(f);
  return (matCache[key] = new THREE.MeshStandardMaterial({ map, color: map ? (f.pattern === 'plank' ? 0xa8a8a8 : 0xf0f0f0) : f.color, roughness: R, envMapIntensity: 0.9 }));
}
const matCache = {};
// Tile and stone textures drawn in code from the spec-sheet colors and layouts. `size` is the inches one texture tile covers.
function tileTexture(f) {
  const N = 512, c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d');
  const base = new THREE.Color(f.color), hex = (col) => '#' + col.getHexString(), vary = (amt) => hex(base.clone().offsetHSL(0, 0, (Math.random() - 0.5) * amt));
  const grout = hex(base.clone().offsetHSL(0, -0.05, -0.12)); let size = 24, rot = 0;
  g.fillStyle = hex(base); g.fillRect(0, 0, N, N);
  const tile = (x, y, w, h, amt = 0.05) => { g.fillStyle = grout; g.fillRect(x, y, w, h); g.fillStyle = vary(amt); g.fillRect(x + 1, y + 1, w - 2, h - 2); };
  if (f.pattern === 'checker') { size = 24; rot = Math.PI / 4; const q = N / 2; tile(0, 0, q, q, 0.03); tile(q, q, q, q, 0.03); g.fillStyle = f.color2 || '#333'; g.fillRect(q + 1, 1, q - 2, q - 2); g.fillRect(1, q + 1, q - 2, q - 2); g.strokeStyle = grout; g.strokeRect(q, 0, q, q); g.strokeRect(0, q, q, q); }
  else if (f.pattern === 'bond') { size = 48; const tw = N / 2, th = N / 4; for (let r = 0; r < 4; r++) for (let k = -1; k < 3; k++) tile(k * tw + (r * tw / 3) % tw, r * th, tw, th, 0.04); }
  else if (f.pattern === 'herringbone') { size = 18; const u = N / 8; g.fillStyle = grout; g.fillRect(0, 0, N, N);
    for (let i = -10; i < 20; i++) for (let j = -10; j < 20; j++) { const x = (i + j) * u, y = (j - i) * u; g.fillStyle = vary(0.08); g.fillRect(x + 1, y + 1, u * 4.5 - 2, u - 2); g.fillStyle = vary(0.08); g.fillRect(x + u * 4.5 - u + 1, y + u + 1, u - 2, u * 4.5 - 2); }
    rot = Math.PI / 4; }
  else if (f.pattern === 'mosaic') { size = 12; const n = 6, u = N / n; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) tile(i * u, j * u, u, u, 0.07); }
  else if (f.pattern === 'penny') { size = 6; const n = 8, u = N / n; g.fillStyle = grout; g.fillRect(0, 0, N, N); for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { g.fillStyle = vary(0.08); g.beginPath(); g.arc(i * u + u / 2 + (j % 2) * u / 2, j * u + u / 2, u * 0.45, 0, 7); g.fill(); } }
  else if (f.pattern === 'concrete' || f.pattern === 'epoxy' || f.pattern === 'quartzite') { size = f.pattern === 'concrete' ? 60 : 36;
    for (let i = 0; i < 9000; i++) { g.fillStyle = vary(f.pattern === 'epoxy' ? 0.18 : 0.08); g.globalAlpha = 0.35; const r = Math.random() * (f.pattern === 'epoxy' ? 1.6 : 3); g.fillRect(Math.random() * N, Math.random() * N, r, r); }
    if (f.pattern === 'quartzite') { g.globalAlpha = 0.25; g.strokeStyle = hex(base.clone().offsetHSL(0, 0, -0.25)); g.lineWidth = 1.5; for (let k = 0; k < 6; k++) { g.beginPath(); let x = Math.random() * N, y = 0; g.moveTo(x, y); while (y < N) { x += (Math.random() - 0.5) * 30; y += 20; g.lineTo(x, y); } g.stroke(); } }
    g.globalAlpha = 1; }
  else return null;
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  t.repeat.set(1 / (size * S), 1 / (size * S)); t.rotation = rot; return t;
}
function flat(ring, z, mat) { const g = new THREE.ShapeGeometry(shape(ring)); const m = new THREE.Mesh(g, mat); m.position.z = z * S; m.userData.flat = true; return m; }
const HEIGHT = { counter: 36, island: 36, cabinet: 84, bench: 18, shelves_box: 84, shelves: 84, sink: 36.2, fridge: 84, wine: 34, range: 36, washer: 40,
  fireplace: 54, toilet: 30, tub: 22, shower: 0.6, bed: 24, nightstand: 26, table: 30, rug: 0.4, sofa: 32, armchair: 32, round_table: 18, pool_table: 31,
  tv: 34, stool: 30, desk: 30, round_chair: 32, car: 58, plant: 40 };
// fixtures and wall pieces with no stored facing: their back goes against the nearest wall
const NEEDS_FACING = new Set(['toilet', 'sink', 'washer', 'fridge', 'range', 'nightstand', 'desk', 'sofa', 'armchair']);
function inRing(pt, ring) { let c = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [xi, yi] = ring[i], [xj, yj] = ring[j]; if ((yi > pt[1]) !== (yj > pt[1]) && pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi) c = !c; } return c; }
function facingFromWalls(it, plan) {
  if (!it.poly) return 'n';
  const xs = it.poly.map((p) => p[0]), ys = it.poly.map((p) => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
  let best = 'n', bestD = 1e9;
  for (const [side, px, py, dx, dy] of [['n', mx, y1, 0, 1], ['s', mx, y0, 0, -1], ['e', x1, my, 1, 0], ['w', x0, my, -1, 0]])
    for (let t = 1; t <= 12; t += 1) if (plan.walls.some((w) => inRing([px + dx * t, py + dy * t], w.ring))) { if (t < bestD) { bestD = t; best = side; } break; }
  return best;
}
function addFinishesAndItems(plan, pres) {
  const F = pres.finishes, RF = pres.room_finish, M = pres.materials;
  for (const r of plan.outline) group.add(flat(r, 0, finishMaterial(F.wood)));
  for (const r of plan.deck || []) group.add(flat(r, -0.5, finishMaterial(F[RF.back_deck])));
  for (const x of plan.exterior_areas || []) group.add(flat(x.poly, 0.05, finishMaterial(F[x.id === 'carport' ? RF.carport : RF.covered_porch])));
  const here = new Set(plan.rooms.map((r) => r.id));
  for (const [rid, polys] of Object.entries(pres.floor_areas || {})) if (here.has(rid)) for (const pl of polys) group.add(flat(pl, 0.1, finishMaterial(F[RF[rid]])));
  for (const r of plan.rooms) if (RF[r.id] && RF[r.id] !== 'wood' && !(pres.floor_areas || {})[r.id] && !['carport', 'covered_porch', 'back_deck'].includes(r.id)) for (const g of r.regions) group.add(flat(g.ring, 0.08, finishMaterial(F[RF[r.id]])));
  for (const it of plan.items || []) {
    const color = it.product?.color || (M[it.material] || {}).color || '#cccccc';
    const KIND = { tv: [0.25, 0.4], fridge: [0.3, 0.6], range: [0.3, 0.6], washer: [0.35, 0.3], sink: [0.2, 0.1], toilet: [0.15, 0], tub: [0.15, 0], counter: [0.3, 0], island: [0.3, 0], round_table: [0.45, 0], table: [0.45, 0], nightstand: [0.5, 0], desk: [0.5, 0] };
    const [rough, metal] = KIND[it.kind] || [it.material === 'leather' ? 0.55 : 0.85, 0];
    const mat = new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal });
    let h = it.height_in || HEIGHT[it.kind] || 30, z0 = 0;
    if (it.kind === 'tv') { z0 = 54; h = 34; }
    if (it.kind === 'sink') { z0 = 35.5; h = 0.8; }
    if (it.kind === 'round_table' && it.r > 14) h = 18; else if (it.kind === 'round_table') h = 28;
    const ring = it.center ? Array.from({ length: 24 }, (_, i) => [it.center[0] + it.r * Math.cos(i / 24 * 2 * Math.PI), it.center[1] + it.r * Math.sin(i / 24 * 2 * Math.PI)]) : it.poly;
    if (it.kind === 'counter' || it.kind === 'island') {
      group.add(extrude(ring, [], 0, 34.5, new THREE.MeshStandardMaterial({ color: (M[it.cab] || M.oak_cab || {}).color || '#cdb38d', roughness: 0.8 })));
      group.add(extrude(ring, [], 34.5, 36, new THREE.MeshStandardMaterial({ color, roughness: 0.4 })));
      continue;
    }
    if (it.kind === 'pool_table') { group.add(extrude(ring, [], 0, 31, new THREE.MeshStandardMaterial({ color: (M.walnut || {}).color || '#5a3d2b', roughness: 0.6 })));
      const xs = ring.map((p) => p[0]), ys = ring.map((p) => p[1]), a = Math.min(...xs) + 6, b = Math.max(...xs) - 6, c = Math.min(...ys) + 6, d = Math.max(...ys) - 6;
      group.add(flat([[a, c], [b, c], [b, d], [a, d]], 31.1, new THREE.MeshStandardMaterial({ color: (M.felt || {}).color || '#2f5d4a', roughness: 0.95 }))); continue; }
    let piece = it.back || it.head || !NEEDS_FACING.has(it.kind) ? it : { ...it, back: facingFromWalls(it, plan) };
    if (it.kind === 'round_chair' && !it.back && it.group && it.center) { // a desk chair faces its desk: its back points away
      const dk = (plan.items || []).find((o) => o.group === it.group && o.kind === 'desk' && o.poly);
      if (dk) { const xs = dk.poly.map((p) => p[0]), ys = dk.poly.map((p) => p[1]), dx = (Math.min(...xs) + Math.max(...xs)) / 2 - it.center[0], dy = (Math.min(...ys) + Math.max(...ys)) / 2 - it.center[1];
        piece = { ...it, back: Math.abs(dy) >= Math.abs(dx) ? (dy > 0 ? 's' : 'n') : (dx > 0 ? 'w' : 'e') }; } }
    { const fm = buildFurniture(piece, color, M); if (fm) { group.add(fm); continue; } }
    if (it.kind === 'bed') { group.add(extrude(ring, [], 0, 24, mat)); continue; }
    if (it.kind === 'shower') { group.add(flat(ring, 0.6, finishMaterial(F[it.finish] || F.penny))); continue; }
    if (it.kind === 'plant') { group.add(extrude(ring, [], 0, 40, new THREE.MeshStandardMaterial({ color: '#5d7f4a', roughness: 0.9 }))); continue; }
    group.add(extrude(ring, [], z0, z0 + h, mat));
  }
}


// ---------- Take photo: path-traced still of the current view ----------
// Light is traced bouncing around the rooms (daylight through the windows, the sun, lamp shades), like an
// architectural renderer. It runs in the browser for a fixed number of passes, then hands back a JPEG.
const photo = { pt: null, target: 0, done: null, onProgress: null, saved: null, t0: 0, maxMs: 0 };
function skyTexture() { // equirect sky for a z-up scene: bright sky overhead, warm ground below
  const W = 256, H = 128, data = new Float32Array(W * H * 4);
  const zen = new THREE.Color(0x9fc2e8), hor = new THREE.Color(0xf2efe8), gnd = new THREE.Color(0x6f6656), c = new THREE.Color();
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
    const lat = ((j + 0.5) / H - 0.5) * Math.PI, lon = ((i + 0.5) / W - 0.5) * 2 * Math.PI, up = Math.cos(lat) * Math.sin(lon);
    if (up >= 0) c.copy(hor).lerp(zen, Math.pow(up, 0.6)); else c.copy(hor).lerp(gnd, Math.min(1, -up * 3));
    const k = (j * W + i) * 4, I = 1.6; data[k] = c.r * I; data[k + 1] = c.g * I; data[k + 2] = c.b * I; data[k + 3] = 1;
  }
  const t = new THREE.DataTexture(data, W, H, THREE.RGBAFormat, THREE.FloatType); t.mapping = THREE.EquirectangularReflectionMapping; t.needsUpdate = true; return t;
}
function photoStep() {
  const pt = photo.pt; pt.renderSample();
  const frac = Math.min(1, Math.max(pt.samples / photo.target, (performance.now() - photo.t0) / photo.maxMs));
  photo.onProgress && photo.onProgress(frac);
  if (frac >= 1) { const url = renderer.domElement.toDataURL('image/jpeg', 0.92); finishPhoto(); photo.done(url); }
}
function finishPhoto() {
  if (!photo.pt) return; const pt = photo.pt; photo.pt = null; try { pt.dispose(); } catch (e) { /* the tracer's own cleanup can trip on parts it never built */ }
  scene.environment = photo.saved.env; scene.background = photo.saved.bg; renderer.toneMappingExposure = photo.saved.exp; ground.visible = true;
  resize();
}
export function cancelPhoto() { if (photo.pt) { finishPhoto(); photo.done && photo.done(null); } }
export async function takePhoto(onProgress) {
  if (photo.pt || !renderer) return null;
  const { WebGLPathTracer } = await import('/vendor/pathtracer.js');
  // the path tracer reads scene fields added in newer three.js releases; give every scene neutral defaults
  for (const k of ['environmentRotation', 'backgroundRotation']) if (!(k in THREE.Scene.prototype)) THREE.Scene.prototype[k] = new THREE.Euler();
  for (const k of ['environmentIntensity', 'backgroundIntensity']) if (!(k in THREE.Scene.prototype)) THREE.Scene.prototype[k] = 1;
  photo.saved = { env: scene.environment, bg: scene.background, exp: renderer.toneMappingExposure };
  const sky = skyTexture(); scene.environment = sky; scene.background = walk.on ? sky : photo.saved.bg;
  renderer.toneMappingExposure = walk.on ? 1.35 : 0.95;
  const pt = new WebGLPathTracer(renderer); pt.bounces = walk.on ? 6 : 4; pt.filterGlossyFactor = 0.5; pt.minSamples = 0; pt.renderDelay = 0; pt.fadeDuration = 0; pt.tiles.set(2, 2);
  pt.setScene(scene, camera);
  photo.pt = pt; photo.onProgress = onProgress; photo.t0 = performance.now();
  const coarse = matchMedia('(pointer: coarse)').matches; photo.target = coarse ? 120 : 400; photo.maxMs = coarse ? 30000 : 60000;
  return new Promise((res) => { photo.done = res; });
}

// stand at a plan point (inches) looking toward a compass heading in degrees (0 = east, 90 = north); used by tests
export function standAt(x, y, headingDeg = 90, floorZ = 0) {
  if (!last) return; enterAt({ x, y, z: floorZ }); walk.yaw = headingDeg * Math.PI / 180; walk.pitch = -0.05;
}
