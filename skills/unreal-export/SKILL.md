---
name: unreal-export
description: Unreal Engine-specific Blender export for FBX scale, LODs, UCX collision, sockets, materials, and skeletal mesh workflows via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.0.0"
  domain: blender
  role: specialist
  triggers: Unreal, UE5, UE4, Unreal export, UCX, Unreal LOD, skeletal mesh, Unreal FBX, socket
  related-skills: export-pipeline, lod-pipeline, collision-proxy, asset-optimization, materials, qa-review
---

# Unreal Export

UE-ready FBX preparation, standardized `1m -> 100cm` scale awareness, `UCX_` collision, LODs, and explicit verification tracking via the **4-State Export Maturity Model**.

## Export Maturity Model (Unreal Engine)

1. **`PREPARED_FOR_EXPORT`**: `export-pipeline/scripts/audit_export_readiness.py` (`target_engine="unreal5_fbx"`) passed (`unit_scale == 1.0`, `scale == (1,1,1)`, `UCX_` colliders, `_LOD0..N` naming, `SOCKET_*` empties, `<= 4` bone influences).
2. **`EXPORTED`**: Actual `.fbx` written to disk (`apply_scale_options='FBX_SCALE_ALL'`, `axis_forward='-Z'`, `axis_up='Y'`, `object_types={'ARMATURE', 'MESH', 'EMPTY'}`, `mesh_smooth_type='FACE'`) and recorded via `pipeline_state.py`.
3. **`IMPORTED_IN_ENGINE`**: Static/Skeletal Mesh imported in UE5 (`1.0m` Blender reference measures `100 UE units`), LODs detected, `UCX_` collision generated, and `USkeletalMeshSocket` synced with verifiable log/screenshot evidence.
4. **`VALIDATED_IN_ENGINE`**: Materials (ORM packing / Material Instances), skeletal animations, sockets, and `SetLeaderPoseComponent` modular parts verified inside Unreal.

## Standardized UE Scale & Naming Rules

- Work cleanly at **1 Blender unit = 1 meter** (`unit_scale = 1.0`) with `apply_scale_options='FBX_SCALE_ALL'` (verify `1m` cube imports as `100 cm` in Unreal — adjust importer scale only if the target project specifies custom unit overrides, never silently).
- Naming: `SM_Name`, `SK_Name`, `SKEL_Name`, `SM_Name_LOD0..N`, `UCX_SM_Name_01`, `SOCKET_Name`.
- Static meshes auto-import `SOCKET_*` empties; skeletal meshes require matching `USkeletalMeshSocket` transforms on the `USkeleton` asset matching verified Blender `SOCKET_*` offsets.

## Constraints

### MUST DO
- Run `audit_export_readiness.py` (`target_engine="unreal5_fbx"`) and report the exact achieved Export Maturity state
- Export `UCX_` convex collision proxies cleanly with `'EMPTY'` included for `SOCKET_*` anchors
- Measure a known dimension (`100 cm` per `1.0 m`) and test LODs/materials/sockets inside Unreal before claiming `IMPORTED_IN_ENGINE` or `VALIDATED_IN_ENGINE`

### MUST NOT DO
- Assume FBX import succeeded in Unreal without testing in engine
- Mix meter/centimeter overrides across scenes without documenting them

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Export Readiness Validator | `../export-pipeline/scripts/audit_export_readiness.py` | Stage 9 Blender pre-flight |
| Unreal Checklist | `references/unreal-checklist.md` | Engine import test |
| UCX Naming | `references/ucx-naming.md` | Convex collider authoring |
| Modular Engine Export | `../accessory-fitting/references/modular-engine-export.md` | UE5 `USkeletalMeshSocket` & `Leader Pose` |
