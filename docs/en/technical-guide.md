# Technical Architecture Guide

This guide summarizes how the **blender-skills** architecture operates and points directly to canonical internal specifications without duplicating their rules.

---

## 1. Orchestration & Automatic Skill Selection (`blender-director`)
- **Orchestrator:** [`skills/blender-director/SKILL.md`](../../skills/blender-director/SKILL.md)
- AI coding agents automatically load Skill `name`, `description`, and `triggers` metadata from YAML frontmatter. When a user requests a multi-step 3D production task, `blender-director` selects the domain specialists dynamically (`character-artist`, `rigging`, `accessory-fitting`, `animation`, `asset-optimization`, `qa-review`, engine exporters, and optional style/biome/genre guides).
- **Discovery Exclusion Rule:** Shared non-skill documentation and scripts reside under [`skills/references/`](../../skills/references/) and are excluded from agent skill indexing (e.g., `"exclude": ["references"]` in Antigravity `skills.json`) so agents do not treat reference guides as standalone Skills while relative `../references/...` paths always resolve cleanly.

---

## 2. 9-Stage Gated Production Pipeline & Profiles
- **Stage Map & Task Adaptation:** [`skills/references/asset-pipeline.md`](../../skills/references/asset-pipeline.md)
- **Production Profiles Schema:** [`skills/references/pipeline/profiles.json`](../../skills/references/pipeline/profiles.json) (`v1.0.0`)
- Every task binds an `asset_profile` + `task_type` + `engine_profile`. Stages outside the active `task_type` are marked `NOT_APPLICABLE`, while required stages must produce persisted executable evidence before advancing:
  1. **Source Model Audit** (`audit_source_model.py`)
  2. **Geometry Prep & Cleanup** (`COL_Backup` + retopo/UV/normals cleanup + re-audit)
  3. **Rigging & Skinning** ([`skills/rigging/SKILL.md`](../../skills/rigging/SKILL.md) -> `audit_rig_and_weights.py`)
  4. **Deformation Validation** (`audit_deformation.py` across rest & extreme joint poses)
  5. **Accessory Integration** ([`skills/accessory-fitting/SKILL.md`](../../skills/accessory-fitting/SKILL.md) -> `inspect_rig_and_bounds.py`, `create_and_align_socket.py`, `check_mesh_clearance.py`, `transfer_accessory_weights.py`)
  6. **Animation & Temporal Validation** ([`skills/animation/SKILL.md`](../../skills/animation/SKILL.md) -> `audit_animation_temporal.py`)
  7. **Asset Optimization** ([`skills/asset-optimization/SKILL.md`](../../skills/asset-optimization/SKILL.md) -> `audit_asset_optimization.py`)
  8. **Independent QA Gate** ([`skills/qa-review/SKILL.md`](../../skills/qa-review/SKILL.md) -> `run_qa_gate.py`)
  9. **Export & 4-State Maturity** ([`skills/export-pipeline/SKILL.md`](../../skills/export-pipeline/SKILL.md) -> `audit_export_readiness.py`)

---

## 3. Executable Validators, Safe-Mode MCP & Shared Helpers
- **Shared Blender Helpers:** [`skills/references/pipeline/blender_common_helpers.py`](../../skills/references/pipeline/blender_common_helpers.py)
- **Bundler & AST Guard:** [`skills/blender-director/scripts/prepare_mcp_script.py`](../../skills/blender-director/scripts/prepare_mcp_script.py)
- **Blender MCP Rules & Catalog:** [`skills/references/mcp-integration.md`](../../skills/references/mcp-integration.md) and [`skills/references/mcp-tools.md`](../../skills/references/mcp-tools.md)
- `prepare_mcp_script.py` verifies Safe-Mode AST compliance (`--action check-safe-mode`) across every registered validator, bundles `blender_common_helpers.py` + `profiles.json` thresholds cleanly for Blender MCP `execute_blender_code` (`--action emit-mcp`), or runs headless Blender directly (`--action run-cli`).

---

## 4. Persistent Context & Independent QA Gate
- **Persistence Manager:** [`skills/blender-director/scripts/pipeline_state.py`](../../skills/blender-director/scripts/pipeline_state.py)
- Stores task progress, raw script JSON outputs, visual capture paths, and export maturity strictly under `<workdir>/.blender_pipeline/<task_id>/` using relative portable paths so context compaction or agent handoff never loses validated state.
- **QA Gate (`run_qa_gate.py`):** Evaluates persisted disk artifacts rather than agent prose summaries, detects contradictions (e.g., `overlap == 0` paired with floating median grip distance), enforces 4-State Export Maturity (`PREPARED_FOR_EXPORT` -> `EXPORTED` -> `IMPORTED_IN_ENGINE` -> `VALIDATED_IN_ENGINE`), and outputs `PASS`, `PASS WITH NOTES`, `PARTIAL`, or `FAIL`.
- See template & checklist: [`skills/qa-review/references/qa-verdict-template.md`](../../skills/qa-review/references/qa-verdict-template.md) and [`skills/references/validation-checklist.md`](../../skills/references/validation-checklist.md).

---

## 5. Engine-Specific Export Integrations
- **Unity:** [`skills/unity-export/SKILL.md`](../../skills/unity-export/SKILL.md) & [`skills/export-pipeline/references/engine-import.md`](../../skills/export-pipeline/references/engine-import.md) (`unity_humanoid`, `unity_generic`)
- **Godot 4:** [`skills/godot-export/SKILL.md`](../../skills/godot-export/SKILL.md) (`godot4_glb` GLTF/GLB workflow, `-col` / collider naming)
- **Unreal Engine 5:** [`skills/unreal-export/SKILL.md`](../../skills/unreal-export/SKILL.md) (`unreal5_fbx`, `LOD0..N`, `UCX_` collision proxies, `SOCKET_` anchors)
- **Roblox Studio:** [`skills/roblox-export/SKILL.md`](../../skills/roblox-export/SKILL.md) (`roblox_experience` vs. `roblox_marketplace`, R15 vs. Custom Rig, `SurfaceAppearance`, `_Att`, `_InnerCage`/`_OuterCage`, stud budgets)

---

## 6. Extending the Ecosystem (New Skills & Validators)
1. **New Skill:** Create `skills/<skill-name>/SKILL.md` with MIT header fields matching existing skills, concise trigger keywords, and relative links to `../references/...`. Register in `SKILLS_GUIDE.md` via `python -B install/generate_skills_guide.py`.
2. **New Validator:** Author pure Safe-Mode Python (no disallowed imports, classes, lambdas, or decorators — follow [`blender_common_helpers.py`](../../skills/references/pipeline/blender_common_helpers.py)), register it in `SCRIPT_REGISTRY` inside [`prepare_mcp_script.py`](../../skills/blender-director/scripts/prepare_mcp_script.py), add targeted synthetic positive/negative cases under [`skills/references/pipeline/tests/`](../../skills/references/pipeline/tests/), and validate via `--action check-safe-mode` + targeted `--only` runs.

---

## 7. Future Backlog (Out of Scope for `v0.1.0-beta.1`)
- Native POSIX (`bash`/`zsh`) install/update script for Linux and macOS workstations.
- Automated end-to-end import/playtest verification pipelines against headless Unity, Godot, Unreal, and Roblox Studio environments.
- Optional MCP Server discovery helper checks (informational only).
