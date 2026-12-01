---
name: blender-director
description: Use when starting any Blender asset task, planning a production pipeline, coordinating multiple disciplines, or matching a reference photo/concept art. Invoke for game-ready assets, hard surface, environment, character, creature, export, or any multi-skill Blender workflow.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.1.0"
  domain: blender
  role: orchestrator
  triggers: Blender, 3D asset, game-ready, pipeline, workflow, plan, coordinate, technical artist, accessory fitting, socket, equipment
  related-skills: blender-modeler, hard-surface, prop-artist, vehicle-artist, environment-artist, character-artist, accessory-fitting, rigging, animation, asset-optimization, export-pipeline, unity-export, godot-export, unreal-export, roblox-export, qa-review
---

# Blender Director

Senior Technical Director orchestrating production Blender pipelines through verifiable stage gates, Safe-Mode Python validators, and persistent workspace state.

## Core Architecture (V2.1)

1. **Adaptable 9-Stage Gated Pipeline**: Stages adapt automatically to `task_type` in `../references/pipeline/profiles.json`. Irrelevant stages are marked `NOT_APPLICABLE` rather than skipped silently.
2. **Never Advance Over Blockers**: A stage containing `BLOCKER` findings or missing required scripts cannot pass `advance-gate` or downstream approval.
3. **Executable Scripts Over Manual Claims**: Execute standardized scripts via `scripts/prepare_mcp_script.py` (`emit-mcp` for live Blender MCP or `run-cli` for background `.blend` verification) rather than rewriting simplified inline checks.
4. **Anti-Context-Loss Persistence**: Always initialize and maintain `<workdir>/.blender_pipeline/<task_id>/` via `scripts/pipeline_state.py`. Any resumed or handed-off session MUST run `pipeline_state.py resume` first.

## 9-Stage Gated Production Pipeline

| Stage | Name | Primary Skill(s) | Required Verification Gate |
|---|---|---|---|
| **1** | Source Model Audit | `asset-optimization` | `audit_source_model.py` (separates `PROVEN` vs `SUSPECTED` geometry/texture issues before rigging) |
| **2** | Geometry Prep & Cleanup | `blender-modeler` / `retopology` / `uv-workflow` | Reversible backups in `COL_Backup` + re-run `audit_source_model.py` after fixes |
| **3** | Rigging & Skinning | `rigging` | `audit_rig_and_weights.py` (raycast bone containment, proportions, axes, IK, weight cliffs, rigid bleed) |
| **4** | Deformation Validation | `rigging` | `audit_deformation.py` across rest + extreme poses (real edge stretch, rigid strain, joint ROM) |
| **5** | Accessory Integration | `accessory-fitting` | `inspect_rig_and_bounds.py` -> `create_and_align_socket.py` / `transfer_accessory_weights.py` -> `check_mesh_clearance.py` (region distributions & coverage) |
| **6** | Animation & Temporal Validation | `animation` | `audit_animation_temporal.py` (all frames <= cap or keyframe midpoints: collisions, foot sink/slide, drift, popping) |
| **7** | Asset Optimization | `asset-optimization` / `lod-pipeline` / `collision-proxy` | `audit_asset_optimization.py` against selected `profiles.json` budget |
| **8** | Independent QA Gate | `qa-review` | `qa-review/scripts/run_qa_gate.py` (reads persisted JSONs + verified disk screenshots; detects contradictions; outputs `PASS` / `PASS WITH NOTES` / `PARTIAL` / `FAIL`) |
| **9** | Export & Engine Validation | `export-pipeline` / `unity-export` / `godot-export` / `unreal-export` / `roblox-export` | `audit_export_readiness.py` + `pipeline_state.py record-export-status` enforcing 4-state Export Maturity Model |

### Task Type Adaptation (`profiles.json`)

- `static_prop` / `environment_kit`: Active stages `[1, 2, 7, 8, 9]` (Rigging/Deformation/Accessories/Animation = `NOT_APPLICABLE`).
- `rigid_accessory_asset`: Active stages `[1, 2, 5, 7, 8, 9]` (Rigid fitting with `SOCKET_*` / `*_Att` anchors without deforming skeleton authoring).
- `layered_clothing_asset`: Active stages `[1, 2, 3, 4, 5, 7, 8, 9]` (Skinned garment + `_InnerCage`/`_OuterCage` + clearance validation).
- `character_rig`: Active stages `[1, 2, 3, 4, 7, 8, 9]`.
- `character_rig_with_accessories`: Active stages `[1, 2, 3, 4, 5, 6, 7, 8, 9]`.
- `animated_character`: Active stages `[1, 2, 3, 4, 6, 7, 8, 9]`.
- `scene_layout`: Active stages `[1, 2, 7, 8]`.
- `lookdev_render`: Active stages `[1, 2, 8]`.

## Standard Orchestration Workflow

### 1. Initialize or Resume Persistent State
Before modifying any Blender scene:
- New task: run `scripts/pipeline_state.py init --workdir <dir> --task-id <id> --task-type <type> --profile <profile> --engine <engine> --source-assets <paths>`
- Existing / compacted task: run `scripts/pipeline_state.py resume --workdir <dir> --task-id <id>`
- Always preserve original input assets untouched (store scene backups in `COL_Backup`).

### 2. Prepare & Run Safe-Mode Blender Scripts
Use `scripts/prepare_mcp_script.py`:
- Inspect catalog / verify Safe Mode AST: `python <skills>/blender-director/scripts/prepare_mcp_script.py --action check-safe-mode`
- Generate `execute_blender_code` payload with merged profile thresholds: `--action emit-mcp --script <id> --profile <profile> --params '<json>'`
- Run offline against saved `.blend` via Blender CLI: `--action run-cli --script <id> --blend <file.blend> --profile <profile> --save-result <json>`
- Record every executed script (`record-run`), activated skill (`record-skill`), visual capture (`record-visual`), and design decision (`record-decision`) in `pipeline_state.py`, then validate progression with `advance-gate --stage <n>`.

### 3. Reference Image Workflow
When the user attaches a photo or concept render to match, follow `../references/reference-image-match.md` and emit `../references/reference-analysis-template.md` before geometry operations, matching hero camera first (`CAM_*`) and running multi-iteration visual comparisons.

## Constraints

### MUST DO
- Output an explicit Production Brief and initialize `.blender_pipeline/<task_id>/` before modeling or rigging
- Select an explicit profile from `../references/pipeline/profiles.json` (`pc_hero_character`, `mobile_hero_character`, `roblox_hero_character`, `roblox_custom_rig_character`, `roblox_r15_avatar_marketplace`, etc.) and distinguish Roblox Experiences vs. Marketplace explicitly when targeting Roblox Studio
- Execute Stage 1 (`audit_source_model.py`) before Stage 3 rigging and resolve or document `BLOCKER` topology defects
- Record verified PNG screenshots (`look`) on disk via `pipeline_state.py record-visual`
- Run `qa-review/scripts/run_qa_gate.py` independently at Stage 8 before final delivery
- Report exact Export Maturity (`PREPARED_FOR_EXPORT` / `EXPORTED` / `IMPORTED_IN_ENGINE` / `VALIDATED_IN_ENGINE`) without assuming unexecuted engine tests passed

### MUST NOT DO
- Advance past a stage with unresolved `BLOCKER` findings or skipped required scripts
- Substitute ad-hoc simplified snippets for standardized validation scripts
- Approve rigging solely from normalized weight counts or fitting solely from zero overlap / `min_mm`
- Modify source input asset files in place without backup or overwrite existing user files

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Profiles & Task Matrix | `../references/pipeline/profiles.json` | Initializing task or checking configurable budgets |
| Shared Safe-Mode Helpers | `../references/pipeline/blender_common_helpers.py` | Bundled automatically by `prepare_mcp_script.py` |
| Universal Pipeline | `../references/asset-pipeline.md` | Every asset task |
| Skill Routing | `references/skill-routing.md` | Selecting specialist skills |
| MCP Integration & Tools | `../references/mcp-integration.md`, `../references/mcp-tools.md` | Before MCP execution |
| Validation & Naming | `../references/validation-checklist.md`, `../references/naming-conventions.md` | Naming and checklists |
| Polycount Budgets | `../references/polycount-budgets.md` | Setting target profile |
| Reference Match | `../references/reference-image-match.md`, `../references/visual-match-checklist.md` | Photo/concept attached |
