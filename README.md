# Valleyridge Planner

Turns stamped city plans + architect CAD files into one measured house model you can review and correct by hand.
Circle a spot on the floor plan with your finger, say what's wrong or what belongs there, and Claude proposes the
fix. The engine checks the fix against the stamped plan before you accept it, and every change is versioned with
who made it and why.

Built for a real custom home (1500 Valleyridge Drive, Austin). First floor today; second floor, phone scans
(as-built check), design files per room, and furniture come next.

## How it works

```
 Phone / browser                Render web service (FastAPI)            Render Workflows
 ───────────────                ────────────────────────────            ────────────────
 plan view, pinch/zoom  ──────▶ /api/plan   (derived geometry)
 circle + describe      ──────▶ /api/markups ─────── start_task ──────▶ correct_markup(markup_id)
 accept / reject        ◀────── proposal + red/green preview                │
 3D view, history                                                         ▼
                                Render Postgres                    Claude Managed Agents  (agent loop)
                                versions (model, ops, reason)              │ tool calls
                                markups (region, text, proposal, log)     ▼
                                                                   Render Sandbox (ephemeral)
                                                                   plan engine + house model:
                                                                   trial edits + stamped-plan check
                                                                   → verified proposal
```

- **engine/**: the house model, edit ops (`remove_walls`, `add_wall`, `add_door`, `add_window`, `set_room`, …),
  and the check against the stamped plan (wall material in the plan but not the model, and the reverse).
  Owner-approved deviations from the stamped plan are recorded and excused from later checks.
- **Code first, AI only when needed:** a correction is first handled by deterministic rules (`app/agents/rules_agent.py`)
  when the request is clear (add/remove a wall, a door or window of a given width, a ceiling height, a room name).
  Claude is called only when the rules can't understand the request. Set `CODE_FIRST=0` to always use Claude.
- **app/**: web API, storage, and the correction pipeline. AI backends, best available first:
  1. `managed`: Claude Managed Agents running its tools in a Render Sandbox (adapted from Render's
     [template](https://github.com/render-examples/claude-managed-agents-sandbox)),
  2. `messages`: Claude Messages API tool loop inside the service,
  3. `rules`: a small phrase parser so the flow works with no keys.
- **Render Sandbox verification** (default when `RENDER_API_KEY` + `RENDER_WORKSPACE_ID` are set): every trial edit
  the agent previews, and the final check of the proposed change against the stamped plan, run in an ephemeral
  Render Sandbox that holds only the engine, the model and the stamped-plan lines (`app/sandbox_runner.py`).
  It works with any agent backend, so Managed Agents is optional. Set `SANDBOX_VERIFY=0` to turn it off.
- **workflows/**: Render Workflows tasks (`correct_markup`, `verify_latest`); durable, retried, observable.
- **seed/**: first-floor model extracted from the stamped plan (A2.0) and the CAD-derived 3D model, the stamped
  plan's wall lines for checking, and a crop of A2.0 for the overlay.
- **static/**: the app (no build step): plan view with stamped-plan overlay, lasso markup with voice input,
  proposal preview, room placeholders for design files, history, and a 3D view.

## Deploy on Render

1. Render Dashboard → **New → Blueprint** → pick this repo. It creates the web service, the `vrp-workflows`
   Workflow service, and Postgres from `render.yaml`.
2. Enter the secrets it asks for: `ANTHROPIC_API_KEY`, `RENDER_API_KEY`, `RENDER_WORKSPACE_ID` (Settings page, starts
   with `tea-`). That's enough for the `messages` backend.
3. Optional, for Managed Agents + Render Sandboxes: run `ANTHROPIC_API_KEY=... python tools/setup_managed_agent.py`,
   create an Environment key for the printed Environment in the Claude Console, and set `ANTHROPIC_AGENT_ID`,
   `ANTHROPIC_ENVIRONMENT_ID`, `ANTHROPIC_ENVIRONMENT_KEY` on `vrp-workflows`.

## Replace furniture with real products

In the Presentation view, tap a piece and paste a product link. The app reads the product page with plain code
(schema.org data, Open Graph tags, dimension patterns like `84"W x 38"D x 30"H`; no AI) and swaps the piece in at the
same spot and facing, at the product's real size: pieces with a back (sofas, chairs, beds) keep their back edge where it
was. The layout check rejects anything that would overlap walls, door swings, built-ins or other furniture. If a
store blocks automated reads, enter the dimensions, or ask Claude through the connector (`replace_furniture`), which
reads the page itself. The 3D view shows the same finishes, built-ins and furniture, with a cutaway mode.

## Chat with the house from claude.ai (your subscription, no API credits)

The web service exposes an MCP connector at `/mcp/<MCP_TOKEN>`. The full URL is printed in the web service's logs at
startup ("Claude connector URL: ..."). In claude.ai: Settings → Connectors → Add custom connector → paste the URL.
Then ask things like "make the master closet door a pocket door" or "move the desk to the center of the office".
Claude reads the model and writes the edit; the app runs it in a Render Sandbox, applies the structure guard and the
stamped-plan/layout checks, and returns a preview link. Nothing is saved until you accept. Keep the URL private:
anyone with it can propose (not accept without you) changes.

## Run locally

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload   # SQLite, rules agent unless ANTHROPIC_API_KEY is set
```

## Rebuilding the seed

`tools/extract_seed.py <model.obj> <stamped.pdf> seed` then `tools/build_seed.py`. The stamped plan wins over the CAD
on every conflict.
