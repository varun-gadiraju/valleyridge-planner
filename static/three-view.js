// Simple 3D massing of the current model: walls extruded to the ceiling, window bands as glass, neutral materials.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

let renderer, scene, camera, controls, group, host, walkLight, headLamp;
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
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    el.appendChild(renderer.domElement);
    scene = new THREE.Scene(); scene.background = new THREE.Color(0xf4f3f0);
    camera = new THREE.PerspectiveCamera(45, 1, 0.1, 500); camera.up.set(0, 0, 1);
    controls = new OrbitControls(camera, renderer.domElement); controls.enableDamping = true;
    scene.add(new THREE.HemisphereLight(0xffffff, 0xb8b4a8, 1.1));
    const sun = new THREE.DirectionalLight(0xffffff, 1.4); sun.position.set(-20, -30, 40); scene.add(sun);
    // indoors the sun can't reach under the ceilings: a soft light that travels with the viewer keeps rooms bright
    walkLight = new THREE.AmbientLight(0xffffff, 0); scene.add(walkLight);
    headLamp = new THREE.PointLight(0xfff6ea, 0, 0, 0); camera.add(headLamp); scene.add(camera);
    addEventListener('resize', resize);
    (function loop(t) { requestAnimationFrame(loop); if (walk.on) stepWalk(t); else controls.update(); renderer.render(scene, camera); })();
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
  if (!opts.walk) frame(bx, Math.max(...plans.map((p) => p.z)));
  resize();
}
let root = null, last = null;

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
    if (n.z < 0.7) return null;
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
  walkLight.intensity = 0.6; headLamp.intensity = 0.6;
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
  controls.target.set(cx, cy, 1.2 + topZ * S); camera.position.set(cx - span * 0.55, cy - span * 0.9, span * 0.85 + topZ * S);
}
function buildFloor(plan, opts, upper) {
  const wallMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.9 });
  const floorMat = new THREE.MeshStandardMaterial({ color: 0xe9e6df, roughness: 1 });
  const extMat = new THREE.MeshStandardMaterial({ color: 0xd6d3cb, roughness: 1 });
  const glassMat = new THREE.MeshStandardMaterial({ color: 0x9cc3dd, transparent: true, opacity: 0.45, roughness: 0.1 });
  const H = opts.cutaway && !opts.walk ? 48 : (plan.ceiling_in || 120);
  const pres = plan.presentation;
  if (pres) addFinishesAndItems(plan, pres); else {
    for (const r of plan.outline) group.add(extrude(r, [], -4, 0, floorMat));
    for (const r of plan.deck || []) group.add(extrude(r, [], -6, -1, extMat));
  }
  for (const w of plan.walls) {
    const m = extrude(w.ring, w.holes, 0, H, wallMat); m.userData.wall = true; group.add(m);
    const e = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 30), new THREE.LineBasicMaterial({ color: 0x9a988f }));
    e.position.copy(m.position); group.add(e);
  }
  for (const w of plan.windows) {
    const [a, b] = [w.a, w.b]; const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, n = [-dy / L * 4, dx / L * 4];
    const ring = [[a[0] + n[0], a[1] + n[1]], [b[0] + n[0], b[1] + n[1]], [b[0] - n[0], b[1] - n[1]], [a[0] - n[0], a[1] - n[1]]];
    if (!opts.cutaway || opts.walk) { const g = extrude(ring, [], 24, 96, glassMat); g.userData.wall = true; group.add(g); }
  }
  if (opts.walk) { const ceil = new THREE.MeshBasicMaterial({ color: 0xeeece7, side: THREE.DoubleSide }); for (const r of plan.outline) { const c = flat(r, H, ceil); c.userData.wall = true; group.add(c); } }
  if (upper) for (const r of plan.outline) group.add(extrude(r, [], -18, -0.2, new THREE.MeshStandardMaterial({ color: 0xe6e3dc, roughness: 1 })));
}
function resize() { if (!renderer || !host) return; const r = host.getBoundingClientRect(); renderer.setSize(r.width, r.height); camera.aspect = r.width / Math.max(r.height, 1); camera.updateProjectionMatrix(); }

// ---------- finishes + furniture (same data as the Presentation view) ----------
const texCache = {};
function plankTexture(color, vertical) {
  const key = color + vertical; if (texCache[key]) return texCache[key];
  const c = document.createElement('canvas'); c.width = 256; c.height = 256; const g = c.getContext('2d');
  const base = new THREE.Color(color);
  // 7.5" x 74.8" planks; the canvas tile covers 30" x 150"
  g.fillStyle = '#' + base.getHexString(); g.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 4; i++) for (let k = -1; k < 3; k++) {
    const t = base.clone().offsetHSL(0, 0, [0, -0.03, 0.035, -0.015][(i + k + 4) % 4]); g.fillStyle = '#' + t.getHexString();
    const y0 = ((k * 74.8 + [0, 37, 18, 56][i]) / 150) * 256; g.fillRect(i * 64, y0, 64, 74.8 / 150 * 256);
    g.strokeStyle = 'rgba(0,0,0,0.18)'; g.lineWidth = 1; g.strokeRect(i * 64, y0, 64, 74.8 / 150 * 256);
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace;
  const w = 30 * S, h = 150 * S; t.repeat.set(vertical ? 1 / w : 1 / h, vertical ? 1 / h : 1 / w); if (!vertical) t.rotation = Math.PI / 2;
  return (texCache[key] = t);
}
function finishMaterial(f) {
  if (!f) return new THREE.MeshStandardMaterial({ color: 0xdddddd });
  if (f.pattern === 'plank') return new THREE.MeshStandardMaterial({ map: plankTexture(f.color, f.direction === 'vertical'), roughness: 0.8 });
  if (f.pattern === 'checker') {
    const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'); g.fillStyle = f.color; g.fillRect(0, 0, 64, 64); g.fillStyle = f.color2; g.fillRect(0, 0, 32, 32); g.fillRect(32, 32, 32, 32);
    const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(1 / (24 * S), 1 / (24 * S)); t.rotation = Math.PI / 4; t.colorSpace = THREE.SRGBColorSpace;
    return new THREE.MeshStandardMaterial({ map: t, roughness: 0.7 });
  }
  return new THREE.MeshStandardMaterial({ color: f.color, roughness: f.pattern === 'epoxy' ? 0.35 : 0.85 });
}
function flat(ring, z, mat) { const g = new THREE.ShapeGeometry(shape(ring)); const m = new THREE.Mesh(g, mat); m.position.z = z * S; return m; }
const HEIGHT = { counter: 36, island: 36, cabinet: 84, bench: 18, shelves_box: 84, shelves: 84, sink: 36.2, fridge: 84, wine: 34, range: 36, washer: 40,
  fireplace: 54, toilet: 30, tub: 22, shower: 0.6, bed: 24, nightstand: 26, table: 30, rug: 0.4, sofa: 32, armchair: 32, round_table: 18, pool_table: 31,
  tv: 34, stool: 30, desk: 30, round_chair: 32, car: 58, plant: 40 };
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
    const mat = new THREE.MeshStandardMaterial({ color, roughness: 0.75 });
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
    if (it.kind === 'bed') { group.add(extrude(ring, [], 0, 24, mat)); continue; }
    if (it.kind === 'shower') { group.add(flat(ring, 0.6, finishMaterial(F[it.finish] || F.penny))); continue; }
    if (it.kind === 'plant') { group.add(extrude(ring, [], 0, 40, new THREE.MeshStandardMaterial({ color: '#5d7f4a', roughness: 0.9 }))); continue; }
    group.add(extrude(ring, [], z0, z0 + h, mat));
  }
}
