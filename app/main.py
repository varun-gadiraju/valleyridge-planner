import json, os, threading
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from engine.model import derived
from engine.ops import apply_ops
from engine.verify import check
from . import store, corrector, sandbox_runner
from .context import stamped_lines

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# MCP connector for claude.ai, served at /mcp/<MCP_TOKEN> (the token keeps the URL private)
import contextlib
from .mcp_server import mcp
from mcp.server.transport_security import TransportSecuritySettings
import re as _re
MCP_TOKEN = _re.sub(r'[^A-Za-z0-9]', '', os.environ.get('MCP_TOKEN', ''))[:48]
if MCP_TOKEN:
    print(f"Claude connector URL: {(os.environ.get('RENDER_EXTERNAL_URL') or 'http://localhost:8000').rstrip('/')}/mcp/{MCP_TOKEN}", flush=True)
_mcp_app = mcp.streamable_http_app(streamable_http_path=f'/mcp/{MCP_TOKEN}', stateless_http=True, json_response=True,
                                   transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False)) if MCP_TOKEN else None

@contextlib.asynccontextmanager
async def lifespan(app):
    if _mcp_app is None:
        yield; return
    async with mcp.session_manager.run():
        yield

app = FastAPI(title='Valleyridge Planner', lifespan=lifespan)
if _mcp_app is not None:
    app.router.routes.extend(_mcp_app.routes)
store.init(json.load(open(os.path.join(ROOT, 'seed', 'house.json'))))

def _migrate_presentation():
    """Adds finishes (from the Material Specifications sheet), plan built-ins and placeholder furniture as one new,
    non-structural version, so existing installs pick it up without losing their history."""
    import copy
    from engine.guard import fingerprint
    v = store.latest(); m = copy.deepcopy(v['model'])
    pres = json.load(open(os.path.join(ROOT, 'seed', 'presentation.json')))
    if m.get('presentation', {}).get('version') == pres.get('version', 1) and m['floors'][0].get('items'): return
    before = fingerprint(v['model'])
    m['presentation'] = {k: pres[k] for k in ('source', 'finishes', 'materials', 'room_finish', 'room_specs', 'floor_areas', 'label_at')}
    m['presentation']['version'] = pres.get('version', 1)
    fl0 = m['floors'][0]; old = fl0.get('items') or []
    if not old:
        fl0['items'] = pres['items']
    else:
        # keep furniture as the owner left it (moves, replacements, removals); refresh plan built-ins from the seed
        removed = set(fl0.get('removed_items', [])); have = {i['id'] for i in old}
        keep = [i for i in old if i.get('layer') == 'furniture']
        fl0['items'] = [i for i in pres['items'] if i.get('layer') != 'furniture'] + keep + \
                       [i for i in pres['items'] if i.get('layer') == 'furniture' and i['id'] not in have and i['id'] not in removed]
    assert fingerprint(m) == before, 'presentation data must not change structure'
    store.add_version(m, v['id'], 'system', 'Finishes from the Material Specifications sheet, built-ins from the stamped plan, placeholder furniture', [{'op': 'set_presentation'}], None)
_migrate_presentation()

def _migrate_second_floor():
    """Adds the second floor (walls, doors, windows, stairs and rooms from the model + stamped A2.1; finishes from the
    spec sheet; fixtures traced from A2.1; placeholder furniture) as one new version. Also merges any new finish data."""
    import copy
    from engine.guard import fingerprint
    v = store.latest(); m = copy.deepcopy(v['model'])
    pres = json.load(open(os.path.join(ROOT, 'seed', 'presentation.json')))
    changed = []
    P = m.setdefault('presentation', {})
    for k in ('finishes', 'materials', 'room_finish', 'room_specs', 'floor_areas', 'label_at'):
        cur = P.setdefault(k, {})
        # spec-sheet text is never edited in the app, so it always follows the seed; everything else only gains new keys
        new = {kk: vv for kk, vv in pres.get(k, {}).items() if kk not in cur or (k == 'room_specs' and cur[kk] != vv)}
        if new: cur.update(new); changed.append(k)
    if not any(f['id'] == 'f2' for f in m['floors']):
        f2 = json.load(open(os.path.join(ROOT, 'seed', 'floor_f2.json')))
        f2['items'] = pres.get('items_f2', [])
        m['floors'].append(f2); changed.append('second floor')
    if not changed: return
    before = fingerprint(v['model'], 'f1')
    assert fingerprint(m, 'f1') == before, 'adding the second floor must not change the first floor'
    store.add_version(m, v['id'], 'system', 'Second floor added from the model + stamped A2.1, with finishes from the spec sheet and placeholder furniture' if 'second floor' in changed else 'Finish data updated from the spec sheet', [{'op': 'add_floor' if 'second floor' in changed else 'set_presentation'}], None)
_migrate_second_floor()

def _apply_owner_changes():
    """Corrections the owner gave directly (not through the markup flow). Each runs through the same engine, structure
    guard and stamped-plan check, is recorded as an approved deviation when it differs from the plan, and gets its own
    version in History. Applied once each."""
    import copy
    from engine.ops import apply_ops
    from engine.guard import check_scope
    from engine.model import floor as _floor
    for ch in json.load(open(os.path.join(ROOT, 'seed', 'owner_changes.json'))):
        v = store.latest(); m = v['model']
        if ch['id'] in m.get('applied_changes', []): continue
        try:
            new = apply_ops(m, ch['ops'])
        except Exception as e:
            print('owner change skipped', ch['id'], e); continue
        g = check_scope(m, new, ch['ops'], ch['region'], ch.get('floor', 'f1'))
        if not g['ok']: print('owner change rejected by guard', ch['id'], g['violations']); continue
        lines = stamped_lines(); fid = ch.get('floor', 'f1')
        b = check(m, lines, fid, ch['region']); a = check(new, lines, fid, ch['region'])
        if len(a['missing']) + len(a['extra']) > len(b['missing']) + len(b['extra']):
            _floor(new, fid).setdefault('deviations', []).append({'region': ch['region'], 'reason': ch['reason'], 'approved_by': 'owner'})
        new['applied_changes'] = m.get('applied_changes', []) + [ch['id']]
        full = check(new, lines, fid)
        store.add_version(new, v['id'], 'owner', ch['reason'], ch['ops'], {'missing': len(full['missing']), 'extra': len(full['extra'])})
_apply_owner_changes()
WORKFLOW = os.environ.get('WORKFLOW_SLUG')  # e.g. "vrp-workflows"

class MarkupIn(BaseModel):
    floor: str = 'f1'
    region: list
    text: str
    author: str = 'owner'

@app.get('/api/status')
def status():
    v = store.latest()
    return {'version': v['id'], 'agent_backend': corrector.backend_name(), 'mcp': bool(MCP_TOKEN), 'workflows': bool(WORKFLOW and os.environ.get('RENDER_API_KEY')), 'sandbox_verify': sandbox_runner.configured()}

@app.get('/api/plan')
def plan(floor: str = 'f1', version: int | None = None):
    v = store.get_version(version) if version else store.latest()
    d = derived(v['model'], floor); d['version'] = v['id']
    return d

@app.get('/api/check')
def plan_check(floor: str = 'f1'):
    v = store.latest(); r = check(v['model'], stamped_lines(), floor)
    return {'version': v['id'], **r}

@app.get('/api/floors')
def floors():
    return [{'id': f['id'], 'name': f['name'], 'elevation_in': f.get('elevation_in', 0)} for f in store.latest()['model']['floors']]

@app.get('/api/layout-check')
def layout_check(floor: str = 'f1'):
    from engine import placement
    return placement.check(store.latest()['model'], floor)

@app.get('/api/history')
def history():
    return store.history()

@app.get('/api/markups')
def markups():
    return store.list_markups()

def _dispatch(mid):
    if WORKFLOW and os.environ.get('RENDER_API_KEY'):
        try:
            from render import Render
            run = Render().workflows.start_task(f'{WORKFLOW}/correct_markup', [mid])
            store.append_log(mid, f'started Render Workflow run {getattr(run, "id", "")}')
            return
        except Exception as e:
            store.append_log(mid, f'workflow dispatch failed ({e}); running in the web service')
    threading.Thread(target=lambda: _safe(mid), daemon=True).start()

def _safe(mid):
    try: corrector.propose(mid)
    except Exception: pass

@app.post('/api/markups')
def create_markup(m: MarkupIn):
    if len(m.region) < 3 or not m.text.strip(): raise HTTPException(400, 'Circle an area and describe it')
    mid = store.create_markup(m.floor, m.region, m.text.strip(), m.author)
    _dispatch(mid)
    return store.get_markup(mid)

class ReplaceIn(BaseModel):
    url: str
    width_in: float | None = None
    depth_in: float | None = None
    height_in: float | None = None
    whole_group: bool = False

@app.post('/api/items/{item_id}/replace')
def replace_item(item_id: str, r: ReplaceIn):
    """Swap a piece of furniture for a product from a link, at the same spot and facing. Plain code, no AI."""
    from .products import read_product
    from engine.placement import item_geom
    from engine.geom import ring_of
    m = store.latest()['model']
    fl_ = next((f for f in m['floors'] if any(i['id'] == item_id for i in f.get('items', []))), m['floors'][0])
    it = next((i for i in fl_.get('items', []) if i['id'] == item_id), None)
    if not it or it.get('layer') != 'furniture': raise HTTPException(404, 'No furniture with that id')
    info = read_product(r.url)
    for k in ('width_in', 'depth_in', 'height_in'):
        if getattr(r, k): info[k] = getattr(r, k)
    # Smallest believable overall size for each kind of piece. A page that only lists a part (an arm, a drawer)
    # gets caught here and you are asked for the overall size, instead of failing later in the sandbox.
    MIN = {'sofa': (48, 24), 'bed': (36, 60), 'table': (24, 24), 'desk': (30, 18), 'rug': (24, 24), 'armchair': (20, 20), 'pool_table': (60, 36)}.get(it['kind'], (6, 6))
    w_, d_ = info.get('width_in'), info.get('depth_in')
    if w_ and d_ and not r.width_in and (max(w_, d_) < max(MIN) or min(w_, d_) < min(MIN) or max(w_, d_) > 240):
        info['warning'] = f'The page lists {w_:g}" x {d_:g}", which looks like a part of the piece, not the whole thing. Enter the overall size.'
        info.pop('width_in', None); info.pop('depth_in', None)
    if not info.get('width_in') or not info.get('depth_in'):
        return JSONResponse({'need_dimensions': True, 'product': info,
                             'message': info.get('warning') or info.get('error') or "Couldn't find the overall size on that page (some stores load it after the page opens). Enter width and depth in inches."}, status_code=422)
    if not (6 <= info['width_in'] <= 240 and 6 <= info['depth_in'] <= 240):
        return JSONResponse({'need_dimensions': True, 'product': info, 'message': 'Width and depth should be in inches, between 6 and 240.'}, status_code=422)
    op = {'op': 'replace_item', 'floor': fl_['id'], 'item_id': item_id, 'whole_group': r.whole_group, **{k: info.get(k) for k in ('name', 'url', 'image', 'price', 'width_in', 'depth_in', 'height_in') if info.get(k)}}
    region = ring_of(item_geom(it).buffer(max(info['width_in'], info['depth_in'])))
    name = info.get('name') or 'the linked product'
    mid = store.create_markup(fl_['id'], region, f"Replace {it['kind'].replace('_', ' ')} with {name}", 'owner')
    def run():
        try: corrector.propose(mid, given={'summary': f"Replace the {it['kind'].replace('_', ' ')} with {name} ({info['width_in']:g}\" W x {info['depth_in']:g}\" D), same spot and facing.", 'ops': [op], 'questions': []}, given_backend='product link (code)')
        except Exception: pass
    threading.Thread(target=run, daemon=True).start()
    return store.get_markup(mid)

class MoveIn(BaseModel):
    floor: str = 'f1'
    by: list[float] | None = None
    rotate: int = 0

@app.post('/api/items/{item_id}/move')
def move_item(item_id: str, r: MoveIn):
    """Drag or turn a piece in the Presentation view. Plain code: the move goes through the same edit engine, the
    structure guard (nothing but furniture may change) and the layout check; if it passes it is saved as a version."""
    from engine.ops import apply_ops
    from engine.guard import check_scope
    from engine.placement import check as layout_check, item_geom
    from engine.geom import ring_of
    v = store.latest(); m = v['model']
    fl_ = next((f for f in m['floors'] if f['id'] == r.floor), None)
    it = next((i for i in (fl_ or {}).get('items', []) if i['id'] == item_id), None)
    if not it or it.get('layer') != 'furniture': raise HTTPException(404, 'No furniture with that id')
    rot = r.rotate % 360
    if rot % 90: raise HTTPException(422, 'Turns are in 90 degree steps')
    by = [round(x, 1) for x in (r.by or [0, 0])]
    if not rot and abs(by[0]) < 0.5 and abs(by[1]) < 0.5: return {'ok': True, 'unchanged': True}
    op = {'op': 'move_item', 'floor': r.floor, 'item_id': item_id, 'by': by, **({'rotate': rot} if rot else {})}
    try: new = apply_ops(m, [op], r.floor)
    except ValueError as e: raise HTTPException(422, str(e))
    moved = {item_id} | ({i['id'] for i in fl_['items'] if it.get('group') and i.get('group') == it['group']})
    region = ring_of(item_geom(it).buffer(200))
    g = check_scope(m, new, [op], region, r.floor)
    if not g['ok']: return JSONResponse({'ok': False, 'message': 'Rejected: ' + '; '.join(g['violations'])}, status_code=422)
    before = {(x['item'], x['rule']) for x in layout_check(m, r.floor)['violations']}
    bad = [x for x in layout_check(new, r.floor)['violations'] if x['item'] in moved and (x['item'], x['rule']) not in before]
    if bad: return JSONResponse({'ok': False, 'message': "Can't put it there: " + '; '.join(sorted({x['rule'] for x in bad})), 'violations': bad}, status_code=422)
    name = it['kind'].replace('_', ' ')
    what = ' and '.join(w for w in [f'moved {round((by[0] ** 2 + by[1] ** 2) ** 0.5)}"' if any(by) else '', f'turned {rot}°' if rot else ''] if w)
    store.add_version(new, v['id'], 'owner', f'{name[0].upper() + name[1:]} {what} (dragged in Presentation)', [op], None)
    return {'ok': True, 'version': store.latest()['id']}

@app.get('/api/markups/{mid}')
def get_markup(mid: str):
    m = store.get_markup(mid)
    if not m: raise HTTPException(404)
    return m

@app.get('/api/markups/{mid}/preview')
def preview(mid: str):
    m = store.get_markup(mid)
    if not m or not m['proposal']: raise HTTPException(404)
    after = apply_ops(store.latest()['model'], m['proposal']['ops'], m['floor'])
    return derived(after, m['floor'])

@app.post('/api/markups/{mid}/accept')
def accept(mid: str):
    m = store.get_markup(mid)
    if not m or m['status'] != 'proposed': raise HTTPException(400, 'Nothing to accept')
    try:
        return {'version': corrector.accept(mid)}
    except ValueError as e:
        raise HTTPException(409, str(e))

@app.post('/api/markups/{mid}/reject')
def reject(mid: str):
    store.update_markup(mid, status='rejected'); store.append_log(mid, 'rejected by owner')
    return {'ok': True}

@app.get('/seed/{name}')
def seed_file(name: str):
    if name not in ('stamped_f1.png', 'stamped_f2.png'): raise HTTPException(404)
    return FileResponse(os.path.join(ROOT, 'seed', name))

# Every deploy gets a new asset version, and browsers must re-check the page and scripts, so a phone that cached the
# last build never runs an old app.js against the new page (that left new buttons with no handlers).
import hashlib
from fastapi.responses import HTMLResponse
_STATIC = os.path.join(ROOT, 'static')
ASSET_V = os.environ.get('RENDER_GIT_COMMIT', '')[:10] or hashlib.sha1(b''.join(open(os.path.join(_STATIC, f), 'rb').read() for f in sorted(os.listdir(_STATIC)) if f.endswith(('.js', '.css', '.html')))).hexdigest()[:10]

@app.get('/', include_in_schema=False)
@app.get('/index.html', include_in_schema=False)
def index():
    html = open(os.path.join(_STATIC, 'index.html')).read().replace('__V__', ASSET_V)
    return HTMLResponse(html, headers={'Cache-Control': 'no-cache'})

@app.middleware('http')
async def _no_stale_assets(request, call_next):
    r = await call_next(request)
    if request.url.path.endswith(('.js', '.css')) and not request.url.path.startswith('/vendor/'): r.headers['Cache-Control'] = 'no-cache'
    return r

app.mount('/', StaticFiles(directory=os.path.join(ROOT, 'static'), html=True), name='static')
