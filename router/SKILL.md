---
name: using-blender
description: Create, diagnose, validate, render or export Blender 3D assets. Routes modeling, characters and creatures, rigging and skinning, accessories, animation, environments, materials and textures, lighting, Geometry Nodes, simulations, optimization and game-engine delivery. Begin by reading this entrypoint, then open the linked routes.
license: MIT
---

# Using Blender

Identify the deliverable, asset type, current stage, engine and platform, visual direction, technical constraints and available tools. Ask for an input only when its absence changes what can safely be carried out.

## Read-only planning

Start by reading this file alone. Use exact paths from the routes below. For a plan without an available scene, select all requested stages, then use [read-plan.py](scripts/read-plan.py) to read decision-relevant sections from the actual required specialist files in one call. Run `python -B <using-blender>/scripts/read-plan.py blender-director rigging` for a rig or deformation plan, or substitute `accessory-fitting` for an accessory fit. For character delivery, get the specialist names from the [delivery route](references/character-delivery.md). Include Character Artist for a complete human or unspecified character handoff. Each output block identifies its specialist file and line range. Read other required specialists directly and use targeted sections when the reader is unavailable.

Use the validation gates and command examples from these sections. Open additional sections only for a decision the current plan needs. With the routes and required reads resolved, answer from that evidence. For asset execution, follow the specialist's full applicable procedure before acting.

## Routing and evidence

1. For any Blender asset production task, multi-discipline work, reference matching or production handoff, start with [Blender Director](references/library/blender-director/specialist.md). If work already has a pipeline task ID, run its resume command before continuing. Use its stage gates and evidence requirements throughout.
2. Select categories for the current stage from the table. For a character handoff spanning multiple stages, use the direct [character delivery routes](references/character-delivery.md). Include the source-character specialist even when the request emphasizes rigging, animation or export. For an end-to-end plan, resolve every requested stage before drafting it.
3. Keep a short list of required specialist paths for those stages, including the dependencies marked Required. Open each `references/library/<name>/specialist.md` and read the relevant instructions. An index, catalog entry, filename listing or script leaves the specialist document pending. Follow optional specialists when their guidance is needed. Resolve references from the specialist folder or shared library root as documented.
4. Use the [operations guide](references/operations.md) when choosing an execution or evidence backend. Verify available tools and permissions, persist stage evidence, and distinguish Blender checks from engine validation.
5. Before responding, check the required list against the file reads and open any missing specialist documents. If a document cannot be opened, identify the affected stage and its missing guidance in the response.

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
