import math
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, GeometryCollection
from shapely.ops import unary_union

def poly(ring, holes=None):
    p = Polygon(ring, holes or [])
    return p if p.is_valid else p.buffer(0)

def parts(g):
    if g is None or g.is_empty: return []
    if isinstance(g, (MultiPolygon, GeometryCollection)): return [p for p in g.geoms if isinstance(p, Polygon) and not p.is_empty]
    return [g] if isinstance(g, Polygon) else []

def ring_of(p, nd=1):
    return [[round(x, nd), round(y, nd)] for x, y in list(p.exterior.coords)[:-1]]

def holes_of(p, nd=1):
    return [[[round(x, nd), round(y, nd)] for x, y in list(h.coords)[:-1]] for h in p.interiors]

def wall_record(i, p):
    return {'id': f'wall{i}', 'poly': ring_of(p), 'holes': holes_of(p)}

def seg_box(a, b, thickness):
    return LineString([a, b]).buffer(thickness / 2, cap_style=2, join_style=2)

def local_wall_axis(walls, at, radius=30):
    """Direction (unit vector) and thickness of the wall nearest `at`."""
    pt = Point(at)
    near = walls.intersection(pt.buffer(radius))
    if near.is_empty:
        return None
    best = min(parts(near), key=lambda p: p.distance(pt))
    r = best.minimum_rotated_rectangle
    c = list(r.exterior.coords)[:4]
    e0 = math.dist(c[0], c[1]); e1 = math.dist(c[1], c[2])
    if e0 >= e1: a, b, t = c[0], c[1], e1
    else: a, b, t = c[1], c[2], e0
    L = math.dist(a, b) or 1
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    # project `at` onto the wall's center line
    mid = ((c[0][0] + c[2][0]) / 2, (c[0][1] + c[2][1]) / 2)
    s = (at[0] - mid[0]) * d[0] + (at[1] - mid[1]) * d[1]
    center = (mid[0] + s * d[0], mid[1] + s * d[1])
    return {'dir': d, 'thickness': max(3.5, min(t, 14)), 'center': center}
