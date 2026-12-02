"""Correction agent on the Claude Messages API (fallback when Managed Agents isn't configured)."""
import base64, json, os
import anthropic
from engine.ops import OP_SCHEMA
from engine.cli import preview
from ..prompts import SYSTEM, task_text
from ..context import agent_context, plan_crop_png, stamped_lines

OPS_JSON = {'type': 'array', 'items': {'type': 'object', 'properties': {'op': {'type': 'string', 'enum': list(OP_SCHEMA)}}, 'required': ['op'], 'additionalProperties': True}}
TOOLS = [
  {'name': 'preview_ops', 'description': 'Apply ops to a copy of the model and report wall changes and the stamped-plan check in the circled region. Op schema: ' + json.dumps(OP_SCHEMA),
   'input_schema': {'type': 'object', 'properties': {'ops': OPS_JSON}, 'required': ['ops']}},
  {'name': 'submit_proposal', 'description': 'Submit the final proposal for the homeowner to accept or reject.',
   'input_schema': {'type': 'object', 'properties': {'summary': {'type': 'string'}, 'ops': OPS_JSON, 'questions': {'type': 'array', 'items': {'type': 'string'}}}, 'required': ['summary', 'ops']}},
]

def run(model, markup, log, previewer=None):
    client = anthropic.Anthropic()
    lines = stamped_lines()
    ctx = json.dumps(agent_context(model, markup, lines), default=str)
    content = []
    crop = plan_crop_png(model, markup)
    if crop:
        png, meta = crop
        content.append({'type': 'text', 'text': f'Crop of the stamped plan around the circled region. Image spans plan x {meta["plan_x0"]}..{meta["plan_x1"]} (left to right) and plan y {meta["plan_y_top"]}..{meta["plan_y_bottom"]} (top to bottom).'})
        content.append({'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': base64.b64encode(png).decode()}})
    content.append({'type': 'text', 'text': task_text(markup, ctx)})
    messages = [{'role': 'user', 'content': content}]
    for turn in range(10):
        resp = client.messages.create(model=os.environ.get('CLAUDE_MODEL', 'claude-sonnet-5-5'), max_tokens=4000, system=SYSTEM, tools=TOOLS, messages=messages)
        messages.append({'role': 'assistant', 'content': resp.content})
        uses = [b for b in resp.content if b.type == 'tool_use']
        for b in resp.content:
            if b.type == 'text' and b.text.strip(): log(f'agent: {b.text.strip()[:400]}')
        if not uses:
            break
        results = []
        for u in uses:
            if u.name == 'submit_proposal':
                log('agent submitted a proposal')
                return {'summary': u.input.get('summary', ''), 'ops': u.input.get('ops', []), 'questions': u.input.get('questions', [])}
            try:
                r = previewer(u.input.get('ops', [])) if previewer else preview(model, markup, lines, u.input.get('ops', []))
            except Exception as e:
                r = {'error': str(e)}
            log(f'preview: {json.dumps(r)[:300]}')
            results.append({'type': 'tool_result', 'tool_use_id': u.id, 'content': json.dumps(r)})
        messages.append({'role': 'user', 'content': results})
    raise RuntimeError('Agent finished without submitting a proposal')
