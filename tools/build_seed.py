import json, sys, re
sys.path.insert(0, '.')
from shapely.geometry import box, Point
from engine.model import outline_geom
raw = json.load(open('seed/house_raw.json')); fl = raw['floors'][0]
ROOMS = {'LIVING ROOM':'Living room','DINING ROOM':'Dining room','KITCHEN':'Kitchen','BAR':'Bar','PANTRY':'Pantry','MUDROOM':'Mudroom',
         'LAUNDRY':'Laundry','ENTRY':'Entry','2  BATH':'Bath','MASTER BEDROOM':'Master bedroom','MASTER BATHROOM':'Master bathroom',
         'LINEN':'Linen','OFFICE':'Office','CARPORT':'Carport','BACK DECK':'Back deck','COVERED':'Covered porch'}
rooms = []
for l in fl['labels']:
    if l['text'] in ROOMS:
        name = ROOMS[l['text']]
        ext = name in ('Carport', 'Back deck', 'Covered porch')
        rooms.append({'id': re.sub(r'\W+', '_', name.lower()), 'name': name, 'at': l['xy'], 'kind': 'exterior' if ext else 'interior',
                      'ceiling_in': 120, 'design_files': []})
mc = [l for l in fl['labels'] if l['text'] == 'MASTER']
if mc: rooms.append({'id': 'master_closet', 'name': 'Master closet', 'at': [mc[0]['xy'][0], mc[0]['xy'][1] - 4], 'kind': 'interior', 'ceiling_in': 120, 'design_files': []})
fl['rooms'] = rooms
# exterior areas from the verified footprints (rotated model coords + offset 277, 324.1)
o = (277, 324.1)
def bx(x0, y0, x1, y1): return [[x0+o[0], y0+o[1]], [x1+o[0], y0+o[1]], [x1+o[0], y1+o[1]], [x0+o[0], y1+o[1]]]
fl['exterior_areas'] = [{'id': 'carport', 'poly': bx(141, 216, 391, 455)}, {'id': 'porch', 'poly': bx(140, -135, 300, 100)}]
fl['notes'] = []; fl['deviations'] = []
keep_labels = [l for l in fl['labels'] if l['text'] in ('UP', 'GAS FIREPLACE', 'ART NICHE', 'BUILT-IN', 'BENCH', 'SKYLIGHT')]
fl['plan_text'] = keep_labels
del fl['labels']
raw['floors'] = [fl]
json.dump(raw, open('seed/house.json', 'w'), indent=1)
O = outline_geom(fl)
print('outline', [round(v) for v in O.bounds], round(O.area/144), 'sqft')
for r in rooms: print(r['id'], r['at'], O.contains(Point(r['at'])))
