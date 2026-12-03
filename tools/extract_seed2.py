"""One-time seed extraction for 1500 Valleyridge, first floor.
Inputs: v9 OBJ (geometry built from CAD + stamped PDF) and the stamped PDF (labels, wall lines).
Plan coords: inches, x east-ish, y north-ish (model axes), origin = model min corner."""
import json, sys, re, math
import numpy as np, trimesh, fitz
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box
from shapely.ops import unary_union
OBJ, PDF, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
IN = 1/0.0254
MN = (-277.0, -324.111107)            # mesh = rotated - MN
REG = {'f1': (3, 1271.7977, 871.8933), 'f2': (4, 1311.2, 707.4)}
FID = sys.argv[4] if len(sys.argv) > 4 else 'f1'
Z0 = 138.0 if FID == 'f2' else 0.0
OFF = (-50.0, 92.0) if FID == 'f2' else (0.0, 0.0)   # floor-2 stair alignment offset (rotated coords)  # page index, tx, ty  (PDF pt = 1.5*rot + t, y flipped)
V=[];objs={};cur=None
for line in open(OBJ):
    if line.startswith('v '): V.append([float(t) for t in line.split()[1:4]])
    elif line.startswith('o '): cur=line.split()[1]; objs.setdefault(cur,[])
    elif line.startswith('f '): objs[cur].append([int(t.split('/')[0])-1 for t in line.split()[1:]])
V=np.array(V); geoms={}
for k,F in objs.items():
    tri=[]
    for f in F:
        for q in range(1,len(f)-1): tri.append([f[0],f[q],f[q+1]])
    tri=np.array(tri); u=np.unique(tri); remap={o:n for n,o in enumerate(u)}
    geoms[k]=trimesh.Trimesh(V[u],np.vectorize(remap.get)(tri),process=False)
def mesh(name):
    m = geoms[name].copy()
    v = m.vertices.copy(); m.vertices = np.c_[v[:,0]*IN, -v[:,2]*IN, v[:,1]*IN]
    return m
def section(m, z):
    s = m.section(plane_origin=[0,0,z], plane_normal=[0,0,1])
    if s is None: return []
    p2, _ = s.to_planar(to_2D=np.eye(4))
    polys = []
    for p in p2.polygons_full: polys.append(p.buffer(0))
    return polys
def as_list(g):
    if g.is_empty: return []
    return list(g.geoms) if hasattr(g, 'geoms') else [g]
def ring(p, nd=1): return [[round(x, nd), round(y, nd)] for x, y in p.exterior.coords[:-1]]
W = mesh('wall_' + FID)
walls = unary_union(section(W, Z0 + 48)).buffer(0.01).buffer(-0.01)
# windows: glass slices at two heights (sills differ)
G = mesh('glass_' + FID)
glass = unary_union(section(G, Z0 + 40) + section(G, Z0 + 80) + section(G, Z0 + 90))
# doors: leaf slices
D = mesh('door')
leaves = [p for p in section(D, Z0 + 48) if p.area > 20]
leaves_f1 = []
fl = mesh('floor_' + FID); fz = fl.vertices[:,2].max()
# floor footprint: top faces of floor slab
tops = [Polygon(fl.vertices[f][:, :2]) for f in fl.faces if np.allclose(fl.vertices[f][:, 2], fz)]
floor = unary_union([t.buffer(0.01) for t in tops if t.area > 0]).buffer(-0.01)
for lf in leaves:
    if floor.buffer(24).contains(lf.centroid): leaves_f1.append(lf)
# door swings
doors = []
for i, lf in enumerate(leaves_f1):
    r = lf.minimum_rotated_rectangle; c = list(r.exterior.coords)[:4]
    e = sorted([(math.dist(c[k], c[(k+1)%4]), k) for k in range(4)])
    k = e[-1][1]; a = np.array(c[k]); b = np.array(c[(k+1)%4]); t = e[0][0]
    # leaf centerline
    off = (np.array(c[(k+2)%4]) - b) / 2
    a2, b2 = a + off, b + off
    # hinge = end closer to walls
    if walls.distance(Point(*a2)) > walls.distance(Point(*b2)): a2, b2 = b2, a2
    L = float(np.linalg.norm(b2 - a2)); d = (b2 - a2) / L
    cand = []
    for sgn in (1, -1):
        ang = sgn*math.pi/4; R = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
        cand.append(a2 + L*(R@d))
    dist = [walls.distance(Point(*p)) for p in cand]
    closed, opened = (cand[0], cand[1]) if dist[0] < dist[1] else (cand[1], cand[0])
    doors.append({'id': (f'D{i+1}' if FID == 'f1' else f'D2_{i+1}'), 'kind': 'door', 'hinge': [round(float(v),1) for v in a2],
                  'closed': [round(float(v),1) for v in closed], 'open': [round(float(v),1) for v in opened],
                  'width': round(L), 'tag': None})
# glass -> windows (also slider for door 6)
windows = []
for j, g in enumerate(as_list(glass.buffer(1).buffer(-1))):
    if g.area < 15: continue
    r = g.minimum_rotated_rectangle; c = list(r.exterior.coords)[:4]
    e = sorted([(math.dist(c[k], c[(k+1)%4]), k) for k in range(4)]); k = e[-1][1]
    off = (np.array(c[(k+2)%4]) - np.array(c[(k+1)%4])) / 2
    a = np.array(c[k]) + off; b = np.array(c[(k+1)%4]) + off
    windows.append({'id': (f'W{j+1}' if FID == 'f1' else f'W2_{j+1}'), 'kind': 'window', 'a': [round(float(v),1) for v in a], 'b': [round(float(v),1) for v in b], 'width': round(e[-1][0])})
# stairs treads (top faces)
S = mesh('stairs'); st = []
for f in S.faces:
    p = S.vertices[f]
    if np.allclose(p[:, 2], p[0, 2]) and Z0 + 1 < p[0, 2] < Z0 + 125: st.append(Polygon(p[:, :2]).buffer(0.01))
stairs = unary_union(st).buffer(-0.01)
tread_lines = []
zs = sorted(set(round(float(S.vertices[f][0,2]),1) for f in S.faces if np.allclose(S.vertices[f][:,2], S.vertices[f][0,2]) and 1 < S.vertices[f][0,2] < 125))
M = mesh('millwork'); mill = [p for p in section(M, Z0 + 24)]
# deck
DK = mesh('deck'); dz = DK.vertices[:,2].max()
deck = unary_union([Polygon(DK.vertices[f][:, :2]).buffer(0.01) for f in DK.faces if np.allclose(DK.vertices[f][:, 2], dz)]).buffer(-0.01) if FID == 'f1' else Polygon()
# ---- PDF: labels + wall lines
doc = fitz.open(PDF); pg, tx, ty = REG[FID]; page = doc[pg]
def pdf2plan(px, py): return ((px - tx)/1.5 - MN[0] + OFF[0], (ty - py)/1.5 - MN[1] + OFF[1])
def plan2pdf(x, y): return (1.5*(x + MN[0] - OFF[0]) + tx, ty - 1.5*(y + MN[1] - OFF[1]))
labels = []
d = page.get_text('dict')
for bl in d['blocks']:
    for ln in bl.get('lines', []):
        txt = ' '.join(s['text'] for s in ln['spans']).strip()
        if not txt: continue
        x0, y0, x1, y1 = ln['bbox']; cx, cy = pdf2plan((x0+x1)/2, (y0+y1)/2)
        if floor.buffer(30).contains(Point(cx, cy)) or deck.buffer(10).contains(Point(cx,cy)):
            labels.append({'text': txt, 'xy': [round(cx,1), round(cy,1)], 'size': round(ln['spans'][0]['size'],1)})
segs = []
for dr in page.get_drawings():
    w = dr.get('width') or 0; col = dr.get('color')
    if w < 1.4 or col is None or max(col) > 0.25: continue
    for it in dr['items']:
        if it[0] == 'l':
            a = pdf2plan(it[1].x, it[1].y); b = pdf2plan(it[2].x, it[2].y)
            if math.dist(a, b) > 3: segs.append([[round(a[0],1), round(a[1],1)], [round(b[0],1), round(b[1],1)]])
        elif it[0] == 're':
            r = it[1]; pts = [(r.x0,r.y0),(r.x1,r.y0),(r.x1,r.y1),(r.x0,r.y1)]
            for q in range(4):
                a = pdf2plan(*pts[q]); b = pdf2plan(*pts[(q+1)%4])
                if math.dist(a, b) > 3: segs.append([[round(a[0],1), round(a[1],1)], [round(b[0],1), round(b[1],1)]])
segs = [s for s in segs if floor.buffer(40).intersects(LineString(s)) or deck.buffer(40).intersects(LineString(s))]
# page raster for overlay, cropped to the house + margin
bx = unary_union([floor, deck]).bounds; m = 60
corners = [plan2pdf(bx[0]-m, bx[1]-m), plan2pdf(bx[2]+m, bx[3]+m)]
clip = fitz.Rect(min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners))
zoom = 3.0
pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
pix.save(OUT + f'/stamped_{FID}.png')
# image placement in plan coords: image x -> plan x ; image top -> larger plan y
ix0, iy0 = pdf2plan(clip.x0, clip.y0); ix1, iy1 = pdf2plan(clip.x1, clip.y1)
seed = {
  'project': {'name': '1500 Valleyridge Drive', 'units': 'in',
              'source': 'Stamped city plans (A2.0) + architect CAD; stamped plan wins on conflicts'},
  'floors': [{
    'id': FID, 'name': 'Second floor' if FID == 'f2' else 'First floor', 'ceiling_in': 120, 'elevation_in': Z0,
    'outline': [ring(p) for p in as_list(floor)],
    'deck': [ring(p) for p in as_list(deck)],
    'walls': [{'id': (f'wall{i+1}' if FID == 'f1' else f'wall2_{i+1}'), 'poly': ring(p), 'holes': [[[round(x,1),round(y,1)] for x,y in h.coords[:-1]] for h in p.interiors]} for i, p in enumerate(as_list(walls)) if p.area > 4],
    'doors': doors, 'windows': windows,
    'stairs': [ring(p) for p in as_list(stairs)],
    'builtins': [] if FID == 'f2' else [{'id': f'B{i+1}', 'name': 'Gas fireplace', 'poly': ring(p)} for i, p in enumerate(mill)],
    'labels': labels,
    'underlay': {'image': f'stamped_{FID}.png', 'x0': round(ix0,2), 'y_top': round(iy0,2), 'x1': round(ix1,2), 'y_bottom': round(iy1,2)},
  }]}
json.dump(seed, open(OUT + f'/house_raw_{FID}.json', 'w'), indent=1)
json.dump({FID: segs}, open(OUT + f'/stamped_wall_lines_{FID}.json', 'w'))
print('walls', len(seed['floors'][0]['walls']), 'doors', len(doors), 'windows', len(windows), 'labels', len(labels), 'segs', len(segs), 'floor', floor.bounds, floor.area/144)
for l in labels: print(l)
