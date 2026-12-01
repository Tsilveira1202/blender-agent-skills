# Modeling

Choose specialists by the current acceptance criteria. Open a required dependency when selecting its specialist.

## [blender-modeler](../library/blender-modeler/specialist.md)

Core Blender modeling specialist for Edit Mode, modifiers, collections, precision modeling, and scene organization. Use for general 3D modeling, blockouts, cleanup, non-destructive workflows, and scene structure in Blender via MCP.

- Activate for model, blockout, edit mode, modifier, collection, mesh, primitive, snap, pivot, scene organization.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [hard-surface](../library/hard-surface/specialist.md), [environment-artist](../library/environment-artist/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md), [uv-workflow](../library/uv-workflow/specialist.md)
- Scripts — —
- References — [modifier-stack.md](../library/blender-modeler/references/modifier-stack.md), [scene-organization.md](../library/blender-modeler/references/scene-organization.md), [asset-pipeline.md](../library/references/asset-pipeline.md), [mcp-integration.md](../library/references/mcp-integration.md), [naming-conventions.md](../library/references/naming-conventions.md)

## [hard-surface](../library/hard-surface/specialist.md)

AAA hard surface modeling for sci-fi, industrial, military, vehicles, weapons, robotics, and mechanical props. Use for boolean/bevel workflows, panel lines, greebles, chamfers, and manufacturing-accurate surfaces in Blender via MCP.

- Activate for hard surface, sci-fi, industrial, military, vehicle, spaceship, weapon, robot, machinery, boolean, bevel, panel line, greeble, mechanical.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [blender-modeler](../library/blender-modeler/specialist.md), [materials](../library/materials/specialist.md), [uv-workflow](../library/uv-workflow/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md), [vehicle-artist](../library/vehicle-artist/specialist.md), [prop-artist](../library/prop-artist/specialist.md), [accessory-fitting](../library/accessory-fitting/specialist.md)
- Scripts — —
- References — [boolean-workflow.md](../library/hard-surface/references/boolean-workflow.md), [greeble-patterns.md](../library/hard-surface/references/greeble-patterns.md), [asset-pipeline.md](../library/references/asset-pipeline.md)

## [prop-artist](../library/prop-artist/specialist.md)

Everyday and hero prop modeling for furniture, tools, household objects, kitbash parts, and readable game props. Use when hard-surface is too sci-fi/mechanical and the asset is a grounded prop.

- Activate for prop, props, furniture, chair, table, bottle, tool, kitbash, household, everyday object, hero prop, set prop.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [blender-modeler](../library/blender-modeler/specialist.md), [hard-surface](../library/hard-surface/specialist.md), [accessory-fitting](../library/accessory-fitting/specialist.md), [materials](../library/materials/specialist.md), [uv-workflow](../library/uv-workflow/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md), [set-dressing](../library/set-dressing/specialist.md)
- Scripts — —
- References — [everyday-prop-checklist.md](../library/prop-artist/references/everyday-prop-checklist.md), [kitbash-library.md](../library/prop-artist/references/kitbash-library.md), [prop-tiers.md](../library/prop-artist/references/prop-tiers.md)

## [retopology](../library/retopology/specialist.md)

Production retopology for animation-ready, low-poly, quad-dominant meshes with proper edge loops and efficient polygon flow. Use after sculpting or high-poly modeling before rigging and UV work in Blender via MCP.

- Activate for retopo, retopology, edge loop, quad, topology, animation ready, poly reduction, remesh.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [character-artist](../library/character-artist/specialist.md), [creature-artist](../library/creature-artist/specialist.md), [sculpting](../library/sculpting/specialist.md), [uv-workflow](../library/uv-workflow/specialist.md)
- Scripts — —
- References — [polycount-budgets.md](../library/references/polycount-budgets.md), [facial-retopo.md](../library/retopology/references/facial-retopo.md), [game-cinematic-topo.md](../library/retopology/references/game-cinematic-topo.md)

## [sculpting](../library/sculpting/specialist.md)

Blender sculpting for organic and hard surface detail using Dyntopo, multiresolution, brushes, alpha workflow, wrinkles, and damage. Use when high-frequency surface detail is needed before retopology in Blender via MCP.

- Activate for sculpt, dyntopo, multires, brush, wrinkle, damage, organic detail, surface detail, alpha.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [retopology](../library/retopology/specialist.md), [character-artist](../library/character-artist/specialist.md), [creature-artist](../library/creature-artist/specialist.md), [blender-modeler](../library/blender-modeler/specialist.md)
- Scripts — —
- References — [brush-guide.md](../library/sculpting/references/brush-guide.md), [specialist.md](../library/texture-workflow/specialist.md)

## [vehicle-artist](../library/vehicle-artist/specialist.md)

Dedicated vehicle modeling for cars, trucks, aircraft, ships, boats, mechs, and transit assets with proportion, panel flow, and game LOD awareness in Blender via MCP.

- Activate for vehicle, car, truck, aircraft, plane, ship, boat, mech, tank, motorcycle, transit, chassis, bodywork.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [hard-surface](../library/hard-surface/specialist.md), [blender-modeler](../library/blender-modeler/specialist.md), [materials](../library/materials/specialist.md), [lod-pipeline](../library/lod-pipeline/specialist.md), [collision-proxy](../library/collision-proxy/specialist.md), [export-pipeline](../library/export-pipeline/specialist.md)
- Scripts — —
- References — [proportion-blockout.md](../library/vehicle-artist/references/proportion-blockout.md), [vehicle-lod-targets.md](../library/vehicle-artist/references/vehicle-lod-targets.md), [vehicle-object-split.md](../library/vehicle-artist/references/vehicle-object-split.md)
