---
name: rigging
description: Production rigging in Blender with armatures, IK/FK, constraints, weight painting, mechanical rigs, facial rigs, and drivers. Use before animation on deforming assets via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.1.0"
  domain: blender
  role: specialist
  triggers: rig, rigging, armature, bone, IK, FK, weight paint, constraint, facial rig, driver
  related-skills: animation, character-artist, accessory-fitting, blender-modeler, roblox-export, qa-review
---

# Rigging

Anatomically grounded skeletons, clean controls, continuous skin weights, and pose-verified evaluated deformation.

## Core Doctrine

1. **Source Topology Prerequisite**: Never rig blindly over broken topology. Require Stage 1 `asset-optimization/scripts/audit_source_model.py` first; if deforming n-gons, fused digits, severe non-manifold edges, or monolithic rigid gear block clean skinning, perform reversible cleanup/retopology or log explicit blocking limitations before proceeding.
2. **Never Judge Skinning From Static Weight Counts Alone**: `unweighted == 0`, `normalize_all`, and `limit_total(4)` are **necessary invariants, never proof of good deformation**. You MUST validate real evaluated mesh deformation across rest and extreme poses via `scripts/audit_rig_and_weights.py` and `scripts/audit_deformation.py`.
3. **Configurable Limits**: Pass a profile from `../references/pipeline/profiles.json` (`pc_hero_character`, `stylized_character`, `realistic_character`, etc.) via `blender-director/scripts/prepare_mcp_script.py` so proportion ratios, stretch limits, and IK expectations match the asset's anatomy and art style.

## Required Validation Scripts

Run through `blender-director/scripts/prepare_mcp_script.py`:
1. **Stage 3 (`scripts/audit_rig_and_weights.py`)** checks:
   - Armature `(1,1,1)` scale, bone hierarchy, and deform/non-deform separation
   - 3-axis parity raycast bone-in-mesh containment (`head`/`mid`/`tail` outside rest mesh -> `BLOCKER`)
   - Limb proportion ratios (`UpperArm/LowerArm`, `UpperLeg/LowerLeg` vs profile bounds)
   - Local axis/roll consistency across sibling finger chains
   - Presence of IK constraints and pole targets when `require_ik_controls` is active
   - Weight-jump cliffs across single edges (`|w_a - w_b| > max_edge_weight_jump`) — eliminates `1.0/0.0` tears at helmets, collars, and cuffs
   - Mutually exclusive cross-region bleed (`LeftLeg` vs `RightLeg`, adjacent fingers)
   - Rigid-zone purity (`rigid_zones` bboxes checked against disallowed limb/arm/leg weights)
   - Engine retargeting checks (T-pose arm elevation warning for Unity Humanoid; **`0` Root bone weights**, `(0,0,0)` Root origin, and **Marketplace R15 10,742 tri / per-region caps** only when `require_r15_marketplace_parts` is enabled — **never force R6/R15 on Custom Experience rigs**)
2. **Stage 4 (`scripts/audit_deformation.py`)** checks on `depsgraph`-evaluated meshes across extreme poses (`overhead`, `deep crouch`, `torso twist`, `cross-reach`):
   - Real-edge stretch and collapse (`rest_len >= min_edge_len_mm`) vs configurable `warn/major/blocker` thresholds
   - Polygon area collapse/explosion
   - Rigid-zone internal strain (%)
   - Finger physiological ROM checks (blocks excessive MCP abduction, axial twist, or inverted phalanx bending)
   - Objective verification that extreme poses reached target bend angles

## Workflow

```
Stage 1 Source Audit Clean/Documented → Skeleton Placement (inside mesh, anatomical pivots & consistent rolls)
  → IK Chains + Pole Targets + Rotation Limits → Skinning & Smooth Gradient Weights (pin rigid islands cleanly)
  → audit_rig_and_weights.py PASS → Extreme Pose Battery → audit_deformation.py PASS + look(shading="xray")
```

## Constraints (Blender 4.x / 5.x + MCP)

### MUST DO
- Use Blender 4.0+/5.x **Bone Collections** (`armature.collections`), never removed `.layers`
- Keep `(1,1,1)` scale on Armature and Skinned Mesh in bind pose
- Enforce `<= 4` bone influences per vertex for game targets, with smooth gradient transitions across bends
- Provide IK controls + pole targets for limbs on game character rigs unless explicitly FK-only by design
- Validate with `audit_rig_and_weights.py`, `audit_deformation.py`, and multi-angle `look(shading="xray")`

### MUST NOT DO
- Approve skinning from `unweighted == 0` / normalized weights without running `audit_deformation.py`
- Cut rigid armor/helmet weights along a hard step without topological separation or smooth transition where shared
- Use `driver_add()` or `.expression` under `BLENDER_MCP_SAFE_MODE=1` (use constraints or keyframes)
- Rig across fused fingers without fixing geometry or flagging an explicit blocker

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Rig & Weight Validator | `scripts/audit_rig_and_weights.py` | Stage 3 gate |
| Deformation Validator | `scripts/audit_deformation.py` | Stage 4 gate |
| Humanoid Rigging | `references/humanoid-rig.md` | Biped skeletons |
| Mechanical Rigging | `references/mechanical-rig.md` | Hard-surface/prop rigs |
