// Presentation view: the exact model drawn with your selected finishes, plan built-ins and placeholder furniture.
const NS = 'http://www.w3.org/2000/svg';
const P = (p) => `${p[0]},${-p[1]}`;
const pathOf = (ring, holes = []) => [ring, ...holes].map((r) => 'M' + r.map(P).join('L') + 'Z').join('');
function el(tag, attrs, parent) { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v); if (parent) parent.appendChild(e); return e; }
const bbox = (poly) => { const xs = poly.map((p) => p[0]), ys = poly.map((p) => p[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };
const shade = (hex, f) => { const n = parseInt(hex.slice(1), 16); let r = n >> 16, g = (n >> 8) & 255, b = n & 255; const t = f < 0 ? 0 : 255, a = Math.abs(f); r = Math.round(r + (t - r) * a); g = Math.round(g + (t - g) * a); b = Math.round(b + (t - b) * a); return `rgb(${r},${g},${b})`; };
const fmtFt = (i) => { const f = Math.floor(i / 12), r = Math.round(i - f * 12); return r ? `${f}'-${r}"` : `${f}'`; };

function defs(svg, pres) {
  const d = el('defs', {}, svg);
  const pat = (id, w, h, extra = {}) => el('pattern', { id, width: w, height: h, patternUnits: 'userSpaceOnUse', ...extra }, d);
  const F = pres.finishes;
  // white oak planks: 7.5" x 74.8", staggered, slight tone variation
  { const c = F.wood.color, p = pat('f-plank', 224.4, 30, F.wood.direction === 'vertical' ? { patternTransform: 'rotate(90)' } : {});
    const tones = [0, -0.05, 0.06, -0.025];
    [[0, 0], [0, 7.5], [0, 15], [0, 22.5]].forEach(([x, y], i) => {
      const off = [0, 37, 18, 56][i];
      for (let k = -1; k < 4; k++) { const x0 = off + k * 74.8; el('rect', { x: x0, y, width: 74.8, height: 7.5, fill: tones[(i + k + 4) % 4] < 0 ? shade(c, tones[(i + k + 4) % 4]) : shade(c, tones[(i + k + 4) % 4]), stroke: shade(c, -0.13), 'stroke-width': 0.35 }, p); }
      el('line', { x1: 0, y1: y + 3.2 + i, x2: 224.4, y2: y + 3.5 + i * 0.6, stroke: shade(c, -0.05), 'stroke-width': 0.25, opacity: 0.6 }, p);
    }); }
  { const f = F.checker, p = pat('f-checker', 24, 24, { patternTransform: 'rotate(45)' });
    el('rect', { width: 24, height: 24, fill: f.color }, p); el('rect', { width: 12, height: 12, fill: f.color2 }, p); el('rect', { x: 12, y: 12, width: 12, height: 12, fill: f.color2 }, p); }
  { const f = F.powder, p = pat('f-mosaic', 4, 4); el('rect', { width: 4, height: 4, fill: shade(f.color, -0.12) }, p); el('rect', { x: 0.25, y: 0.25, width: 3.5, height: 3.5, rx: 0.8, fill: f.color }, p); }
  { const f = F.primary, p = pat('f-bond', 48, 72); el('rect', { width: 48, height: 72, fill: f.color }, p);
    [0, 16, 32].forEach((o, i) => { el('line', { x1: 0, y1: i * 24, x2: 48, y2: i * 24, stroke: shade(f.color, -0.16), 'stroke-width': 0.4 }, p); for (const x of [o, o + 48]) el('line', { x1: x % 48, y1: i * 24, x2: x % 48, y2: i * 24 + 24, stroke: shade(f.color, -0.16), 'stroke-width': 0.4 }, p); }); }
  if (F.bath4) { const f = F.bath4, p = pat('f-herringbone', 18, 18); el('rect', { width: 18, height: 18, fill: f.color }, p);
    for (let k = -2; k < 4; k++) { el('path', { d: `M${k * 9} 0 l9 9 M${k * 9 + 9} 18 l9 -9`, stroke: shade(f.color, -0.18), 'stroke-width': 0.35, fill: 'none' }, p); el('path', { d: `M${k * 9 + 4.5} 4.5 l4.5 -4.5 M${k * 9 + 4.5} 13.5 l4.5 4.5`, stroke: shade(f.color, -0.12), 'stroke-width': 0.3, fill: 'none' }, p); } }
  if (F.bath3) { const f = F.bath3, p = pat('f-bond3', 48, 72); el('rect', { width: 48, height: 72, fill: f.color }, p);
    [0, 16, 32].forEach((o, i) => { el('line', { x1: 0, y1: i * 24, x2: 48, y2: i * 24, stroke: shade(f.color, -0.12), 'stroke-width': 0.4 }, p); el('line', { x1: o, y1: i * 24, x2: o, y2: i * 24 + 24, stroke: shade(f.color, -0.12), 'stroke-width': 0.4 }, p); }); }
  if (F.bath5) { const f = F.bath5, p = pat('f-mosaic5', 3, 3); el('rect', { width: 3, height: 3, fill: shade(f.color, -0.08) }, p); el('rect', { x: 0.2, y: 0.2, width: 2.6, height: 2.6, fill: f.color }, p); el('path', { d: 'M0 1.5 L3 2.2', stroke: '#c9c7c2', 'stroke-width': 0.15 }, p); }
  { const f = F.penny, p = pat('f-penny', 1.6, 1.4); el('rect', { width: 1.6, height: 1.4, fill: shade(f.color, -0.15) }, p); el('circle', { cx: 0.8, cy: 0.7, r: 0.6, fill: f.color }, p); }
  { const f = F.concrete, p = pat('f-concrete', 120, 120); el('rect', { width: 120, height: 120, fill: f.color }, p); el('path', { d: 'M0 0H120M0 0V120', stroke: shade(f.color, -0.14), 'stroke-width': 0.6 }, p);
    for (let i = 0; i < 40; i++) el('circle', { cx: (i * 37) % 120, cy: (i * 53) % 120, r: 0.6, fill: shade(f.color, -0.07) }, p); }
  { const f = F.epoxy, p = pat('f-epoxy', 10, 10); el('rect', { width: 10, height: 10, fill: f.color }, p);
    [[2, 3, -0.12], [7, 1, 0.12], [5, 7, -0.08], [9, 6, 0.1], [1, 9, -0.1]].forEach(([x, y, s]) => el('circle', { cx: x, cy: y, r: 0.45, fill: shade(f.color, s) }, p)); }
  { const m = pres.materials.quartzite, p = pat('m-quartzite', 60, 40); el('rect', { width: 60, height: 40, fill: m.color }, p);
    el('path', { d: 'M-5 30 C10 22, 22 34, 35 18 S 55 8, 65 14', stroke: m.vein, 'stroke-width': 0.6, fill: 'none', opacity: 0.8 }, p);
    el('path', { d: 'M-5 8 C12 14, 30 2, 45 10 S 60 30, 66 28', stroke: m.vein, 'stroke-width': 0.35, fill: 'none', opacity: 0.6 }, p); }
  const sh = el('filter', { id: 'soft', x: '-20%', y: '-20%', width: '140%', height: '140%' }, d);
  el('feDropShadow', { dx: 0.6, dy: 0.9, stdDeviation: 0.9, 'flood-color': '#000', 'flood-opacity': 0.22 }, sh);
}

const finishFill = (key) => ({ bath3: 'url(#f-bond3)', bath3_shower: 'url(#f-mosaic)', bath4: 'url(#f-herringbone)', bath5: 'url(#f-mosaic5)', patio: 'url(#f-concrete)', wood: 'url(#f-plank)', checker: 'url(#f-checker)', powder: 'url(#f-mosaic)', primary: 'url(#f-bond)', penny: 'url(#f-penny)', concrete: 'url(#f-concrete)', epoxy: 'url(#f-epoxy)' }[key] || '#eee');

function item(g, it, M) {
  const mat = M[it.material] || { color: '#ccc' }, c = mat.color, k = it.kind;
  if (it.center) {
    const [x, y] = it.center, r = it.r;
    if (k === 'plant') { const gg = el('g', { filter: 'url(#soft)' }, g); [[0, 0, 1], [-0.5, 0.4, 0.6], [0.5, 0.35, 0.65], [0.1, -0.55, 0.6], [-0.45, -0.4, 0.5]].forEach(([dx, dy, s], i) => el('circle', { cx: x + dx * r, cy: -(y + dy * r), r: r * 0.55 * s + 2, fill: shade(c, [0, 0.12, -0.12, 0.2, -0.05][i]) }, gg)); return; }
    el('circle', { cx: x, cy: -y, r, fill: k === 'round_chair' ? c : shade(c, 0.05), stroke: shade(c, -0.3), 'stroke-width': 0.5, filter: 'url(#soft)' }, g);
    if (k === 'round_table') el('circle', { cx: x, cy: -y, r: r * 0.82, fill: 'none', stroke: shade(c, 0.15), 'stroke-width': 0.4 }, g);
    return;
  }
  const [x0, y0, x1, y1] = bbox(it.poly), w = x1 - x0, h = y1 - y0, R = (x, y, ww, hh, a) => el('rect', { x, y: -(y + hh), width: ww, height: hh, ...a }, g);
  switch (k) {
    case 'counter': case 'island': case 'cabinet': case 'bench': case 'shelves_box': {
      const fill = it.material === 'quartzite' ? 'url(#m-quartzite)' : c;
      R(x0, y0, w, h, { fill, stroke: shade(M[it.cab]?.color || c, -0.35), 'stroke-width': 0.8, filter: 'url(#soft)' });
      if (it.accent) { const a = M[it.accent].color, s = it.accent_side; if (s === 'w') R(x0, y0, 2.5, h, { fill: a }); if (s === 'n') R(x0, y1 - 2.5, w, 2.5, { fill: a }); }
      if (it.label && w > 20) el('text', { x: (x0 + x1) / 2, y: -(y0 + y1) / 2 + 2, class: 'pitem' }, g).textContent = it.label.toUpperCase();
      break; }
    case 'bookcase_wall': { // base cabinets full width; open bookcases at the ends; seen from above
      const along = it.back === 'n' || it.back === 's', L = along ? w : h, T = it.tower_in || 36, sd = it.shelf_depth_in || 14;
      R(x0, y0, w, h, { fill: c, stroke: shade(c, -0.4), 'stroke-width': 0.8, filter: 'url(#soft)' });
      const seg = (a, b) => along ? [x0 + a, x0 + b] : [y0 + a, y0 + b];
      for (const [a, b] of [seg(0, T), seg(L - T, L)]) { // tower tops (shallower, against the wall)
        if (along) { const yy = it.back === 's' ? y0 : y1 - sd; R(a, yy, b - a, sd, { fill: shade(c, 0.12), stroke: shade(c, -0.4), 'stroke-width': 0.5 }); }
        else { const xx = it.back === 'w' ? x0 : x1 - sd; R(xx, a, sd, b - a, { fill: shade(c, 0.12), stroke: shade(c, -0.4), 'stroke-width': 0.5 }); } }
      const pulls = along ? [T / 2, L / 2 - 6, L / 2 + 6, L - T / 2] : [];
      for (const t of pulls) { const fy = it.back === 's' ? y1 - 1.2 : y0 + 1.2; el('circle', { cx: x0 + t, cy: -fy, r: 0.8, fill: '#c9a35b' }, g); }
      if (it.label && L > 40) el('text', { x: (x0 + x1) / 2, y: -(y0 + y1) / 2 + 2, class: 'pitem', fill: '#e9e6df' }, g).textContent = it.label.toUpperCase();
      break; }
    case 'shelves': el('path', { d: pathOf(it.poly), fill: c, stroke: shade(c, -0.35), 'stroke-width': 0.7, filter: 'url(#soft)' }, g); break;
    case 'sink': R(x0, y0, w, h, { rx: 2, fill: '#fff', stroke: '#9a9a96', 'stroke-width': 0.6 }); R(x0 + 2, y0 + 2, w - 4, h - 4, { rx: 1.5, fill: '#f1f1ef', stroke: '#c2c2bd', 'stroke-width': 0.4 }); el('circle', { cx: (x0 + x1) / 2, cy: -(y0 + y1) / 2, r: 0.9, fill: '#8d8d88' }, g); break;
    case 'fridge': case 'wine': R(x0, y0, w, h, { fill: '#d5d7d8', stroke: '#8d9092', 'stroke-width': 0.6, filter: 'url(#soft)' }); el('line', { x1: x0 + 3, y1: -y0, x2: x0 + 3, y2: -y1, stroke: '#9fa2a4', 'stroke-width': 0.5 }, g); if (it.label) el('text', { x: (x0 + x1) / 2 + 1.5, y: -(y0 + y1) / 2 + 2, class: 'pitem' }, g).textContent = k === 'fridge' ? 'FRIDGE' : 'WINE'; break;
    case 'range': R(x0, y0, w, h, { fill: '#3a3b3d', stroke: '#1d1d1e', 'stroke-width': 0.6, filter: 'url(#soft)' }); for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) el('circle', { cx: x0 + w * (0.3 + 0.4 * j), cy: -(y0 + h * (0.2 + 0.3 * i)), r: 3.6, fill: 'none', stroke: '#8f9194', 'stroke-width': 0.6 }, g); break;
    case 'washer': R(x0, y0, w, h, { rx: 1.5, fill: '#fbfbfb', stroke: '#9a9c9e', 'stroke-width': 0.6, filter: 'url(#soft)' }); el('circle', { cx: (x0 + x1) / 2, cy: -(y0 + y1) / 2, r: Math.min(w, h) * 0.32, fill: '#e7eaec', stroke: '#a7aaad', 'stroke-width': 0.5 }, g); break;
    case 'fireplace': R(x0, y0, w, h, { fill: c, stroke: shade(c, -0.3), 'stroke-width': 0.8, filter: 'url(#soft)' }); R(x0 + 8, y1 - 5, w - 16, 3, { fill: '#2c2b29' }); el('text', { x: (x0 + x1) / 2, y: -(y0 + y1) / 2 + 1, class: 'pitem' }, g).textContent = 'GAS FIREPLACE'; break;
    case 'toilet': { const n = it.tank === 'n', tank = n ? [x0 + 1, y1 - 7, w - 2, 7] : [x0 + 1, y0, w - 2, 7]; R(...tank, { rx: 1.5, fill: '#fff', stroke: '#9a9a96', 'stroke-width': 0.6, filter: 'url(#soft)' });
      el('ellipse', { cx: (x0 + x1) / 2, cy: -(n ? y0 + (h - 7) / 2 : y0 + 7 + (h - 7) / 2), rx: w * 0.4, ry: (h - 7) * 0.48, fill: '#fff', stroke: '#9a9a96', 'stroke-width': 0.6 }, g); break; }
    case 'tub': R(x0, y0, w, h, { rx: Math.min(w, h) * 0.45, fill: '#fff', stroke: '#9a9a96', 'stroke-width': 0.7, filter: 'url(#soft)' }); R(x0 + 3, y0 + 3, w - 6, h - 6, { rx: Math.min(w, h) * 0.38, fill: '#f3f4f4', stroke: '#c9c9c5', 'stroke-width': 0.5 }); break;
    case 'shower': { R(x0, y0, w, h, { fill: it.finish ? finishFill(it.finish) : 'url(#f-penny)', stroke: M[it.walls]?.color || '#333', 'stroke-width': 2.4 });
      const gl = { n: [x0, y1, x1, y1], s: [x0, y0, x1, y0], e: [x1, y0, x1, y1], w: [x0, y0, x0, y1] }[it.glass || 'n'];
      el('line', { x1: gl[0], y1: -gl[1], x2: gl[2], y2: -gl[3], stroke: '#9cc0d6', 'stroke-width': 1.2 }, g); } el('circle', { cx: (x0 + x1) / 2, cy: -(y0 + y1) / 2, r: 1.4, fill: '#888' }, g); break;
    case 'bed': { const head = it.head || 's'; R(x0, y0, w, h, { rx: 2, fill: '#f6f3ee', stroke: '#b5aea2', 'stroke-width': 0.7, filter: 'url(#soft)' });
      const hy = head === 's' ? y0 : y1 - 8; R(x0, hy, w, 3, { fill: '#a99c8a' });
      const py = head === 's' ? y0 + 4 : y1 - 18; R(x0 + 5, py, w / 2 - 8, 13, { rx: 3, fill: '#fff', stroke: '#c9c2b7', 'stroke-width': 0.5 }); R(x0 + w / 2 + 3, py, w / 2 - 8, 13, { rx: 3, fill: '#fff', stroke: '#c9c2b7', 'stroke-width': 0.5 });
      const fy = head === 's' ? y1 - 22 : y0 + 4; R(x0 + 1, fy, w - 2, 18, { fill: '#cfc6b8', opacity: 0.9 }); break; }
    case 'nightstand': R(x0, y0, w, h, { fill: c, stroke: shade(c, -0.3), 'stroke-width': 0.5, filter: 'url(#soft)' }); el('circle', { cx: (x0 + x1) / 2, cy: -(y0 + y1) / 2, r: 4, fill: '#f5ecd8', stroke: '#c9b88f', 'stroke-width': 0.5 }, g); break;
    case 'table': { const seats = it.seats || 6, per = Math.floor((seats - 2) / 2); const ch = (cx, cy) => R(cx - 8, cy - 8, 16, 16, { rx: 4, fill: '#d9c9ae', stroke: '#9c8a6c', 'stroke-width': 0.5, filter: 'url(#soft)' });
      for (let i = 0; i < per; i++) { const yy = y0 + h * (i + 0.5) / per; ch(x0 - 9, yy); ch(x1 + 9, yy); } ch((x0 + x1) / 2, y0 - 9); ch((x0 + x1) / 2, y1 + 9);
      R(x0, y0, w, h, { rx: 1.5, fill: c, stroke: shade(c, -0.3), 'stroke-width': 0.6, filter: 'url(#soft)' }); break; }
    case 'pool_table': { R(x0, y0, w, h, { rx: 2, fill: (M.walnut || {}).color || '#5a3d2b', filter: 'url(#soft)' }); R(x0 + 6, y0 + 6, w - 12, h - 12, { fill: (M.felt || {}).color || '#2f5d4a' });
      for (const [px, py] of [[x0 + 6, y0 + 6], [x1 - 6, y0 + 6], [x0 + 6, y1 - 6], [x1 - 6, y1 - 6], [(x0 + x1) / 2, y0 + 5], [(x0 + x1) / 2, y1 - 5]]) el('circle', { cx: px, cy: -py, r: 2.2, fill: '#1d1d1b' }, g);
      el('circle', { cx: x0 + w * 0.25, cy: -(y0 + y1) / 2, r: 1.2, fill: '#fff' }, g); break; }
    case 'rug': R(x0, y0, w, h, { fill: c, stroke: shade(c, -0.1), 'stroke-width': 1.2, opacity: 0.95 }); R(x0 + 4, y0 + 4, w - 8, h - 8, { fill: 'none', stroke: shade(c, -0.08), 'stroke-width': 0.6 }); break;
    case 'sofa': case 'armchair': { const b = it.back || 'n', t = k === 'sofa' ? 9 : 7; R(x0, y0, w, h, { rx: 3, fill: c, stroke: shade(c, -0.25), 'stroke-width': 0.6, filter: 'url(#soft)' });
      const back = { n: [x0, y1 - t, w, t], s: [x0, y0, w, t], e: [x1 - t, y0, t, h], w: [x0, y0, t, h] }[b]; R(...back, { rx: 2.5, fill: shade(c, -0.08) });
      if (k === 'sofa') { const n = Math.max(1, Math.round((b === 'n' || b === 's' ? w : h) / 32)); for (let i = 1; i < n; i++) { if (b === 'n' || b === 's') { const xx = x0 + w * i / n; el('line', { x1: xx, y1: -y0, x2: xx, y2: -y1, stroke: shade(c, -0.15), 'stroke-width': 0.5 }, g); } else { const yy = y0 + h * i / n; el('line', { x1: x0, y1: -yy, x2: x1, y2: -yy, stroke: shade(c, -0.15), 'stroke-width': 0.5 }, g); } } } break; }
    case 'tv': R(x0, y0, w, h, { fill: '#1c1c1c' }); break;
    case 'stool': el('circle', { cx: (x0 + x1) / 2, cy: -(y0 + y1) / 2, r: w / 2, fill: c, stroke: shade(c, -0.3), 'stroke-width': 0.5, filter: 'url(#soft)' }, g); break;
    case 'desk': R(x0, y0, w, h, { fill: c, stroke: shade(c, -0.3), 'stroke-width': 0.6, filter: 'url(#soft)' }); break;
    case 'car': { R(x0, y0, w, h, { rx: 14, fill: c, stroke: shade(c, -0.35), 'stroke-width': 0.8, filter: 'url(#soft)' }); const gl = shade(c, c === '#e9eaeb' ? -0.55 : 0.25), f = it.front || 'n';
      if (f === 'n' || f === 's') { const L = h, ws = f === 'n' ? y1 - 62 : y0 + 40, rw = f === 'n' ? y0 + 30 : y1 - 46;
        R(x0 + 8, ws, w - 16, 22, { rx: 6, fill: gl }); R(x0 + 9, rw, w - 18, 16, { rx: 5, fill: gl }); R(x0 + 8, Math.min(ws, rw) + (f === 'n' ? 16 : 22), w - 16, Math.abs(ws - rw) - (f === 'n' ? 16 : 22), { rx: 4, fill: shade(c, -0.06) }); }
      else { const ws = f === 'w' ? x0 + 40 : x1 - 62, rw = f === 'w' ? x1 - 46 : x0 + 30;
        R(ws, y0 + 8, 26, h - 16, { rx: 6, fill: gl }); R(rw, y0 + 10, 14, h - 20, { rx: 5, fill: gl });
        const hx = f === 'w' ? x0 + 3 : x1 - 9; R(hx, y0 + 7, 6, 10, { rx: 2, fill: '#f3e9b8' }); R(hx, y1 - 17, 6, 10, { rx: 2, fill: '#f3e9b8' }); const a = Math.min(ws, rw) + (f === 'w' ? 26 : 14), b = Math.max(ws, rw); R(a, y0 + 8, b - a, h - 16, { rx: 4, fill: shade(c, -0.06) }); }
      break; }
    default: R(x0, y0, w, h, { fill: c, stroke: shade(c, -0.3), 'stroke-width': 0.5 });
  }
}

export function draw(svg, D, opts) {
  const pres = D.presentation; svg.innerHTML = '';
  if (!pres) { el('text', { x: 0, y: 0 }, svg).textContent = 'No finishes loaded'; return; }
  defs(svg, pres);
  const top = el('g', {}, svg), M = pres.materials;
  // floors sit in their own layer, softened so they read as background (true color shows in each room's panel)
  const root = el('g', { opacity: opts.floorOpacity ?? 0.55 }, top);
  for (const r of D.outline) el('path', { d: pathOf(r), fill: finishFill('wood') }, root);
  for (const r of D.deck || []) el('path', { d: pathOf(r), fill: finishFill(pres.room_finish.back_deck) }, root);
  for (const x of D.exterior_areas || []) el('path', { d: pathOf(x.poly), fill: finishFill(x.id === 'carport' ? pres.room_finish.carport : pres.room_finish.covered_porch) }, root);
  const here = new Set(D.rooms.map((r) => r.id));
  for (const [rid, polys] of Object.entries(pres.floor_areas || {})) { if (!here.has(rid)) continue; const f = pres.room_finish[rid]; for (const pl of polys) el('path', { d: pathOf(pl), fill: finishFill(f) }, root); }
  for (const r of D.rooms) { const f = pres.room_finish[r.id]; if (!f || f === 'wood' || (pres.floor_areas || {})[r.id] || ['carport', 'covered_porch', 'back_deck'].includes(r.id)) continue; for (const g of r.regions) el('path', { d: pathOf(g.ring, g.holes), fill: finishFill(f) }, root); }
  // stairs: treads every ~10 in along the long side
  for (const s of D.stairs || []) { el('path', { d: pathOf(s), fill: shade(pres.finishes.wood.color, 0.08), stroke: shade(pres.finishes.wood.color, -0.35), 'stroke-width': 0.6 }, root);
    const [sx0, sy0, sx1, sy1] = bbox(s), horiz = sx1 - sx0 > sy1 - sy0;
    if (horiz) for (let x = sx0 + 10; x < sx1 - 2; x += 10) el('line', { x1: x, y1: -sy0, x2: x, y2: -sy1, stroke: shade(pres.finishes.wood.color, -0.3), 'stroke-width': 0.5 }, root);
    else for (let y = sy0 + 10; y < sy1 - 2; y += 10) el('line', { x1: sx0, y1: -y, x2: sx1, y2: -y, stroke: shade(pres.finishes.wood.color, -0.3), 'stroke-width': 0.5 }, root); }
  const layersParent = top;
  const layers = { rug: el('g', {}, layersParent), builtin: el('g', {}, layersParent), fixture: el('g', {}, layersParent), furniture: el('g', {}, layersParent) };
  for (const it of D.items || []) {
    if (it.layer === 'furniture' && !opts.furniture) continue;
    if (it.kind === 'car' && !opts.cars) continue;
    const layer = it.kind === 'rug' ? layers.rug : layers[it.layer] || layers.furniture;
    // each piece of furniture sits in its own group so it can be dragged and turned live
    item(it.layer === 'furniture' ? el('g', { 'data-move': it.id }, layer) : layer, it, M);
  }
  for (const it of D.items || []) if (it.product?.name && opts.furniture && it.layer === 'furniture') {
    const g = it.center ? [it.center[0], it.center[1]] : (() => { const b = bbox(it.poly); return [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; })();
    const t = el('text', { x: g[0], y: -g[1] + 2, class: 'pitem prod' }, layers.furniture); t.textContent = it.product.name.split(/[|,–-]/)[0].trim().slice(0, 28).toUpperCase(); }
  // walls on top
  const wallFill = opts.darkWalls ? '#2d2c2a' : '#ffffff', wallStroke = opts.darkWalls ? '#1a1a19' : '#2d2c2a';
  for (const w of D.walls) el('path', { d: pathOf(w.ring, w.holes), fill: wallFill, stroke: wallStroke, 'stroke-width': opts.darkWalls ? 0.6 : 1.3, 'vector-effect': 'non-scaling-stroke' }, top);
  for (const w of D.windows) { const [a, b] = [w.a, w.b], dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, n = [-dy / L * 2.4, dx / L * 2.4];
    el('path', { d: 'M' + [[a[0] + n[0], a[1] + n[1]], [b[0] + n[0], b[1] + n[1]], [b[0] - n[0], b[1] - n[1]], [a[0] - n[0], a[1] - n[1]]].map(P).join('L') + 'Z', fill: '#f4f8fa', stroke: wallStroke, 'stroke-width': 0.6 }, top);
    el('line', { x1: a[0], y1: -a[1], x2: b[0], y2: -b[1], stroke: '#8fb5cc', 'stroke-width': 0.9 }, top); }
  for (const d of D.doors) window.drawDoor(top, d, { leaf: '', arc: '' }, { leaf: { stroke: '#3b3a37', 'stroke-width': 1.6 }, arc: { fill: 'none', stroke: '#6e6a63', 'stroke-width': 0.6 } });
  // labels
  for (const r of D.rooms) { const [x, y] = (pres.label_at || {})[r.id] || r.at; const small = r.area_sqft && r.area_sqft < 70;
    const t = el('text', { x, y: -y, class: 'plabel' + (small ? ' small' : '') }, top); t.textContent = r.name.toUpperCase();
    if (r.kind === 'interior' && r.ceiling_in && !small) { const s = el('text', { x, y: -y + 11, class: 'plabel sub' }, top); s.textContent = `${fmtFt(r.ceiling_in)} CLG`; } }
  // tap targets
  for (const r of D.rooms) for (const g of r.regions) { const p = el('path', { d: pathOf(g.ring, g.holes), fill: 'transparent', 'data-room': r.id, class: 'ptap' }, svg); p.addEventListener('click', () => opts.onRoom(r.id)); }
  // furniture is tappable on top of rooms: tap a piece to replace it with a real product
  // rugs first so the pieces standing on them stay on top and get the click; a rug is grabbed by its exposed edges
  const tapOrder = (D.items || []).filter((i) => i.layer === 'furniture').sort((a, b) => (b.kind === 'rug') - (a.kind === 'rug'));
  if (opts.furniture) for (const it of tapOrder) {
    if (it.kind === 'car' && !opts.cars) continue;
    const t = it.center ? el('circle', { cx: it.center[0], cy: -it.center[1], r: it.r, class: 'itap', 'data-item': it.id }, svg) : el('path', { d: pathOf(it.poly), class: 'itap', 'data-item': it.id }, svg);
    t.dataset.move = it.id; t.addEventListener('click', (e) => { e.stopPropagation(); opts.onItem && opts.onItem(it.id); });
  }
  // proposal preview: outline the changed area
  if (opts.highlight) el('path', { d: pathOf(opts.highlight), class: 'mk' }, svg);
}
