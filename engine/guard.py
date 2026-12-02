"""Deterministic structure guard. Runs (in the sandbox) on every proposed change, independent of the AI.

Two rules, both checked with geometry, not judgment:
1. Content changes (labels, notes, design files, furniture) must leave the structure byte-for-byte identical:
   walls, doors, windows, stairs, outline, built-ins, ceilings.
2. Structural corrections may only change geometry inside the area the owner circled (plus a small margin).
   Nothing outside it may move.
A proposal that breaks either rule is rejected before the owner ever sees it."""
import hashlib, json
from shapely.geometry import LineString
from .geom import poly
from .model import floor, walls_geom

STRUCTURAL_OPS = {'remove_walls', 'add_wall', 'add_door', 'add_window', 'remove_openings'}
STRUCT_KEYS = ('outline', 'walls', 'doors', 'windows', 'stairs', 'builtins', 'deck', 'exterior_areas', 'ceiling_in')

def fingerprint(model, fid='f1', room_ids=None):
    fl = floor(model, fid)
    core = {k: fl.get(k) for k in STRUCT_KEYS}
    # ceilings of the rooms that already existed (adding or renaming a label is not structural)
    core['ceilings'] = sorted((r['id'], r.get('ceiling_in')) for r in fl.get('rooms', []) if room_ids is None or r['id'] in room_ids)
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:16]

def _openings(fl):
    out = {}
    for d in fl['doors']: out['d:' + json.dumps([d['hinge'], d['closed'], d['open']])] = LineString([d['hinge'], d['closed']])
    for w in fl['windows']: out['w:' + json.dumps([w['a'], w['b']])] = LineString([w['a'], w['b']])
    return out

def check_scope(before, after, ops, region, fid='f1', margin=12.0):
    structural = any(o['op'] in STRUCTURAL_OPS for o in ops) or any(o['op'] == 'set_room' and o.get('ceiling_in') is not None for o in ops)
    ids = {r['id'] for r in floor(before, fid).get('rooms', [])}
    fb, fa = fingerprint(before, fid, ids), fingerprint(after, fid, ids)
    res = {'structural_change_requested': structural, 'fingerprint_before': fb, 'fingerprint_after': fa, 'violations': []}
    if not structural:
        if fb != fa: res['violations'].append('A non-structural change altered the structure (walls, openings, stairs or ceilings).')
        res['ok'] = not res['violations']; return res
    R = poly(region).buffer(margin)
    # A new wall the owner asked for may run past the circle to meet other walls (it is shown before accepting),
    # but only if it starts inside the circle. Its own footprint is the only thing allowed outside.
    from .geom import seg_box
    for o in ops:
        if o['op'] == 'add_wall':
            fp = seg_box(o['from'], o['to'], float(o.get('thickness', 4.5)))
            if fp.intersects(poly(region)): R = R.union(fp.buffer(1.0))
            else: res['violations'].append('A new wall does not touch the circled area.')
    A = walls_geom(floor(before, fid)); B = walls_geom(floor(after, fid))
    outside = A.symmetric_difference(B).difference(R)
    if outside.area > 1.0:
        c = outside.centroid
        res['violations'].append(f'Walls changed outside the circled area ({round(outside.area)} sq in near {round(c.x)}, {round(c.y)}).')
    oa, ob = _openings(floor(before, fid)), _openings(floor(after, fid))
    for k in set(oa) ^ set(ob):
        g = oa.get(k) or ob.get(k)
        if not R.intersects(g): res['violations'].append('A door or window outside the circled area changed.')
    for k in ('outline', 'stairs', 'builtins', 'deck', 'exterior_areas'):
        if floor(before, fid).get(k) != floor(after, fid).get(k): res['violations'].append(f'{k} changed; corrections may not alter it.')
    res['ok'] = not res['violations']
    return res
