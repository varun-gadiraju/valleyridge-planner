"""One-time setup for the Managed Agents backend. Creates the plan-correction Agent and a dedicated
self_hosted Environment, then prints the IDs to put in Render.

  ANTHROPIC_API_KEY=... python tools/setup_managed_agent.py

Afterwards, create an Environment key for the printed Environment in the Claude Console and set it as
ANTHROPIC_ENVIRONMENT_KEY in Render (the worker in each Render Sandbox uses it to poll for work)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import anthropic
from app.prompts import SYSTEM
c = anthropic.Anthropic()
agent = c.beta.agents.create(
    name='valleyridge-plan-corrector', model=os.environ.get('CLAUDE_MODEL', 'claude-sonnet-5-5'),
    description='Turns a homeowner markup on the floor plan into validated edits to the house model.',
    system=SYSTEM + "\n\nYou work in /workspace inside a sandbox. Read /workspace/AGENT.md for the commands and the output file.",
    tools=[{'type': 'agent_toolset_20260401', 'default_config': {'permission_policy': {'type': 'always_allow'}}}])
env = c.beta.environments.create(name='valleyridge-render-sandbox', config={'type': 'self_hosted'},
                                 description='Render Sandboxes worker for the Valleyridge planner')
print('ANTHROPIC_AGENT_ID=' + agent.id)
print('ANTHROPIC_ENVIRONMENT_ID=' + env.id)
print('Next: create an Environment key for', env.id, 'in the Claude Console and set ANTHROPIC_ENVIRONMENT_KEY in Render.')
