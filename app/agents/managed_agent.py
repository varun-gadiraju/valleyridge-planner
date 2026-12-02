"""Correction agent on Claude Managed Agents, executing in a Render Sandbox.

Claude Managed Agents runs the agent loop (the "brain"); a worker inside an ephemeral Render Sandbox
runs its bash/file tools (the "hands") next to the plan engine and the house model. Ported from
Render's template: github.com/render-examples/claude-managed-agents-sandbox

Needs: RENDER_API_KEY, RENDER_WORKSPACE_ID, ANTHROPIC_API_KEY, ANTHROPIC_AGENT_ID,
ANTHROPIC_ENVIRONMENT_ID (a dedicated self_hosted Environment) and ANTHROPIC_ENVIRONMENT_KEY."""
import json, os, tempfile, threading, time, shutil
import anthropic
from render import Render
from render.sandbox import EgressRule, NetworkPolicy, SandboxExecExit, SandboxExecOutput
from ..prompts import task_text
from ..context import agent_context, plan_crop_png, stamped_lines

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EGRESS = ['api.anthropic.com', 'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com',
          'pypi.org', 'files.pythonhosted.org', 'deb.debian.org', 'security.debian.org', 'archive.ubuntu.com', 'security.ubuntu.com']

def configured():
    return all(os.environ.get(k) for k in ('RENDER_API_KEY', 'RENDER_WORKSPACE_ID', 'ANTHROPIC_API_KEY', 'ANTHROPIC_AGENT_ID', 'ANTHROPIC_ENVIRONMENT_ID', 'ANTHROPIC_ENVIRONMENT_KEY'))

def _exec(sb, sid, cmd):
    out, code = [], None
    for ev in sb.exec(sid, cmd):
        if isinstance(ev, SandboxExecOutput): out.append(ev.data)
        elif isinstance(ev, SandboxExecExit): code = ev.exit_code
    return code, ''.join(out)

def _consume(stream, log):
    final, worker_ids = '', set()
    for raw in stream:
        e = raw.model_dump() if hasattr(raw, 'model_dump') else dict(raw)
        t = e.get('type')
        if t == 'agent.message':
            txt = ''.join(b.get('text', '') for b in e.get('content') or [] if b.get('type') == 'text')
            if txt: final = txt; log(f'agent: {txt[:400]}')
        elif t == 'agent.tool_use':
            if e.get('id') and e.get('evaluated_permission') != 'ask': worker_ids.add(e['id'])
            log(f"tool: {e.get('name')} {json.dumps(e.get('input'))[:200]}")
        elif t == 'session.error':
            raise RuntimeError(f"Managed Agents session error: {(e.get('error') or {}).get('message')}")
        elif t == 'session.status_terminated':
            raise RuntimeError('Managed Agents session terminated early')
        elif t == 'session.status_idle':
            sr = e.get('stop_reason') or {}
            if sr.get('type') == 'requires_action' and sr.get('event_ids') and all(i in worker_ids for i in sr['event_ids']):
                continue  # the sandbox worker is running a tool call
            if sr.get('type') != 'end_turn':
                raise RuntimeError(f"Managed Agents session stopped: {sr.get('type')}")
            return final
    raise RuntimeError('event stream ended before the session went idle')

def run(model, markup, log, previewer=None, timeout_s=600):
    claude = anthropic.Anthropic()
    sb = Render(token=os.environ['RENDER_API_KEY'], owner_id=os.environ['RENDER_WORKSPACE_ID']).sandboxes
    env_id = os.environ['ANTHROPIC_ENVIRONMENT_ID']; agent_id = os.environ['ANTHROPIC_AGENT_ID']
    stats = claude.beta.environments.work.stats(env_id)
    if (stats.workers_polling or 0) > 0:
        raise RuntimeError('Another correction is running in this environment; try again in a minute')
    sandbox = session_id = None
    with tempfile.TemporaryDirectory() as tmp:
        ctxdir = os.path.join(tmp, 'context'); os.makedirs(ctxdir)
        json.dump(model, open(os.path.join(ctxdir, 'model.json'), 'w'))
        json.dump(markup, open(os.path.join(ctxdir, 'markup.json'), 'w'))
        json.dump(stamped_lines(), open(os.path.join(ctxdir, 'stamped_wall_lines.json'), 'w'))
        crop = plan_crop_png(model, markup)
        if crop: open(os.path.join(ctxdir, 'stamped_plan_crop.png'), 'wb').write(crop[0]); json.dump(crop[1], open(os.path.join(ctxdir, 'stamped_plan_crop.json'), 'w'))
        shutil.copytree(os.path.join(ROOT, 'engine'), os.path.join(tmp, 'engine'), ignore=shutil.ignore_patterns('__pycache__'))
        try:
            log('provisioning Render Sandbox')
            s = sb.create(name=f"vrp-{markup['id'][:8]}", plan='1c-2g', timeout_seconds=timeout_s + 300,
                          network_policy=NetworkPolicy(type='allow-list', rules=[EgressRule(domain=d) for d in EGRESS]),
                          env={'ANTHROPIC_ENVIRONMENT_ID': env_id, 'ANTHROPIC_ENVIRONMENT_KEY': os.environ['ANTHROPIC_ENVIRONMENT_KEY'], 'VRP_WORKSPACE': '/workspace'},
                          wait=True)
            sandbox = s.id; log(f'sandbox {sandbox} running')
            sb.copy_to(sandbox, os.path.join(ROOT, 'sandbox', 'install.sh'), '/tmp/install.sh')
            code, out = _exec(sb, sandbox, 'mkdir -p /workspace/output && bash /tmp/install.sh')
            log(out[-400:])
            if code != 0: raise RuntimeError(f'sandbox setup failed ({code})')
            sb.copy_to(sandbox, os.path.join(tmp, 'engine'), '/workspace/engine')
            sb.copy_to(sandbox, ctxdir, '/workspace/context')
            sb.copy_to(sandbox, os.path.join(ROOT, 'sandbox', 'AGENT.md'), '/workspace/AGENT.md')
            worker = threading.Thread(target=_exec, args=(sb, sandbox, '/workspace/.managed-agent/bin/ant beta:worker poll --workdir /workspace --log-format json'), daemon=True)
            worker.start()
            t0 = time.time()
            while time.time() - t0 < 60:
                if (claude.beta.environments.work.stats(env_id).workers_polling or 0) > 0: break
                time.sleep(1)
            else:
                raise RuntimeError('sandbox worker never started polling')
            log('worker polling; starting Managed Agents session')
            session = claude.beta.sessions.create(agent=agent_id, environment_id=env_id, title=f"Markup {markup['id'][:8]}")
            session_id = session.id
            stream = claude.beta.sessions.events.stream(session_id)
            ctx = json.dumps(agent_context(model, markup), default=str)
            prompt = (task_text(markup, ctx) + '\n\nRead /workspace/AGENT.md first. Look at /workspace/context/stamped_plan_crop.png '
                      '(its plan-coordinate extent is in stamped_plan_crop.json). Preview your ops, then write /workspace/output/proposal.json.')
            claude.beta.sessions.events.send(session_id, events=[{'type': 'user.message', 'content': [{'type': 'text', 'text': prompt}]}])
            _consume(stream, log)
            local = os.path.join(tmp, 'proposal.json')
            sb.copy_from(sandbox, '/workspace/output/proposal.json', local)
            p = json.load(open(local))
            return {'summary': p.get('summary', ''), 'ops': p.get('ops', []), 'questions': p.get('questions', [])}
        finally:
            if session_id:
                try:
                    claude.beta.sessions.events.send(session_id, events=[{'type': 'user.interrupt'}])
                    time.sleep(1); claude.beta.sessions.delete(session_id)
                except Exception as e: log(f'session cleanup: {e}')
            if sandbox:
                try: sb.terminate(sandbox); log('sandbox terminated')
                except Exception as e: log(f'sandbox cleanup: {e}')
