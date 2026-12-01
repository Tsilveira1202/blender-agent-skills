# Optimization

Select entries for the current stage. Read required dependencies. Follow optional skills when relevant.

## [asset-optimization](../library/asset-optimization/specialist.md)

Validates and optimizes Blender assets for polycount, topology, UV efficiency, material count, naming, collections, and game-ready performance. Use before export on all production assets via MCP.

- Activate for optimize, optimization, polycount, LOD, cleanup, performance, game ready, validate, triangle count.
- Optional — export-pipeline, blender-modeler, accessory-fitting, uv-workflow, rigging, roblox-export, qa-review
- Scripts — [audit_asset_optimization.py](../library/asset-optimization/scripts/audit_asset_optimization.py), [audit_source_model.py](../library/asset-optimization/scripts/audit_source_model.py)
- References — [lod-strategies.md](../library/asset-optimization/references/lod-strategies.md), [prepare_mcp_script.py](../library/blender-director/scripts/prepare_mcp_script.py), [profiles.json](../library/references/pipeline/profiles.json), [polycount-budgets.md](../library/references/polycount-budgets.md), [validation-checklist.md](../library/references/validation-checklist.md)

## [collision-proxy](../library/collision-proxy/specialist.md)

Collision proxy authoring for games including UCX/UHX naming, convex hulls, capsules, and simple collider meshes in Blender via MCP.

- Activate for collision, collider, UCX, UHX, convex hull, physics proxy, hitbox, blocking volume, CollisionFidelity.
- Optional — lod-pipeline, unity-export, unreal-export, roblox-export, asset-optimization, physics-sim
- References — [collider-recipes.md](../library/collision-proxy/references/collider-recipes.md), [engine-naming.md](../library/collision-proxy/references/engine-naming.md)

## [lod-pipeline](../library/lod-pipeline/specialist.md)

Dedicated LOD generation, naming, screen-size targets, and validation for game meshes in Blender via MCP.

- Activate for LOD, LODs, level of detail, decimate, LOD0, LOD1, impostor, screen size, RenderFidelity.
- Optional — asset-optimization, export-pipeline, unity-export, unreal-export, roblox-export, collision-proxy
- References — [lod-budgets.md](../library/lod-pipeline/references/lod-budgets.md), [lod-validation.md](../library/lod-pipeline/references/lod-validation.md)
