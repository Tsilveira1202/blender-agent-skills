# Optimization

Choose specialists by the current acceptance criteria. Open a required dependency when selecting its specialist.

## [asset-optimization](../library/asset-optimization/specialist.md)

Validates and optimizes Blender assets for polycount, topology, UV efficiency, material count, naming, collections, and game-ready performance. Use before export on all production assets via MCP.

- Activate for optimize, optimization, polycount, LOD, cleanup, performance, game ready, validate, triangle count.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [export-pipeline](../library/export-pipeline/specialist.md), [blender-modeler](../library/blender-modeler/specialist.md), [accessory-fitting](../library/accessory-fitting/specialist.md), [uv-workflow](../library/uv-workflow/specialist.md), [rigging](../library/rigging/specialist.md), [roblox-export](../library/roblox-export/specialist.md), [qa-review](../library/qa-review/specialist.md)
- Scripts — [audit_asset_optimization.py](../library/asset-optimization/scripts/audit_asset_optimization.py), [audit_source_model.py](../library/asset-optimization/scripts/audit_source_model.py)
- References — [lod-strategies.md](../library/asset-optimization/references/lod-strategies.md), [audit_asset_optimization.py](../library/asset-optimization/scripts/audit_asset_optimization.py), [audit_source_model.py](../library/asset-optimization/scripts/audit_source_model.py), [prepare_mcp_script.py](../library/blender-director/scripts/prepare_mcp_script.py), [profiles.json](../library/references/pipeline/profiles.json), [polycount-budgets.md](../library/references/polycount-budgets.md), [validation-checklist.md](../library/references/validation-checklist.md)

## [collision-proxy](../library/collision-proxy/specialist.md)

Collision proxy authoring for games including UCX/UHX naming, convex hulls, capsules, and simple collider meshes in Blender via MCP.

- Activate for collision, collider, UCX, UHX, convex hull, physics proxy, hitbox, blocking volume, CollisionFidelity.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [lod-pipeline](../library/lod-pipeline/specialist.md), [unity-export](../library/unity-export/specialist.md), [unreal-export](../library/unreal-export/specialist.md), [roblox-export](../library/roblox-export/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md), [physics-sim](../library/physics-sim/specialist.md)
- Scripts — —
- References — [collider-recipes.md](../library/collision-proxy/references/collider-recipes.md), [engine-naming.md](../library/collision-proxy/references/engine-naming.md)

## [lod-pipeline](../library/lod-pipeline/specialist.md)

Dedicated LOD generation, naming, screen-size targets, and validation for game meshes in Blender via MCP.

- Activate for LOD, LODs, level of detail, decimate, LOD0, LOD1, impostor, screen size, RenderFidelity.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [asset-optimization](../library/asset-optimization/specialist.md), [export-pipeline](../library/export-pipeline/specialist.md), [unity-export](../library/unity-export/specialist.md), [unreal-export](../library/unreal-export/specialist.md), [roblox-export](../library/roblox-export/specialist.md), [collision-proxy](../library/collision-proxy/specialist.md)
- Scripts — —
- References — [lod-budgets.md](../library/lod-pipeline/references/lod-budgets.md), [lod-validation.md](../library/lod-pipeline/references/lod-validation.md)
