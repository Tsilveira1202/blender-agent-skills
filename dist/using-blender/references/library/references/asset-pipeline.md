# Universal Asset Pipeline

Every Blender asset follows an adaptable **9-Stage Gated Pipeline** (`pipeline/profiles.json`). Irrelevant stages for the chosen `task_type` are marked `NOT_APPLICABLE`, while active stages require executable validation before advancing.

```
[Stage 1] Source Model Audit       (audit_source_model.py)
               ↓ Gate
[Stage 2] Geometry Prep & Cleanup  (COL_Backup + clean/retopo/UVs + re-audit)
               ↓ Gate
[Stage 3] Rigging & Skinning       (audit_rig_and_weights.py — if rigged/animated)
               ↓ Gate
[Stage 4] Deformation Validation   (audit_deformation.py across rest + extremes)
               ↓ Gate
[Stage 5] Accessory Integration    (inspect -> socket/weight_transfer -> check_mesh_clearance.py)
               ↓ Gate
[Stage 6] Animation & Temporal     (audit_animation_temporal.py — all frames / midpoints)
               ↓ Gate
[Stage 7] Asset Optimization       (audit_asset_optimization.py vs profiles.json budget)
               ↓ Gate
[Stage 8] Independent QA Gate      (qa-review/scripts/run_qa_gate.py + look captures)
               ↓ Gate
[Stage 9] Export & Engine Checks   (audit_export_readiness.py + 4-State Export Maturity)
```

## Task Type Adaptation (`pipeline/profiles.json`)

| `task_type` | Active Stages | Notes |
|---|---|---|
| `static_prop` | `1, 2, 7, 8, 9` | Stages 3–6 marked `NOT_APPLICABLE` |
| `environment_kit` | `1, 2, 7, 8, 9` | Modular snaps, texel density, LODs & colliders (Studio `RenderFidelity`/`CollisionFidelity` for Roblox) |
| `rigid_accessory_asset` | `1, 2, 5, 7, 8, 9` | Rigid fitting via `SOCKET_*` / `*_Att` without deforming rig authoring |
| `layered_clothing_asset` | `1, 2, 3, 4, 5, 7, 8, 9` | Skinned clothing + `_InnerCage`/`_OuterCage` pair + clearance validation |
| `character_rig` | `1, 2, 3, 4, 7, 8, 9` | Stage 5–6 marked `NOT_APPLICABLE` if static pose battery only |
| `character_rig_with_accessories` | `1..9` | Full rigging, deformation, fitting, temporal & QA gates |
| `animated_character` | `1, 2, 3, 4, 6, 7, 8, 9` | Stage 5 `NOT_APPLICABLE` if no attached gear |
| `scene_layout` | `1, 2, 7, 8` | Layout/set-dressing, no export maturity gate |
| `lookdev_render` | `1, 2, 8` | Lighting, shader lookdev, offline render QA |

## Persistence Against Context Loss

Every task initializes `<workdir>/.blender_pipeline/<task_id>/` via `blender-director/scripts/pipeline_state.py`:
- Stores `manifest.json`, `state.json`, raw JSON results (`results/`), verified PNG captures (`evidence/`), and `qa_report.{json,md}`.
- Resume interrupted or compacted sessions by calling `pipeline_state.py resume` first rather than relying on summary text.
