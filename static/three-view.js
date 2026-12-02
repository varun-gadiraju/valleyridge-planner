// Simple 3D massing of the current model: walls extruded to the ceiling, window bands as glass, neutral materials.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

let renderer, labelRenderer, scene, camera, controls, group, host;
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

export function show(el, plan) {
  host = el;
  if (!renderer) {
    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    el.appendChild(renderer.domElement);
    labelRenderer = new CSS2DRenderer();
    Object.assign(labelRenderer.domElement.style, { position: 'absolute', inset: '0', pointerEvents: 'none' });
    el.appendChild(labelRenderer.domElement);
    scene = new THREE.Scene(); scene.background = new THREE.Color(0xf4f3f0);
    camera = new THREE.PerspectiveCamera(45, 1, 0.1, 500); camera.up.set(0, 0, 1);
    controls = new OrbitControls(camera, renderer.domElement); controls.enableDamping = true;
    scene.add(new THREE.HemisphereLight(0xffffff, 0xb8b4a8, 1.1));
    const sun = new THREE.DirectionalLight(0xffffff, 1.4); sun.position.set(-20, -30, 40); scene.add(sun);
    addEventListener('resize', resize);
    (function loop() { requestAnimationFrame(loop); controls.update(); renderer.render(scene, camera); labelRenderer.render(scene, camera); })();
  }
  if (group) { group.traverse((o) => { if (o.isCSS2DObject) o.element.remove(); }); scene.remove(group); }
  group = new THREE.Group(); scene.add(group);
  const wallMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.9 });
  const floorMat = new THREE.MeshStandardMaterial({ color: 0xe9e6df, roughness: 1 });
  const extMat = new THREE.MeshStandardMaterial({ color: 0xd6d3cb, roughness: 1 });
  const glassMat = new THREE.MeshStandardMaterial({ color: 0x9cc3dd, transparent: true, opacity: 0.45, roughness: 0.1 });
  const H = plan.ceiling_in || 120;
  for (const r of plan.outline) group.add(extrude(r, [], -4, 0, floorMat));
  for (const r of plan.deck || []) group.add(extrude(r, [], -6, -1, extMat));
  for (const w of plan.walls) {
    const m = extrude(w.ring, w.holes, 0, H, wallMat); group.add(m);
    const e = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 30), new THREE.LineBasicMaterial({ color: 0x9a988f }));
    e.position.copy(m.position); group.add(e);
  }
  for (const w of plan.windows) {
    const [a, b] = [w.a, w.b]; const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, n = [-dy / L * 4, dx / L * 4];
    const ring = [[a[0] + n[0], a[1] + n[1]], [b[0] + n[0], b[1] + n[1]], [b[0] - n[0], b[1] - n[1]], [a[0] - n[0], a[1] - n[1]]];
    group.add(extrude(ring, [], 24, 96, glassMat));
  }
  // room labels: name + ceiling, floating at eye level; tap to open the room's design placeholders
  const fmt = (i) => { const f = Math.floor(i / 12), r = Math.round(i - f * 12); return r ? `${f}'-${r}"` : `${f}'`; };
  for (const r of plan.rooms) {
    const d = document.createElement('div');
    d.className = 'tag3d' + (r.kind === 'interior' ? '' : ' ext');
    d.innerHTML = `<b>${r.name}</b>${r.kind === 'interior' && r.ceiling_in ? `<span>${fmt(r.ceiling_in)} clg</span>` : ''}`;
    d.style.pointerEvents = 'auto';
    d.onclick = () => window.dispatchEvent(new CustomEvent('room3d', { detail: r.id }));
    const o = new CSS2DObject(d); o.position.set(r.at[0] * S, r.at[1] * S, (r.kind === 'interior' ? 60 : 30) * S);
    group.add(o);
  }
  const [x0, y0, x1, y1] = plan.bounds; const cx = (x0 + x1) / 2 * S, cy = (y0 + y1) / 2 * S, span = Math.max(x1 - x0, y1 - y0) * S;
  controls.target.set(cx, cy, 1.2); camera.position.set(cx - span * 0.55, cy - span * 0.9, span * 0.85);
  resize();
}
function resize() { if (!renderer || !host) return; const r = host.getBoundingClientRect(); renderer.setSize(r.width, r.height); labelRenderer.setSize(r.width, r.height); camera.aspect = r.width / Math.max(r.height, 1); camera.updateProjectionMatrix(); }
