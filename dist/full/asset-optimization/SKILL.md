---
name: asset-optimization
description: Validates and optimizes Blender assets for polycount, topology, UV efficiency, material count, naming, collections, and game-ready performance. Use before export on all production assets via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.1.0"
  domain: blender
  role: specialist
  triggers: optimize, optimization, polycount, LOD, cleanup, performance, game ready, validate, triangle count
  related-skills: export-pipeline, blender-modeler, accessory-fitting, uv-workflow, rigging, roblox-export, qa-review
---

# Asset Optimization

Profile-driven geometry auditing, configurable budgets, and executable optimization gates.

## Core Doctrine

1. **Configurable Profiles, Never Arbitrary Numbers**: Select an asset profile from `../references/pipeline/profiles.json` (`pc_hero_character`, `pc_standard_npc`, `mobile_hero_character`, `stylized_character`, `realistic_character`, `hero_weapon_prop`, `standard_prop`, `environment_module`, `cinematic_hero`, or `roblox_*` profiles) matched to platform, engine, and visual fidelity requirements.
2. **Roblox Platform Limits vs. Performance Budgets**: For Roblox targets, strictly separate hard platform ceilings (`20,000` tris/`MeshPart`, `[0.05, 2048]` stud bounds at `0.28 m/stud`, `1` material / `[0,1]` UV per `MeshPart` for Experiences; `10,742` R15 / `4,000` accessory tris & `2048` tex cap for Marketplace; auto-LODs via Studio `RenderFidelity` with `require_lods: false`) from recommended PC/mobile budgets.
3. **Pre-Rigging Gate (`scripts/audit_source_model.py`)**: Audit imported/authored meshes *before* rigging at Stage 1 — catch deforming n-gons, fused appendages, monolithic rigid gear shells, unapplied scales, duplicate/degenerate elements, wrong texture colorspaces, Metallic-in-Specular FBX bugs, unbaked procedural shaders (Roblox), and disconnected `TEX_IMAGE` nodes. Separate `PROVEN` defects from `SUSPECTED` caveats.
4. **Pre-Export Gate (`scripts/audit_asset_optimization.py`)**: At Stage 7, objectively measure LOD0 polycount, material slot counts, estimated RGBA VRAM (MB), oversized/unpacked/orphaned textures, bone influences (`<= 4`), LOD chains (`_LOD0.._LODN` when required), and collision proxies (`COL_Collision` / `UCX_` / `_COL`).
5. **Preserve Visual Quality**: Optimization never justifies collapsing silhouettes, breaking hard edges, or starving fingers/joints below deformation density. If high-poly source geometry cannot be decimated without degrading intended fidelity, keep LOD0 clean and document the profile exception or LOD requirement explicitly rather than inventing fake compliance.

## Workflow

```
Stage 1: audit_source_model.py → Reversible Cleanup (COL_Backup) / Retopology Decision
Stage 7: Budget Selection (profiles.json) → LODs + Colliders → audit_asset_optimization.py PASS
  → Visual Silhouette Check (look) → Stage 8 QA Gate
```

## Constraints

### MUST DO
- Execute `scripts/audit_source_model.py` (Stage 1) and `scripts/audit_asset_optimization.py` (Stage 7) via `../blender-director/scripts/prepare_mcp_script.py`
- Create backups in `COL_Backup` prior to decimation or destructive mesh cleanup
- Report exact triangle count, material slots, max texture resolution, and estimated VRAM vs selected profile
- Verify `<= 4` bone influences on rigged meshes and silhouette preservation on LODs

### MUST NOT DO
- Enforce a single arbitrary polygon limit across PC hero, mobile, and offline assets
- Ignore disconnected textures, `sRGB` Normal/Roughness/Metallic maps, or `Specular`-linked Metallic textures
- Decimate rigged hands/joints without re-running `rigging/scripts/audit_deformation.py`

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Pre-Rigging Source Audit | `scripts/audit_source_model.py` | Stage 1 gate |
| Optimization Budget Audit | `scripts/audit_asset_optimization.py` | Stage 7 gate |
| Configurable Profiles | `../references/pipeline/profiles.json` | Selecting profile budgets |
| Polycount Reference Tables | `../references/polycount-budgets.md` | Baseline tier guidance |
| LOD Strategies | `references/lod-strategies.md` | Authoring LOD chains |
| Full Validation Checklist | `../references/validation-checklist.md` | Cross-checking criteria |
