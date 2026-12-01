---
name: export-pipeline
description: Production export from Blender to FBX, GLTF, OBJ, USD, and Alembic with scale, pivot, rotation, normals, materials, animation, and collision verification via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.1.0"
  domain: blender
  role: specialist
  triggers: export, FBX, GLTF, GLB, OBJ, USD, Alembic, Unity, Unreal, Godot, Roblox, Roblox Studio, game engine import
  related-skills: asset-optimization, blender-modeler, accessory-fitting, materials, qa-review, unity-export, godot-export, unreal-export, roblox-export
---

# Export Pipeline

Verified exports enforcing the **4-State Export Maturity Model**. Never conflate "ready in Blender" with "validated in engine".

## Export Maturity Model (Mandatory)

| State | Meaning | Proof Required (`pipeline_state.py`) |
|---|---|---|
| `PREPARED_FOR_EXPORT` | Blender transforms, scales `(1,1,1)`, sockets, materials, and Action settings pass `scripts/audit_export_readiness.py` | Recorded result of `audit_export_readiness.py` |
| `EXPORTED` | Export operator (`fbx`/`gltf`/`usd`/`obj`) wrote actual file(s) to disk | Verified non-empty `--artifact-path` on disk |
| `IMPORTED_IN_ENGINE` | File imported cleanly into Unity / Godot / Unreal / Roblox Studio without missing mesh/rig/materials | Engine CLI/MCP import log or screenshot `--evidence-file` on disk |
| `VALIDATED_IN_ENGINE` | Scale, Avatar/Skeleton, shaders, sockets, colliders, and animation clips tested in engine | Verifiable engine validation report/log `--evidence-file` on disk |

> **Hard Blocking Rule:** Running `scripts/audit_export_readiness.py` inside Blender reaches at most **`PREPARED_FOR_EXPORT`**. For any target engine (`!= blend_only`), leaving engine import/validation unexecuted keeps QA at **`PARTIAL`**, never `PASS`.

## Pre-Export Gate & Formats

1. Pass Stage 8 `qa-review` (`run_qa_gate.py`) or run `scripts/audit_export_readiness.py` via `../blender-director/scripts/prepare_mcp_script.py`.
2. Select target format cleanly:
   - **FBX**: Unreal Engine, Unity Humanoid / legacy skeletal + `EMPTY` sockets, and Roblox Studio (`object_types={'MESH', 'ARMATURE', 'EMPTY'}`, `apply_scale_options='FBX_SCALE_UNITS'` for Roblox / `'FBX_SCALE_ALL'`, `axis_forward='-Z'`, `axis_up='Y'`, `add_leaf_bones=False` & `use_selection=True` for Roblox, `bake_anim=False` unless exporting 1 clip; max `1` animation track per Roblox FBX).
   - **GLTF/GLB**: Godot 4, Web, Unity `glTFast`, Roblox Studio PBR meshes (`export_format='GLB'`, `export_yup=True`, `export_apply=True`).
   - **OBJ / USD / Alembic**: Static interchange / multi-asset VFX caches per pipeline.

## Key Engine Gotchas Checked by `audit_export_readiness.py`

- **Blender `BONE`-parent FBX tail offset**: Blender internally positions `BONE`-parented children relative to bone **tail**; always inspect socket child `Transform` offsets after FBX import (and expose `SOCKET_*` under Unity `Optimize Game Objects`).
- **Separate Metallic & Roughness maps**: glTF preserves them natively; Unity Standard/URP typically requires Smoothness packed into Metallic Alpha; Roblox `SurfaceAppearance` requires strictly `1` material per `MeshPart` (`[0,1]` UV for `SurfaceAppearance` vs. `MaterialVariant` for tiling), OpenGL `+Y` normals, and zero active unbaked procedural Blender shader nodes.
- **Roblox Experience vs. Marketplace (`roblox-export`)**: Enforces `<= 20,000` tris / `<= 65,535` verts per `MeshPart`, `0.001–2,048` studs visual (`< 0.05` studs physics clamped to `0.05`; `1 stud = 0.28 m`), `0` Root weights, `<= 4` influences, plus Marketplace `10,742` R15 / `4,000` accessory caps, `<= 2048` textures, and `_InnerCage`+`_OuterCage` pairing when `target_engine="roblox_marketplace"`.
- **No `.scale` F-curves**: Any bone scale keyframe triggers a `BLOCKER`.

## Constraints

### MUST DO
- Run `scripts/audit_export_readiness.py` before exporting and log exact Export Maturity state in `pipeline_state.py record-export-status`
- Include `'EMPTY'` in FBX `object_types` (or preserve glTF node hierarchy) whenever `SOCKET_*` anchors are exported
- Inspect `bpy.ops.export_scene.*.get_rna_type().properties` before calling export operators in Blender 5.x
- State clearly which maturity state (`PREPARED_FOR_EXPORT` vs `EXPORTED` vs `IMPORTED_IN_ENGINE` vs `VALIDATED_IN_ENGINE`) was actually achieved

### MUST NOT DO
- Claim "Unity/Unreal/Godot compatible/ready" without executing import and runtime tests in that engine
- Export with unapplied non-unit scale or unbaked incompatible modifiers
- Omit `unverified` notes when working Blender-only (no engine runtime connection)

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Export Readiness Validator | `scripts/audit_export_readiness.py` | Stage 9 Blender pre-flight |
| Engine Profiles & Maturity | `../references/pipeline/profiles.json` | Checking axis/material expectations |
| Modular Accessory Export | `../accessory-fitting/references/modular-engine-export.md` | Sockets & modular rigs |
| Engine Import Notes | `references/engine-import.md` | First engine import test |
