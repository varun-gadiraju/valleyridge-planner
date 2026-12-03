"""The correction pipeline: owner markup -> agent proposal -> engine validation -> owner accepts -> new version.
Runs as a Render Workflow task when one is configured, otherwise in a background thread of the web service."""
import os, traceback
from engine.ops import apply_ops, wall_diff
from engine.verify import check
from engine.guard import check_scope
from engine.model import floor
from shapely.geometry import Polygon
from . import store
from .context import stamped_lines
from .agents import rules_agent, messages_agent, managed_agent
from . import sandbox_runner
import contextlib

def backend_name():
    """The AI backend, used only when plain code can't handle the request (see propose())."""
    if os.environ.get('AGENT_BACKEND'): return os.environ['AGENT_BACKEND']
    if managed_agent.configured(): return 'managed'
    if os.environ.get('ANTHROPIC_API_KEY'): return 'messages'
    return 'rules'

def propose(markup_id, given=None, given_backend=None):
    """given: a proposal written by an outside assistant (e.g. Claude in claude.ai via MCP). It skips the agents
    and goes straight to the same sandbox verification, structure guard and checks."""
    m = store.get_markup(markup_id)
    v = store.latest(); model = v['model']; lines = stamped_lines()
    log = lambda s: store.append_log(markup_id, s)
    be = backend_name()
    store.update_markup(markup_id, status='running')
    if given is None: log(f'agent backend: {be}')
    try:
        agent = {'managed': managed_agent, 'messages': messages_agent, 'rules': rules_agent}[be]
        fid = m.get('floor', 'f1')
        vs = None
        if sandbox_runner.configured():
            try:
                vs = sandbox_runner.VerifySandbox(model, m, lines, log).__enter__()
            except Exception as e:
                log(f'Render Sandbox unavailable ({e}); verifying inside the service'); vs = None
        try:
            previewer = vs.preview if vs else None
            # Code first: simple, clear requests are handled by deterministic rules (no AI, no tokens).
            # Claude is called only when the rules can't understand the request.
            p = None
            if given is not None:
                p, be = dict(given), given_backend or 'external'
                log(f'proposal written by {be}')
            elif os.environ.get('CODE_FIRST', '1') != '0' and be != 'rules':
                r = rules_agent.run(model, m, log)
                if r.get('confident', True):
                    p, be = r, 'rules'
                    log('handled by code (no AI used)')
                else:
                    log('request needs AI; calling ' + be)
            if p is None:
                try:
                    p = agent.run(model, m, log, previewer=previewer)
                except Exception as e:
                    if be == 'rules': raise
                    log(f'{be} agent failed ({e}); falling back to the rules agent'); be = 'rules'
                    p = rules_agent.run(model, m, log)
            r = None
            if vs:
                log('verifying the proposed change in the Render Sandbox')
                try:
                    r = vs.verify(p['ops'])
                    diff, pc, verified_in, guard = r['diff'], r['plan_check'], f'Render Sandbox {vs.id}', r['guard']
                except Exception as e:
                    log(f'sandbox verification failed ({e}); verifying inside the service')
            if r is None:
                after = apply_ops(model, p['ops'], m.get('floor', 'f1'))
                before_c = check(model, lines, fid, m['region']); after_c = check(after, lines, fid, m['region'])
                diff = wall_diff(model, after, fid)
                pc = {'before': {'missing': len(before_c['missing']), 'extra': len(before_c['extra'])},
                      'after': {'missing': len(after_c['missing']), 'extra': len(after_c['extra'])}}
                verified_in = 'web service'
                guard = check_scope(model, after, p['ops'], m['region'], fid)
        finally:
            if vs: vs.__exit__(None, None, None)
        if any(o['op'] in ('move_item', 'replace_item') for o in p['ops']):
            from engine import placement
            lc = placement.check(apply_ops(model, p['ops'], m.get('floor', 'f1')), fid)
            moved = {o['item_id'] for o in p['ops'] if o['op'] in ('move_item', 'replace_item')}
            bad = [v for v in lc['violations'] if v['item'] in moved]
            log('layout check: ' + ('passed' if not bad else 'FAILED: ' + '; '.join(f"{v['item']} {v['rule']}" for v in bad)))
            if bad:
                guard = {**guard, 'ok': False, 'violations': guard['violations'] + [f"{v['item']} {v['rule']}" for v in bad]}
        log('structure guard: ' + ('passed, nothing changed outside the circled area' if guard['ok'] else 'FAILED: ' + '; '.join(guard['violations'])))
        if not guard['ok']:
            store.update_markup(markup_id, status='failed', proposal={**p, 'guard': guard, 'verified_in': verified_in})
            raise RuntimeError('Rejected by the checks: ' + '; '.join(guard['violations']))
        conflict = pc['after']['missing'] + pc['after']['extra'] > pc['before']['missing'] + pc['before']['extra']
        p.update({'backend': be, 'base_version': v['id'], 'diff': diff, 'plan_check': pc,
                  'conflicts_with_stamped_plan': conflict, 'verified_in': verified_in, 'guard': guard})
        store.update_markup(markup_id, status='proposed', proposal=p)
        log('proposal ready, verified in ' + verified_in + (' (differs from the stamped plan; needs your OK)' if conflict else ''))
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
    new = apply_ops(model, p['ops'], m.get('floor', 'f1'))
    g = check_scope(model, new, p['ops'], m['region'], m.get('floor', 'f1'))
    if not g['ok']:
        store.append_log(markup_id, 'accept blocked by structure guard: ' + '; '.join(g['violations']))
        raise ValueError('Structure guard: ' + '; '.join(g['violations']))
    if p.get('conflicts_with_stamped_plan'):
        floor(new, m.get('floor', 'f1')).setdefault('deviations', []).append(
            {'region': m['region'], 'reason': m['text'], 'markup_id': markup_id, 'approved_by': author})
    full = check(new, stamped_lines(), m.get('floor', 'f1'))
    vid = store.add_version(new, v['id'], author, m['text'], p['ops'], {'missing': len(full['missing']), 'extra': len(full['extra'])})
    store.update_markup(markup_id, status='accepted', version_id=vid)
    store.append_log(markup_id, f'accepted -> version {vid}')
    return vid
