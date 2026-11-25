# Roblox Export Settings, Studio Import & Validation

Deterministic Blender export setup, Roblox Studio import inspection, and **4-State Export Maturity** rules.

## 1. Blender Export Presets (Roblox Studio)

Before exporting, pass Stage 1 (`audit_source_model.py`), Stage 7 (`audit_asset_optimization.py`), Stage 8 (`run_qa_gate.py`), and Stage 9 (`audit_export_readiness.py` with `target_engine="roblox_experience"` or `"roblox_marketplace"`).

### FBX (Primary for Rigs, Accessories, Layered Clothing, Single-Clip Animations)
- `Apply Scalings = FBX Unit Scale` (`apply_scale_options='FBX_SCALE_UNITS'`; keep Blender transforms frozen `scale=(1,1,1)`, `rot=(0,0,0)` — **`1 Stud = 0.28 m`**, verify imported Studio dimensions in studs)
- `Selected Objects = On` (`use_selection=True` so helper scenes/backups do not export)
- `axis_forward='-Z'`, `axis_up='Y'` (right-handed Y-up)
- `Path Mode = Copy` + `Embed Textures = On` (`path_mode='COPY'`, `embed_textures=True`)
- `Add Leaf Bones = False` (`use_leaf_bones=False` — **critical**: avoids spurious extra leaf bones at chain tips)
- `object_types={'ARMATURE', 'MESH', 'EMPTY'}` (preserve `*_Att` / `SOCKET_*` empties and `[Asset]_InnerCage`/`_OuterCage`)
- `Bake Animation = False` (`bake_anim=False`) for character/prop mesh FBX; export **at most 1 Action track** per animation FBX

### glTF 2.0 `.glb` (Clean PBR & Hierarchy Alternative)
- `export_format='GLB'`, `export_yup=True`, `export_apply=True`
- Exports native right-handed Y-up coordinates and maps Principled BSDF `Base Color`, `Metallic`, `Roughness`, `Normal` (`+Y` OpenGL), and `Emission` directly.

## 2. Scale Reference Check (`0.28 m = 1 Stud`)

- Place a **`1.0` stud (`0.28 m`)** or **`5.0` stud (`1.40 m`)** reference block or compute `max(dim_m) / 0.28`.
- Confirm **every** exported `MeshPart` satisfies **`0.001 <= axis_studs <= 2048.0`** visually (noting any axis `< 0.05` studs simulates physically as `0.05` studs) before writing to disk.

## 3. Roblox Studio Import & Post-Import Checklist

> Because local MCP environments typically lack an active Roblox Studio MCP server (`audit_mcp`), reaching `IMPORTED_IN_ENGINE` or `VALIDATED_IN_ENGINE` requires importing in Roblox Studio and saving verifiable screenshot/log evidence before updating `pipeline_state.py record-export-status`.

### 3D Importer & Explorer Verification (`IMPORTED_IN_ENGINE`)
- [ ] Zero 3D Importer errors (triangle limit warnings, negative scale, missing textures, invalid cage names)
- [ ] Dimensions in Explorer match expected **Studs** (`1 stud = 0.28 m`)
- [ ] Each `MeshPart` has clean `SurfaceAppearance` (`ColorMap`, OpenGL `NormalMap`, `RoughnessMap`, `MetalnessMap`, optional `EmissiveMaskContent`, `AlphaMode`)
- [ ] Custom Rig uses `AnimationController` + `Animator`; R15/Avatar uses `Humanoid` + `Animator`; `PrimaryPart` / `Root` positioned cleanly at origin with `0` Root weights
- [ ] `Attachment` (`*_Att`) world pivots and `[Asset]_InnerCage`/`_OuterCage` (`WrapLayer`/`WrapTarget`) hierarchy intact

### Runtime & Playtest Verification (`VALIDATED_IN_ENGINE`)
- [ ] `Animator:LoadAnimation()` plays clips cleanly with zero foot sinking, popped joints, or weapon drift
- [ ] `RenderFidelity` (`Automatic` / `Precise` / `Performance`) inspected at distance without broken silhouettes
- [ ] `CollisionFidelity` (`Box`, `Hull`, `Default`, `PreciseConvexDecomposition`) tested physically (`CanCollide`, character walkthrough, raycasts/hitboxes)
- [ ] Lighting / Atmosphere test: albedo not crushed or clipping (`< 100%` emissive bloom blowouts), normal tangent direction accurate under dynamic sun + point lights
- [ ] Viewport test on mobile emulation / performance stats (`< 20k` tri `MeshPart`s, VRAM budget healthy)
