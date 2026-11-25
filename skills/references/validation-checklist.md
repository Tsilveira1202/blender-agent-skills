# Asset Validation Checklist

Consolidated cross-stage checklist executed through Blender Safe-Mode scripts (`prepare_mcp_script.py`) and verified by `qa-review/scripts/run_qa_gate.py`.

## Stage 1 & 2 — Source Model & Geometry Prep (`audit_source_model.py`)
- [ ] Unit scale `(1,1,1)`, logical pivot, real-world height/dimensions verified
- [ ] Clean topology: zero n-gons on deforming areas (or explicitly flagged if retopology deferred)
- [ ] Duplicate vertices, loose verts, wire edges, zero-area faces, non-manifold & open boundaries audited
- [ ] Fused appendages (e.g., gloved digits bridged by edges) and monolithic rigid gear shells flagged (`PROVEN` vs `SUSPECTED`)
- [ ] Materials/textures verified: valid node graphs, correct color space (`Non-Color` on Normal/Metallic/Roughness/AO), Metallic wired to `Metallic` (not `Specular`), no missing/unconnected textures, valid UVs

## Stage 3 & 4 — Rigging & Deformation (`audit_rig_and_weights.py`, `audit_deformation.py`)
- [ ] Bone landmarks reside inside rest mesh (3-axis parity raycast check)
- [ ] Anatomical limb ratios (`UpperArm/LowerArm`, `UpperLeg/LowerLeg`) and sibling finger local axes consistent
- [ ] IK controls & pole targets configured (unless documented FK-only rig)
- [ ] `unweighted == 0`, `<= max_influences` (4 for games), zero non-deform group weights
- [ ] Continuous gradient weights (no single-edge cliffs at helmets/collars/cuffs), zero cross-region bleeding, rigid hardware zones protected
- [ ] Evaluated mesh shows zero tearing (`edge_stretch < blocker`) and zero rigid-zone strain across extreme poses; finger rotations obey physiological ROM

## Stage 5 — Accessory Integration (`accessory-fitting/scripts/*.py`)
- [ ] `SOCKET_*` empties unit scale `(1,1,1)` and clean parenting (`BONE` tail-offset documented)
- [ ] `check_mesh_clearance.py` evaluated across rest + extremes with `contact_regions` and `anchor_gap_checks`
- [ ] Expected contact zones satisfy `contact_coverage_pct` and `unsigned_median_mm` (not `min_mm` alone); non-contact zones free of overlap
- [ ] Open-mesh limitations explicitly documented when boundary edges > 0

## Stage 6 — Temporal Animation (`audit_animation_temporal.py`)
- [ ] Zero stray Actions on non-armature objects; zero bone `.scale` F-curves
- [ ] All frames (`<= full_eval_max_frames`) or dense + exact keyframe midpoints audited
- [ ] Zero mid-motion body-vs-accessory collisions, foot sinking, foot sliding, accessory drift, popping, or loop seam mismatch

## Stage 7 — Optimization (`audit_asset_optimization.py`)
- [ ] Polycount, material slots, max texture resolution, and estimated RGBA VRAM conform to selected `pipeline/profiles.json` profile
- [ ] LOD chains (`_LOD0.._LODN`) preserve silhouette bounds and `COL_Collision` / `UCX_` colliders exist when required by profile

## Stage 8 & 9 — Independent QA & Export Maturity (`run_qa_gate.py`, `audit_export_readiness.py`)
- [ ] Multi-angle screenshots (`front`, `back`, `left`, `right`, `3/4`, `xray`, `grip_closeup`) captured, visually inspected, and verified on disk
- [ ] `run_qa_gate.py` returns explicit verdict: `PASS` | `PASS WITH NOTES` | `PARTIAL` | `FAIL` (`0` blockers, `0` contradictions, `0` missing mandatory checks for `PASS`)
- [ ] Export Maturity explicitly reported: `PREPARED_FOR_EXPORT` -> `EXPORTED` -> `IMPORTED_IN_ENGINE` -> `VALIDATED_IN_ENGINE`

## Roblox-Specific Pre-Flight (when targeting `roblox_experience` or `roblox_marketplace`)
- [ ] Experience vs. Marketplace mode explicitly chosen (`roblox_*` profile in `pipeline/profiles.json`); Custom Experience rigs NOT forced into R6/R15
- [ ] Every `MeshPart` `<= 20,000` tris & `<= 65,535` verts (`<= 4,000` Marketplace accessories/clothing; R15 Marketplace total `<= 10,742`, Head `<= 4,000`, Torso `<= 1,750`, Limbs `<= 1,248`) and visual bounds `0.001`–`2,048` studs (`1 stud = 0.28 m`; `< 0.05` studs physics simulated as `0.05`)
- [ ] Strictly `1` material per `MeshPart` (`[0,1]` UV for `SurfaceAppearance` vs. `MaterialVariant` `StudsPerTile`); OpenGL `+Y` normals; zero active unbaked procedural Blender shader nodes; texture resolution within hard cap (`<= 2048` Marketplace, `<= 4096` Experience with dynamic streaming; `1024` recommended)
- [ ] Skinned rigs hold `0` weights on Root bone (`(0,0,0)`), `<= 4` influences/vertex, `0` bone `.scale` F-curves, `Apply Scalings=FBX Unit Scale`, `Add Leaf Bones=False`, `Selected Objects=On`, max `1` animation track per FBX
- [ ] Rigid Marketplace accessories include `*_Att` anchor (or Studio Accessory Fitting Tool); Layered Clothing includes untouched `[Asset]_InnerCage` + `[Asset]_OuterCage` pair (`WrapLayer`/`WrapTarget`)
- [ ] Studio-side `RenderFidelity`, `CollisionFidelity`, `SurfaceAppearance`, and `Animator:LoadAnimation()` recorded as `UNVERIFIED` (`PARTIAL`) until verified in Roblox Studio
