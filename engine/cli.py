"""Command line used by the correction agent inside its sandbox.

  python3 -m engine.cli context            # the markup, the region, and what the model has there
  python3 -m engine.cli schema             # the edit ops you can propose
  python3 -m engine.cli preview ops.json   # apply ops to a copy; report wall changes and the stamped-plan check
"""
import json, sys, os
from .model import summary
from .ops import apply_ops, OP_SCHEMA, wall_diff
from .verify import check
from .guard import check_scope

WS = os.environ.get('VRP_WORKSPACE', '/workspace')

def _load():
    model = json.load(open(f'{WS}/context/model.json'))
    markup = json.load(open(f'{WS}/context/markup.json'))
    lines = json.load(open(f'{WS}/context/stamped_wall_lines.json'))
    return model, markup, lines

def preview(model, markup, lines, ops):
    region = markup['region']
    before = check(model, lines, markup.get('floor', 'f1'), region)
    try:
        after_model = apply_ops(model, ops, markup.get('floor', 'f1'))
    except Exception as e:
        return {'error': str(e)}
    after = check(after_model, lines, markup.get('floor', 'f1'), region)
    d = wall_diff(model, after_model, markup.get('floor', 'f1'))
    g = check_scope(model, after_model, ops, region, markup.get('floor', 'f1'))
    return {'structure_guard': {'ok': g['ok'], 'violations': g['violations']},'wall_pieces_removed': len(d['removed']), 'wall_pieces_added': len(d['added']),
            'plan_check_before': {'missing': len(before['missing']), 'extra': len(before['extra'])},
            'plan_check_after': {'missing': [m['center'] for m in after['missing']], 'extra': [m['center'] for m in after['extra']]},
            'conflicts_with_stamped_plan': len(after['missing']) + len(after['extra']) > len(before['missing']) + len(before['extra'])}

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'context'
    model, markup, lines = _load()
    if cmd == 'context':
        print(json.dumps({'markup': markup, 'model_near_region': summary(model, markup.get('floor', 'f1'), markup['region']),
                          'plan_check_in_region': {k: v for k, v in check(model, lines, markup.get('floor', 'f1'), markup['region']).items() if k in ('missing', 'extra')}}, indent=1, default=str))
    elif cmd == 'verify':
        ops = json.load(open(sys.argv[2]))
        fid = markup.get('floor', 'f1')
        after = apply_ops(model, ops, markup.get('floor', 'f1'))
        region_before = check(model, lines, fid, markup['region']); region_after = check(after, lines, fid, markup['region'])
        full = check(after, lines, fid)
        guard = check_scope(model, after, ops, markup['region'], fid)
        print(json.dumps({'model': after, 'diff': wall_diff(model, after, fid), 'guard': guard,
                          'plan_check': {'before': {'missing': len(region_before['missing']), 'extra': len(region_before['extra'])},
                                         'after': {'missing': len(region_after['missing']), 'extra': len(region_after['extra'])}},
                          'full_check': {'missing': len(full['missing']), 'extra': len(full['extra'])}}))
    elif cmd == 'schema':
        print(json.dumps(OP_SCHEMA, indent=1))
    elif cmd == 'preview':
        ops = json.load(open(sys.argv[2]))
        ops = ops.get('ops', ops) if isinstance(ops, dict) else ops
        print(json.dumps(preview(model, markup, lines, ops), indent=1))
    else:
        print(__doc__)

if __name__ == '__main__':
    main()
