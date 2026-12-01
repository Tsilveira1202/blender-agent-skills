# Engine Import

## Unreal Engine 5

1. Import FBX with Combine Meshes off for modular
2. Import Normals: Import Normals and Tangents
3. Transform: Verify scale — may need 0.01 if Blender 1m = UE 1cm
4. Materials: Create Material Instances from imported slots
5. Collision: Import `SM_*_COL` as UCX/UBX

## Unity

1. GLTF or FBX import
2. Scale Factor: 1 (verify)
3. Generate Lightmap UVs if not provided
4. Humanoid rig: Configure Avatar mapping

## Godot 4

1. GLB preferred
2. Root scale 1.0
3. Materials: StandardMaterial3D from PBR textures

## Roblox Studio

1. FBX (`Apply Scalings=FBX Unit Scale`, `Add Leaf Bones=False`, `Path Mode=Copy`, `Embed Textures=On`, `Selected Objects=On`, `Bake Animation=False` unless 1 clip) or GLB
2. Scale: `1 Stud = 0.28 m` (`25:7` ratio); visual bounds `0.001`–`2,048` studs per axis (`< 0.05` studs physics simulates as `0.05` studs)
3. Materials: Strictly `1` material per `MeshPart` (`SurfaceAppearance` expects `[0,1]` UVs + OpenGL `+Y` NormalMap + zero active procedural nodes; tiling surfaces use `MaterialVariant`)
4. Geometry & Rigs: Experiences allow `<= 20,000` tris / `<= 65,535` verts per `MeshPart` and Custom Rigs (`AnimationController` + `Animator`); Marketplace enforces R15 (`<= 10,742` tris), Accessories (`<= 4,000` tris), `<= 2048` textures, and `_InnerCage` + `_OuterCage` pairs
5. LOD & Physics: Configured in Studio via `RenderFidelity` and `CollisionFidelity`

## First Import Test Checklist

- [ ] Known dimension matches (door = 2m)
- [ ] Normals correct (no black faces)
- [ ] Textures assigned
- [ ] Pivot at expected location
- [ ] Animation plays (if rigged)
