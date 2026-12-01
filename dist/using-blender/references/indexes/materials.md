# Materials

Choose specialists by the current acceptance criteria. Open a required dependency when selecting its specialist.

## [lookdev](../library/lookdev/specialist.md)

Look development loop for Blender assets combining materials, lighting, camera, and screenshot comparison until shading reads correctly via MCP.

- Activate for lookdev, look development, shading review, material lighting loop, turntable, asset presentation.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [materials](../library/materials/specialist.md), [lighting](../library/lighting/specialist.md), [rendering](../library/rendering/specialist.md), [camera-cinematography](../library/camera-cinematography/specialist.md), [compositing](../library/compositing/specialist.md), [qa-review](../library/qa-review/specialist.md)
- Scripts — —
- References — [lookdev-checklist.md](../library/lookdev/references/lookdev-checklist.md), [lookdev-rig.md](../library/lookdev/references/lookdev-rig.md)

## [materials](../library/materials/specialist.md)

Blender PBR and stylized material creation for metal, wood, concrete, fabric, glass, dirt, rust, and procedural shaders. Use for look development, material reuse, and production shading in Blender via MCP.

- Activate for material, shader, PBR, procedural, metal, wood, fabric, glass, rust, moss, Principled BSDF, SurfaceAppearance.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [texture-workflow](../library/texture-workflow/specialist.md), [uv-workflow](../library/uv-workflow/specialist.md), [lighting](../library/lighting/specialist.md), [rendering](../library/rendering/specialist.md), [roblox-export](../library/roblox-export/specialist.md)
- Scripts — —
- References — [procedural-patterns.md](../library/materials/references/procedural-patterns.md), [surface-recipes.md](../library/materials/references/surface-recipes.md)

## [texture-workflow](../library/texture-workflow/specialist.md)

Production texture workflow for atlases, baking AO/curvature/normal/roughness maps, decals, and texture memory optimization. Use for game-ready texture pipelines in Blender via MCP.

- Activate for texture, bake, normal map, AO, curvature, roughness, metallic, height, atlas, decal, emission.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [uv-workflow](../library/uv-workflow/specialist.md), [materials](../library/materials/specialist.md), [asset-optimization](../library/asset-optimization/specialist.md)
- Scripts — —
- References — [naming-conventions.md](../library/references/naming-conventions.md), [polycount-budgets.md](../library/references/polycount-budgets.md), [bake-troubleshooting.md](../library/texture-workflow/references/bake-troubleshooting.md), [orm-packing.md](../library/texture-workflow/references/orm-packing.md)

## [uv-workflow](../library/uv-workflow/specialist.md)

Production UV unwrapping for seam placement, UV packing, texel density, UDIM, lightmap UVs, and modular UV layouts. Use when preparing meshes for texturing and engine export in Blender via MCP.

- Activate for UV, unwrap, seam, texel density, UV pack, UDIM, lightmap UV, UV layout.
- Skip when applicable. Skip if the work does not need the discipline or visual direction described above.
- Required dependencies — —
- Optional dependencies — [texture-workflow](../library/texture-workflow/specialist.md), [materials](../library/materials/specialist.md), [export-pipeline](../library/export-pipeline/specialist.md)
- Scripts — —
- References — [texel-density.md](../library/uv-workflow/references/texel-density.md), [trim-sheets.md](../library/uv-workflow/references/trim-sheets.md)
