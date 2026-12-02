"""Render Workflow service: durable, retryable tasks for the planner.
Deployed as its own service (type: workflow in render.yaml); the web service triggers runs with the Render SDK."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from render import Workflows, TaskContext, Retry
from app import store, corrector
from engine.verify import check
from app.context import stamped_lines
import json

app = Workflows()
store.init(json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'seed', 'house.json'))))

@app.task(timeout_seconds=1200, retry=Retry(max_retries=1, wait_duration_ms=5000, backoff_scaling=1.0))
def correct_markup(ctx: TaskContext, markup_id: str) -> dict:
    """Owner markup -> Claude proposal (Managed Agents in a Render Sandbox) -> validated against the stamped plan."""
    p = corrector.propose(markup_id)
    return {'markup_id': markup_id, 'ops': len(p['ops']), 'conflicts_with_stamped_plan': p['conflicts_with_stamped_plan']}

@app.task(timeout_seconds=300)
def verify_latest(ctx: TaskContext) -> dict:
    """Full check of the current model against the stamped plan."""
    v = store.latest(); r = check(v['model'], stamped_lines())
    return {'version': v['id'], 'missing': len(r['missing']), 'extra': len(r['extra'])}

if __name__ == '__main__':
    app.start()
