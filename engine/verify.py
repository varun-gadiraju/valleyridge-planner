"""Check the model against the stamped plan: wall material the plan has that the model lacks (missing)
and wall material the model has that the plan lacks (extra). Owner-approved deviations are excused."""
import json
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
from .geom import poly, parts, ring_of
from .model import floor, walls_geom

def stamped_walls(lines):
    return unary_union([LineString(s).buffer(3.4, cap_style=2) for s in lines])

def check(model, lines_by_floor, fid='f1', region=None, tol=7.0, min_area=60.0):
    fl = floor(model, fid)
    P = stamped_walls(lines_by_floor[fid])
    M = walls_geom(fl)
    excused = unary_union([poly(d['region']).buffer(6) for d in fl.get('deviations', [])]) if fl.get('deviations') else None
    R = poly(region).buffer(24) if region else None
    def filt(g):
        if excused is not None: g = g.difference(excused)
        if R is not None: g = g.intersection(R)
        return [p for p in parts(g) if p.area >= min_area]
    # openings are drawn lighter on the plan, so don't count them as 'extra' model wall
    op_mask = unary_union([LineString([w['a'], w['b']]).buffer(8, cap_style=2) for w in fl['windows']] +
                          [LineString([d['hinge'], d['closed']]).buffer(8, cap_style=2) for d in fl['doors']]) if (fl['windows'] or fl['doors']) else None
    missing = filt(P.difference(M.buffer(tol)))
    extra_g = M.difference(P.buffer(tol))
    if op_mask is not None: extra_g = extra_g.difference(op_mask)
    extra = filt(extra_g)
    # plan symbols that are not walls (stairs, built-ins, decks) are skipped
    skip = unary_union([poly(r).buffer(4) for r in fl.get('stairs', [])] + [poly(b['poly']).buffer(4) for b in fl.get('builtins', [])] + [poly(r).buffer(12) for r in fl.get('deck', [])] + [poly(x['poly']) for x in fl.get('exterior_areas', [])])
    missing = [p for p in missing if not skip.contains(p.centroid)]
    def rec(p): return {'bbox': [round(v) for v in p.bounds], 'area_sqin': round(p.area), 'center': [round(p.centroid.x), round(p.centroid.y)], 'ring': ring_of(p)}
    return {'ok': not missing and not extra, 'missing': [rec(p) for p in missing], 'extra': [rec(p) for p in extra],
            'model_wall_area': round(M.area), 'plan_wall_area': round(P.area)}
