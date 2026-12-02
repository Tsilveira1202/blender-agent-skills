---
name: using-blender
description: Create, diagnose, validate, render or export Blender 3D assets. Routes modeling, characters and creatures, rigging and skinning, accessories, animation, environments, materials and textures, lighting, Geometry Nodes, simulations, optimization and game-engine delivery. Begin by reading this entrypoint, then open the linked routes.
license: MIT
---

# Using Blender

Identify deliverable, asset type, current stage, target engine/platform, visual direction, and available tools. Ask only when missing input blocks safe execution.

## Adaptive Routing (Auto-Tiered)

Read this file **once**. For pure 3D/Blender tasks without engine gameplay code, `using-blender` is self-contained. When paired with `using-gamedev`, `using-blender` owns 3D modeling, rigging, animation, GLB/FBX export, and Blender QA, while `using-gamedev` owns engine/web runtime and gameplay QA — do not duplicate each other's docs.

| Tier | Mandatory Scope Rules | Specialists & Context Loading | QA Level |
| --- | --- | --- | --- |
| **Direct** | Pure conceptual Blender/API question or trivial 1-step edit needing no specialist | **0 specialists** — answer or act directly | Syntax/sanity check only |
| **Lite** | Focused single-discipline task (material tweak, lighting fix, simple prop, single-concept query) | **1 specialist** (`references/library/<slug>/specialist.md`) | Targeted check on changed item |
| **Standard** | Single-stage static asset work (prop/environment modeling, UV/bake, or static export) | **1–3 specialists**; use `read-plan.py` if 3+ | Active-stage validation + core render |
| **Production** | **Mandatory** for any **rigging + animation**, **character/creature delivery**, **reference matching**, or **multi-stage engine/web export** | **Must include** `blender-director` + `qa-review` + stage specialists via `read-plan.py` | Full QA gate + `verify_glb.py` (for GLB) |

## Batch Routing & Context Budget

1. Select **all** required specialists in one step using **Direct Batch Paths** below (or [character delivery routes](references/character-delivery.md) / category indexes only for unlisted specialists).
2. **When loading 3 or more specialists, run `python -B <using-blender>/scripts/read-plan.py --resolve-deps <slugs...>` once** (defaults to `--max-chars 18000`) instead of reading 3+ full `specialist.md` files. For 1–2 specialists, read `references/library/<slug>/specialist.md` directly in parallel.
3. **Efficiency & automatic fallback:** Never re-read this file or files already loaded via `read-plan.py`. In `Production`, combine modeling, rigging, animation, preview renders, and GLB export into **1** clean Blender run (plus at most **1** fix pass if `verify_glb.py` or visual render fails) instead of multiple separate `prepare_mcp_script.py` CLI invocations. If any helper script (`read-plan.py`, `probe.py`, `pipeline_state.py`) fails or times out, fall back immediately to `read_file` on the needed `specialist.md` or direct Blender CLI execution — never loop or retry the same failing helper more than once.

| Stage / Need | Direct Specialist Path |
| --- | --- |
| Coordination & gates (Production) | `references/library/blender-director/specialist.md` |
| Human / unspecified character | `references/library/character-artist/specialist.md` |
| Creature anatomy | `references/library/creature-artist/specialist.md` |
| Rig, skinning & deformation | `references/library/rigging/specialist.md` |
| Accessories & sockets | `references/library/accessory-fitting/specialist.md` |
| Animation, NLA & retargeting | `references/library/animation/specialist.md` |
| Budgets & optimization | `references/library/asset-optimization/specialist.md` |
| LOD chain & decimation | `references/library/lod-pipeline/specialist.md` |
| Independent QA gates | `references/library/qa-review/specialist.md` |
| Export & maturity model | `references/library/export-pipeline/specialist.md` |
| Engine targets (`unity`, `godot`, `unreal`, `roblox`) | `references/library/<target>-export/specialist.md` |

## Routing, Compatibility & Verification

1. **Production escalation:** Never downgrade a rigged+animated character or multi-stage engine/web asset to `Lite`/`Standard` without `blender-director` and `qa-review`. For character handoffs, use [character delivery routes](references/character-delivery.md).
2. **NLA & GLB animation verification:** When exporting GLB animations with `NLA_TRACKS`, **never** set `strip.mute = True` on exported tracks. Always run `python -B <using-blender>/scripts/verify_glb.py <file.glb> --require-skin --require-anims <names...>` to prove non-frozen keyframe motion (`max - min > 1e-3`).
3. **Compatibility & telemetry:** Run `python -B <using-blender>/scripts/probe.py --check-version` before version-sensitive `bpy` operations, consult [operations guide](references/operations.md), and log metrics via `scripts/telemetry.py` or `pipeline_state.py`.

| Work | Index |
| --- | --- |
| Production planning, reference matching and resumption | [Production](references/indexes/production.md) |
| Modeling, props, vehicles, sculpting and retopology | [Modeling](references/indexes/modeling.md) |
| Characters, creatures, hair and anatomy | [Characters](references/indexes/characters.md) |
| Skeletons, fingers, skin weights and deformation | [Rigging](references/indexes/rigging.md) |
| Sockets, grips, wearables and equipment attachment | [Accessories](references/indexes/accessories.md) |
| Motion, retargeting, clips and temporal verification | [Animation](references/indexes/animation.md) |
| Environments, vegetation, architecture and set dressing | [Environments](references/indexes/environments.md) |
| Shaders, UVs, baked maps and texture budgets | [Materials](references/indexes/materials.md) |
| Cameras, lighting, compositing and render delivery | [Rendering](references/indexes/rendering.md) |
| Geometry Nodes and procedural assets | [Procedural](references/indexes/procedural.md) |
| Cloth, physics and VFX | [Simulation](references/indexes/simulation.md) |
| Archetypes, moods and console-era art direction | [Art direction](references/indexes/art-direction.md) |
| Visual styles and rendering aesthetics | [Styles](references/indexes/styles.md) |
| Game genres, biomes and world settings | [Genres and worlds](references/indexes/genres-worlds.md) |
| Budgets, LODs and collision proxies | [Optimization](references/indexes/optimization.md) |
| Independent evidence and delivery gates | [QA](references/indexes/qa.md) |
| Formats, Unity, Godot, Unreal and Roblox | [Export](references/indexes/export.md) |
