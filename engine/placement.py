"""Deterministic layout check for furniture (placeholder or chosen). Built-ins traced from the plan are exempt.
Rules: no overlap with walls; nothing in a door's swing; nothing tall (TV, cabinets, shelving) in front of a window
or glass door; every piece stays inside the house or its outdoor area."""
import math
from shapely.geometry import Point, Polygon, LineString
from shapely.ops import unary_union
from .geom import poly
from .model import floor, walls_geom, outline_geom

def item_geom(it):
    if 'center' in it: return Point(it['center']).buffer(it.get('r', 10))
    return poly(it['poly'])

def swing(d):
    h, c, o = d['hinge'], d['closed'], d['open']
    r = math.dist(h, c)
    a0 = math.atan2(c[1] - h[1], c[0] - h[0]); a1 = math.atan2(o[1] - h[1], o[0] - h[0])
    da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    pts = [tuple(h)] + [(h[0] + r * math.cos(a0 + da * t / 12), h[1] + r * math.sin(a0 + da * t / 12)) for t in range(13)]
    return Polygon(pts).buffer(0)

def check(model, fid='f1'):
    fl = floor(model, fid)
    W = walls_geom(fl)
    swings = [(d.get('tag') or d['id'], swing(d)) for d in fl['doors'] if d.get('type', 'swing') in ('swing', 'double')]
    glass = [LineString([w['a'], w['b']]) for w in fl['windows']]
    site = unary_union([outline_geom(fl)] + [poly(r) for r in fl.get('deck', [])] + [poly(x['poly']) for x in fl.get('exterior_areas', [])]).buffer(2)
    out = []
    solid = [(i, item_geom(i).buffer(-0.5)) for i in fl.get('items', []) if i.get('kind') != 'rug' and i.get('layer') in ('furniture', 'builtin', 'fixture')]
    for it in fl.get('items', []):
        if it.get('layer') != 'furniture' or it.get('kind') == 'rug': continue
        g = item_geom(it).buffer(-0.5)
        for o, og in solid:
            if o is it or (it.get('group') and o.get('group') == it.get('group')): continue
            if g.intersection(og).area > 2: out.append({'item': it['id'], 'rule': f"overlaps {o['id'].replace('_', ' ')}"})
        if g.intersection(W).area > 1: out.append({'item': it['id'], 'rule': 'overlaps a wall'})
        for tag, s in swings:
            if g.intersection(s).area > 4: out.append({'item': it['id'], 'rule': f'blocks the swing of door {tag}'})
        if it.get('tall') and any(g.distance(gl) < 24 for gl in glass): out.append({'item': it['id'], 'rule': 'tall piece in front of a window'})
        if not site.contains(g): out.append({'item': it['id'], 'rule': 'outside the house and outdoor areas'})
    return {'ok': not out, 'violations': out, 'checked': sum(1 for it in fl.get('items', []) if it.get('layer') == 'furniture')}
