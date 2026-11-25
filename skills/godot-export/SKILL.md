---
name: godot-export
description: Godot-specific Blender export favoring GLTF/GLB with correct scale, materials, animation clips, and collision shapes via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.0.0"
  domain: blender
  role: specialist
  triggers: Godot, Godot export, Godot GLTF, Godot GLB, Godot materials, Godot animation
  related-skills: export-pipeline, lod-pipeline, collision-proxy, asset-optimization, materials, qa-review
---

# Godot Export

GLTF/GLB-first export for Godot 4.x with explicit tracking of the **4-State Export Maturity Model**.

## Export Maturity Model (Godot 4)

1. **`PREPARED_FOR_EXPORT`**: `export-pipeline/scripts/audit_export_readiness.py` (`target_engine="godot4_glb"`) passed (`scale == (1,1,1)`, Principled BSDF Metallic-Roughness compatibility, clean Actions/NLA, `<= 4` influences, `SOCKET_*` unit scale).
2. **`EXPORTED`**: Actual `.glb` (default) or `.gltf` written to disk via `bpy.ops.export_scene.gltf` (`export_yup=True`, `export_apply=True`) and recorded in `pipeline_state.py`.
3. **`IMPORTED_IN_ENGINE`**: `.glb` imported into Godot (`Skeleton3D`, `AnimationPlayer`/`AnimationLibrary`, `StandardMaterial3D`, `BoneAttachment3D` / `SOCKET_*` nodes) with verifiable import evidence on disk.
4. **`VALIDATED_IN_ENGINE`**: Scene instantiation, 1m scale, normal orientation, animations, and physics collision shapes verified inside Godot runtime.

## Hierarchy & Materials Rules

- Keep Principled BSDF graphs GLTF-exportable (Base Color, Metallic, Roughness, Normal, Emission); avoid procedural Blender-only shader math unless baked first.
- Export `SOCKET_*` empties cleanly as glTF child nodes for `BoneAttachment3D` or direct node attachment; bind modular clothing meshes to the shared `Skeleton3D`.
- Name actions `AN_[Clip]` and push intended clips to NLA / clean Action Slots before export.

## Constraints

### MUST DO
- Run `audit_export_readiness.py` (`target_engine="godot4_glb"`) and report exact Export Maturity state achieved
- Test `.glb` import inside Godot (or Godot MCP `scene_get_tree` / `game_start`) before claiming `IMPORTED_IN_ENGINE` or `VALIDATED_IN_ENGINE`
- Keep naming consistent with `../references/naming-conventions.md`

### MUST NOT DO
- Declare Godot compatibility verified from Blender `.blend` inspection alone
- Rely on unbaked Blender shader nodes that fail glTF export

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Export Readiness Validator | `../export-pipeline/scripts/audit_export_readiness.py` | Stage 9 Blender pre-flight |
| Godot Checklist | `references/godot-checklist.md` | Godot import verification |
| Modular Engine Export | `../accessory-fitting/references/modular-engine-export.md` | `Skeleton3D` & `BoneAttachment3D` setup |
