// Valleyridge Planner front end: plan view (pan, pinch, lasso markup), proposals, room placeholders, 3D view.
const $ = (s) => document.querySelector(s);
const NS = 'http://www.w3.org/2000/svg';
const svg = $('#plan');
const api = async (path, opts) => {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
};

let PLAN = null;          // derived plan from the server
let PREVIEW = null;       // derived plan of a pending proposal
let view = null;          // {x, y, w, h} in plan inches (y up)
let mode = 'view';        // 'view' | 'mark'
let overlay = 0;
let checkResult = null;
let showCheck = false;
let pendingMarkup = null; // {region, id, proposal}
let tab = 'plan';
let FLOOR = 'f1';
const V = new URL(import.meta.url).search; // same build version as app.js, so phones never mix old and new files
let presMod = null;
const popts = { furniture: true, cars: true, darkWalls: true, floorOpacity: 0.55 };

// ---------- drawing helpers (plan y is up; svg y is down) ----------
const P = (p) => `${p[0]},${-p[1]}`;
const pathOf = (ring, holes = []) => [ring, ...holes].map((r) => 'M' + r.map(P).join('L') + 'Z').join('');
function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}
const fmtFt = (inches) => { const f = Math.floor(inches / 12), i = Math.round(inches - f * 12); return i ? `${f}'-${i}"` : `${f}'`; };

function setViewBox() { svg.setAttribute('viewBox', `${view.x} ${-view.y - view.h} ${view.w} ${view.h}`); }
function fitView(b) {
  const r = svg.getBoundingClientRect(), pad = 40;
  const w = b[2] - b[0] + pad * 2, h = b[3] - b[1] + pad * 2;
  const aspect = r.width / r.height;
  let vw = w, vh = h;
  if (w / h > aspect) vh = w / aspect; else vw = h * aspect;
  view = { x: b[0] - pad - (vw - w) / 2, y: b[1] - pad - (vh - h) / 2, w: vw, h: vh };
  setViewBox();
}

function draw() {
  if (tab === 'pres' && presMod) { presMod.draw(svg, PREVIEW || PLAN, { ...popts, highlight: PREVIEW ? pendingMarkup?.region : null, onRoom: (id) => { if (!moved) openRoom(id); }, onItem: () => {} }); lassoEl = null; rotHandle = null; $('#legend').hidden = true; return; }
  const D = PREVIEW || PLAN;
  svg.innerHTML = '';
  const root = el('g', {}, svg);
  // stamped-plan underlay
  if (overlay > 0 && D.underlay) {
    const u = D.underlay;
    el('image', { href: '/seed/' + u.image, x: u.x0, y: -u.y_top, width: u.x1 - u.x0, height: u.y_top - u.y_bottom, opacity: overlay / 100, preserveAspectRatio: 'none' }, root);
  }
  const base = el('g', { opacity: overlay > 60 ? 0.7 : 1 }, root);
  for (const r of D.outline) el('path', { d: pathOf(r), class: 'outline' }, base);
  for (const r of D.deck || []) el('path', { d: pathOf(r), class: 'ext' }, base);
  for (const x of D.exterior_areas || []) el('path', { d: pathOf(x.poly), class: 'ext' }, base);
  // rooms (click targets + placeholders)
  const roomsG = el('g', {}, base);
  for (const r of D.rooms) for (const g of r.regions) {
    const p = el('path', { d: pathOf(g.ring, g.holes), class: 'room', 'data-room': r.id }, roomsG);
    p.addEventListener('click', (e) => { if (mode === 'view' && !moved) openRoom(r.id); });
  }
  // stairs
  for (const s of D.stairs || []) el('path', { d: pathOf(s), class: 'stair' }, base);
  for (const b of D.builtins || []) el('path', { d: pathOf(b.poly), class: 'builtin' }, base);
  // walls
  for (const w of D.walls) el('path', { d: pathOf(w.ring, w.holes), class: 'wall' }, base);
  // windows: three-line glazing symbol drawn over the wall
  for (const w of D.windows) {
    const [a, b] = [w.a, w.b]; const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1; const n = [-dy / L, dx / L];
    const t = 2.6, q = (p, s) => [p[0] + n[0] * s, p[1] + n[1] * s];
    el('path', { d: 'M' + [q(a, t), q(b, t), q(b, -t), q(a, -t)].map(P).join('L') + 'Z', class: 'winfill' }, base);
    el('line', { x1: a[0], y1: -a[1], x2: b[0], y2: -b[1], class: 'win' }, base);
  }
  // doors: open leaf + swing arc
  for (const d of D.doors) drawDoor(base, d, { leaf: 'leaf', arc: 'arc' });
  // room labels + design placeholders
  for (const r of D.rooms) {
    const [x, y] = r.at;
    const small = r.area_sqft && r.area_sqft < 70;
    const t = el('text', { x, y: -y, class: 'rname' + (small ? ' small' : '') }, base); t.textContent = r.name;
    if (small) continue;
    const sub = [r.kind === 'interior' && r.ceiling_in ? `${fmtFt(r.ceiling_in)} CLG` : null, r.area_sqft ? `${r.area_sqft} sf` : null].filter(Boolean).join(' · ');
    if (sub) { const s = el('text', { x, y: -y + 12, class: 'rsub' }, base); s.textContent = sub; }
    if (r.kind === 'interior') { const ph = el('text', { x, y: -y + 23, class: 'rph' }, base); ph.textContent = (r.design_files || []).length ? `${r.design_files.length} design file(s)` : '+ design'; }
  }
  for (const n of D.notes || []) { el('circle', { cx: n.at[0], cy: -n.at[1], r: 5, class: 'note' }, base); }
  // proposal diff
  if (PREVIEW && pendingMarkup?.proposal) {
    for (const r of pendingMarkup.proposal.diff.removed) el('path', { d: pathOf(r), class: 'rem' }, root);
    for (const r of pendingMarkup.proposal.diff.added) el('path', { d: pathOf(r), class: 'add' }, root);
  }
  if (pendingMarkup?.region) el('path', { d: pathOf(pendingMarkup.region), class: 'mk' }, root);
  // plan check results
  if (showCheck && checkResult && !PREVIEW) {
    for (const m of checkResult.missing) el('path', { d: pathOf(m.ring), class: 'miss' }, root);
    for (const m of checkResult.extra) el('path', { d: pathOf(m.ring), class: 'extra' }, root);
  }
  $('#legend').hidden = !(PREVIEW || showCheck);
  lassoEl = null;
}

// door symbols by type: swing (leaf + arc), pocket (slides into the wall), barn (slides along the wall face), double
function drawDoor(g, d, cls, styles = {}) {
  const h = d.hinge, c = d.closed, o = d.open, r = Math.hypot(c[0] - h[0], c[1] - h[1]), type = d.type || 'swing';
  const ux = (c[0] - h[0]) / r, uy = (c[1] - h[1]) / r, nx = (o[0] - h[0]) / r, ny = (o[1] - h[1]) / r;
  const L = (a, b, extra = {}) => el('line', { x1: a[0], y1: -a[1], x2: b[0], y2: -b[1], class: cls.leaf, ...styles.leaf, ...extra }, g);
  const arc = (from, to, rad, hinge) => { const cross = (from[0] - hinge[0]) * (to[1] - hinge[1]) - (from[1] - hinge[1]) * (to[0] - hinge[0]); el('path', { d: `M${P(from)} A${rad},${rad} 0 0 ${cross > 0 ? 0 : 1} ${P(to)}`, class: cls.arc, ...styles.arc }, g); };
  if (type === 'pocket') { const pk = { stroke: '#c8693a', 'stroke-width': 1.8 };
    L(h, [h[0] - ux * r, h[1] - uy * r], { ...pk, 'stroke-dasharray': '4 3' }); L([h[0] - ux * r * 0.2, h[1] - uy * r * 0.2], [h[0] + ux * r * 0.25, h[1] + uy * r * 0.25], pk);
    el('text', { x: (h[0] + c[0]) / 2, y: -((h[1] + c[1]) / 2) - 3, class: 'pitem', fill: '#c8693a' }, g).textContent = 'POCKET'; return; }
  if (type === 'barn') { const off = 4, a = [h[0] + nx * off - ux * r * 0.5, h[1] + ny * off - uy * r * 0.5], b = [a[0] + ux * r, a[1] + uy * r]; L(a, b); L([a[0] - ux * r * 0.5, a[1] - uy * r * 0.5], [b[0] + ux * r * 0.1, b[1] + uy * r * 0.1], { 'stroke-dasharray': '2 2', 'stroke-width': 0.6 }); return; }
  if (type === 'double') { const m = [h[0] + ux * r / 2, h[1] + uy * r / 2], rr = r / 2; const o1 = [h[0] + nx * rr, h[1] + ny * rr], o2 = [c[0] + nx * rr, c[1] + ny * rr]; L(h, o1); arc(m, o1, rr, h); L(c, o2); arc(m, o2, rr, c); return; }
  L(h, o); arc(c, o, r, h);
}

// ---------- pan / pinch / lasso ----------
const pts = new Map(); let last = null, moved = false, lasso = [], lassoEl = null, pinch = null;
function toPlan(cx, cy) { const p = new DOMPoint(cx, cy).matrixTransform(svg.getScreenCTM().inverse()); return [p.x, -p.y]; }
// ---------- drag and turn furniture (Presentation) ----------
// Drag a piece to move it; drag the round handle above it to turn it (snaps to quarter turns). On release the move is
// sent to the server, which runs it through the edit engine, the structure guard and the layout check, then saves it
// as a version. If a check fails the piece snaps back and says why. The 3D view draws from the same saved plan.
let drag = null, rotHandle = null;
const itemById = (id) => (PLAN.items || []).find((x) => x.id === id);
function itemCenter(it) { if (it.center) return it.center; const xs = it.poly.map((p) => p[0]), ys = it.poly.map((p) => p[1]); return [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2]; }
function itemTop(it) { return it.center ? it.center[1] + it.r : Math.max(...it.poly.map((p) => p[1])); }
function groupIds(it) { return it.group ? (PLAN.items || []).filter((x) => x.group === it.group).map((x) => x.id) : [it.id]; }
function previewMove(d) {
  const [cx, cy] = d.c, t = `translate(${d.dx},${-d.dy}) rotate(${-90 * d.k},${cx},${-cy})`;
  for (const id of d.ids) svg.querySelectorAll(`[data-move="${CSS.escape(id)}"]`).forEach((n) => n.setAttribute('transform', t));
  if (rotHandle) rotHandle.setAttribute('transform', t);
}
function showRotHandle(id) {
  if (rotHandle) { rotHandle.remove(); rotHandle = null; }
  const it = itemById(id); if (!it || tab !== 'pres' || mode === 'mark') return;
  const [cx] = itemCenter(it), ty = itemTop(it), r = Math.max(3, view.w / 140);
  rotHandle = el('g', { class: 'roth', 'data-rot': id }, svg);
  el('line', { x1: cx, y1: -ty, x2: cx, y2: -(ty + r * 3), class: 'rothl' }, rotHandle);
  el('circle', { cx, cy: -(ty + r * 3), r, class: 'rothc' }, rotHandle);
  el('title', {}, rotHandle).textContent = 'Drag to turn';
}
svg.addEventListener('pointerover', (e) => { if (drag || e.pointerType === 'touch') return; const t = e.target.closest?.('.itap'); if (t && t.dataset.item !== rotHandle?.dataset.rot) showRotHandle(t.dataset.item); });
async function commitMove(d) {
  const by = [Math.round(d.dx * 10) / 10, Math.round(d.dy * 10) / 10], rotate = ((d.k % 4) + 4) % 4 * 90;
  if (Math.hypot(...by) < 0.5 && !rotate) { previewMove({ ...d, dx: 0, dy: 0, k: 0 }); return; }
  try {
    const r = await fetch(`/api/items/${encodeURIComponent(d.id)}/move`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ floor: FLOOR, by, rotate }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { previewMove({ ...d, dx: 0, dy: 0, k: 0 }); toast(j.message || j.detail || "Couldn't move it"); return; }
    await load(false); showRotHandle(d.id);
  } catch (err) { previewMove({ ...d, dx: 0, dy: 0, k: 0 }); toast("Couldn't reach the server"); }
}
function toast(msg) { let t = $('#toast'); if (!t) { t = document.createElement('div'); t.id = 'toast'; document.body.appendChild(t); } t.textContent = msg; t.hidden = false; clearTimeout(toast.h); toast.h = setTimeout(() => { t.hidden = true; }, 4000); }
document.addEventListener('keydown', (e) => { if (drag && (e.key === 'r' || e.key === 'R')) { drag.k += 1; previewMove(drag); } });

svg.addEventListener('pointerdown', (e) => {
  if (tab === 'pres' && mode !== 'mark' && !PREVIEW && pts.size === 0) {
    const rh = e.target.closest?.('.roth'), t = e.target.closest?.('.itap');
    const id = rh ? rh.dataset.rot : t?.dataset.item, it = id && itemById(id);
    if (it) {
      svg.setPointerCapture(e.pointerId); moved = false;
      drag = { id, ids: groupIds(it), c: itemCenter(it), start: toPlan(e.clientX, e.clientY), sx: e.clientX, sy: e.clientY, dx: 0, dy: 0, k: 0, turn: !!rh, pid: e.pointerId };
      if (rh) { drag.a0 = Math.atan2(drag.start[1] - drag.c[1], drag.start[0] - drag.c[0]); }
      e.preventDefault(); return;
    }
  }
  svg.setPointerCapture(e.pointerId); pts.set(e.pointerId, [e.clientX, e.clientY]); moved = false;
  if (pts.size === 2) { const [a, b] = [...pts.values()]; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]), mid: toPlan((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), view: { ...view } }; lasso = []; if (lassoEl) { lassoEl.remove(); lassoEl = null; } return; }
  last = [e.clientX, e.clientY];
  if (mode === 'mark') { lasso = [toPlan(e.clientX, e.clientY)]; lassoEl = el('path', { class: 'lasso' }, svg); }
});
svg.addEventListener('pointermove', (e) => {
  if (drag && e.pointerId === drag.pid) {
    if (Math.abs(e.clientX - drag.sx) + Math.abs(e.clientY - drag.sy) > 4) moved = true;
    if (!moved) return;
    const p = toPlan(e.clientX, e.clientY);
    if (drag.turn) { const a = Math.atan2(p[1] - drag.c[1], p[0] - drag.c[0]); drag.k = Math.round((a - drag.a0) / (Math.PI / 2)); }
    else { const snap = e.shiftKey ? 1 : 0.5; drag.dx = Math.round((p[0] - drag.start[0]) / snap) * snap; drag.dy = Math.round((p[1] - drag.start[1]) / snap) * snap; }
    previewMove(drag); return;
  }
  if (!pts.has(e.pointerId)) return;
  pts.set(e.pointerId, [e.clientX, e.clientY]);
  if (pts.size === 2 && pinch) {
    const [a, b] = [...pts.values()]; const d = Math.hypot(a[0] - b[0], a[1] - b[1]); const s = pinch.d / d;
    const r = svg.getBoundingClientRect(); const mx = (a[0] + b[0]) / 2 - r.left, my = (a[1] + b[1]) / 2 - r.top;
    const w = Math.min(Math.max(pinch.view.w * s, 60), 4000), h = w * (pinch.view.h / pinch.view.w);
    view = { x: pinch.mid[0] - (mx / r.width) * w, y: pinch.mid[1] - (1 - my / r.height) * h, w, h }; setViewBox(); moved = true; return;
  }
  const dx = e.clientX - last[0], dy = e.clientY - last[1];
  if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
  if (mode === 'mark' && lassoEl) { lasso.push(toPlan(e.clientX, e.clientY)); lassoEl.setAttribute('d', 'M' + lasso.map(P).join('L')); return; }
  const r = svg.getBoundingClientRect(); view.x -= dx * view.w / r.width; view.y += dy * view.h / r.height; setViewBox(); last = [e.clientX, e.clientY];
});
const up = (e) => {
  if (drag && e.pointerId === drag.pid) {
    const d = drag; drag = null;
    if (moved) { commitMove(d); setTimeout(() => { moved = false; }, 0); }
    else if (d.turn) { d.k = 1; previewMove(d); commitMove(d); }  // a tap on the handle turns it a quarter
    else openItem(d.id);
    return;
  }
  pts.delete(e.pointerId); if (pts.size < 2) pinch = null;
  if (pts.size === 1) { last = [...pts.values()][0]; }
  if (mode === 'mark' && lassoEl && pts.size === 0) {
    if (lasso.length > 6 && polyArea(lasso) > 50) { lassoEl.setAttribute('d', 'M' + lasso.map(P).join('L') + 'Z'); openMarkupForm(simplify(lasso)); }
    else { lassoEl.remove(); lassoEl = null; }
  }
};
svg.addEventListener('pointerup', up); svg.addEventListener('pointercancel', up);
svg.addEventListener('wheel', (e) => {
  e.preventDefault(); const [px, py] = toPlan(e.clientX, e.clientY); const s = Math.exp(e.deltaY * 0.0015);
  const w = Math.min(Math.max(view.w * s, 60), 4000), h = w * view.h / view.w;
  view = { x: px - (px - view.x) * (w / view.w), y: py - (py - view.y) * (h / view.h), w, h }; setViewBox();
}, { passive: false });
const polyArea = (p) => Math.abs(p.reduce((s, a, i) => { const b = p[(i + 1) % p.length]; return s + a[0] * b[1] - b[0] * a[1]; }, 0) / 2);
function simplify(p) { const out = [p[0]]; for (const q of p) { const l = out[out.length - 1]; if (Math.hypot(q[0] - l[0], q[1] - l[1]) > 4) out.push(q.map((v) => Math.round(v * 10) / 10)); } return out; }

// ---------- sheet ----------
function sheet(html) { $('#sheetBody').innerHTML = html; $('#sheet').hidden = !html; }
function closeSheet() { sheet(''); }
function setMode(m) { mode = m; $('#markBtn').setAttribute('aria-pressed', m === 'mark'); $('#markBtn span').textContent = m === 'mark' ? 'Circle an area' : 'Mark'; $('#hint').textContent = m === 'mark' ? 'Draw a circle around the spot with your finger · two fingers to zoom' : 'Pinch or scroll to zoom · drag to move · tap a room'; }
$('#markBtn').onclick = () => { if (mode === 'mark') { setMode('view'); draw(); closeSheet(); } else { PREVIEW = null; pendingMarkup = null; setMode('mark'); draw(); } };

function openMarkupForm(region) {
  pendingMarkup = { region };
  const speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  sheet(`<h2>What should be here?</h2><p class="sub">Describe what's wrong or what belongs in the circled area. For example: "the bar is open to the dining room, no wall" or "30 inch pocket door here".</p>
    <textarea id="mtext" placeholder="Type or tap the mic"></textarea>
    <div class="row">${speech ? '<button class="icon-btn" id="mic" title="Speak"><svg viewBox="0 0 24 24" width="18" height="18"><rect x="9" y="3" width="6" height="11" rx="3" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3" fill="none" stroke="currentColor" stroke-width="1.8"/></svg></button>' : ''}
    <span class="grow"></span><button class="btn" id="mcancel">Cancel</button><button class="btn primary" id="msend">Send</button></div>`);
  setTimeout(() => $('#mtext')?.focus(), 50);
  $('#mcancel').onclick = () => { pendingMarkup = null; closeSheet(); draw(); };
  $('#msend').onclick = submitMarkup;
  if (speech) {
    $('#mic').onclick = () => {
      const rec = new speech(); rec.lang = 'en-US'; rec.interimResults = true; $('#mic').classList.add('live');
      rec.onresult = (ev) => { $('#mtext').value = [...ev.results].map((r) => r[0].transcript).join(' '); };
      rec.onend = () => $('#mic')?.classList.remove('live'); rec.start();
    };
  }
}

async function submitMarkup() {
  const text = $('#mtext').value.trim(); if (!text) return $('#mtext').focus();
  $('#msend').disabled = true;
  try {
    const m = await api('/api/markups', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ floor: FLOOR, region: pendingMarkup.region, text }) });
    pendingMarkup.id = m.id; setMode('view'); draw(); pollMarkup(m.id);
  } catch (e) { alert(e.message); $('#msend').disabled = false; }
}

async function pollMarkup(id) {
  const m = await api('/api/markups/' + id);
  if (m.status === 'queued' || m.status === 'running') {
    sheet(`<h2><span class="spin"></span>Working on it</h2><p class="sub">"${esc(m.text)}"</p><div class="log">${esc(m.log.join('\n'))}</div>`);
    const lg = document.querySelector('.log'); if (lg) lg.scrollTop = 1e6;
    return setTimeout(() => pollMarkup(id), 1500);
  }
  if (m.status === 'failed') { sheet(`<h2>Couldn't do that</h2><p class="sub">"${esc(m.text)}"</p><div class="log">${esc(m.log.join('\n'))}</div><div class="row"><span class="grow"></span><button class="btn" id="cl">Close</button></div>`); $('#cl').onclick = () => { pendingMarkup = null; closeSheet(); draw(); }; return; }
  pendingMarkup = { ...pendingMarkup, region: m.region, id, proposal: m.proposal };
  PREVIEW = await api(`/api/markups/${id}/preview`); draw();
  const p = m.proposal, pc = p.plan_check;
  sheet(`<h2>Proposed change</h2><p class="sub">"${esc(m.text)}"</p>
    <p class="summary">${esc(p.summary)}</p>
    ${(p.questions || []).map((q) => `<div class="q">${esc(q)}</div>`).join('')}
    ${p.conflicts_with_stamped_plan ? `<div class="warn">This differs from the stamped city plan. If you accept, it's saved as an approved change and flagged to confirm with the builder.</div>` : ''}
    ${p.guard ? `<p class="meta">${p.guard.ok ? '✓ Structure guard: nothing changed outside the circled area' : 'Structure guard failed'}</p>` : ''}
    <p class="meta">Stamped-plan check in this area: ${pc.before.missing + pc.before.extra} difference(s) before → ${pc.after.missing + pc.after.extra} after · ${p.ops.length} edit(s) · ${p.backend === 'rules' ? 'handled by code (no AI)' : 'AI: ' + esc(p.backend)}${p.verified_in ? ' · verified in ' + esc(p.verified_in) : ''}</p>
    <details><summary class="meta">Details</summary><div class="log">${esc(JSON.stringify(p.ops, null, 1))}\n\n${esc(m.log.join('\n'))}</div></details>
    <div class="row"><span class="grow"></span><button class="btn danger" id="rj">Reject</button><button class="btn primary" id="ac">Accept</button></div>`);
  $('#ac').onclick = async () => { $('#ac').disabled = true; await api(`/api/markups/${id}/accept`, { method: 'POST' }); PREVIEW = null; pendingMarkup = null; closeSheet(); await load(false); refreshCheck(); };
  $('#rj').onclick = async () => { await api(`/api/markups/${id}/reject`, { method: 'POST' }); PREVIEW = null; pendingMarkup = null; closeSheet(); draw(); };
}
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function openRoom(id) {
  const r = PLAN.rooms.find((x) => x.id === id); if (!r) return;
  document.querySelectorAll('.room').forEach((p) => p.classList.toggle('sel', p.dataset.room === id));
  const cats = r.kind === 'interior' ? ['Flooring', 'Walls & paint', 'Lighting', 'Cabinets & built-ins', 'Fixtures', 'Furniture'] : ['Surface', 'Lighting', 'Furniture'];
  const pres = PLAN.presentation, fk = pres?.room_finish?.[id], fin = fk && pres.finishes[fk], specs = pres?.room_specs?.[id] || [];
  const selections = fin ? `<ul class="spec"><li><span class="swatch" style="background:${fin.color}"></span><b>Floor</b>: ${esc(fin.label)}${fin.standin ? '<span class="tag">stand-in</span>' : ''}${fin.note ? `<br><span class="meta">${esc(fin.note)}</span>` : ''}</li>${specs.filter((x) => !/^FL-01 floor$/.test(x)).map((x) => `<li>${esc(x)}</li>`).join('')}</ul><p class="meta">From ${esc(pres.source)}. Furniture is placeholder.</p>` : '';
  sheet(`<h2>${esc(r.name)}</h2><p class="sub">${r.area_sqft ? r.area_sqft + ' sq ft' : ''}${r.kind === 'interior' ? ' · ' + fmtFt(r.ceiling_in) + ' ceiling' : ' · outdoor'}</p>
    ${selections || cats.map((c) => `<div class="ph"><b>${c}</b><br>No design file yet. This stays blank until you add a selection.</div>`).join('')}
    <div class="row"><span class="grow"></span><button class="btn" id="cl">Close</button></div>`);
  $('#cl').onclick = () => { closeSheet(); document.querySelectorAll('.room.sel').forEach((p) => p.classList.remove('sel')); };
}

function openItem(id) {
  const it = (PLAN.items || []).find((x) => x.id === id); if (!it) return;
  const b = it.center ? [it.center[0] - it.r, it.center[1] - it.r, it.center[0] + it.r, it.center[1] + it.r] : [Math.min(...it.poly.map((p) => p[0])), Math.min(...it.poly.map((p) => p[1])), Math.max(...it.poly.map((p) => p[0])), Math.max(...it.poly.map((p) => p[1]))];
  const w = Math.round(b[2] - b[0]), d = Math.round(b[3] - b[1]), kind = it.kind.replace('_', ' ');
  const prod = it.product ? `<div class="prodcard">${it.product.image ? `<img src="${esc(it.product.image)}" alt="">` : ''}<div><b>${esc(it.product.name || 'Product')}</b><br><span class="meta">${esc(it.product.price || '')}</span><br><a href="${esc(it.product.url)}" target="_blank" rel="noopener">Open product page</a></div></div>` : '';
  sheet(`<h2>${esc(kind[0].toUpperCase() + kind.slice(1))}</h2><p class="sub">${w}" × ${d}" · ${esc(it.source || '')}</p>${prod}
    <p class="meta" style="margin-top:12px">Paste a product link. It replaces this piece at the exact same spot, facing the same way, at the product's real size.</p>
    <input type="url" id="purl" placeholder="https://… product page">
    ${it.group ? `<label class="meta" style="display:flex;gap:6px;margin-top:8px"><input type="checkbox" id="pgroup" checked> Replace the whole set (${esc(it.group)})</label>` : ''}
    <div class="dims" id="pdims" hidden><label>Width (in)<input type="number" id="pw" step="0.5"></label><label>Depth (in)<input type="number" id="pd" step="0.5"></label><label>Height (in)<input type="number" id="ph" step="0.5"></label></div>
    <p class="meta" id="pmsg"></p>
    <div class="row"><span class="grow"></span><button class="btn" id="cl">Close</button><button class="btn primary" id="pgo">Replace</button></div>`);
  $('#cl').onclick = closeSheet;
  $('#pgo').onclick = async () => {
    const url = $('#purl').value.trim(); if (!url) return $('#purl').focus();
    $('#pgo').disabled = true; $('#pmsg').textContent = 'Reading the product page…';
    const body = { url, whole_group: !!$('#pgroup')?.checked, width_in: +$('#pw').value || null, depth_in: +$('#pd').value || null, height_in: +$('#ph').value || null };
    const r = await fetch(`/api/items/${id}/replace`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
    const j = await r.json();
    if (r.status === 422) { $('#pdims').hidden = false; $('#pmsg').textContent = (j.product?.name ? `Found "${j.product.name}". ` : '') + j.message; $('#pgo').disabled = false; return; }
    if (!r.ok) { $('#pmsg').textContent = j.detail || 'Something went wrong'; $('#pgo').disabled = false; return; }
    pendingMarkup = { region: j.region, id: j.id }; pollMarkup(j.id);
  };
}

async function refreshCheck() {
  checkResult = await api('/api/check?floor=' + FLOOR);
  const n = checkResult.missing.length + checkResult.extra.length;
  const b = $('#checkBtn'); b.textContent = n ? `Plan check · ${n} to review` : 'Plan check · matches'; b.className = 'chip ' + (n ? 'bad' : 'good');
}
$('#checkBtn').onclick = () => { showCheck = !showCheck; PREVIEW = null; draw();
  if (showCheck && checkResult) sheet(`<h2>Model vs stamped plan</h2><p class="sub">Blue: drawn on the stamped plan but not in the model. Yellow: in the model but not on the stamped plan. Owner-approved changes are excluded.</p>
    <ul class="list">${[...checkResult.missing.map((m) => ['In plan, not model', m]), ...checkResult.extra.map((m) => ['In model, not plan', m])].map(([k, m]) => `<li><b>${k}</b> <span class="when">near (${m.center.join(', ')}) · ${Math.round(m.area_sqin)} sq in</span></li>`).join('')}</ul>
    <div class="row"><span class="grow"></span><button class="btn" id="cl">Close</button></div>`), $('#cl').onclick = () => { showCheck = false; closeSheet(); draw(); };
  else closeSheet(); };
$('#histBtn').onclick = async () => {
  const h = await api('/api/history');
  sheet(`<h2>History</h2><p class="sub">Every change to the model, newest first.</p><ul class="list">${h.map((v) => `<li><b>v${v.id}</b> ${esc(v.reason)}<br><span class="when">${v.created_at.replace('T', ' ').slice(0, 16)} · ${esc(v.author)} · ${v.ops.length} edit(s)</span></li>`).join('')}</ul><div class="row"><span class="grow"></span><button class="btn" id="cl">Close</button></div>`);
  $('#cl').onclick = closeSheet;
};
$('#underlay').oninput = (e) => { overlay = +e.target.value; draw(); };

// ---------- 3D ----------
let three = null;
function selectTab(t) {
  if (t !== '3d' && three && (three.walking() || $('#walkBtn').textContent === 'Cancel')) three.exitWalk();
  tab = t; for (const [id, k] of [['#tabPlan', 'plan'], ['#tabPres', 'pres'], ['#tabThree', '3d']]) $(id).classList.toggle('on', k === t);
  $('#three').hidden = t !== '3d'; $('#walkbar').hidden = t !== '3d'; svg.style.display = t === '3d' ? 'none' : ''; $('#markBtn').hidden = t === '3d'; $('#popts').hidden = t !== 'pres'; $('#t3opts').hidden = t !== '3d';
  if (t !== '3d') { setMode(mode); draw(); }
}
$('#tabPlan').onclick = () => selectTab('plan');
$('#tabPres').onclick = async () => { if (!presMod) presMod = await import('./presentation.js' + V); closeSheet(); selectTab('pres'); $('#hint').textContent = 'Drag furniture to move it · drag its round handle to turn it · tap a piece to replace it'; };
for (const [id, k] of [['#oFurn', 'furniture'], ['#oCars', 'cars'], ['#oDark', 'darkWalls']]) $(id).onchange = (e) => { popts[k] = e.target.checked; draw(); };
$('#oFloor').oninput = (e) => { popts.floorOpacity = +e.target.value / 100; draw(); };
$('#oCut').onchange = () => show3d();
$('#oBoth').onchange = () => show3d();
async function show3d() {
  if (!three) return;
  if (three.walking && three.walking()) three.exitWalk();
  let plans = [{ plan: PLAN, z: FLOOR === 'f2' ? 0 : 0 }];
  if ($('#oBoth').checked) { const f1 = FLOOR === 'f1' ? PLAN : await api('/api/plan?floor=f1'); const f2 = FLOOR === 'f2' ? PLAN : await api('/api/plan?floor=f2'); plans = [{ plan: f1, z: 0 }, { plan: f2, z: 138 }]; }
  three.show($('#three'), plans, { cutaway: $('#oCut').checked });
}
document.querySelectorAll('#floorSeg button').forEach((b) => b.onclick = async () => {
  FLOOR = b.dataset.f; document.querySelectorAll('#floorSeg button').forEach((x) => x.classList.toggle('on', x === b));
  closeSheet(); pendingMarkup = null; await load(true); refreshCheck(); if (tab === '3d') show3d();
});
$('#layoutBtn').onclick = async () => { const r = await api('/api/layout-check?floor=' + FLOOR);
  sheet(`<h2>Layout check</h2><p class="sub">Furniture is checked by fixed rules: no piece overlaps a wall, blocks a door's swing, or sits outside the house; tall pieces (like the TV) can't stand in front of a window. Built-ins come from the stamped plan.</p>
    ${r.ok ? `<div class="q">All clear: ${r.checked} pieces checked.</div>` : `<ul class="list">${r.violations.map((v) => `<li><b>${esc(v.item)}</b> ${esc(v.rule)}</li>`).join('')}</ul>`}
    <div class="row"><span class="grow"></span><button class="btn" id="cl">Close</button></div>`); $('#cl').onclick = closeSheet; };
$('#tabThree').onclick = async () => {
  selectTab('3d'); $('#legend').hidden = true; $('#hint').textContent = 'Drag to orbit · scroll or pinch to zoom'; closeSheet();
  if (!three) three = await import('./three-view.js' + V);
  show3d();
};

async function load(fit = true) {
  PLAN = await api('/api/plan?floor=' + FLOOR); PREVIEW = null; $('#floorName').textContent = PLAN.name;
  if (fit || !view) fitView(PLAN.bounds);
  draw();
}
window.addEventListener('resize', () => { if (PLAN) { const v = view; fitView(PLAN.bounds); } });
load().then(refreshCheck).then(() => {
  // opened from a claude.ai proposal link: show that proposal with Accept / Reject
  const mid = new URLSearchParams(location.search).get('markup');
  if (mid) { pendingMarkup = {}; pollMarkup(mid); }
});

window.drawDoor = drawDoor;

// ---------- walkthrough ----------
const HINT3D = 'Drag to orbit · scroll or pinch to zoom';
function walkState(st) {
  $('#walkBtn').textContent = st === 'pick' ? 'Cancel' : 'Walk in';
  $('#walkBtn').classList.toggle('primary', st === 'pick');
  $('#walkExit').hidden = st !== 'walk'; $('#t3opts').hidden = st === 'walk' || tab !== '3d';
  $('#hint').textContent = st === 'pick' ? 'Click a spot on the floor to stand there' : st === 'walk' ? 'Drag to look around · click the floor to move there · scroll to zoom · Esc to exit' : HINT3D;
}
$('#walkBtn').onclick = () => { if (!three) return; if ($('#walkBtn').textContent === 'Cancel') three.cancelPick(); else three.startWalk(walkState); };
$('#walkExit').onclick = () => three && three.exitWalk();

// ---------- Take photo ----------
function photoUi(on) { $('#photobox').hidden = !on; }
$('#photoBtn').onclick = async () => {
  if (!three) return;
  photoUi(true); $('#phImg').hidden = true; $('#phSave').hidden = true; $('#phClose').textContent = 'Cancel'; $('#phStatus').textContent = 'Rendering photo… keep this tab open'; $('#phBar').style.width = '0%';
  const url = await three.takePhoto((f) => { $('#phBar').style.width = Math.round(f * 100) + '%'; });
  if (!url) { photoUi(false); return; }
  $('#phStatus').textContent = 'Photo of this view'; $('#phImg').src = url; $('#phImg').hidden = false; $('#phSave').href = url; $('#phSave').hidden = false; $('#phClose').textContent = 'Close';
};
$('#phClose').onclick = () => { if (three) three.cancelPhoto(); photoUi(false); };
