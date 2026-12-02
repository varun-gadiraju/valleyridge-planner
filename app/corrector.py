"""The correction pipeline: owner markup -> agent proposal -> engine validation -> owner accepts -> new version.
Runs as a Render Workflow task when one is configured, otherwise in a background thread of the web service."""
import os, traceback
from engine.ops import apply_ops, wall_diff
from engine.verify import check
from engine.model import floor
from shapely.geometry import Polygon
from . import store
from .context import stamped_lines
from .agents import rules_agent, messages_agent, managed_agent

def backend_name():
    if os.environ.get('AGENT_BACKEND'): return os.environ['AGENT_BACKEND']
    if managed_agent.configured(): return 'managed'
    if os.environ.get('ANTHROPIC_API_KEY'): return 'messages'
    return 'rules'

def propose(markup_id):
    m = store.get_markup(markup_id)
    v = store.latest(); model = v['model']; lines = stamped_lines()
    log = lambda s: store.append_log(markup_id, s)
    be = backend_name()
    store.update_markup(markup_id, status='running')
    log(f'agent backend: {be}')
    try:
        agent = {'managed': managed_agent, 'messages': messages_agent, 'rules': rules_agent}[be]
        try:
            p = agent.run(model, m, log)
        except Exception as e:
            if be == 'rules': raise
            log(f'{be} agent failed ({e}); falling back to the rules agent'); be = 'rules'
            p = rules_agent.run(model, m, log)
        after = apply_ops(model, p['ops'])
        fid = m.get('floor', 'f1')
        before_c = check(model, lines, fid, m['region']); after_c = check(after, lines, fid, m['region'])
        conflict = len(after_c['missing']) + len(after_c['extra']) > len(before_c['missing']) + len(before_c['extra'])
        p.update({'backend': be, 'base_version': v['id'], 'diff': wall_diff(model, after, fid),
                  'plan_check': {'before': {'missing': len(before_c['missing']), 'extra': len(before_c['extra'])},
                                 'after': {'missing': len(after_c['missing']), 'extra': len(after_c['extra'])}},
                  'conflicts_with_stamped_plan': conflict})
        store.update_markup(markup_id, status='proposed', proposal=p)
        log('proposal ready' + (' (differs from the stamped plan; needs your OK)' if conflict else ''))
        return p
    except Exception as e:
        log('failed: ' + ''.join(traceback.format_exception_only(type(e), e)).strip())
        store.update_markup(markup_id, status='failed')
        raise

def accept(markup_id, author='owner'):
    m = store.get_markup(markup_id); p = m['proposal']
    v = store.latest(); model = v['model']
    if p['base_version'] != v['id']:
        model = v['model']  # ops are coordinate based, so they still apply to a newer version
    new = apply_ops(model, p['ops'])
    if p.get('conflicts_with_stamped_plan'):
        floor(new, m.get('floor', 'f1')).setdefault('deviations', []).append(
            {'region': m['region'], 'reason': m['text'], 'markup_id': markup_id, 'approved_by': author})
    full = check(new, stamped_lines(), m.get('floor', 'f1'))
    vid = store.add_version(new, v['id'], author, m['text'], p['ops'], {'missing': len(full['missing']), 'extra': len(full['extra'])})
    store.update_markup(markup_id, status='accepted', version_id=vid)
    store.append_log(markup_id, f'accepted -> version {vid}')
    return vid
