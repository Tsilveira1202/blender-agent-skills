# Modular Accessory & Socket Export (Unity, Godot, Unreal, Roblox)

## 1. Pre-Export Invariants (All Engines)

Before exporting any modular accessory or socketed character:
1. `asset-optimization` PASS + `accessory-fitting` Fit Validation PASS (`0` unresolved blockers).
2. All exported objects (`ARM_*`, `SM_*`, `SOCKET_*`) have **`scale == (1.0, 1.0, 1.0)`**.
3. Standalone rigid weapons/tools intended to attach at runtime have their **grip/attach origin at `(0, 0, 0)`** with consistent forward/up axes matching the character's `SOCKET_*` orientation.
4. Deformable modular clothing/armor pieces have **normalized weights with `<= 4` bone influences per vertex** and **exact matching bone names** to the master skeleton.
5. `object_types` in FBX export includes `'EMPTY'` whenever `SOCKET_*` empties must travel with the rig!

## 2. Unity (`unity-export`)

### Rigid Accessories & Sockets
- **Recommended formats:** `FBX` for skeletal/Humanoid rigs with `SOCKET_*` bone children; `GLB` for static props and modern glTFast pipelines.
- **Socket setup in Blender:**
  - Parent `SOCKET_Hand_R` (Empty) to the exact deform bone (`parent_type='BONE'`, `parent_bone='RightHand'` or `DEF-hand.R`).
  - Export character FBX with `object_types={'ARMATURE', 'MESH', 'EMPTY'}`, `apply_scale_options='FBX_SCALE_ALL'`, `axis_forward='-Z'`, `axis_up='Y'`.
  - In Unity, `SOCKET_Hand_R` appears as a child `Transform` under the bone; instantiate weapon prefab at `localPosition = Vector3.zero`, `localRotation = Quaternion.identity`.
- **Standalone weapon/prop FBX/GLB:** Export centered at grip `(0, 0, 0)` with transforms applied.

### Deformable Modular Gear
- Export base body + rig in one FBX, and modular clothing/armor pieces bound to the **same exact Armature** (with shared bone names and rest pose) in separate FBX files (selecting Armature + single garment mesh).
- In Unity, bind modular `SkinnedMeshRenderer.bones` and `.rootBone` to the master character rig's runtime bone transforms (matching by bone name).

## 3. Godot 4 (`godot-export`)

- **Format:** `GLB` (`bpy.ops.export_scene.gltf`, `export_format='GLB'`, `export_yup=True`, `export_apply=True`).
- **Rigid accessories:**
  - Export `SOCKET_*` empties as glTF nodes (they import as `Node3D` under a `BoneAttachment3D` or directly attach `BoneAttachment3D` to the target bone name inside `Skeleton3D`).
  - Export rigid accessory `.glb` with grip origin at `(0, 0, 0)` and drop directly under the `BoneAttachment3D` / socket node.
- **Deformable modular gear:**
  - Export each wearable `.glb` skinned to the shared `Skeleton3D` hierarchy, or assign all modular `MeshInstance3D` nodes to share the same `Skeleton3D` path in the Godot scene.

## 4. Unreal Engine (`unreal-export`)

- **Format:** `FBX` (`apply_scale_options='FBX_SCALE_ALL'`, `axis_forward='-Z'`, `axis_up='Y'`, `mesh_smooth_type='FACE'`).
- **Rigid accessories & Sockets:**
  - Unreal auto-recognizes empties prefixed `SOCKET_` (`SOCKET_Hand_R`) on static meshes; for skeletal meshes, create/sync `USkeletalMeshSocket` on the `Skeleton` asset matching the exact local offset and Euler rotation verified in Blender `SOCKET_*`.
  - Export static weapon/prop with grip at `(0, 0, 0)` and cm-consistent scale (`1 Blender unit = 1m` → verify `100 UE units` on import).
- **Deformable modular gear:**
  - Export modular armor/clothing `SK_*` meshes referencing the master `SKEL_*` skeleton (`Skeleton` asset in UE5) so `SetLeaderPoseComponent` (formerly `SetMasterPoseComponent`) drives all pieces synchronously.

## 5. Roblox Studio (`roblox-export`)

- **Format:** `FBX` (`path_mode='COPY'`, `embed_textures=True`, `add_leaf_bones=False`, `object_types={'ARMATURE', 'MESH', 'EMPTY'}`) or `GLB` (`1 stud = 0.28 m`).
- **Rigid accessories & Attachments:** Name Studio attachment empties `*_Att` (or `*Attachment` / mapped `SOCKET_*`) with unit scale `(1,1,1)`. Experience accessories allow up to `20,000` tris/`MeshPart`; Marketplace accessories are strictly capped at `4,000` tris, watertight volume, `1` material, `[0,1]` UV.
- **Deformable & Layered Clothing:** Skin deformable items to target bones with `<= 4` influences and **`0` weights on Root**. Marketplace Layered Clothing requires complete `[Asset]_InnerCage` + `[Asset]_OuterCage` meshes sharing original untouched template topology and UVs (`WrapLayer`).

## 6. Post-Export Verification Checklist

- [ ] Standalone rigid prop opens at `(0, 0, 0)` grip pivot with expected scale (`1m` check)
- [ ] `SOCKET_*` transforms present inside exported hierarchy (not stripped by `object_types`)
- [ ] Deformable accessory bone list matches master skeleton 1:1 (no missing or renamed bones)
- [ ] Imported animations play with zero accessory lag, scale distortion, or exploded vertices
