# Third-Party Notices & Attribution

This repository packages, extends, and distributes a derivative production ecosystem built upon the open-source **`arjun988/blender-skills`** project under the MIT License. All original copyrights and permissions are preserved intact in [`LICENSE`](./LICENSE).

---

## 1. Upstream Origin

- **Upstream Repository:** https://github.com/arjun988/blender-skills
- **License:** MIT License (`Copyright (c) 2026 blender-skills contributors`)
- **Upstream Author Reference:** `arjun988` (https://github.com/arjun988)
- **Pinned Base Commit Reflected in Lock History:** `904f095d8f36a6e72adaebb08d07f884a074743d`

### Inherited Components (MIT)

- Core Blender specialist Skills library (82 unmodified base style, genre, world, mood, modeling, lighting, lookdev, VFX, and utility Skills at version `1.0.0`).
- Foundational instructions and shared documentation conventions under `skills/references/` (`mcp-integration.md`, `mcp-tools.md`, `naming-conventions.md`, `polycount-budgets.md`, `reference-analysis-template.md`, `reference-image-match.md`, `validation-checklist.md`, `visual-match-checklist.md`, and base `asset-pipeline.md`).

---

## 2. Derivative Modifications & Structural Additions (`Tsilveira1202`)

Authorship of the original upstream Skills remains attributed to `arjun988/blender-skills`. The following improvements, extensions, and distribution tooling were authored separately and licensed under the same MIT License:

### Newly Authored Skills
- `skills/accessory-fitting/` (`v2.1.0`): Mathematical socket/bone fitting, BVH overlap/clearance distribution auditing, open-mesh honesty checks, weight transfer, and executable fitting validators (`inspect_rig_and_bounds.py`, `create_and_align_socket.py`, `check_mesh_clearance.py`, `transfer_accessory_weights.py`).
- `skills/roblox-export/` (`v1.0.0`): Dedicated Roblox Studio integration distinguishing Roblox Experiences vs. Marketplace, R15 vs. Custom Rig rules, `SurfaceAppearance`, `_Att` attachments, `_InnerCage`/`_OuterCage` layered clothing rules, and 4-state export maturity.

### Upgraded Upstream Skills & Compatibility Enhancements
- `blender-director` (`v2.1.0`): Upgraded to a 9-stage gated production pipeline orchestrator with persistent context management and Safe-Mode MCP script preparation (`prepare_mcp_script.py`, `pipeline_state.py`).
- `rigging` (`v2.1.0`): Added executable rig/weight/deformation audits (`audit_rig_and_weights.py`, `audit_deformation.py`).
- `animation` (`v2.1.0`): Added multi-frame/midpoint temporal animation auditing (`audit_animation_temporal.py`).
- `asset-optimization` (`v2.1.0`): Added source geometry and optimization budget auditing (`audit_source_model.py`, `audit_asset_optimization.py`).
- `qa-review` (`v2.1.0`): Added independent executable QA Gate (`run_qa_gate.py`) and contradiction detection between numerical metrics and visual/rig checks.
- `export-pipeline` (`v2.1.0`), `unity-export` (`v2.0.0`), `godot-export` (`v2.0.0`), `unreal-export` (`v2.0.0`): Added executable export readiness validator (`audit_export_readiness.py`), standardized 4-state Export Maturity tracking, and engine-specific import references.
- `collision-proxy` (`v1.1.0`), `lod-pipeline` (`v1.1.0`), `materials` (`v1.1.0`): Expanded compatibility with automated validation, Roblox Studio texture/material semantics (`MaterialVariant`), and LOD/collision rules.

### Shared Pipeline Infrastructure, Tests & Distribution Tooling
- `skills/references/pipeline/profiles.json` (`v1.0.0`): Consolidated asset, task-type, and engine profiles (PC, Mobile, Stylized, Realistic, Cinematic, Unity, Godot, Unreal Engine, Roblox Studio).
- `skills/references/pipeline/blender_common_helpers.py`: Shared headless Blender/MCP-safe geometry, rig, UV, texture, and metric utilities.
- `skills/references/pipeline/tests/`: Portable dynamic regression and integration suites (`test_skills_core_regression.py`, `test_roblox_integration.py`, `run_all_tests.py`).
- `install/`, `docs/`, `examples/`, `.github/workflows/`, and root governance/documentation files: Windows PowerShell installer/updater/uninstaller/recovery suite, dynamic catalog generator, CI workflows, and bilingual documentation.

---

## 3. Intentionally Excluded Components

- **`find-skills`:** Third-party utility skill excluded from this repository because it is not authored as part of the Blender Skills ecosystem and lacks bundled redistribution licensing metadata.
