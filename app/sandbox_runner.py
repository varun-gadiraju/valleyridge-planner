"""Runs proposed edits and the stamped-plan check inside an ephemeral Render Sandbox.

The app never applies an AI-suggested change in its own process first: each trial edit and the final
verification run in an isolated sandbox that holds only the plan engine, the house model and the
stamped-plan wall lines. Needs RENDER_API_KEY and RENDER_WORKSPACE_ID (Render Sandboxes enabled)."""
import json, os, shutil, tempfile
from render import Render
from render.sandbox import EgressRule, NetworkPolicy, SandboxExecExit, SandboxExecOutput

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EGRESS = ['pypi.org', 'files.pythonhosted.org', 'deb.debian.org', 'security.debian.org', 'archive.ubuntu.com', 'security.ubuntu.com']
SETUP = ('mkdir -p /workspace && cd /workspace && '
         '(command -v python3 >/dev/null || (apt-get update -qq && apt-get install -y -qq python3 python3-pip) >/dev/null) && '
         '(python3 -c "import shapely" 2>/dev/null || python3 -m pip install -q --break-system-packages shapely 2>/dev/null || python3 -m pip install -q shapely) && '
         'python3 -c "import shapely; print(\'sandbox ready, shapely\', shapely.__version__)"')

def configured():
    return bool(os.environ.get('RENDER_API_KEY') and os.environ.get('RENDER_WORKSPACE_ID')) and os.environ.get('SANDBOX_VERIFY', '1') != '0'

class VerifySandbox:
    def __init__(self, model, markup, lines, log):
        self.log = log
        self.sb = Render(token=os.environ['RENDER_API_KEY'], owner_id=os.environ['RENDER_WORKSPACE_ID']).sandboxes
        self.tmp = tempfile.mkdtemp()
        self.id = None
        ctx = os.path.join(self.tmp, 'context'); os.makedirs(ctx)
        json.dump(model, open(os.path.join(ctx, 'model.json'), 'w'))
        json.dump(markup, open(os.path.join(ctx, 'markup.json'), 'w'))
        json.dump(lines, open(os.path.join(ctx, 'stamped_wall_lines.json'), 'w'))
        shutil.copytree(os.path.join(ROOT, 'engine'), os.path.join(self.tmp, 'engine'), ignore=shutil.ignore_patterns('__pycache__'))

    def __enter__(self):
        s = self.sb.create(name=f"vrp-verify-{self._short()}", plan='1c-2g', timeout_seconds=1800, idle_timeout_seconds=600,
                           network_policy=NetworkPolicy(type='allow-list', rules=[EgressRule(domain=d) for d in EGRESS]),
                           env={'VRP_WORKSPACE': '/workspace'}, wait=True)
        self.id = s.id
        self.log(f'Render Sandbox {self.id} started')
        code, out = self.run(SETUP)
        if code != 0: raise RuntimeError(f'sandbox setup failed: {out[-300:]}')
        self.sb.copy_to(self.id, os.path.join(self.tmp, 'engine'), '/workspace/engine')
        self.sb.copy_to(self.id, os.path.join(self.tmp, 'context'), '/workspace/context')
        self.log(out.strip().splitlines()[-1] if out.strip() else 'sandbox ready')
        return self

    def _short(self):
        return os.path.basename(self.tmp)[-8:].lower().replace('_', '')

    def run(self, cmd):
        out, code = [], None
        for ev in self.sb.exec(self.id, cmd):
            if isinstance(ev, SandboxExecOutput): out.append(ev.data)
            elif isinstance(ev, SandboxExecExit): code = ev.exit_code
        return code, ''.join(out)

    def _engine(self, args, payload=None):
        if payload is not None:
            p = os.path.join(self.tmp, 'payload.json'); json.dump(payload, open(p, 'w'))
            self.sb.copy_to(self.id, p, '/workspace/payload.json')
        code, out = self.run(f'cd /workspace && VRP_WORKSPACE=/workspace python3 -m engine.cli {args}')
        if code != 0: raise RuntimeError(f'engine failed in sandbox: {out[-400:]}')
        return json.loads(out[out.index('{'):])

    def preview(self, ops):
        """Apply ops to a copy of the model in the sandbox; report wall changes and the plan check in the region."""
        return self._engine('preview payload.json', ops)

    def verify(self, ops):
        """Final verification: apply ops, run the full stamped-plan check, return the resulting model and results."""
        return self._engine('verify payload.json', ops)

    def __exit__(self, *exc):
        if self.id:
            try: self.sb.terminate(self.id); self.log(f'Render Sandbox {self.id} terminated')
            except Exception as e: self.log(f'sandbox cleanup: {e}')
        shutil.rmtree(self.tmp, ignore_errors=True)
