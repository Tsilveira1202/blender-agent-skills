# Export

Choose specialists by the current acceptance criteria. Open a required dependency when selecting its specialist.

## [export-pipeline](../library/export-pipeline/specialist.md)

Production export from Blender to FBX, GLTF, OBJ, USD, and Alembic with scale, pivot, rotation, normals, materials, animation, and collision verification via MCP.

- Activate for export, FBX, GLTF, GLB, OBJ, USD, Alembic, Unity, Unreal, Godot, Roblox, Roblox Studio, game engine import.
- Skip when applicable. An asset handoff without a format or engine target only needs the export specialist when preparing export.
- Required dependencies — —
- Optional dependencies — [asset-optimization](../library/asset-optimization/specialist.md), [blender-modeler](../library/blender-modeler/specialist.md), [accessory-fitting](../library/accessory-fitting/specialist.md), [materials](../library/materials/specialist.md), [qa-review](../library/qa-review/specialist.md), [unity-export](../library/unity-export/specialist.md), [godot-export](../library/godot-export/specialist.md), [unreal-export](../library/unreal-export/specialist.md), [roblox-export](../library/roblox-export/specialist.md)
- Scripts — [audit_export_readiness.py](../library/export-pipeline/scripts/audit_export_readiness.py)
- References — [modular-engine-export.md](../library/accessory-fitting/references/modular-engine-export.md), [prepare_mcp_script.py](../library/blender-director/scripts/prepare_mcp_script.py), [engine-import.md](../library/export-pipeline/references/engine-import.md), [audit_export_readiness.py](../library/export-pipeline/scripts/audit_export_readiness.py), [profiles.json](../library/references/pipeline/profiles.json)

## [godot-export](../library/godot-export/specialist.md)

Godot-specific Blender export favoring GLTF/GLB with correct scale, materials, animation clips, and collision shapes via MCP.

- Activate for Godot, Godot export, Godot GLTF, Godot GLB, Godot materials, Godot animation.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — [export-pipeline](../library/export-pipeline/specialist.md)
- Optional dependencies — [lod-pipeline](../library/lod-pipeline/specialist.md), [collision-proxy](../library/collision-proxy/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md), [materials](../library/materials/specialist.md), [qa-review](../library/qa-review/specialist.md)
- Scripts — —
- References — [modular-engine-export.md](../library/accessory-fitting/references/modular-engine-export.md), [audit_export_readiness.py](../library/export-pipeline/scripts/audit_export_readiness.py), [godot-checklist.md](../library/godot-export/references/godot-checklist.md), [naming-conventions.md](../library/references/naming-conventions.md)

## [roblox-export](../library/roblox-export/specialist.md)

Roblox Studio-specific Blender preparation, optimization, PBR SurfaceAppearance, custom/R15 rigging, accessory/cage export, and Studio validation workflow via MCP.

- Activate for Roblox, Roblox Studio, MeshPart, SurfaceAppearance, R15, Custom Rig, Layered Clothing, InnerCage, OuterCage, Attachment, Stud, Roblox export.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — [export-pipeline](../library/export-pipeline/specialist.md)
- Optional dependencies — [asset-optimization](../library/asset-optimization/specialist.md), [rigging](../library/rigging/specialist.md), [accessory-fitting](../library/accessory-fitting/specialist.md), [animation](../library/animation/specialist.md), [materials](../library/materials/specialist.md), [collision-proxy](../library/collision-proxy/specialist.md), [lod-pipeline](../library/lod-pipeline/specialist.md), [qa-review](../library/qa-review/specialist.md), [blender-director](../library/blender-director/specialist.md)
- Scripts — —
- References — [audit_export_readiness.py](../library/export-pipeline/scripts/audit_export_readiness.py), [profiles.json](../library/references/pipeline/profiles.json), [roblox-accessories-and-clothing.md](../library/roblox-export/references/roblox-accessories-and-clothing.md), [roblox-characters-and-rigs.md](../library/roblox-export/references/roblox-characters-and-rigs.md), [roblox-materials-and-pbr.md](../library/roblox-export/references/roblox-materials-and-pbr.md), [roblox-specifications-and-sources.md](../library/roblox-export/references/roblox-specifications-and-sources.md), [roblox-studio-import-and-validation.md](../library/roblox-export/references/roblox-studio-import-and-validation.md)

## [unity-export](../library/unity-export/specialist.md)

Unity-specific Blender export for scale, axis, materials, humanoid/generic rigs, LODs, and collision import via MCP.

- Activate for Unity, Unity export, Unity FBX, Unity GLTF, humanoid, Unity materials, Unity LOD, Unity collision.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — [export-pipeline](../library/export-pipeline/specialist.md)
- Optional dependencies — [lod-pipeline](../library/lod-pipeline/specialist.md), [collision-proxy](../library/collision-proxy/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md), [materials](../library/materials/specialist.md), [accessory-fitting](../library/accessory-fitting/specialist.md), [qa-review](../library/qa-review/specialist.md)
- Scripts — —
- References — [modular-engine-export.md](../library/accessory-fitting/references/modular-engine-export.md), [audit_export_readiness.py](../library/export-pipeline/scripts/audit_export_readiness.py), [unity-checklist.md](../library/unity-export/references/unity-checklist.md), [unity-materials.md](../library/unity-export/references/unity-materials.md)

## [unreal-export](../library/unreal-export/specialist.md)

Unreal Engine-specific Blender export for FBX scale, LODs, UCX collision, sockets, materials, and skeletal mesh workflows via MCP.

- Activate for Unreal, UE5, UE4, Unreal export, UCX, Unreal LOD, skeletal mesh, Unreal FBX, socket.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — [export-pipeline](../library/export-pipeline/specialist.md)
- Optional dependencies — [lod-pipeline](../library/lod-pipeline/specialist.md), [collision-proxy](../library/collision-proxy/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md), [materials](../library/materials/specialist.md), [qa-review](../library/qa-review/specialist.md)
- Scripts — —
- References — [modular-engine-export.md](../library/accessory-fitting/references/modular-engine-export.md), [audit_export_readiness.py](../library/export-pipeline/scripts/audit_export_readiness.py), [ucx-naming.md](../library/unreal-export/references/ucx-naming.md), [unreal-checklist.md](../library/unreal-export/references/unreal-checklist.md)
