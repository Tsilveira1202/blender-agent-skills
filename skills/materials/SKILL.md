---
name: materials
description: Blender PBR and stylized material creation for metal, wood, concrete, fabric, glass, dirt, rust, and procedural shaders. Use for look development, material reuse, and production shading in Blender via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "1.1.0"
  domain: blender
  role: specialist
  triggers: material, shader, PBR, procedural, metal, wood, fabric, glass, rust, moss, Principled BSDF, SurfaceAppearance
  related-skills: texture-workflow, uv-workflow, lighting, rendering, roblox-export
---

# Materials

Production shading with material reuse. PBR-accurate or intentionally stylized. Minimal unique materials.

## When to Use

- Look development after UVs
- Procedural material creation
- Master material library setup
- Material variation from shared masters
- Engine export material preparation

## Workflow

```
Master Materials → Instance Variations → Object Assignment
    → Vertex Color/Mask Setup → Validation → Export Prep
```

## Master Material Library

Create reusable masters in `MAT_` prefix:

| Master | Base Setup (Principled BSDF 4.0+/5.x) |
|--------|----------------------------------------|
| MAT_Metal_Base | Principled: `Metallic` 1.0, adjustable `Roughness` |
| MAT_Plastic_Base | Principled: `Metallic` 0.0, `Specular IOR Level` 0.5 |
| MAT_Fabric_Base | Principled + `Sheen Weight` |
| MAT_Glass_Base | Principled: `Transmission Weight` 1.0, `IOR` 1.45 |
| MAT_Emissive_Base | Principled: `Emission Color` + `Emission Strength` |
| MAT_Organic_Base | `Subsurface Weight` + `Subsurface Scale`/`Radius` |

Instance variations: duplicate master, adjust parameters only.

## PBR Value Ranges

| Material | Metallic | Roughness | Notes |
|----------|----------|-----------|-------|
| Polished metal | 1.0 | 0.1–0.3 | |
| Brushed metal | 1.0 | 0.4–0.6 | `Anisotropic` if available |
| Painted metal | 0.0 | 0.3–0.5 | `Base Color` = paint |
| Plastic | 0.0 | 0.3–0.6 | |
| Rubber | 0.0 | 0.7–0.9 | |
| Concrete | 0.0 | 0.8–0.95 | |
| Wood (raw) | 0.0 | 0.5–0.7 | |
| Glass | 0.0 | 0.0 | `Transmission Weight` 1.0 |
| Skin | 0.0 | 0.4–0.6 | `Subsurface Weight` 0.1–0.3 |
| Fabric | 0.0 | 0.7–0.9 | `Sheen Weight` |

## Procedural Material Patterns

**Wear mask:** Noise → ColorRamp → Lerp between clean/worn
**Edge wear:** Bevel node → Pointiness or Ambient Occlusion
**Dirt accumulation:** AO inverted → multiply with dirt color
**Rust:** Noise mask on metal → orange/brown color override

## Material Count Budget

| Asset Type | Max Materials |
|------------|---------------|
| Hero prop | 3–5 |
| Standard prop | 1–2 |
| Modular piece | 1 (atlas) |
| Character | 3–8 (body, cloth, eyes, hair) |
| Environment module | 1–2 |

## Vertex Color Usage

- RGB: variation masks (wear, moss, color variation)
- R: wear amount, G: dirt, B: wetness
- Document channel usage in material notes

## Stylized Materials

See stylized-style skill. Key differences:
- Flatten roughness range
- Hand-painted base color priority
- Rim light via Fresnel mix
- NPR toon shaders if project requires

## MCP Integration

1. Create material slots via MCP
2. Assign materials to objects via MCP
3. Set Principled BSDF parameters via `execute_blender_code`:
   - Locate nodes by `n.type == "BSDF_PRINCIPLED"` (never by localized name)
   - Resolve sockets defensively for Blender 4.0+/5.x (`inputs.get("Specular IOR Level") or inputs.get("Specular")`, `Emission Color`, `Transmission Weight`, `Subsurface Weight`, `Sheen Weight`)
   - In Blender 5.0+, `mat.use_nodes` is always `True` (don't toggle it off)
   - Set data textures (roughness, metallic, normal) to `Non-Color`
4. Query material count per scene (`get_scene_info`) and validate via `look(mode="camera", shading="material")`
5. Verify material names follow convention

## Roblox `SurfaceAppearance` Notes

- Strictly **`1` material (`SurfaceAppearance`)** per Roblox `MeshPart`, with `[0, 1]` UVs whenever using `SurfaceAppearance` (use Studio **`MaterialVariant`** with `StudsPerTile` for repeating textures outside `[0, 1]`).
- Map Principled BSDF image textures cleanly: `ColorMap` (`sRGB`), `NormalMap` (**OpenGL `+Y`**, `Non-Color`), `RoughnessMap` (`Non-Color`), `MetalnessMap` (`Non-Color`), and `EmissiveMaskContent` (`Non-Color` mask + Studio tint/strength). Texture caps: `<= 4096×4096` (Experiences; streaming auto-downscales on mobile) and `<= 2048×2048` strict (Marketplace; `1024×1024` recommended).
- Set `AlphaMode` appropriately in Studio (`Overlay`, `Transparency` with `MeshPart.Transparency=0` for sharp cutouts or `>= 0.02` for soft blending, `TintMask`, or `Opaque`).
- **Bake Procedural Graphs:** Blender procedural nodes (`Noise`, `Voronoi`, `ColorRamp`, `Bevel`, `Mix Shader`, `AO`) do **not** transfer to Roblox Studio and must be baked to PBR textures before export.

## Constraints

### MUST DO
- Reuse master materials; instance variations
- Name materials `MAT_[Surface]_[Descriptor]`
- Match PBR values to style skill direction
- Limit material count per asset budget
- Test materials in target lighting setup

### MUST NOT DO
- Unique material per object (unless hero)
- PBR values outside physically plausible range (realistic style)
- Skip vertex color masks for variation
- Leave default material names
- Finalize materials before UVs complete

## Reference Guide

| Topic | Reference | Load When |
|-------|-----------|-----------|
| Surface recipes | `references/surface-recipes.md` | Specific materials |
| Procedural nodes | `references/procedural-patterns.md` | Wear, dirt, variation |
