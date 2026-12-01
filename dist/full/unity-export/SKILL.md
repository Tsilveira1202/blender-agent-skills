---
name: unity-export
description: Unity-specific Blender export for scale, axis, materials, humanoid/generic rigs, LODs, and collision import via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.0.0"
  domain: blender
  role: specialist
  triggers: Unity, Unity export, Unity FBX, Unity GLTF, humanoid, Unity materials, Unity LOD, Unity collision
  related-skills: export-pipeline, lod-pipeline, collision-proxy, asset-optimization, materials, accessory-fitting, qa-review
---

# Unity Export

Unity-ready Blender preparation, explicit FBX/GLB export, and verifiable Unity import/Avatar testing. **Never declare Unity Humanoid or runtime compatibility verified without testing inside Unity.**

## Export Maturity Model (Unity)

1. **`PREPARED_FOR_EXPORT`**: `export-pipeline/scripts/audit_export_readiness.py` (`target_engine="unity_humanoid"` or `"unity_generic"`) passed in Blender (`scale == (1,1,1)`, `<= 4` influences, `0` scale F-curves, `SOCKET_*` verified).
2. **`EXPORTED`**: Actual `.fbx` (`object_types={'ARMATURE', 'MESH', 'EMPTY'}`, `apply_scale_options='FBX_SCALE_ALL'`, `axis_forward='-Z'`, `axis_up='Y'`) or `.glb` written and verified on disk via `pipeline_state.py record-export-status`.
3. **`IMPORTED_IN_ENGINE`**: Asset imported in Unity Editor (`1 unit = 1m`), Humanoid Avatar mapping tested (`Configure Avatar`), and materials/sockets verified in Hierarchy with saved log/screenshot evidence.
4. **`VALIDATED_IN_ENGINE`**: Retargeted Animator playback, `SOCKET_*` child alignment, Two-Bone IK off-hand targets (if two-handed), LOD transitions, and colliders tested in Play/Scene view with recorded evidence.

## Unity-Specific Risk Checks

- **A-Pose vs T-Pose Humanoid Mapping**: Steep A-pose rest arms (`> 35–40°` below horizontal) or pre-bent elbows trigger `Enforce T-Pose` rotational adjustments in Unity Humanoid Avatar — always test a real Humanoid clip on the imported Avatar before claiming retargeting works.
- **FBX `BONE`-Parent `SOCKET_*` Offsets & Avatar Optimization**: Verify `SOCKET_Hand_R` / `SOCKET_OffHand` local offsets after import; if `Optimize Game Objects` is enabled in the Unity Model Importer Rig tab, add `SOCKET_*` transforms to **Extra Transforms to Expose**.
- **PBR Texture Channels**: Standard/URP Lit shaders expect **Smoothness in the Alpha channel of Metallic** (or HDRP MaskMap); Blender's separate `Metallic` + `Roughness` PNGs require shader/channel conversion on import (whereas `glTFast` `.glb` reads glTF Metallic-Roughness directly).

## Constraints

### MUST DO
- Run `audit_export_readiness.py` with `target_engine="unity_humanoid"` or `"unity_generic"`
- Differentiate explicitly between `PREPARED_FOR_EXPORT`, `EXPORTED`, `IMPORTED_IN_ENGINE`, and `VALIDATED_IN_ENGINE` in every report
- Test Avatar mapping + animation retargeting + material channels in Unity before marking Unity compatibility `PASS`

### MUST NOT DO
- Claim Humanoid retargeting or `SOCKET_*` alignment is proven inside Unity based solely on Blender bone names
- Ignore separate Metallic/Roughness channel differences or omit `EMPTY` from FBX `object_types`

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Export Readiness Validator | `../export-pipeline/scripts/audit_export_readiness.py` | Stage 9 Blender pre-flight |
| Unity Checklist | `references/unity-checklist.md` | Unity import verification |
| Unity Materials | `references/unity-materials.md` | URP/HDRP/Built-in channel setup |
| Modular Sockets | `../accessory-fitting/references/modular-engine-export.md` | Runtime weapon/armor attachment |
