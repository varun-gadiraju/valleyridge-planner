"""House model: load/save and derived geometry (walls union, rooms, openings) used by the UI, ops and checks."""
import copy, json, math
from shapely.geometry import Polygon, Point, LineString, MultiPoint
from shapely.ops import unary_union, voronoi_diagram
from .geom import poly, parts, ring_of, holes_of

def load(path):
    return json.load(open(path))

def floor(model, fid='f1'):
    return next(f for f in model['floors'] if f['id'] == fid)

def walls_geom(fl):
    return unary_union([poly(w['poly'], w.get('holes')) for w in fl['walls']]) if fl['walls'] else Polygon()

def outline_geom(fl):
    return unary_union([poly(r) for r in fl['outline']])

def door_barriers(fl):
    lines = []
    for d in fl['doors']:
        lines.append(LineString([d['hinge'], d['closed']]).buffer(1.0, cap_style=2))
    return unary_union(lines) if lines else Polygon()

def room_regions(fl):
    """Split the floor into one clickable region per room label."""
    W = walls_geom(fl)
    free = outline_geom(fl).difference(W).difference(door_barriers(fl))
    regions = [p for p in parts(free) if p.area > 100]
    out = {}
    extra = {'exterior': [poly(r) for r in fl.get('deck', [])] + [poly(x['poly']) for x in fl.get('exterior_areas', [])]}
    for reg in regions + extra['exterior']:
        inside = [r for r in fl['rooms'] if reg.buffer(0.5).contains(Point(r['at']))]
        if not inside: continue
        if len(inside) == 1:
            out[inside[0]['id']] = reg; continue
        pts = MultiPoint([tuple(r['at']) for r in inside])
        cells = voronoi_diagram(pts, envelope=reg.buffer(200))
        for r in inside:
            cell = next((c for c in cells.geoms if c.buffer(0.01).contains(Point(r['at']))), None)
            if cell is not None:
                out[r['id']] = cell.intersection(reg)
    return out

def derived(model, fid='f1'):
    """Everything the plan view needs, as plain JSON."""
    fl = floor(model, fid)
    W = walls_geom(fl)
    regs = room_regions(fl)
    rooms = []
    for r in fl['rooms']:
        g = regs.get(r['id'])
        rooms.append({**r, 'regions': [{'ring': ring_of(p), 'holes': holes_of(p)} for p in parts(g)] if g is not None else [],
                      'area_sqft': round(g.area / 144) if g is not None else None})
    return {
        'floor': fid, 'name': fl['name'], 'ceiling_in': fl.get('ceiling_in'),
        'walls': [{'ring': ring_of(p), 'holes': holes_of(p)} for p in parts(W)],
        'outline': fl['outline'], 'deck': fl.get('deck', []), 'exterior_areas': fl.get('exterior_areas', []),
        'doors': fl['doors'], 'windows': fl['windows'], 'stairs': fl.get('stairs', []),
        'builtins': fl.get('builtins', []), 'rooms': rooms, 'notes': fl.get('notes', []),
        'underlay': fl.get('underlay'), 'deviations': fl.get('deviations', []),
        'items': fl.get('items', []), 'presentation': model.get('presentation'), 'plan_text': fl.get('plan_text', []),
        'bounds': list(unary_union([W, outline_geom(fl)] + [poly(r) for r in fl.get('deck', [])]).bounds),
    }

def summary(model, fid='f1', region=None):
    """Compact text-friendly view of the elements in (or near) a region, for the correction agent."""
    fl = floor(model, fid)
    R = poly(region).buffer(24) if region else None
    def keep(g): return R is None or R.intersects(g)
    W = walls_geom(fl)
    walls = []
    for p in parts(W if R is None else W.intersection(R)):
        mrr = p.minimum_rotated_rectangle
        c = list(mrr.exterior.coords)[:4]
        e = sorted([math.dist(c[0], c[1]), math.dist(c[1], c[2])])
        walls.append({'bbox': [round(v) for v in p.bounds], 'length_in': round(e[1]), 'thickness_in': round(e[0], 1)})
    doors = [d for d in fl['doors'] if keep(LineString([d['hinge'], d['closed']]))]
    wins = [w for w in fl['windows'] if keep(LineString([w['a'], w['b']]))]
    rooms = [{'id': r['id'], 'name': r['name'], 'at': r['at'], 'ceiling_in': r.get('ceiling_in')} for r in fl['rooms'] if R is None or R.buffer(120).contains(Point(r['at']))]
    return {'floor': fid, 'region_bbox': [round(v) for v in R.bounds] if R is not None else None,
            'walls_in_region': walls, 'doors': doors, 'windows': wins, 'rooms_nearby': rooms,
            'deviations': fl.get('deviations', [])}

def door_list(model, fid='f1'):
    fl = floor(model, fid); regs = room_regions(fl); names = {r['id']: r['name'] for r in fl['rooms']}
    out = []
    for d in fl['doors']:
        h, c = d['hinge'], d['closed']; mx, my = (h[0] + c[0]) / 2, (h[1] + c[1]) / 2
        dx, dy = c[0] - h[0], c[1] - h[1]; L = math.hypot(dx, dy) or 1; nx, ny = -dy / L, dx / L
        sides = []
        for s in (1, -1):
            p = Point(mx + nx * 18 * s, my + ny * 18 * s)
            rid = next((k for k, g in regs.items() if g.buffer(2).contains(p)), None)
            sides.append(names.get(rid, 'hall'))
        out.append({'id': d['id'], 'tag': d.get('tag'), 'type': d.get('type', 'swing'), 'width_in': d['width'],
                    'between': sides, 'center': [round(mx), round(my)]})
    return out
