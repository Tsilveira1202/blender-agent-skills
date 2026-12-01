# Character delivery

For a handoff spanning several production stages, open the specialist links for each stage in scope. A complete character delivery includes the source-character review even when the character already has a rig or clips. Use Character Artist for human, humanoid and unspecified characters. Choose Creature Artist for creature-specific anatomy.

| Stage | Required specialist documents |
| --- | --- |
| Pipeline coordination and delivery gates | [Blender Director](library/blender-director/specialist.md) |
| Source character modeling or acceptance | [Character Artist](library/character-artist/specialist.md) or [Creature Artist](library/creature-artist/specialist.md), according to the asset |
| Rig, skinning and deformation validation | [Rigging](library/rigging/specialist.md) |
| Clip authoring or temporal validation | [Animation](library/animation/specialist.md) |
| Asset budget or optimization review | [Asset Optimization](library/asset-optimization/specialist.md) |
| Independent QA | [QA Review](library/qa-review/specialist.md) |
| Export and import validation | [Export Pipeline](library/export-pipeline/specialist.md) and the target specialist below |

For engine delivery, open [Unity Export](library/unity-export/specialist.md), [Godot Export](library/godot-export/specialist.md), [Unreal Export](library/unreal-export/specialist.md) or [Roblox Export](library/roblox-export/specialist.md) according to the target. Use its import checklist to identify the checks and evidence required in the engine.

Use these links for routing the listed stages. Consult the category indexes when the work introduces another specialist need.

For a read-only plan, pass the selected names in one call to [read-plan.py](../scripts/read-plan.py). For example, a full Unity character delivery with rig, clips, budget and independent QA uses `blender-director character-artist rigging animation asset-optimization qa-review export-pipeline unity-export`. The output contains excerpts from each selected specialist. Consult a target checklist section when the plan needs a detail beyond those excerpts.
