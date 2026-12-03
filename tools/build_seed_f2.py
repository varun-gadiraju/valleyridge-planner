import json, re, sys
sys.path.insert(0, '.')
from shapely.geometry import Point
raw = json.load(open('seed/house_raw_f2.json')); fl = raw['floors'][0]
NAMES = [('BEDROOM 3', 'bedroom_3', 'Bedroom 3'), ('BEDROOM 4', 'bedroom_4', 'Bedroom 4'), ('BEDROOM 5', 'bedroom_5', 'Bedroom 5'),
         ('FAMILY RM', 'family_room', 'Family room'), ('LINEN', 'linen_2', 'Linen'), ('HVAC', 'hvac', 'HVAC'), ('UNCOVERED', 'patio_2', 'Uncovered patio')]
rooms = []
def add(rid, name, xy, kind='interior'):
    rooms.append({'id': rid, 'name': name, 'at': xy, 'kind': kind, 'ceiling_in': 120, 'design_files': []})
for l in fl['labels']:
    for key, rid, name in NAMES:
        if l['text'] == key and not any(r['id'] == rid for r in rooms):
            add(rid, name, [l['xy'][0], l['xy'][1] - (4 if key == 'UNCOVERED' else 0)], 'exterior' if rid == 'patio_2' else 'interior')
baths = sorted([l for l in fl['labels'] if l['text'] == 'BATHRM'], key=lambda l: -l['xy'][1])
# A2.1 bath labels mapped to the spec sheet's names by position (assumed): north = Bath 4 (kid's), middle = Hallway bath 3, south = Bath 5
for l, (rid, name) in zip(baths, [('bath_4', "Bath 4 (kids')"), ('bath_3', 'Hall bath 3'), ('bath_5', 'Bath 5')]):
    add(rid, name, l['xy'])
for i, l in enumerate(sorted([l for l in fl['labels'] if l['text'] == 'CLOSET'], key=lambda l: (-l['xy'][1], l['xy'][0]))):
    add(f'closet_2_{i+1}', 'Closet', l['xy'])
dn = next((l for l in fl['labels'] if l['text'] == 'DN'), None)
if dn: add('stair_hall', 'Stair hall', [dn['xy'][0] + 20, dn['xy'][1] + 40])
fl['rooms'] = rooms
fl['exterior_areas'] = []; fl['notes'] = []; fl['deviations'] = []
fl['plan_text'] = [l for l in fl['labels'] if l['text'] in ('DN',)]
del fl['labels']
json.dump(fl, open('seed/floor_f2.json', 'w'), indent=1)
print([(r['id'], r['at']) for r in rooms])
