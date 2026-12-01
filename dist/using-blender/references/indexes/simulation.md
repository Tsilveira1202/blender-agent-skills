# Simulation

Choose specialists by the current acceptance criteria. Open a required dependency when selecting its specialist.

## [cloth-sim](../library/cloth-sim/specialist.md)

Garment blockout, cloth simulation, pin groups, and bake to shape keys or caches for characters and props in Blender via MCP.

- Activate for cloth, garment, clothing sim, fabric sim, pin group, shape key bake, cloth bake, dress, cape, soft clothing.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [character-artist](../library/character-artist/specialist.md), [physics-sim](../library/physics-sim/specialist.md), [materials](../library/materials/specialist.md), [animation](../library/animation/specialist.md), [export-pipeline](../library/export-pipeline/specialist.md)
- Scripts — —
- References — [bake-targets.md](../library/cloth-sim/references/bake-targets.md), [cloth-settings-presets.md](../library/cloth-sim/references/cloth-settings-presets.md), [pin-and-collide.md](../library/cloth-sim/references/pin-and-collide.md)

## [physics-sim](../library/physics-sim/specialist.md)

Rigid body, soft body, and destruction setups in Blender including constraints, cell fracture debris, and baked caches via MCP.

- Activate for physics, rigid body, soft body, destruction, fracture, debris, constraint, simulation bake, collapse.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [vfx-fx](../library/vfx-fx/specialist.md), [cloth-sim](../library/cloth-sim/specialist.md), [animation](../library/animation/specialist.md), [export-pipeline](../library/export-pipeline/specialist.md), [collision-proxy](../library/collision-proxy/specialist.md)
- Scripts — —
- References — [destruction-pipeline.md](../library/physics-sim/references/destruction-pipeline.md), [rigid-body-presets.md](../library/physics-sim/references/rigid-body-presets.md), [sim-bake-checklist.md](../library/physics-sim/references/sim-bake-checklist.md)

## [vfx-fx](../library/vfx-fx/specialist.md)

Cinematic and game VFX in Blender including smoke, fire, particles, trails, and Geometry Nodes FX setups via MCP.

- Activate for VFX, FX, smoke, fire, explosion, particles, sparks, trails, muzzle flash, magic effect, geometry nodes FX.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [geometry-nodes](../library/geometry-nodes/specialist.md), [physics-sim](../library/physics-sim/specialist.md), [materials](../library/materials/specialist.md), [lighting](../library/lighting/specialist.md), [rendering](../library/rendering/specialist.md), [compositing](../library/compositing/specialist.md)
- Scripts — —
- References — [fx-timing-brief.md](../library/vfx-fx/references/fx-timing-brief.md), [game-fx-export.md](../library/vfx-fx/references/game-fx-export.md), [volume-domain-rules.md](../library/vfx-fx/references/volume-domain-rules.md)
