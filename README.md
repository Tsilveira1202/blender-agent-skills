# blender-skills

[![Version](https://img.shields.io/badge/version-v0.1.0--beta.1-orange.svg)](./VERSION)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> **Pre-Release (`v0.1.0-beta.1`):** Gated 3D game-asset production ecosystem for **Blender + Blender MCP**, AI coding agents (**Google Antigravity**, **Claude Code**, **OpenAI Codex**), and target engines (**Unity**, **Godot 4**, **Unreal Engine 5**, **Roblox Studio**).

🇧🇷 **Português:** Leia em [`README.pt-BR.md`](./README.pt-BR.md) | ⚡ **Quickstart:** [`QUICKSTART.md`](./QUICKSTART.md) | 📚 **Full Skills Catalog:** [`SKILLS_GUIDE.md`](./SKILLS_GUIDE.md)

---

## 1. Project Purpose & Origin

**blender-skills** packages and extends [`arjun988/blender-skills`](https://github.com/arjun988/blender-skills) (MIT License) from a specialist documentation library into an end-to-end **verified 3D production pipeline**. Instead of relying on unverified LLM prose, [`blender-director`](./skills/blender-director/SKILL.md) enforces sequential validation gates, shared metric helpers, Safe-Mode MCP script execution, context persistence, and an independent QA Gate.

---

## 2. Key Capabilities

- **Dynamic Multi-Discipline Library:** `96` active Blender Skills covering modeling, rigging, accessory fitting, animation, optimization, QA, style/world art direction, and engine export ([`SKILLS_GUIDE.md`](./SKILLS_GUIDE.md)).
- **9-Stage Gated Production Pipeline:** Source audit -> Geometry prep -> Rigging/skinning -> Deformation validation -> Accessory fitting -> Animation temporal checks -> Optimization -> Independent QA Gate -> Export readiness ([`skills/references/asset-pipeline.md`](./skills/references/asset-pipeline.md)).
- **Executable MCP-Safe Validators:** Pre-audited AST checks via `prepare_mcp_script.py` (`emit-mcp` / `run-cli`) sharing standardized tolerances across `22` asset profiles and `7` engine profiles in [`profiles.json`](./skills/references/pipeline/profiles.json).
- **Precision Accessory Fitting (`accessory-fitting`):** `SOCKET_*` / bone constraints, weight transfer, BVH overlap, contact coverage percentages, and open-mesh signed-distance honesty.
- **Independent QA Gate & Persistent Context:** `run_qa_gate.py` reads disk-persisted metrics (`pipeline_state.py`), catches metric-vs-ergonomics contradictions, enforces 4-State Export Maturity, and classifies strictly (`PASS`, `PASS WITH NOTES`, `PARTIAL`, `FAIL`).
- **First-Class Roblox Studio Support (`roblox-export`):** Strict separation between **Roblox Experiences** (custom rigs, `20k` tris/`65,535` verts per `MeshPart`) and **Marketplace** (`10,742` R15 avatar / `4,000` accessory caps, `_Att`, `_InnerCage`/`_OuterCage`).

---

## 3. Architecture Overview

```text
User Prompt (Antigravity / Claude Code / Codex)
      │
      ▼
skills/blender-director/SKILL.md ──▶ Selects Specialist Skills dynamically
      │
      ├── skills/<specialist>/SKILL.md + scripts/*.py
      ├── skills/references/            (shared guides, profiles.json, helpers, portable tests)
      └── <workdir>/.blender_pipeline/  (persisted manifests, raw JSON results, visual captures)
```

- Shared `skills/references/` stays centralized outside agent skill registration (`"exclude": ["references"]` in Antigravity) while relative `../references/...` paths resolve identically inside the repository and user installations.
- See [`docs/en/technical-guide.md`](./docs/en/technical-guide.md) and [`docs/en/testing-policy.md`](./docs/en/testing-policy.md).

---

## 4. Supported Agents & Target Engines

- **AI Coding Agents (Windows):** Google Antigravity (`skills.json`), Claude Code (`~/.claude/skills` junctions), OpenAI Codex (native `~/.agents/skills` or custom junctions).
- **3D Authoring:** Blender 4.x / 5.x via Blender MCP (or headless CLI).
- **Target Engines:** Unity (`unity_humanoid` / `unity_generic`), Godot 4 (`godot4_glb`), Unreal Engine 5 (`unreal5_fbx`), Roblox Studio (`roblox_experience` / `roblox_marketplace`).

> Check exact verification boundaries (structural vs. synthetic vs. in-engine runtime) in [`COMPATIBILITY.md`](./COMPATIBILITY.md).

---

## 5. Prerequisites

- **Windows 10/11** with PowerShell 5.1+ or 7+ (no admin rights required)
- **Git for Windows** (with Git Credential Manager or SSH if repository is private — never embed tokens)
- **Python 3.10+** (for static checks, QA Gate, persistence, catalog scripts)
- **Blender 4.x / 5.x + Blender MCP** configured in your AI agent

---

## 6. Quick Installation & Maintenance

```powershell
# Clone repository
git clone https://github.com/Tsilveira1202/blender-skills.git
cd blender-skills

# Install globally for all auto-detected agents (Antigravity, Claude Code, Codex)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -SourcePath .

# Or install directly from GitHub at a specific version / specific agents:
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Version v0.1.0-beta.1 -Agents antigravity,claude-code,codex
```

### Maintenance Commands

```powershell
# Inspect installed version, local modifications, and backups
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Status

# Query available remote versions
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Versions

# Update safely (checks SHA-256 local edits, backs up first, auto-rollbacks on error)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update

# Restore from latest backup
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Recover

# Selective uninstall (removes only manifest-tracked items; keeps 3rd-party skills & MCPs)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Uninstall
```

Full guide (including private-repo auth and troubleshooting): [`docs/en/installation.md`](./docs/en/installation.md)

---

## 7. Prompt Examples

You can invoke workflows naturally without naming individual Skills — see [`examples/prompts-en.md`](./examples/prompts-en.md) (`13` scenarios covering import audit, character rigging, weapon fitting, animations, optimization, environments, Unity, Godot, Unreal, Roblox, and QA review).

---

## 8. Known Limitations

- **Skills CLI (`npx skills add`) is incomplete:** Testing confirmed `npx skills add` discovers `SKILL.md` skills but **omits shared `skills/references/`** (dropping `profiles.json` and `blender_common_helpers.py`). Use `install/blender-skills.ps1` instead.
- **No automated in-engine runtime tests yet:** Export readiness rules are validated inside Blender; actual import/playtest inside Unity, Godot, Unreal, and Roblox Studio Editors requires manual verification (QA Gate marks incomplete engine states as `PARTIAL`).
- **Windows-first installer:** Linux/macOS automated `.sh` installers are planned in the backlog (Python core is already cross-platform).

---

## 9. License & Credits

- **License:** MIT License ([`LICENSE`](./LICENSE)).
- **Credits & Attribution:** Based on [`arjun988/blender-skills`](https://github.com/arjun988/blender-skills) (`Copyright (c) 2026 blender-skills contributors`), extended with gated validation, `accessory-fitting`, `roblox-export`, QA Gate, installer automation, and bilingual docs ([`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md)).
