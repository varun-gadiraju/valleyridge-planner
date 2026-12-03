"""Builds what the correction agent sees: model summary near the circled region + a crop of the stamped plan."""
import io, json, base64, os
from PIL import Image
from shapely.geometry import Polygon
from engine.model import summary, floor
from engine.verify import check

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = os.path.join(ROOT, 'seed')

def stamped_lines():
    out = json.load(open(os.path.join(SEED, 'stamped_wall_lines.json')))
    f2 = os.path.join(SEED, 'stamped_wall_lines_f2.json')
    if os.path.exists(f2): out.update(json.load(open(f2)))
    return out

def plan_crop_png(model, markup, margin=96, out_px=900):
    fl = floor(model, markup.get('floor', 'f1'))
    u = fl.get('underlay')
    if not u: return None
    img = Image.open(os.path.join(SEED, u['image']))
    W, H = img.size
    x0, y0, x1, y1 = Polygon(markup['region']).bounds
    x0 -= margin; y0 -= margin; x1 += margin; y1 += margin
    sx = W / (u['x1'] - u['x0']); sy = H / (u['y_top'] - u['y_bottom'])
    box = (int(max(0, (x0 - u['x0']) * sx)), int(max(0, (u['y_top'] - y1) * sy)), int(min(W, (x1 - u['x0']) * sx)), int(min(H, (u['y_top'] - y0) * sy)))
    crop = img.crop(box).convert('RGB')
    crop.thumbnail((out_px, out_px))
    buf = io.BytesIO(); crop.save(buf, 'PNG')
    return buf.getvalue(), {'plan_x0': round(x0), 'plan_y_top': round(y1), 'plan_x1': round(x1), 'plan_y_bottom': round(y0), 'px': crop.size}

def agent_context(model, markup, lines=None):
    lines = lines or stamped_lines()
    fid = markup.get('floor', 'f1')
    v = check(model, lines, fid, markup['region'])
    return {'model_near_region': summary(model, fid, markup['region']),
            'plan_check_in_region': {'missing_from_model': [m['center'] for m in v['missing']], 'extra_in_model': [m['center'] for m in v['extra']]}}
