---
name: accessory-fitting
description: Precision fitting of weapons, tools, equipment, backpacks, helmets, clothing, and armor onto rigged characters or props in Blender via MCP. Covers anatomical bone mapping, SOCKET_* anchors, Bone Parenting vs. Child Of vs. weight transfer, matrix math, grip/finger alignment, BVH interpenetration/clearance checks, extreme-pose/animation validation, and modular export for Unity, Godot, and Unreal.
license: MIT
metadata:
  author: Tsilveira1202
  version: "2.1.0"
  domain: blender
  role: specialist
  triggers: accessory, fitting, socket, equip, weapon, grip, hand pose, helmet, backpack, holster, armor, clothing, attachment, child of, bone parent, weight transfer, clipping, interpenetration
  related-skills: blender-director, character-artist, rigging, animation, prop-artist, hard-surface, asset-optimization, qa-review, export-pipeline, unity-export, godot-export, unreal-export, roblox-export
---

# Accessory Fitting

Mathematically grounded, distribution-verified attachment of rigid, deformable, and hybrid accessories via standardized Safe-Mode scripts.

## Core Doctrine

1. **Standardized Script Execution Is Mandatory**: Execute all fitting and validation scripts (`scripts/*.py`) via `../blender-director/scripts/prepare_mcp_script.py` (`emit-mcp` or `run-cli`). **NEVER** substitute simplified inline snippets for `check_mesh_clearance.py` unless there is an explicit, documented technical reason AND the replacement collects the exact same metrics (BVH overlap, per-region distance distributions, contact coverage %, anchor gaps, open-mesh caveats, and post-fit edge stretch).
2. **Absence of Overlap Is NOT Fit Quality**: Zero BVH overlap or a single low `min_mm` vertex does **NOT** prove ergonomic grip or proper placement. Always inspect **per-region distributions (`min`, `p10`, `median`, `p90`, `max`)**, **`contact_coverage_pct`**, and **anatomical `anchor_gap_checks`** (e.g., palm web-to-grip distance, buttstock-to-shoulder contact).
3. **Separate Contact Expectations Strictly**:
   - `EXPECTED_CONTACT_OK`: expected contact region meets coverage and median distance tolerances without undue interpenetration.
   - `FLOATING_EXPECTED_CONTACT` (**BLOCKER**): expected contact region shows `overlap == 0` / low `min_mm` while `median` or `coverage` fails (catches open-tray hands floating inches off handles).
   - `ACCEPTABLE_CLEARANCE`: non-contact region stays collision-free above minimum clearance.
   - `UNDUE_INTERPENETRATION` (**BLOCKER**): unintended mesh intersection or exceeding `penetration_tol_mm`.
4. **Open-Mesh Honesty**: Whenever `body_open_edges > 0` or `accessory_open_edges > 0`, `dot(delta, hit_normal)` signed distances are unreliable. Rely on `BVHTree.overlap`, 3-axis parity raycasting (when closed), unsigned surface distributions, and multi-angle `look()` renders, and report the open-mesh limitation explicitly.
5. **Preserve Scale & Backups**: Enforce `scale == (1, 1, 1)` on armature, body, sockets, and accessories; store backups in `COL_Backup`.

## Fitting Pipeline (Stage 5)

```
1. INSPECT         → prepare_mcp_script.py (inspect_rig_and_bounds.py) — check bones, axes, scales, open edges, bounds
2. CHECK FIT BUDGET→ confirm dimensional compatibility (e.g. gloved finger diameter vs trigger-guard opening) before posing
3. ATTACH / SKIN   → Rigid: create_and_align_socket.py (SOCKET_Hand_R + optional SOCKET_OffHand)
                     Deformable: transfer_accessory_weights.py (reversible backup + rigid_vgroups + <= 4 inf)
4. POSE & FIT      → Pose fingers within physiological ROM (no hyperextension, excessive twist, or post-fit tearing)
5. QUANTIFY        → check_mesh_clearance.py across rest + extreme poses + keyframes with contact_regions & anchor_gap_checks
6. VISUAL AUDIT    → look(mode="angles", shading="solid"/"material"/"xray") + look(mode="frames")
7. RECORD STATE    → pipeline_state.py record-run + record-visual before advancing gate
```

## Weapon & Two-Handed Grip Rules

- Standardize weapon origin `(0,0,0)` at grip center, barrel forward (`+Y`), sights up (`+Z`).
- Place `SOCKET_Hand_R` in palm crease oriented via Gram-Schmidt palm axes (`references/matrix-math-and-constraints.md`); define `SOCKET_OffHand` on weapon forend for secondary hand alignment.
- Check trigger finger clearance vs trigger-guard opening: if gloved finger diameter exceeds guard opening, document the dimensional limitation honestly and align in tactical frame-discipline along the upper receiver **without** bending fingers backwards or tearing finger skin (`check_post_fit_stretch` enforces this).
- Note on Blender `BONE` parenting: Blender internally offsets `BONE`-parented children from bone **tail**; `create_and_align_socket.py` handles `matrix_world` accurately in Blender and emits an explicit FBX export reminder.

## Roblox Attachments & Layered Clothing

- **Rigid & Marketplace Accessories:** Use `*_Att` empties (or map `SOCKET_*`) cleanly via `create_and_align_socket.py`; Marketplace caps accessories at **`4,000` tris**, watertight topology, `1` material, and `[0,1]` UVs (`Experience` rigid props allow up to `20,000` tris/`MeshPart`).
- **Layered Clothing (`WrapLayer`):** Keep matching `[Asset]_InnerCage` + `[Asset]_OuterCage` meshes alongside the garment (`<= 4,000` tris Marketplace, `<= 4` influences, `0` Root weights) and **never alter template cage topology or UVs** (`inspect_rig_and_bounds.py` and `audit_export_readiness.py` verify cage completeness).

## Constraints

### MUST DO
- Execute `inspect_rig_and_bounds.py`, `create_and_align_socket.py` / `transfer_accessory_weights.py`, and `check_mesh_clearance.py` via `prepare_mcp_script.py`
- Define `contact_regions` and `anchor_gap_checks` when fitting weapons or held props so floating hands/grips fail objectively
- Evaluate clearance across rest pose, extreme poses, AND clip motion (`animation/scripts/audit_animation_temporal.py`)
- Store dedicated grip pose data (`AN_Hand_Grip_*` or action pose) cleanly and verify `>= 3` angles + `xray`

### MUST NOT DO
- Substitute simplified inline scripts skipping medians, coverage %, stretch checks, or open-mesh flags
- Approve a fit when expected contact median > threshold or coverage < threshold even if `overlap == 0`
- Leave non-uniform scale or exceed 4 bone influences per vertex on deformable gear

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Rig & Bounds Inspector | `scripts/inspect_rig_and_bounds.py` | Step 1 inspection |
| Socket Alignment | `scripts/create_and_align_socket.py` | Rigid attachment (`mutate`) |
| Weight Transfer | `scripts/transfer_accessory_weights.py` | Deformable clothing/armor (`mutate`) |
| Clearance & Contact Audit | `scripts/check_mesh_clearance.py` | Multi-pose & region distribution gate |
| Anatomical Mapping & Tolerances | `references/anatomical-sockets-and-grip.md` | Bone naming & grip ergonomics |
| Matrix Math & Constraints | `references/matrix-math-and-constraints.md` | `Child Of` / Gram-Schmidt math |
| Weight Transfer & BVH Limits | `references/deformable-weights-and-validation.md` | Clothing layers & open-mesh math |
| Engine Export | `references/modular-engine-export.md` | Unity / Godot / Unreal handoff |
