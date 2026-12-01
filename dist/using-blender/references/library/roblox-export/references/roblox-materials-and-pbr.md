# Roblox `SurfaceAppearance` PBR & Baking Guide

Authoring materials and baking Blender shader graphs into clean **`SurfaceAppearance`** maps for Roblox Studio.

## 1. Hard `MeshPart` Material Rules

- **Strictly `1` material per `MeshPart`:** A Blender mesh object exported as a Roblox `MeshPart` supports strictly **one** material (`SurfaceAppearance`) and cannot use multi-material slots/IDs cleanly; split multi-material objects into separate meshes or merge textures into a single `[0, 1]` UV atlas / trim sheet.
- **UV Bounds `[0, 1]` vs. `MaterialVariant`:** `SurfaceAppearance` requires UV coordinates inside `[0.0, 1.0]` (`uv_out_of_0_1 == 0`) — UVs pushed outside `[0, 1]` risk clamping/artifacts rather than automatic tiling. For repeating architectural/terrain tiling textures in Experiences, omit `SurfaceAppearance` and assign a Studio **`MaterialVariant`** (`StudsPerTile`) instead.
- **No Unbaked Procedural Graphs:** Studio's 3D Importer reads Principled BSDF image texture connections (`Base Color`, `Metallic`, `Roughness`, `Normal`, `Emission`) — procedural Blender nodes (`ShaderNodeTexNoise`, `ValToRGB`, `ShaderNodeBevel`, `ShaderNodeMix`, `AmbientOcclusion` shader math) **do not translate to Studio** and must be baked before export.

## 2. `SurfaceAppearance` Texture Channels & Color Spaces

| `SurfaceAppearance` Property | Blender Source / Image Setup | Color Space | Notes |
|---|---|---|---|
| **`ColorMap`** | Principled `Base Color` image | `sRGB` | Albedo without baked directional light; avoid pure `0.0` black or `1.0` white |
| **`NormalMap`** | Tangent-space `Normal Map` node | `Non-Color` | Must be **OpenGL** (`+Y` Green up — Blender native). Invert DirectX `-Y` maps before export |
| **`RoughnessMap`** | Principled `Roughness` grayscale image | `Non-Color` | `0.0` (black) = glossy/smooth; `1.0` (white) = rough/matte |
| **`MetalnessMap`** | Principled `Metallic` grayscale image | `Non-Color` | Binary-leaning mask (`0` dielectric, `1` bare metal); keep grey transitions minimal |
| **`EmissiveMaskContent`** | Emissive intensity mask (Red / Grayscale) | `Non-Color` | Driven with Studio `EmissiveTint` and `EmissiveStrength` |

## 3. `AlphaMode` Rules

- **`Overlay`** *(default)*: ColorMap alpha blends transparently over `MeshPart.Color` (useful for decals, paintable team/skin variants).
- **`Transparency`**: Alpha transparency for foliage cards, chainlink fences, or glass:
  - Set `MeshPart.Transparency = 0` in Studio for sharp alpha-cutout leaves/grates (cleaner Z-sorting).
  - Set `MeshPart.Transparency >= 0.02` in Studio for smooth semi-transparent blending (tinted glass, visors).
- **`TintMask`**: RGB or Alpha tinting masks driven by `MeshPart.Color`.
- **`Opaque`**: Ignores alpha channel completely (use when no transparency is needed for best mobile fill-rate).

## 4. Recommended & Hard Texture Sizes

- **Experience hard cap:** `4096×4096` supported; Roblox texture streaming automatically starts low and downscales maps dynamically on lower-end/mobile devices.
- **Marketplace hard cap:** `2048×2048` max (`4096×4096` triggers Marketplace upload rejection; `1024×1024` recommended).
- **Footprint Guide (Performance Recommendation):** `256×256` (~5×5 studs), `512×512` (~10×10 studs), `1024×1024` (~20×20 studs), `2048×2048` large hero landmarks.
