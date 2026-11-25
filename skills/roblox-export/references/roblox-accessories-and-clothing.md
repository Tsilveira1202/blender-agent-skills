# Roblox Accessories, Attachments & Layered Clothing Cages

Reference for rigid accessories, deformable gear, attachment anchors (`*_Att`), and Marketplace Layered Clothing (`_InnerCage` / `_OuterCage`).

## 1. Rigid Accessories (`Attachment` / `*_Att`)

- **Attachments in Blender / Studio AFT:** Create an Empty named `*_Att` (`HatAttachment`, `FaceCenterAttachment`, `NeckAttachment`, `RightGripAttachment`, `BodyBackAttachment`, or pipeline `SOCKET_*`), or configure attachments using Roblox Studio's **Accessory Fitting Tool (AFT)** on import.
  - Keep unit scale `(1.0, 1.0, 1.0)` on every Empty and MeshPart.
  - Position accessory geometry flush against the target anatomical surface without gaps (`FLOATING_EXPECTED_CONTACT`) or deep interpenetration (`UNDUE_INTERPENETRATION`), audited with `accessory-fitting/scripts/check_mesh_clearance.py`.
- **Experiences vs. Marketplace:**
  - **Experience rigid gear / held weapons:** Up to `20,000` tris/`MeshPart` (`<= 6,000` recommended for gameplay tools/weapons); origin at grip `(0,0,0)` for runtime `RightGripAttachment` or Motor6D snapping.
  - **Marketplace rigid accessory:** Strict **`<= 4,000` tris**, watertight manifold geometry, `1` material, `[0, 1]` UV, `<= 2048` texture, and matching attachment (`*_Att` Empty or Studio AFT).

## 2. Deformable Accessories (Experience Skinned Gear)

- Bind deformable capes, belts, vests, armor flaps, or packs to the exact target skeleton (`transfer_accessory_weights.py`) with **`<= 4` influences per vertex**, **`0` weights on Root**, and preserved rigid buckles/plates (`rigid_vgroups`).
- Validate extreme poses (`audit_deformation.py`) and intermediate animation frames (`audit_animation_temporal.py`) so moving limbs do not clip or tear garment borders.

## 3. Layered Clothing (`WrapLayer` / `WrapTarget`)

When preparing Layered Clothing (especially for **Roblox Marketplace**):
- **Maximum Accessory Mesh Budget:** **`<= 4,000` tris**, manifold quad-friendly surfaces without non-manifold edges/flipped backfaces (garments naturally keep intentional open neck/armhole/hem openings), `1` material, `[0, 1]` UVs, skinned to R15 bones with `<= 4` influences and `0` Root weights.
- **Required Cage Pair (`WrapLayer` vs. Avatar Body `WrapTarget`):** Avatar base bodies carry an outer body cage (`WrapTarget`); Layered Clothing requires both `[Asset]_InnerCage` and `[Asset]_OuterCage` (`WrapLayer`), with the visual garment mesh kept **strictly between `_InnerCage` and `_OuterCage`** so outer layers wrap without clipping or behaving rigidly.
  - **`_InnerCage`**: Tracks the body contour / `WrapTarget` fit reference underneath the garment.
  - **`_OuterCage`**: Smooth outer envelope enclosing the garment cleanly (`_OuterCage` vertices surround the garment and `_InnerCage` without self-crossing holes).
- **CRITICAL — Never Alter Cage UV or Base Topology:**
  - Do **NOT** delete, add, merge, split, or re-unwrap vertices on Roblox template `_InnerCage` / `_OuterCage` meshes — only conform vertex positions to fit the garment (`WrapLayer`/`WrapTarget` matching relies on original template vertex counts and UVs).
  - Verify both `_InnerCage` and `_OuterCage` are exported cleanly alongside the skinned garment in the same `.fbx` / `.glb` (`audit_export_readiness.py` checks cage pairing completeness).
