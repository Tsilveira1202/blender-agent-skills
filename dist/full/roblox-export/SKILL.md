---
name: roblox-export
description: Roblox Studio-specific Blender preparation, optimization, PBR SurfaceAppearance, custom/R15 rigging, accessory/cage export, and Studio validation workflow via MCP.
license: MIT
metadata:
  author: Tsilveira1202
  version: "1.0.0"
  domain: blender
  role: specialist
  triggers: Roblox, Roblox Studio, MeshPart, SurfaceAppearance, R15, Custom Rig, Layered Clothing, InnerCage, OuterCage, Attachment, Stud, Roblox export
  related-skills: export-pipeline, asset-optimization, rigging, accessory-fitting, animation, materials, collision-proxy, lod-pipeline, qa-review, blender-director
---

# Roblox Export

Roblox Studio-ready Blender preparation, strict Experience vs. Marketplace branching, FBX/GLB export, and honest **4-State Export Maturity** tracking. **Never conflate Blender readiness with Roblox Studio runtime validation, and never assume Roblox Marketplace limits apply to Custom Experience rigs unless `marketplace_mode` is explicitly active.**

## Export Maturity Model (Roblox Studio)

| State | Meaning | Proof Required (`pipeline_state.py`) |
|---|---|---|
| `PREPARED_FOR_EXPORT` | `export-pipeline/scripts/audit_export_readiness.py` (`target_engine="roblox_experience"` or `"roblox_marketplace"`) passes (`<= max_tris_per_meshpart`, `<= 65,535` verts, `0.001–2,048` stud visual bounds, `1` material/`[0,1]` UV per `SurfaceAppearance` `MeshPart`, `<= 4` bone influences, `0` Root weights, `0` `.scale` F-curves) | Recorded result of `audit_export_readiness.py` |
| `EXPORTED` | `.fbx` (`Apply Scalings=FBX Unit Scale`, `Add Leaf Bones=False`, `Path Mode=Copy`, `Embed Textures=On`, `Selected Objects=On`, max `1` anim track/file) or `.glb` written and verified on disk | Verified non-empty `--artifact-path` on disk |
| `IMPORTED_IN_ENGINE` | Asset imported via Roblox Studio 3D Importer (`MeshPart`, `SurfaceAppearance`, `AnimationController`/`Humanoid`, `Attachment`, `WrapLayer`), scale confirmed (`1 stud = 0.28 m`) | Studio Explorer screenshot + import output log `--evidence-file` |
| `VALIDATED_IN_ENGINE` | Tested in Roblox Studio Play mode across PC/mobile viewport: `SurfaceAppearance` PBR/alpha/emissive, `CollisionFidelity` physics, `RenderFidelity` LOD transitions, `Animator:LoadAnimation()`, and accessory/cage fitting | Recorded Studio playtest validation `--evidence-file` |

> **Local MCP Audit Rule:** If no Roblox Studio MCP server is configured in `mcp_config.json`, automated Blender checks stop strictly at `PREPARED_FOR_EXPORT` / `EXPORTED`, and `run_qa_gate.py` returns **`PARTIAL`** until manual import and Studio playtest evidence files are supplied.

## Core Doctrine: Experiences vs. Marketplace

| Dimension | Roblox Experiences (`roblox_experience`) | Roblox Marketplace (`roblox_marketplace`) |
|---|---|---|
| **Triangle & Vertex Limit** | Hard max **`20,000` tris / `~65,535` verts per `MeshPart`** (3D Importer auto-decimates larger meshes) | Avatar body: **`10,742` tris total** (`DynamicHead <= 4,000`, `Torso <= 1,750`, each Limb `<= 1,248`). Rigid / Layered Accessories: **`4,000` tris max** |
| **Rig Topology** | **Custom Rigs allowed** (creatures, mechs, stylized rigs) via `AnimationController` + `Animator`; R6/R15 NOT forced | Strict **R15** schema + required body parts/nodes & `WrapTarget` / facial rules |
| **Textures** | Supported up to **`4096×4096`** (dynamic engine streaming downscales on low-end devices); recommended `256` (~5×5 studs), `512` (~10×10), `1024` (~20×20 PBR default), `2048` hero | Hard max **`2048×2048`** (`1024×1024` recommended) |
| **Scale & Bounds** | **`1 Stud = 0.28 m`** (`25:7` ratio); visual min **`0.001` studs**, max **`2,048` studs** (`< 0.05` studs physics simulated as `0.05` studs) | Same visual/physics bounds (`> 2,048` auto-scaled down) |
| **Materials & UVs** | **1 material / 1 `SurfaceAppearance` per `MeshPart`** (`[0, 1]` UV for `SurfaceAppearance`; repeating surfaces use `MaterialVariant` `StudsPerTile`); OpenGL normals (`+Y`) | Same strict 1 material / `[0, 1]` UV per `MeshPart` |
| **LODs & Collisions** | Studio auto-generates LODs via `RenderFidelity` (no Blender `_LOD0..N` required); physics via `CollisionFidelity` | Same Studio rendering + strict manifold/watertight & cage rules (`WrapTarget` / `WrapLayer` `_InnerCage` + `_OuterCage`) |

## Blender -> Roblox Export Checklist

1. **Select the Exact Profile** from `../references/pipeline/profiles.json` (`roblox_hero_character`, `roblox_custom_rig_character`, `roblox_r15_avatar_marketplace`, `roblox_rigid_accessory_experience`, `roblox_rigid_accessory_marketplace`, `roblox_layered_clothing_marketplace`, `roblox_modular_environment`, `roblox_mobile_experience`, etc.).
2. **Enforce Per-`MeshPart` Splits**: Split multi-material meshes or bake onto a single `[0, 1]` texture atlas before export. Verify every mesh stays within **`0.001`–`2,048` studs** visually (`< 0.05` studs physics behavior documented if intentionally ultra-thin).
3. **Bake Procedural Shaders**: Studio does **not** import Blender procedural `Noise`/`ColorRamp`/`Bevel`/`Mix Shader` graphs — bake to `ColorMap`, OpenGL `NormalMap`, `RoughnessMap`, `MetalnessMap`, and `EmissiveMaskContent` PNGs first.
4. **Root Bone & Weight Hygiene**: Freeze transforms (`scale=(1,1,1)`), place Root bone at `(0,0,0)` with **`0` vertex weights**, cap deform weights at **`<= 4` influences**, strip bone `.scale` F-curves, and export **1 Action per FBX** (`add_leaf_bones=False`) or use `.glb`.
5. **Preserve Cage Pairs & Attachments**: Rigid/Marketplace accessories use `*_Att` empties; Layered Clothing must keep `[Asset]_InnerCage` and `[Asset]_OuterCage` with matching untouched cage topology and UVs.

## Constraints

### MUST DO
- Distinguish **Experience** (`roblox_experience`) vs **Marketplace** (`roblox_marketplace`) explicitly in every Production Brief and QA report
- Run `audit_source_model.py`, `audit_asset_optimization.py`, and `audit_export_readiness.py` with a `roblox_*` profile/target engine
- Report exact Export Maturity state achieved (`PREPARED_FOR_EXPORT` / `EXPORTED` / `IMPORTED_IN_ENGINE` / `VALIDATED_IN_ENGINE`)
- Document Studio-only checks (`RenderFidelity`, `CollisionFidelity`, `SurfaceAppearance` runtime shading, `Animator:LoadAnimation()`, cage wrapping) as `UNVERIFIED` until proven in Roblox Studio

### MUST NOT DO
- Force R6 or R15 bone layouts onto non-humanoid or Custom Experience rigs
- Require custom Blender `_LOD0.._LODN` chains for Roblox (`RenderFidelity` handles LODs inside Studio)
- Claim Roblox Studio compatibility verified from Blender scripts alone or simulate Studio import without an active Studio connection
- Export multi-material single meshes or Root-weighted vertices to Roblox

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Verified Limits & Official URLs | `references/roblox-specifications-and-sources.md` | Checking hard numbers or Experience vs Marketplace rules |
| Rigs, Custom R15 & Adaptive Animation | `references/roblox-characters-and-rigs.md` | Rigging characters, creatures, HRD/DRD |
| Attachments, Rigid Gear & Cages | `references/roblox-accessories-and-clothing.md` | `*_Att`, rigid gear, Layered Clothing `_InnerCage`/`_OuterCage` |
| `SurfaceAppearance` PBR & Baking | `references/roblox-materials-and-pbr.md` | Authoring/baking OpenGL normals, alpha, emissive |
| Blender Export, Studio Import & QA | `references/roblox-studio-import-and-validation.md` | Stage 9 FBX/GLB export & Studio checklist |
| Executable Export Validator | `../export-pipeline/scripts/audit_export_readiness.py` | Stage 9 automated pre-flight |
