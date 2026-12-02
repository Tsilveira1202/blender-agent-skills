# Changelog

## 0.3.0-alpha · 2026-12-01

- **Adaptive Routing & Mandatory Production Escalation (`router/SKILL.md`):** Added `Direct`, `Lite`, `Standard`, and `Production` tiers; enforced mandatory escalation to `blender-director` + `qa-review` for rigging + animation, character/creature delivery, reference matching, and multi-stage engine/web exports; added cross-library cooperation rules with `using-gamedev`.
- **Batch Routing & Context Budget (`router/scripts/read-plan.py`):** Defaulted `--max-chars` to `18000`, added `--resolve-deps`, `--tier`, `--telemetry-out`, deduplication, and automatic fallback instructions when helper scripts fail.
- **Deterministic GLB Validator (`router/scripts/verify_glb.py`):** Added binary glTF/GLB inspection verifying meshes, `JOINTS_0`/`WEIGHTS_0` skinning, and non-zero keyframe motion (catching muted/frozen NLA exports with `FROZEN_ANIMATION`).
- **Adaptive QA, Compatibility & Telemetry:** Added `--qa-level {auto,lite,standard,production}` to `run_qa_gate.py`, `--check-version`/`--engine` to `probe.py`, `router/scripts/telemetry.py`, and `--task-type`/`--engine` aliases + `record-telemetry` in `pipeline_state.py`.
- **Preservation & Installer Integrity:** Preserved all 96 Blender specialists in both Router (`using-blender`) and Full (`dist/full`) modes; kept Router as default global install with conflict protection against simultaneous Full coexistence.
- **Known Windows Nested-CLI Limitation:**
  - *Proven facts:* Spawning `agy.exe` nested inside an already-sandboxed Antigravity agent terminal on Windows failed with exit code `-1073741502` (`STATUS_DLL_INIT_FAILED`) on consecutive runs (reproduced even in an empty workspace with 0 skills), whereas running the exact same isolated benchmark directly from a local user PowerShell succeeded.
  - *Hypothesis:* Windows AppContainer / nested sandbox job-object or desktop-heap limits when nesting multiple `agy.exe` sessions inside another agent's sandboxed shell.

## 0.2.0-alpha · 2026-12-01

- Corrected the accessory clearance regression fixture to exercise two distinct animated poses. A single-frame run still returns `PARTIAL`, as required by the existing validator.
- Made `prepare_mcp_script.py --action emit-mcp` write UTF-8 when piping its payload to another process.
- Reduced repetition in the Router's category indexes and guided agents toward current-stage references and specific script parameters.
- Added direct routes for character delivery and a check for unread required specialists before responding.
- Added `router/scripts/read-plan.py` for compact read-only planning excerpts across selected specialists.
- Hardened `pipeline_state.py` and `run_qa_gate.py`: strict stage-gate ordering, downstream and working-asset audit invalidation, SHA-256 result/evidence integrity checks, `--phase {pre_export,final}` QA separation, export-maturity prerequisite guards, visual freshness + explicit inspection verification (`--inspected` / `--notes`), non-overwrite `init` protection, and exclusive `.lock` concurrency control.
- Made universal non-interactive global installation the default of `install/portable.py` (`python -B install/portable.py install`), auto-detecting compatible agents, defaulting to Router mode (`using-blender` with 96 specialties), deduplicating shared roots (`~/.agents/skills`), preserving third-party skills, and supporting single-command `status`/`update`/`uninstall`.

## 0.1.0-alpha · 2026-12-01

- Added the single-entrypoint Router, generated specialist indexes and the Full compatibility bundle.
- Added an independent Python installer with project/global path selection, SHA-256 receipts, reversible mode switching, retained backups and interruption recovery.
- Added the baseline inventory, a Windows/Linux/macOS CI matrix, isolated architecture tests, and a 46-case routing benchmark.
- Corrected the preexisting optional relationship `surreal-mood` to `dream-surreal-mood`. Preserved all pipeline script bytes and profiles.
- Closed validation for controlled field testing after three paired Codex scenarios and one isolated Blender MCP audit with Safe Mode. Recorded the inherited accessory-fitting failure on Blender 5.3.0 and the limits of Antigravity discovery, token measurement and engine validation.

All notable changes to the **blender-skills** distribution package will be documented in this file.

> **Versioning Policy:** The overall distribution follows [Semantic Versioning](https://semver.org/). Individual `SKILL.md` frontmatter versions, Python pipeline schema versions, and installation manifest schemas are versioned independently and preserved alongside the package version in `VERSION`.

---

## [0.1.0-beta.1] - 2026-11-25 (Pre-Release)

> **Pre-Release Notice:** `v0.1.0-beta.1` is a pre-release distribution intended for testing and validation of packaging, installation, discovery, and targeted workflows. Do **not** treat this release as stable yet.

### Origin & Upstream Baseline
- Forked/extended from [`arjun988/blender-skills`](https://github.com/arjun988/blender-skills) (MIT License), inheriting the multi-skill Blender domain library and base shared reference docs.

### Ecosystem & Pipeline Architecture
- **Shared References & Discovery Fixes:** Fixed relative `../references/` linking across Skills and standardized Antigravity exclusion (`exclude: ["references"]`) so `references/` stays accessible to agents without cluttering active Skill discovery.
- **`accessory-fitting` (`v2.1.0`):** Implemented structured socket/bone fitting (`SOCKET_*` / `*_Att`), weight transfer helpers, BVH overlap & per-region clearance distributions, contact coverage checks, and open-mesh signed-distance caveats.
- **9-Stage Production Pipeline (`blender-director` `v2.1.0`):** Replaced ad-hoc coordination with gated stages (Source Audit -> Geometry Prep -> Rigging & Skinning -> Deformation Validation -> Accessory Integration -> Animation & Temporal Validation -> Optimization -> Independent QA Gate -> Export & Engine Validation).
- **Executable Safe-Mode Validators & Shared Library:** Added `blender_common_helpers.py`, `prepare_mcp_script.py` (`emit-mcp`, `run-cli`, `check-safe-mode` AST verification), and specialized `audit_*.py` / fitting scripts.
- **Consolidated Production Profiles:** Created `profiles.json` defining configurable thresholds across asset categories, task types, and target engines (`unity_humanoid`, `unity_generic`, `godot4_glb`, `unreal5_fbx`, `blend_only`, `roblox_experience`, `roblox_marketplace`).
- **Independent QA Gate & Persistent Context:** Implemented `qa-review/scripts/run_qa_gate.py` (contradiction detection and pass/partial/fail gating) and `blender-director/scripts/pipeline_state.py` to survive long sessions and context compaction.
- **Roblox Studio Integration (`roblox-export` `v1.0.0`):** Added first-class Roblox Experience & Marketplace support (20k tris / 65,535 verts per `MeshPart`, `0.001` visual vs. `0.05` physics stud rules, `10,742` R15 avatar / `4,000` accessory limits, `SurfaceAppearance`, `_Att` / `_InnerCage` / `_OuterCage` checks) audited against Roblox Creator Hub specifications to prevent false blockers.
- **Portability & Dynamic Verification:** Removed machine-specific paths and fixed Skill/Junction counts from tests and scripts; added dynamic catalog/manifest checks and zero-`__pycache__` enforcement.
- **Incremental Targeted Testing Policy:** Added `references/pipeline/tests/run_all_tests.py` supporting `--static-only`, `--mode targeted`, `--only`, and `--mode full` so maintenance runs test proportionally to change scope without relaxing asset quality gates.

### Distribution, Installer & Documentation (`v0.1.0-beta.1`)
- Packaged the Blender Skills ecosystem cleanly under `skills/` (excluding unrelated 3rd-party Skills such as `find-skills`).
- Added Windows PowerShell automation (`install/blender-skills.ps1`) supporting `Install`, `Update`, `Uninstall`, `Status`, `Versions`, and `Recover`, with `-DryRun`, `-Force`, `-TargetDir` isolation, SHA-256 local-modification protection, backups, automatic rollback on update failure, and selective uninstallation via `.blender-skills-manifest.json`.
- Added dynamic catalog generator (`install/generate_skills_guide.py`) and isolated installer test suite (`install/test_installer.ps1`).
- Added bilingual English and Brazilian Portuguese documentation (`README.md`, `README.pt-BR.md`, `QUICKSTART.md`, `SKILLS_GUIDE.md`, `COMPATIBILITY.md`, `docs/en/`, `docs/pt-BR/`, `examples/`).
- Configured lean GitHub Actions workflows (`.github/workflows/ci-fast.yml` and manual/release-only `.github/workflows/ci-full-blender.yml`).
