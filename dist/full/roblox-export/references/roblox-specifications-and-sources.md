# Roblox Specifications & Official Sources

Technical specifications consolidated from Roblox Creator Hub and Blender official documentation (`verified 2026-11-25`). All limits distinguish **Roblox Experiences** (in-game worlds/custom assets) from **Roblox Marketplace** (public catalog avatars/accessories).

## 1. Units, Coordinate Space & `MeshPart` Bounds

| Parameter | Official Specification | Notes |
|---|---|---|
| **Coordinate System** | Right-handed, **Y-Up** (`+Y` up, `-Z` forward for FBX export) | Matches standard glTF 2.0 `.glb` Y-up convention |
| **Unit Conversion** | **`1 Stud = 0.28 m`** (`25:7` ratio; `1 m ≈ 3.5714 studs`) | Standard 1.8m humanoid ≈ `6.43` studs tall |
| **Min Visual Size** | **`0.001` studs** per axis | Dimensions **`< 0.05` studs** render at exact size visually, while Roblox physics/collision simulates them as **`0.05` studs** |
| **Max `MeshPart` Size** | **`2,048` studs** per axis (`~573.44 m`) | Larger imports are automatically scaled down by Studio 3D Importer |
| **Mesh Ceiling** | **`20,000` tris / `~65,535` verts** max per `MeshPart` | 3D Importer may automatically decimate oversized Experience imports; keeping `< 20k` preserves 16-bit mobile indexing |
| **Supported Formats** | **`.fbx`**, **`.gltf`/`.glb`** (rigs, skinning, PBR, 1 anim track); **`.obj`** (static geometry only) | FBX supports only **1 animation track per file** |

## 2. Classification: Platform Mandatory vs. Importer Behavior vs. Performance vs. Marketplace

Never mix hard technical blockers with importer behaviors, optional performance recommendations, or catalog Marketplace-only constraints:

| Category | Rules & Limits |
|---|---|
| **1. Obrigatório da Plataforma (Experiences & Geral)** | `<= 20,000` tris and `<= 65,535` verts per `MeshPart`; min visual size `0.001` studs / max `2,048` studs per axis; **`1` material (`SurfaceAppearance`) per `MeshPart`**; `<= 4` bone influences per vertex; **`0` weights on Root bone** (`(0,0,0)` with frozen transforms); OpenGL `+Y` tangent-space `NormalMap`; up to **`4096×4096`** textures supported; Custom Rigs allowed via `AnimationController` + `Animator` (R6/R15 **never** forced). |
| **2. Limitações / Comportamento do Importador & Engine** | Axes **`< 0.05` studs** render visually (`>= 0.001`) yet simulate physically as `0.05` studs; meshes `> 2,048` studs are auto-scaled down; meshes `> 20,000` tris trigger auto-decimation; `SurfaceAppearance` expects `[0,1]` UVs (UVs outside `[0,1]` clamp/artifact — use Studio **`MaterialVariant`** with `StudsPerTile` for repeating/tiling materials); Studio texture streaming dynamically downscales textures on lower-end mobile/GPU tiers; Blender procedural shader graphs (`Noise`, `ColorRamp`, `Bevel`, `Mix`) do not import and must be baked; FBX carries max **1 animation track/file** (`Animator:LoadAnimation()` preferred over deprecated `Humanoid:LoadAnimation()`); LODs auto-generated via `RenderFidelity`. |
| **3. Recomendações de Desempenho** | Footprint texture guide: **`256×256`** (~5×5 studs), **`512×512`** (~10×10), **`1024×1024`** (~20×20 / balanced cross-device PBR default), **`2048×2048`** focal hero props; mobile polycount budgets (`3.5k–8k`); `RenderFidelity` (`Automatic`: `<250` high, `250–500` mid, `505+` low; `Performance`) & `CollisionFidelity` (`Box` / `Hull` / invisible proxy primitives instead of `PreciseConvexDecomposition` on heavy scenery). |
| **4. Exigências Específicas do Marketplace (`marketplace_mode = true`)** | **R15 Character Body total `<= 10,742` tris** (`DynamicHead <= 4,000`, `Torso [Upper+Lower] <= 1,750`, `LeftArm/RightArm/LeftLeg/RightLeg <= 1,248` each; `< 50` facial bones recommended); **Rigid & Layered Accessories `<= 4,000` tris**; **strict `<= 2048×2048` max texture resolution**; strict `[0,1]` UV and manifold watertight surfaces (layered clothing preserves natural armhole/neck/hem openings while cages remain clean and outward-facing); attachments (`*_Att` or Studio **Accessory Fitting Tool**); **Avatar body `WrapTarget`** (`_OuterCage`) vs. **Layered Clothing `WrapLayer`** (`[Asset]_InnerCage` + `[Asset]_OuterCage` with untouched template topology/UVs and garment strictly inside `_OuterCage`). |

## 3. Official Sources Consulted (`2026-11-25`)

- Roblox 3D Importer & General Modeling Specifications: `https://create.roblox.com/docs/art/modeling`
- Roblox Characters & Rigging Overview: `https://create.roblox.com/docs/art/characters`
- Roblox R15 Character Body Specifications: `https://create.roblox.com/docs/art/characters/specifications`
- Roblox Avatar Setup Specifications: `https://create.roblox.com/docs/avatar/avatar-setup/specifications`
- Roblox Layered Clothing & Cages: `https://create.roblox.com/docs/art/accessories/layered-clothing`
- Roblox Adaptive Animation (`HumanoidRigDescription`, `DigitsRigDescription`): `https://create.roblox.com/docs/avatar/adaptive-animation`
- Roblox Creator Hub Docs (`SurfaceAppearance`, `EmissiveMaskContent`, `AlphaMode`, `CollisionFidelity`, `RenderFidelity`, Blender Export Guide, Marketplace Specs): `https://create.roblox.com/docs`
- Blender Manual (FBX & glTF 2.0 I/O, Principled BSDF, Add Leaf Bones): `https://docs.blender.org/manual/en/latest/`
