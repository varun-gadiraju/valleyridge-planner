import json, sys
sys.path.insert(0, '.')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Arc
from PIL import Image
from engine.model import derived
from engine.verify import check
m = json.load(open(sys.argv[1])); lines = json.load(open('seed/stamped_wall_lines.json'))
D = derived(m); V = check(m, lines)
fig, ax = plt.subplots(figsize=(14, 16))
u = D['underlay']
if len(sys.argv) > 3:
    ax.imshow(Image.open('seed/' + u['image']), extent=[u['x0'], u['x1'], u['y_bottom'], u['y_top']], alpha=.45)
import random
for r in D['rooms']:
    for reg in r['regions']:
        ax.add_patch(MP(reg['ring'], fc=(random.random(), random.random(), random.random(), .15), ec='none'))
    ax.text(*r['at'], f"{r['name']}\n{r.get('area_sqft')} sf", ha='center', fontsize=7)
for w in D['walls']: ax.add_patch(MP(w['ring'], fc='white', ec='#222', lw=.8))
for d in D['doors']:
    ax.plot(*zip(d['hinge'], d['open']), c='#333', lw=.8); ax.plot(*zip(d['hinge'], d['closed']), c='orange', lw=.5)
for w in D['windows']: ax.plot(*zip(w['a'], w['b']), c='#3a8dde', lw=2)
for p in V['missing']: ax.add_patch(MP(p['ring'], fc='blue', alpha=.7))
for p in V['extra']: ax.add_patch(MP(p['ring'], fc='lime', alpha=.7))
b = D['bounds']; ax.set_xlim(b[0]-60, b[2]+60); ax.set_ylim(b[1]-60, b[3]+60); ax.set_aspect('equal')
fig.savefig(sys.argv[2], dpi=70, bbox_inches='tight')
print('missing', [(p['center'], p['area_sqin']) for p in V['missing']]); print('extra', [(p['center'], p['area_sqin']) for p in V['extra']])
