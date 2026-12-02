# Your job

The homeowner circled part of their floor plan and wrote what is wrong or what belongs there.
Propose edits to the house model that fix it.

Files
- context/markup.json: the owner's note and the circled region (plan inches)
- context/model.json: the full house model
- context/stamped_plan_crop.png: the stamped city plan around the region (look at it)
- engine/: the plan engine

Commands (run from /workspace)
- python3 -m engine.cli context: what the model has near the region + the stamped-plan check there
- python3 -m engine.cli schema: the edit ops you can use
- python3 -m engine.cli preview ops.json: apply your ops to a copy and see the result

Finish by writing /workspace/output/proposal.json:
{"summary": "one or two plain sentences for the homeowner", "ops": [...], "questions": ["optional"]}
