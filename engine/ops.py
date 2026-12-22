"""Edits to the house model. Every change is an op: small, explicit, logged, replayable.
The correction agent proposes ops; the engine applies them and re-checks against the stamped plan."""
import copy, math, uuid
from shapely.geometry import Point, LineString
from shapely.ops import unary_union
from .geom import poly, parts, wall_record, seg_box, local_wall_axis
from .model import floor, walls_geom

OP_SCHEMA = {
  'remove_walls': {'region': 'polygon [[x,y],...] in plan inches; wall material inside it is removed'},
  'add_wall': {'from': '[x,y]', 'to': '[x,y]', 'thickness': 'inches, default 4.5 interior / 8 exterior'},
  'add_door': {'at': '[x,y] point on a wall', 'width': 'inches (schedule width, e.g. 30)', 'into': 'optional [x,y] point on the side the door swings toward', 'hinge': "optional 'start'|'end' along the wall direction", 'tag': 'optional door number'},
  'add_window': {'at': '[x,y] point on a wall', 'width': 'inches', 'tag': 'optional window letter'},
  'remove_openings': {'region': 'polygon; doors/windows touching it are removed'},
  'set_room': {'room_id': 'existing room id, or omit to create', 'name': 'optional', 'at': 'optional [x,y] label point', 'ceiling_in': 'optional inches'},
  'remove_room': {'room_id': 'room id'},
  'note': {'at': '[x,y]', 'text': 'something to confirm with the builder/architect; changes no geometry'},
  'set_door_type': {'door_id': 'door id (see list_doors)', 'type': "'swing' | 'pocket' | 'barn' | 'double'", 'note': 'changes only how that door operates; the opening and walls stay exactly as they are'},
  'replace_item': {'item_id': 'furniture id', 'whole_group': 'optional true: replace the whole set (e.g. both sectional pieces) with this one product', 'name': 'product name', 'url': 'product page', 'width_in': 'number (side to side)', 'depth_in': 'number (front to back)', 'height_in': 'optional number', 'color': 'optional #hex', 'image': 'optional image url', 'price': 'optional text', 'note': 'keeps the exact center and facing of the piece it replaces'},
  'remove_item': {'item_id': 'furniture id (or a list in item_ids)', 'note': 'removes furniture only; built-ins come from the plan'},
  'set_fixture': {'item_id': 'built-in fixture id (tub, shower, toilet, vanity...)', 'kind': "optional new kind, e.g. 'shower' or 'tub'", 'finish': 'optional finish key for its floor', 'glass': "optional side of the glass/opening: 'n'|'s'|'e'|'w'", 'note': 'changes only that fixture; its footprint and the walls stay the same'},
  'set_builtin_style': {'item_id': 'built-in id', 'material': 'optional paint/material key', 'center_doors': 'optional number of doors on the middle base cabinet', 'art': 'optional {w, h, bottom} in inches for one framed piece above the middle cabinet', 'note': 'changes only how a built-in looks; its footprint stays the same'},
  'set_item_style': {'item_id': 'furniture id', 'style': "optional build style, e.g. 'pedestal' for a desk", 'top': "optional top finish, e.g. 'oyster_burl'", 'base': "optional base finish, e.g. 'weathered_steel'", 'note': 'changes only how a piece is drawn; size and position stay'},
  'add_builtin': {'item': "built-in record: id, kind (e.g. 'bookcase_wall'), poly, back side, height_in, material, label", 'note': 'adds a built-in (cabinetry fixed to a wall); checked like a structural edit, only inside the circled area'},
  'add_item': {'item': "furniture record: id, kind, poly (or center + r), material, optional back/head", 'note': 'adds furniture only; the layout check must pass'},
  'move_item': {'item_id': 'furniture id', 'to': 'optional [x,y] new center', 'by': 'optional [dx,dy] inches', 'rotate': 'optional 90|180|270'},
}

def _rewrite_walls(fl, geom):
    fl['walls'] = [wall_record(i + 1, p) for i, p in enumerate(parts(geom)) if p.area > 4]

def _l_pair(members):
    # two rectangular pieces whose backs are at right angles (one n/s, one e/w) form an L sectional
    if len(members) != 2 or not all('poly' in m and m.get('back') in ('n', 's', 'e', 'w') for m in members): return None
    A = next((m for m in members if m['back'] in ('n', 's')), None); B = next((m for m in members if m['back'] in ('e', 'w')), None)
    return (A, B) if A and B else None

def apply_op(model, op):
    fl = floor(model, op.get('floor', 'f1'))
    kind = op['op']
    if kind == 'remove_walls':
        R = poly(op['region'])
        _rewrite_walls(fl, walls_geom(fl).difference(R))
    elif kind == 'add_wall':
        t = float(op.get('thickness', 4.5))
        _rewrite_walls(fl, unary_union([walls_geom(fl), seg_box(op['from'], op['to'], t)]))
    elif kind in ('add_door', 'add_window'):
        W = walls_geom(fl)
        ax = local_wall_axis(W, op['at'])
        if ax is None:
            raise ValueError(f"No wall within 30 in of {op['at']}")
        d, c, t = ax['dir'], ax['center'], ax['thickness']
        w = float(op['width'])
        a = (c[0] - d[0] * w / 2, c[1] - d[1] * w / 2)
        b = (c[0] + d[0] * w / 2, c[1] + d[1] * w / 2)
        if kind == 'add_window':
            fl['windows'].append({'id': 'W' + uuid.uuid4().hex[:5], 'kind': 'window', 'a': [round(v, 1) for v in a], 'b': [round(v, 1) for v in b], 'width': round(w), 'tag': op.get('tag')})
        else:
            _rewrite_walls(fl, W.difference(seg_box(a, b, t + 2)))
            hinge, other = (b, a) if op.get('hinge') == 'end' else (a, b)
            n = (-d[1], d[0])
            if op.get('into'):
                v = (op['into'][0] - c[0], op['into'][1] - c[1])
                if v[0] * n[0] + v[1] * n[1] < 0: n = (-n[0], -n[1])
            opened = (hinge[0] + n[0] * w, hinge[1] + n[1] * w)
            fl['doors'].append({'id': 'D' + uuid.uuid4().hex[:5], 'kind': 'door', 'hinge': [round(v, 1) for v in hinge],
                                'closed': [round(v, 1) for v in other], 'open': [round(v, 1) for v in opened], 'width': round(w), 'tag': op.get('tag')})
    elif kind == 'remove_openings':
        R = poly(op['region'])
        fl['doors'] = [d for d in fl['doors'] if not R.intersects(LineString([d['hinge'], d['closed']]))]
        fl['windows'] = [x for x in fl['windows'] if not R.intersects(LineString([x['a'], x['b']]))]
    elif kind == 'set_room':
        rid = op.get('room_id')
        r = next((r for r in fl['rooms'] if r['id'] == rid), None) if rid else None
        if r is None:
            if not op.get('at') or not op.get('name'): raise ValueError('new room needs name and at')
            r = {'id': rid or 'room_' + uuid.uuid4().hex[:5], 'name': op['name'], 'at': op['at'], 'ceiling_in': op.get('ceiling_in', fl.get('ceiling_in')), 'kind': 'interior', 'design_files': []}
            fl['rooms'].append(r)
        for k in ('name', 'at', 'ceiling_in'):
            if op.get(k) is not None: r[k] = op[k]
    elif kind == 'remove_room':
        fl['rooms'] = [r for r in fl['rooms'] if r['id'] != op['room_id']]
    elif kind == 'set_door_type':
        d = next((x for x in fl['doors'] if x['id'] == op['door_id']), None)
        if d is None: raise ValueError(f"no door {op['door_id']}")
        if op['type'] not in ('swing', 'pocket', 'barn', 'double'): raise ValueError('type must be swing, pocket, barn or double')
        d['type'] = op['type']
    elif kind == 'replace_item':
        it = next((i for i in fl.get('items', []) if i['id'] == op['item_id']), None)
        if it is None: raise ValueError(f"no item {op['item_id']}")
        if it.get('layer') != 'furniture': raise ValueError('only furniture can be replaced; built-ins come from the plan')
        members = [i for i in fl['items'] if it.get('group') and i.get('group') == it['group']]
        L = _l_pair(members) if op.get('whole_group') else None
        if L:
            # an L-shaped sectional stays an L: keep the outside corner where both backs meet, stretch each leg to the
            # product's overall size, keep the seat depth (or use the product's)
            W, Dp = float(op['width_in']), float(op['depth_in'])
            if not (6 <= W <= 240 and 6 <= Dp <= 240): raise ValueError('product size looks wrong (expect 6 to 240 inches)')
            A, B = L  # A runs along x (back n/s), B runs along y (back e/w)
            ax = [p[0] for p in A['poly']]; ay = [p[1] for p in A['poly']]; bx = [p[0] for p in B['poly']]; by = [p[1] for p in B['poly']]
            cy = max(ay) if A['back'] == 'n' else min(ay); cx = max(bx) if B['back'] == 'e' else min(bx)
            sy = -1 if A['back'] == 'n' else 1; sx = -1 if B['back'] == 'e' else 1
            seat = float(op.get('seat_depth_in') or 0)
            tA = seat or (max(ay) - min(ay)); tB = seat or (max(bx) - min(bx))
            legx, legy = (max(W, Dp), min(W, Dp)) if (max(ax) - min(ax)) + tB >= (max(by) - min(by)) else (min(W, Dp), max(W, Dp))
            def rect(x0, x1, y0, y1): x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); return [[round(x0, 1), round(y0, 1)], [round(x1, 1), round(y0, 1)], [round(x1, 1), round(y1, 1)], [round(x0, 1), round(y1, 1)]]
            A['poly'] = rect(cx + sx * tB, cx + sx * legx, cy, cy + sy * tA)
            B['poly'] = rect(cx, cx + sx * tB, cy, cy + sy * legy)
            prod = {k: op.get(k) for k in ('name', 'url', 'image', 'price', 'color') if op.get(k)}
            for x in (A, B):
                x['product'] = prod; x['source'] = 'product: ' + (op.get('name') or op.get('url') or 'link')
                if op.get('height_in'): x['height_in'] = float(op['height_in'])
            return model
        if op.get('whole_group') and it.get('group'):
            # replace the whole set (e.g. both sectional pieces) with one product, centered where the set was
            # only pieces of the same kind make up the set (both sectional halves); a desk's chair stays
            members = [i for i in fl['items'] if i.get('group') == it['group'] and i.get('kind') == it.get('kind')]
            from .placement import item_geom
            b = unary_union([item_geom(i) for i in members]).bounds
            fl['items'] = [i for i in fl['items'] if i is it or i not in members]
            if not any(i.get('group') == it['group'] and i is not it for i in fl['items']): it.pop('group', None)
            if 'poly' in it: it['poly'] = [[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]]
        W, Dp = float(op['width_in']), float(op['depth_in'])
        if not (6 <= W <= 240 and 6 <= Dp <= 240): raise ValueError('product size looks wrong (expect 6 to 240 inches)')
        if 'center' in it:
            cx, cy = it['center']; it['r'] = round(max(W, Dp) / 2, 1)
        else:
            xs = [p[0] for p in it['poly']]; ys = [p[1] for p in it['poly']]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            # keep the facing: the 'width' runs along the side the piece faces from (its back / head), else its long side
            facing = it.get('back') or it.get('head') or it.get('front')
            along_x = facing in ('n', 's') if facing else (max(xs) - min(xs)) >= (max(ys) - min(ys))
            w2, d2 = (W / 2, Dp / 2) if along_x else (Dp / 2, W / 2)
            # pieces with a back (sofas, chairs, beds) stay against the same line: keep the back edge, not the center
            back = it.get('back') or it.get('head')
            if back == 'n': cy = max(ys) - d2
            elif back == 's': cy = min(ys) + d2
            elif back == 'e': cx = max(xs) - w2
            elif back == 'w': cx = min(xs) + w2
            if it['kind'] == 'car': w2, d2 = (max(W, Dp) / 2, min(W, Dp) / 2) if it.get('front') in ('e', 'w') else (min(W, Dp) / 2, max(W, Dp) / 2)
            it['poly'] = [[round(cx - w2, 1), round(cy - d2, 1)], [round(cx + w2, 1), round(cy - d2, 1)], [round(cx + w2, 1), round(cy + d2, 1)], [round(cx - w2, 1), round(cy + d2, 1)]]
        it['product'] = {k: op.get(k) for k in ('name', 'url', 'image', 'price', 'color') if op.get(k)}
        if op.get('height_in'): it['height_in'] = float(op['height_in'])
        it['source'] = 'product: ' + (op.get('name') or op.get('url') or 'link')
    elif kind == 'remove_item':
        ids = set(op.get('item_ids') or [op['item_id']])
        for i in fl.get('items', []):
            if i['id'] in ids and i.get('layer') != 'furniture': raise ValueError(f"{i['id']} is a built-in from the plan, not furniture")
        missing = ids - {i['id'] for i in fl.get('items', [])}
        if missing: raise ValueError(f'no furniture {sorted(missing)}')
        fl['items'] = [i for i in fl.get('items', []) if i['id'] not in ids]
        fl.setdefault('removed_items', []).extend(sorted(ids))
    elif kind == 'set_item_style':
        it = next((i for i in fl.get('items', []) if i['id'] == op['item_id'] and i.get('layer') == 'furniture'), None)
        if it is None: raise ValueError(f"no furniture {op['item_id']}")
        for k in ('style', 'top', 'base'):
            if op.get(k): it[k] = op[k]
    elif kind == 'set_builtin_style':
        it = next((i for i in fl.get('items', []) if i['id'] == op['item_id'] and i.get('layer') == 'builtin'), None)
        if it is None: raise ValueError(f"no built-in {op['item_id']}")
        for k in ('material', 'center_doors', 'art'):
            if op.get(k) is not None: it[k] = op[k]
    elif kind == 'add_builtin':
        it = dict(op['item']); it['layer'] = 'builtin'; it.setdefault('source', 'owner')
        if any(i['id'] == it['id'] for i in fl.get('items', [])): raise ValueError(f"item {it['id']} already exists")
        fl.setdefault('items', []).append(it)
        fl.setdefault('builtins', []).append({'id': it['id'], 'name': it.get('label') or it['kind'].replace('_', ' '), 'poly': it['poly']})
    elif kind == 'add_item':
        it = dict(op['item']); it['layer'] = 'furniture'; it.setdefault('source', 'owner')
        if any(i['id'] == it['id'] for i in fl.get('items', [])):
            if op.get('if_missing'): return model   # put it back only if it's gone
            raise ValueError(f"item {it['id']} already exists")
        fl.setdefault('items', []).append(it)
    elif kind == 'set_fixture':
        it = next((i for i in fl.get('items', []) if i['id'] == op['item_id']), None)
        if it is None: raise ValueError(f"no item {op['item_id']}")
        if it.get('layer') != 'fixture': raise ValueError(f"{op['item_id']} is not a built-in fixture")
        for k in ('kind', 'finish', 'glass'):
            if op.get(k): it[k] = op[k]
        if op.get('kind'): it['source'] = 'owner'
    elif kind == 'move_item':
        it = next((i for i in fl.get('items', []) if i['id'] == op['item_id']), None)
        if it is None: raise ValueError(f"no item {op['item_id']}")
        if it.get('layer') != 'furniture': raise ValueError('only furniture can be moved; built-ins come from the plan')
        if 'center' in it: cx, cy = it['center']
        else:
            xs = [p[0] for p in it['poly']]; ys = [p[1] for p in it['poly']]; cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        tx, ty = op['to'] if op.get('to') else (cx + op.get('by', [0, 0])[0], cy + op.get('by', [0, 0])[1])
        rot = int(op.get('rotate', 0)) % 360
        if it.get('group') and not op.get('_member'):
            # move the whole set (sectional pieces, desk + chair) together, about the main piece's center
            dx, dy = tx - cx, ty - cy
            for o in fl.get('items', []):
                if o is not it and o.get('group') == it['group']:
                    if 'center' in o:
                        ox, oy = o['center'][0] - cx, o['center'][1] - cy
                        for _ in range(rot // 90): ox, oy = -oy, ox
                        o['center'] = [round(tx + ox, 1), round(ty + oy, 1)]
                    else:
                        def mv2(p):
                            x, y = p[0] - cx, p[1] - cy
                            for _ in range(rot // 90): x, y = -y, x
                            return [round(tx + x, 1), round(ty + y, 1)]
                        o['poly'] = [mv2(p) for p in o['poly']]
        def mv(p):
            x, y = p[0] - cx, p[1] - cy
            for _ in range(rot // 90): x, y = -y, x
            return [round(tx + x, 1), round(ty + y, 1)]
        if 'center' in it: it['center'] = [round(tx, 1), round(ty, 1)]
        else: it['poly'] = [mv(p) for p in it['poly']]
        # a quarter turn (counter-clockwise, plan y up) also turns which side the back/headboard is on
        turn = {'n': 'w', 'w': 's', 's': 'e', 'e': 'n'}
        for o in [it] + ([x for x in fl.get('items', []) if x is not it and x.get('group') == it['group']] if it.get('group') and not op.get('_member') else []):
            for key in ('back', 'head'):
                if o.get(key) in turn:
                    for _ in range(rot // 90): o[key] = turn[o[key]]
    elif kind == 'note':
        fl.setdefault('notes', []).append({'at': op['at'], 'text': op['text']})
    else:
        raise ValueError(f'unknown op {kind}')
    return model

def apply_ops(model, ops, default_floor='f1'):
    m = copy.deepcopy(model)
    for op in ops:
        apply_op(m, op if 'floor' in op else {**op, 'floor': default_floor})
    return m

def wall_diff(before, after, fid='f1'):
    """Wall material removed / added between two models (for the red/green preview)."""
    A = walls_geom(floor(before, fid)); B = walls_geom(floor(after, fid))
    rem = [p for p in parts(A.difference(B)) if p.area > 2]
    add = [p for p in parts(B.difference(A)) if p.area > 2]
    from .geom import ring_of
    return {'removed': [ring_of(p) for p in rem], 'added': [ring_of(p) for p in add]}
