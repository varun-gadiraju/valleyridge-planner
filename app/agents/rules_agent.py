"""No-API fallback: understands a few common phrasings so the markup flow works without keys."""
import re
from shapely.geometry import Polygon, Point
from engine.model import floor

def run(model, markup, log, previewer=None):
    t = markup['text'].lower(); R = Polygon(markup['region']); c = [round(R.centroid.x, 1), round(R.centroid.y, 1)]
    fl = floor(model, markup.get('floor', 'f1'))
    num = re.search(r'(\d+(?:\.\d+)?)\s*(?:in\b|inch|"|”)', t) or re.search(r'(\d+)\s*(?:wide)', t)
    ft = re.search(r"(\d+)\s*(?:ft|feet|foot|')", t)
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
        a, b = _long_axis(R)
        return {'summary': f'Add a wall along the circled area ({round(Point(a).distance(Point(b)))}" long).',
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
