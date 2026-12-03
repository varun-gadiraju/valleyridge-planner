"""MCP connector for the Valleyridge Planner.

Add this app as a custom connector in claude.ai (URL: <app>/mcp/<MCP_TOKEN>) and chat with Claude about the house on
your Claude subscription. Claude reads the model and writes the edit; the app runs it in a Render Sandbox, checks it with
the structure guard and the stamped-plan check, and saves it as a proposal you accept or reject in the app. Nothing is
saved until it is accepted, and nothing outside the stated area can change."""
import json, os
from mcp.server.mcpserver import MCPServer
from shapely.geometry import Point, LineString, MultiPoint
from shapely.ops import unary_union
from engine.model import derived, summary, door_list, room_regions, floor
from engine.ops import OP_SCHEMA
from engine.geom import poly, seg_box, ring_of, parts
from engine.placement import item_geom
from . import store, corrector

APP_URL = os.environ.get('APP_URL') or os.environ.get('RENDER_EXTERNAL_URL') or 'http://localhost:8000'

mcp = MCPServer(
    name='Valleyridge Planner',
    instructions=(
        "You are editing the measured model of the house at 1500 Valleyridge Drive (first floor). Coordinates are plan "
        "inches: x grows to the right of the plan, y grows toward the top. Start with `overview`, then `list_doors`, "
        "`list_furniture` or `describe_area` to find what the owner means. Express every change as edit ops "
        "(`edit_schema`) and submit them with `propose_change`. The app verifies the proposal in a Render Sandbox: a "
        "deterministic structure guard rejects anything that changes geometry outside the stated area, and furniture "
        "must pass the layout check. Use the smallest set of ops; never touch things the owner did not ask about. "
        "Tell the owner the preview link and let them accept in the app, or call `accept_proposal` only when they say so."))

def _model():
    return store.latest()['model']

@mcp.tool(description='Rooms, finishes, counts and the current version of the house model. Call this first.')
def overview() -> dict:
    v = store.latest(); m = v['model']
    pres = m.get('presentation') or {}
    out = {'version': v['id'], 'house': m['project']['name'], 'units': 'inches', 'app': APP_URL, 'floors': []}
    for f in m['floors']:
        D = derived(m, f['id'])
        out['floors'].append({'floor_id': f['id'], 'name': f['name'], 'plan_bounds': [round(x) for x in D['bounds']],
            'doors': len(D['doors']), 'windows': len(D['windows']), 'furniture': sum(1 for i in D['items'] if i.get('layer') == 'furniture'),
            'rooms': [{'id': r['id'], 'name': r['name'], 'kind': r['kind'], 'area_sqft': r['area_sqft'], 'ceiling_in': r.get('ceiling_in'), 'label_at': r['at'],
                       'floor_finish': (pres.get('finishes', {}).get(pres.get('room_finish', {}).get(r['id']), {}) or {}).get('label')} for r in D['rooms']]})
    return out
    rooms = [{'id': r['id'], 'name': r['name'], 'kind': r['kind'], 'area_sqft': r['area_sqft'], 'ceiling_in': r.get('ceiling_in'),
              'label_at': r['at'], 'floor_finish': (pres.get('finishes', {}).get(pres.get('room_finish', {}).get(r['id']), {}) or {}).get('label')} for r in D['rooms']]
    return {'version': v['id'], 'house': m['project']['name'], 'units': 'inches', 'plan_bounds': [round(x) for x in D['bounds']],
            'rooms': rooms, 'doors': len(D['doors']), 'windows': len(D['windows']), 'furniture': sum(1 for i in D['items'] if i.get('layer') == 'furniture'),
            'app': APP_URL}

@mcp.tool(description='Every door with its id, type (swing/pocket/barn/double), width and the rooms on each side.')
def list_doors(floor_id: str = 'f1') -> dict:
    return {'doors': door_list(_model(), floor_id)}

@mcp.tool(description='Furniture pieces with id, kind, room, center and whether it is placeholder or from the plan.')
def list_furniture(floor_id: str = 'f1') -> dict:
    m = _model(); fl = floor(m, floor_id); regs = room_regions(fl); names = {r['id']: r['name'] for r in fl['rooms']}
    out = []
    for it in fl.get('items', []):
        if it.get('layer') != 'furniture': continue
        c = item_geom(it).centroid
        rid = next((k for k, g in regs.items() if g.buffer(2).contains(c)), None)
        out.append({'id': it['id'], 'kind': it['kind'], 'room': names.get(rid), 'center': [round(c.x), round(c.y)],
                    'size_in': [round(v) for v in item_geom(it).bounds], 'group': it.get('group'), 'source': it.get('source')})
    return {'furniture': out}

@mcp.tool(description='What the model has (walls, doors, windows, rooms) inside a circle around a point.')
def describe_area(x: float, y: float, radius_in: float = 60, floor_id: str = 'f1') -> dict:
    region = ring_of(Point(x, y).buffer(radius_in, 16))
    return summary(_model(), floor_id, region)

@mcp.tool(description='The edit ops you can submit with propose_change, with their parameters.')
def edit_schema() -> dict:
    return OP_SCHEMA

@mcp.tool(description='Open markups the owner circled in the app (region + their note), to work on by id.')
def list_markups(status: str | None = None) -> dict:
    ms = store.list_markups()
    return {'markups': [{'id': x['id'], 'text': x['text'], 'region': x['region'], 'status': x['status'], 'created_at': x['created_at']}
            for x in ms if status is None or x['status'] == status][:20]}

def _region_for(m, ops, room_id=None, fid='f1'):
    """The area a change is allowed to touch. A named room is used as-is (ops reaching outside it are rejected by the
    guard); only when no room or region is given is the area derived from the ops themselves."""
    fl = floor(m, fid); geoms = []
    if room_id:
        g = room_regions(fl).get(room_id)
        if g is None: raise ValueError(f'no room {room_id}')
        return ring_of(max(parts(g.buffer(6)), key=lambda p: p.area))
    for o in ops:
        k = o['op']
        if k in ('remove_walls', 'remove_openings'): geoms.append(poly(o['region']))
        elif k == 'add_wall': geoms.append(seg_box(o['from'], o['to'], float(o.get('thickness', 4.5))))
        elif k in ('add_door', 'add_window'): geoms.append(Point(o['at']).buffer(float(o.get('width', 36)) / 2 + 12))
        elif k == 'set_door_type':
            d = next((d for d in fl['doors'] if d['id'] == o['door_id']), None)
            if d: geoms.append(LineString([d['hinge'], d['closed']]).buffer(12))
        elif k == 'move_item':
            it = next((i for i in fl.get('items', []) if i['id'] == o['item_id']), None)
            if it:
                g = item_geom(it); geoms.append(g)
                if o.get('to'): geoms.append(Point(o['to']).buffer(max(g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1])))
        elif k in ('set_room', 'note') and o.get('at'): geoms.append(Point(o['at']).buffer(24))
    if not geoms: raise ValueError('Could not tell where this change happens; pass room_id or region')
    u = unary_union(geoms).convex_hull.buffer(6)
    return ring_of(max(parts(u), key=lambda p: p.area) if u.geom_type != 'Polygon' else u)

@mcp.tool(description=(
    'Submit edit ops for the owner to review. The app runs them in a Render Sandbox, applies the structure guard '
    '(nothing outside the area may change) and the stamped-plan and layout checks, and returns the result plus a '
    'preview link. Pass floor_id (f1 or f2) for second-floor changes. '
    'preview link. Pass markup_id to answer a markup the owner circled in the app; otherwise pass room_id or region '
    '(polygon in plan inches), or let the app derive the area from the ops.'))
def propose_change(summary: str, ops: list[dict], markup_id: str | None = None, room_id: str | None = None, floor_id: str = 'f1',
                   region: list | None = None, questions: list[str] | None = None, note_for_history: str | None = None) -> dict:
    m = _model()
    if markup_id:
        mk = store.get_markup(markup_id)
        if not mk: return {'error': f'no markup {markup_id}'}
        mid = markup_id
    else:
        reg = region or _region_for(m, ops, room_id, floor_id)
        mid = store.create_markup(floor_id, reg, note_for_history or summary, 'owner via Claude (claude.ai)')
    try:
        p = corrector.propose(mid, given={'summary': summary, 'ops': ops, 'questions': questions or []}, given_backend='Claude (claude.ai, your subscription)')
    except Exception as e:
        mk = store.get_markup(mid)
        return {'markup_id': mid, 'status': 'rejected', 'reason': str(e), 'log': mk['log'][-6:] if mk else []}
    return {'markup_id': mid, 'status': 'proposed', 'summary': p['summary'], 'verified_in': p.get('verified_in'),
            'structure_guard': p.get('guard'), 'plan_check': p['plan_check'], 'differs_from_stamped_plan': p['conflicts_with_stamped_plan'],
            'walls_removed': len(p['diff']['removed']), 'walls_added': len(p['diff']['added']),
            'preview': f'{APP_URL}/?markup={mid}', 'next': 'Ask the owner to review the preview and accept it in the app, or call accept_proposal if they say so.'}

@mcp.tool(description=(
    'Replace a piece of furniture with a real product, at the exact spot and facing of the current piece. Read the '
    'product page yourself and pass its width and depth in inches (side to side, front to back); the app checks the '
    'layout and returns a preview link. Use whole_group to replace a set (e.g. a two-piece sectional) with one product.'))
def replace_furniture(item_id: str, product_url: str, name: str, width_in: float, depth_in: float, height_in: float | None = None,
                      image_url: str | None = None, price: str | None = None, whole_group: bool = False) -> dict:
    m = _model(); fl_ = next((f for f in m['floors'] if any(i['id'] == item_id for i in f.get('items', []))), None)
    it = next((i for i in fl_.get('items', []) if i['id'] == item_id), None) if fl_ else None
    if not it: return {'error': f'no furniture {item_id}; see list_furniture'}
    op = {'op': 'replace_item', 'item_id': item_id, 'name': name, 'url': product_url, 'width_in': width_in, 'depth_in': depth_in,
          'whole_group': whole_group, **({'height_in': height_in} if height_in else {}), **({'image': image_url} if image_url else {}), **({'price': price} if price else {})}
    region = ring_of(item_geom(it).buffer(max(width_in, depth_in)))
    return propose_change(summary=f"Replace the {it['kind'].replace('_', ' ')} with {name} ({width_in:g}\" W x {depth_in:g}\" D), same spot and facing.",
                          ops=[op], region=region, floor_id=fl_['id'], note_for_history=f'Replace {item_id} with {name}')

@mcp.tool(description='Accept a verified proposal (only when the owner says so). Saves a new version.')
def accept_proposal(markup_id: str) -> dict:
    try:
        return {'version': corrector.accept(markup_id), 'app': APP_URL}
    except Exception as e:
        return {'error': str(e)}

@mcp.tool(description='Reject a proposal.')
def reject_proposal(markup_id: str) -> dict:
    store.update_markup(markup_id, status='rejected'); store.append_log(markup_id, 'rejected via claude.ai')
    return {'ok': True}

@mcp.tool(description='Recent versions of the model: who changed what and why.')
def history(limit: int = 10) -> dict:
    return {'versions': store.history()[:limit]}
