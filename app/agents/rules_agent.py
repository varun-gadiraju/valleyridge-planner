"""No-API fallback: understands a few common phrasings so the markup flow works without keys."""
import re
from shapely.geometry import Polygon, Point
from engine.model import floor

def run(model, markup, log, previewer=None):
    t = markup['text'].lower(); R = Polygon(markup['region']); c = [round(R.centroid.x, 1), round(R.centroid.y, 1)]
    fl = floor(model, markup.get('floor', 'f1'))
    num = re.search(r'(\d+(?:\.\d+)?)\s*(?:in\b|inch|"|”)', t) or re.search(r'(\d+)\s*(?:wide)', t)
    ft = re.search(r"(\d+)\s*(?:ft|feet|foot|')", t)
    if re.search(r'\b(remove|take out|get rid of|delete|clear)\b', t) and re.search(r'furniture|chair|sofa|table|desk|stool|plant|rug|bed|nightstand|car|tv|everything', t):
        from engine.placement import item_geom
        named = [w for w in ('chair', 'sofa', 'table', 'desk', 'stool', 'plant', 'rug', 'bed', 'nightstand', 'car', 'tv') if w in t]
        its = [i for i in fl.get('items', []) if i.get('layer') == 'furniture' and item_geom(i).intersects(R)
               and (not named or 'furniture' in t or any(n in i['kind'] for n in named))]
        if its:
            return {'summary': f"Remove {len(its)} piece(s) of furniture in the circled area: " + ', '.join(i['kind'].replace('_', ' ') for i in its) + '.',
                    'ops': [{'op': 'remove_item', 'item_ids': [i['id'] for i in its]}], 'questions': []}
    if re.search(r'\b(move|shift|slide|center|centre|put|rotate|turn)\b', t) and not re.search(r'\bwall|door|window\b', t):
        r = _move_furniture(model, fl, R, t, num, ft)
        if r: return r
    m_type = re.search(r'\b(pocket|barn|double|swing(?:ing)?)\b', t)
    if m_type and 'door' in t and not re.search(r'\b(add|new)\b', t):
        from engine.geom import poly as _p
        from shapely.geometry import LineString as _L
        ds = [d for d in fl['doors'] if R.buffer(6).intersects(_L([d['hinge'], d['closed']]))]
        if ds:
            d = max(ds, key=lambda d: R.buffer(6).intersection(_L([d['hinge'], d['closed']])).length)
            typ = {'swinging': 'swing'}.get(m_type.group(1), m_type.group(1))
            return {'summary': f'Make this {d["width"]}" door a {typ} door (same opening, nothing else changes).',
                    'ops': [{'op': 'set_door_type', 'door_id': d['id'], 'type': typ}], 'questions': []}
    if 'door' in t and not re.search(r'no door|remove|take out', t):
        w = float(num.group(1)) if num else (float(ft.group(1)) * 12 if ft else 30)
        return {'summary': f'Add a {int(w)}" door in the circled wall.', 'ops': [{'op': 'add_door', 'at': c, 'width': w}], 'questions': ['Which way should it swing?']}
    if 'window' in t and not re.search(r'no window|remove', t):
        w = float(num.group(1)) if num else 36
        return {'summary': f'Add a {int(w)}" window in the circled wall.', 'ops': [{'op': 'add_window', 'at': c, 'width': w}], 'questions': []}
    if 'ceiling' in t and ft:
        rooms = [r for r in fl['rooms'] if R.buffer(60).contains(Point(r['at']))] or fl['rooms']
        r = min(rooms, key=lambda r: Point(r['at']).distance(R.centroid))
        return {'summary': f"Set the {r['name']} ceiling to {ft.group(1)}'.", 'ops': [{'op': 'set_room', 'room_id': r['id'], 'ceiling_in': int(ft.group(1)) * 12}], 'questions': []}
    if re.search(r"(add|put|should be|needs?|is|there.?s|missing)\s+(a |an |the )?(exterior |interior |outside |garage |carport )?wall|wall (here|goes|belongs|is missing)|close (this|it) (off|in)", t) and not re.search(r"no wall|not a wall|isn.t a wall|remove", t):
        th = float(num.group(1)) if num and float(num.group(1)) <= 12 else (8.0 if re.search(r'exterior|outside|garage|carport', t) else 4.5)
        a, b, how = _wall_line(model, fl, R, th)
        return {'summary': f'Add a wall {how} ({round(Point(a).distance(Point(b)))}" long).',
                'ops': [{'op': 'add_wall', 'from': a, 'to': b, 'thickness': th}], 'questions': ['Is this a full-height wall, and does it line up with the walls on either side?']}
    if re.search(r"open|no wall|remove|shouldn.t be|should not be|take out|not there|doesn.t exist", t):
        ops = [{'op': 'remove_walls', 'region': markup['region']}]
        if re.search(r'door|window|opening', t): ops.append({'op': 'remove_openings', 'region': markup['region']})
        return {'summary': 'Remove the wall inside the circled area (it is open there).', 'ops': ops, 'questions': []}
    m = re.search(r'(?:this is|label|rename|call it|should be) (?:the |a |an )?([a-z ]+)', t)
    if m and re.search(r'wall|door|window|opening', m.group(1)): m = None
    if m:
        name = m.group(1).strip().title()
        return {'summary': f'Label this area "{name}".', 'ops': [{'op': 'set_room', 'name': name, 'at': c}], 'questions': []}
    return {'summary': 'Saved as a note to confirm with the builder (no geometry change).', 'ops': [{'op': 'note', 'at': c, 'text': markup['text']}], 'questions': [], 'confident': False}

def _long_axis(R):
    """Centerline of the circled shape along its long side: where the owner drew the wall."""
    c = list(R.minimum_rotated_rectangle.exterior.coords)[:4]
    import math
    if math.dist(c[0], c[1]) >= math.dist(c[1], c[2]):
        a = ((c[0][0] + c[3][0]) / 2, (c[0][1] + c[3][1]) / 2); b = ((c[1][0] + c[2][0]) / 2, (c[1][1] + c[2][1]) / 2)
    else:
        a = ((c[0][0] + c[1][0]) / 2, (c[0][1] + c[1][1]) / 2); b = ((c[3][0] + c[2][0]) / 2, (c[3][1] + c[2][1]) / 2)
    return [round(a[0], 1), round(a[1], 1)], [round(b[0], 1), round(b[1], 1)]

def _wall_line(model, fl, R, th):
    """Where the wall goes. A long, thin loop is read literally. A round circle only says 'around here', so the wall
    is snapped to what is there: a stamped-plan line or house edge inside the circle sets its line and direction,
    and it runs until it meets existing walls on both sides."""
    import math
    from shapely.geometry import LineString, Point as Pt
    from shapely.ops import unary_union
    from engine.model import walls_geom, outline_geom
    from app.context import stamped_lines
    c = list(R.minimum_rotated_rectangle.exterior.coords)[:4]
    e0, e1 = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    if max(e0, e1) / max(1e-6, min(e0, e1)) >= 2.0:
        a, b = _long_axis(R)
        return a, b, 'along the line you drew'
    cx, cy = R.centroid.x, R.centroid.y
    # candidate guide lines inside the circle: stamped-plan lines, then the edges of the house outline
    guides = []
    try:
        for s in stamped_lines()[fl.get('id', 'f1')]:
            L = LineString(s)
            if L.length > 24 and L.intersects(R): guides.append((L, 'on the stamped-plan line'))
    except Exception:
        pass
    O = outline_geom(fl).boundary
    for g in getattr(O, 'geoms', [O]):
        cs = list(g.coords)
        for p, q in zip(cs, cs[1:]):
            L = LineString([p, q])
            if L.length > 24 and L.intersects(R): guides.append((L, 'on the house edge'))
    if guides:
        # nearest guide to the circle's center that runs horizontal or vertical
        def axis(L):
            (x0, y0), (x1, y1) = L.coords[0], L.coords[-1]
            return 'h' if abs(y1 - y0) < abs(x1 - x0) else 'v'
        L, how = min(guides, key=lambda t: t[0].distance(Pt(cx, cy)))
        ax = axis(L)
        (x0, y0), (x1, y1) = L.coords[0], L.coords[-1]
        # keep the wall's outer face on the guide line: shift by half the thickness toward the circle's center
        if ax == 'h':
            y = (y0 + y1) / 2; y += (th / 2) * (1 if cy > y else -1); line = ((cx - 600, y), (cx + 600, y))
        else:
            x = (x0 + x1) / 2; x += (th / 2) * (1 if cx > x else -1); line = ((x, cy - 600), (x, cy + 600))
    else:
        a, b = _long_axis(R); return a, b, 'across the circled area'
    # run from the circle until it meets existing walls on each side (max 30 ft each way)
    W = walls_geom(fl)
    ux, uy = (1, 0) if ax == 'h' else (0, 1)
    px, py = (cx, line[0][1]) if ax == 'h' else (line[0][0], cy)
    ends = []
    # never run past the ends of the guide line itself
    gl = [L.coords[0][0], L.coords[-1][0]] if ax == 'h' else [L.coords[0][1], L.coords[-1][1]]
    lo, hi = min(gl), max(gl); here = px if ax == 'h' else py
    for sgn in (-1, 1):
        reach = (here - lo) if sgn < 0 else (hi - here)
        ray = LineString([(px, py), (px + sgn * ux * min(360, reach), py + sgn * uy * min(360, reach))])
        hit = ray.intersection(W.buffer(-0.5))
        if hit.is_empty:
            d = max(min(360, reach), 6)
        else:
            d = min(Pt(px, py).distance(Pt(q)) for g in getattr(hit, 'geoms', [hit]) for q in g.coords) + th / 2
        ends.append((round(px + sgn * ux * d, 1), round(py + sgn * uy * d, 1)))
    return list(ends[0]), list(ends[1]), how + ', running wall to wall'

def _move_furniture(model, fl, R, t, num, ft):
    """'move this desk to the center of the room', 'move the sofa 12 inches left', 'rotate this chair'."""
    from shapely.geometry import Point as Pt
    from engine.model import room_regions
    from engine.placement import item_geom
    items = [i for i in fl.get('items', []) if i.get('layer') == 'furniture' and item_geom(i).intersects(R)]
    if not items: return None
    named = [i for i in items if i['kind'].replace('_', ' ') in t or i['id'].split('_')[0] in t]
    it = (named or sorted(items, key=lambda i: -item_geom(i).intersection(R).area))[0]
    name = it['kind'].replace('_', ' ')
    rot = 90 if re.search(r'\b(rotate|turn)\b', t) else 0
    if re.search(r'cent(er|re)', t):
        regs = room_regions(fl)
        c = item_geom(it).centroid
        rid = next((k for k, g in regs.items() if g.buffer(1).contains(c)), None)
        if rid is None: return None
        g = regs[rid]; room = next(r for r in fl['rooms'] if r['id'] == rid)
        to = [round(g.centroid.x, 1), round(g.centroid.y, 1)]
        return {'summary': f"Move the {name} to the center of the {room['name']}.", 'ops': [{'op': 'move_item', 'item_id': it['id'], 'to': to, **({'rotate': rot} if rot else {})}], 'questions': []}
    d = float(num.group(1)) if num else (float(ft.group(1)) * 12 if ft else 12)
    dirs = {'left': (-1, 0), 'west': (-1, 0), 'right': (1, 0), 'east': (1, 0), 'up': (0, 1), 'north': (0, 1), 'down': (0, -1), 'south': (0, -1)}
    k = next((k for k in dirs if re.search(r'\b' + k + r'\b', t)), None)
    if k:
        return {'summary': f'Move the {name} {int(d)}" {k}.', 'ops': [{'op': 'move_item', 'item_id': it['id'], 'by': [dirs[k][0] * d, dirs[k][1] * d], **({'rotate': rot} if rot else {})}], 'questions': []}
    if rot:
        return {'summary': f'Rotate the {name} 90 degrees.', 'ops': [{'op': 'move_item', 'item_id': it['id'], 'rotate': 90}], 'questions': []}
    return None
