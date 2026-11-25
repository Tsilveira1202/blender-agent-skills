# Compatibility & Verification Matrix

This document strictly distinguishes between **structurally aligned specifications**, **proven agent discovery**, **synthetic Blender tests**, **real production usage**, and **external engine import/runtime states**. Unverified capabilities are never marked as proven.

---

## 1. AI Agent Compatibility

| Agent | Structural Compatibility | Discovery Config Verified | Live Session Skill Recognition | MCP Integration Configured |
|---|---|---|---|---|
| **Google Antigravity** | Verified (`skills.json` + `exclude: ["references"]`) | Tested in live environment & isolated installer suite | **Proven** (all Blender Skills natively recognized) | Uses user's existing `mcp_config.json` (untouched by installer) |
| **Claude Code** | Verified (`SKILL.md` YAML + NTFS junctions in `~/.claude/skills`) | Tested (`junctions` created & resolved by installer tests + core regression) | Structural (expected via junctions; not live-session tested inside this packaging pass) | User-managed (`.mcp.json` / `~/.claude.json`, untouched) |
| **OpenAI Codex** | Verified (`~/.agents/skills` native discovery + custom `-CodexSkillsDir` junction fallback) | Structural + isolated custom-junction test passed | Structural (Codex native `~/.agents/skills` scan documented; not live-session tested inside this task) | User-managed (`~/.codex/config.toml`, untouched) |

---

## 2. Blender, Scripts & Pipeline Verification

| Layer | Status | Scope & Notes |
|---|---|---|
| **Python Validators & Safe Mode AST** | **Proven** | `prepare_mcp_script.py --action check-safe-mode` (`10` registry scripts + `blender_common_helpers.py` pass AST validation) |
| **Static Portability, YAML, JSON, Links** | **Proven** | `run_all_tests.py --static-only` dynamically checks every active Skill, `profiles.json` (`22` asset / `7` engine profiles), relative links, and zero `__pycache__`/local-path leaks |
| **Core Pipeline Synthetic Suites (`A–F`, `emit_mcp`)** | **Proven (Reused Baseline)** | Passed headless Blender 5.x synthetic regression (`7/7`) prior to packaging; only targeted static + installer tests run during pre-release packaging |
| **Roblox Synthetic Integration (`RBX-1..7`)** | **Proven (Reused Baseline)** | Passed headless Blender synthetic tests (`13/13` prior baseline + targeted `RBX-1/2/5/7` after creator-doc accuracy audit) |
| **Real Production Workflow Usage** | **Partial / Case-Scoped** | Pipeline and QA Gate were forged and verified through critical real-asset auditing prior to packaging; independent `qa-review` classifies incomplete engine imports accurately as `PARTIAL` |

---

## 3. Target Engine Maturity Status

| Engine / Profile | Rules & Blender Validators (`PREPARED_FOR_EXPORT`) | Blender Export Execution (`EXPORTED`) | Engine Importer Validation (`IMPORTED_IN_ENGINE`) | In-Engine Runtime Validation (`VALIDATED_IN_ENGINE`) |
|---|---|---|---|---|
| **Unity** (`unity_humanoid`, `unity_generic`) | **Proven** (script checks scale, axis semantics, max `<=4` influences, materials, LODs) | Supported in Blender workflows & specs | **Not automated / Not engine-verified** in CI or this release | **Not validated inside Unity Editor** |
| **Godot 4** (`godot4_glb`) | **Proven** (`audit_export_readiness.py` + `godot-export` rules) | Supported via Blender glTF/GLB exporter | **Not automated / Not engine-verified** | **Not validated inside Godot Engine** |
| **Unreal Engine 5** (`unreal5_fbx`) | **Proven** (`audit_export_readiness.py` + `UCX_` / LOD / FBX rules) | Supported via Blender FBX exporter | **Not automated / Not engine-verified** | **Not validated inside Unreal Editor** |
| **Roblox Studio** (`roblox_experience`, `roblox_marketplace`) | **Proven** (synthetic `RBX-1..7` against Creator Hub specs: `20k` tri/`65,535` vert `MeshPart`, `0.001`/`0.05` stud thresholds, R15 `10,742`, accessory `4,000`, `SurfaceAppearance`, `_Att`, cages) | Supported via Blender FBX/GLB (`0` leaf bones, unit scaling) | **Not engine-verified** (no Roblox Studio MCP installed) | **Not validated inside Roblox Studio** (QA Gate intentionally stops at `PARTIAL` until Studio evidence files are provided) |

---

## 4. Operating System Support

| OS | Official Automated Installer | Python Pipeline / Validators / Tests | Status |
|---|---|---|---|
| **Windows 10/11** | [`install/blender-skills.ps1`](./install/blender-skills.ps1) (NTFS Junctions, no admin required) | Tested on Windows 11 + PowerShell 5.1 / 7+ | **Supported (Primary)** |
| **Linux / macOS** | Not included in `v0.1.0-beta.1` (future backlog) | Portable Python (`pathlib`, `-B`, no Windows drive literals) | **Manual install only / Experimental** |

---

## 5. Distribution Methods

| Method | Completeness | Notes |
|---|---|---|
| **Official Installer (`install/blender-skills.ps1`)** | **Complete** | Installs all Skills, shared `references/`, `profiles.json`, helpers, tests, manifest, junctions, backups & rollback |
| **`npx skills add Tsilveira1202/blender-skills ...`** | **Incomplete** | Discovers `SKILL.md` Skills (`96`), **omits shared `skills/references/`** (`profiles.json`, `blender_common_helpers.py`), breaking shared relative dependencies |
