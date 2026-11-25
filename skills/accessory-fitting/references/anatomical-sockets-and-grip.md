# Anatomical Sockets, Bone Mapping, and Grip Alignment

## 1. Cross-Rig Anatomical Bone Mapping

Use `scripts/inspect_rig_and_bounds.py` first to read exact bone names from the active armature. Common equivalents:

| Anatomical Anchor | Rigify (`DEF-*` / `ORG-*`) | Mixamo (`mixamorig:*`) | Unity Humanoid | Unreal Mannequin (UE4/UE5) |
|---|---|---|---|---|
| **Root / Pelvis** | `spine` / `DEF-spine` | `Hips` | `Hips` | `pelvis` |
| **Lower / Upper Spine** | `DEF-spine.001`..`.003` | `Spine`, `Spine1`, `Spine2` | `Spine`, `Chest`, `UpperChest` | `spine_01`..`spine_05` |
| **Neck / Head** | `DEF-spine.004`..`.006` | `Neck`, `Head` | `Neck`, `Head` | `neck_01`, `head` |
| **Upper Arm (L/R)** | `DEF-upper_arm.L/R` | `LeftArm` / `RightArm` | `LeftUpperArm` / `RightUpperArm` | `upperarm_l` / `upperarm_r` |
| **Forearm (L/R)** | `DEF-forearm.L/R` | `LeftForeArm` / `RightForeArm` | `LeftLowerArm` / `RightLowerArm` | `lowerarm_l` / `lowerarm_r` |
| **Hand / Palm (L/R)** | `DEF-hand.L/R` | `LeftHand` / `RightHand` | `LeftHand` / `RightHand` | `hand_l` / `hand_r` |
| **Thigh / Calf (L/R)** | `DEF-thigh.L/R`, `DEF-shin.L/R` | `LeftUpLeg`, `LeftLeg` | `LeftUpperLeg`, `LeftLowerLeg` | `thigh_l`, `calf_l` |

> **Rigify warning:** Always skin deformable clothing to **`DEF-*`** bones (never control widgets). For `BONE` parenting rigid props in Blender, parent to `DEF-hand.R` / `ORG-hand.R` (or export `SOCKET_*` empties parented to the deform bone that exists in the game skeleton).

## 2. Standardized Socket Catalog (`COL_Sockets`)

| Socket Name | Anchor Bone | Local Origin Placement | Recommended Local Orientation |
|---|---|---|---|
| `SOCKET_Hand_R` / `_L` | Hand / Palm | Center of palm crease (distal to wrist, proximal to middle-finger MCP) | `+Y` along grip barrel/blade forward; `+Z` out of back of hand / thumb-side up (match project spec) |
| `SOCKET_Back` / `_Backpack` | Upper Spine / Chest | Dorsal midline, 10–20 mm posterior to spine/scapula surface | `+Y` backward or up per gear spec; `+Z` world up in rest pose |
| `SOCKET_Head` / `_Helmet` | Head | Cranial base / brow-line center or eye-level center | `+Y` forward (`-Y` in Blender front conventions if matching character) |
| `SOCKET_Hip_L` / `_R` | Pelvis / Thigh top | Lateral iliac crest outside trouser/hip geometry | Aligned vertically along thigh rest vector |
| `SOCKET_Shoulder_L` / `_R` | Clavicle / Upper Arm | Acromion ridge above deltoid curve | Follows upper-arm rest tangent with clearance |
| `SOCKET_OffHand` | Child on Two-Handed Weapon | Forend / second grip zone on weapon mesh | Target for off-hand IK during two-hand poses |

## 3. Clearance & Contact Tolerances (Game-Ready Defaults)

| Accessory Category | Intentional Contact Zone | Minimum Clearance Elsewhere | Allowed Penetration |
|---|---|---|---|
| **Weapons / Tools (Hand)** | Palm + inner fingers (`0.0` to `+1.5 mm`) | `1.5–4.0 mm` at guard/knuckles | `0 mm` (zero finger-through-metal) |
| **Helmets / Masks** | Inner brow/pad contact (`0–2 mm` hidden pad) | `4–12 mm` shell-to-scalp/nose/ears | `0 mm` outer shell through face/hair |
| **Backpacks / Quivers** | Strap pads on traps/chest (`0–1 mm`) | `3–10 mm` pack body behind spine/scapula | `0 mm` rigid pack into torso |
| **Belts / Holsters** | Waist band contact (`+0.5` to `+2 mm` outside hips) | `2–6 mm` holster off thigh during walk/crouch | `0 mm` through pelvis/thigh |
| **Rigid Pauldrons / Plates** | Mounting strap/clavicle (`+2 mm` outside body) | `5–15 mm` swing clearance above deltoid | `0 mm` during `90°` arm raise |
| **Deformable Clothing** | Inner garment offset (`+1.5` to `+5 mm` outside skin) | `+2 mm` base layer; `+4 mm` outer jacket | `0 mm` skin poking through cloth (or cull hidden body faces only if non-swappable) |

## 4. Precision Weapon Grip & Finger Alignment Protocol

1. **Author the weapon pivot at the grip center**:
   - Origin `(0, 0, 0)` sits where the middle-finger / palm grip center holds the handle.
   - Measure grip diameter/thickness via `inspect_rig_and_bounds.py` (typical sword/rifle grip: `28–38 mm` width/depth).
2. **Compute hand-grip axis from armature**:
   - Vector from `hand` head to middle-finger MCP (`finger_middle.01` head) establishes palm length.
   - Vector between index MCP (`finger_index.01`) and pinky MCP (`finger_pinky.01`) establishes the grip axis across the palm!
   - Cross product gives the **palm normal** (pointing inward toward the held weapon).
3. **Align `SOCKET_Hand_R` using those three orthogonal vectors** (see `references/matrix-math-and-constraints.md` for Gram-Schmidt orthogonalization).
4. **Pose fingers quantitatively**:
   - Curl proximal/intermediate/distal phalanges (`finger_*.01/.02/.03`) incrementally (`15°–75°`) around local flexion axis, running `check_mesh_clearance.py` between hand/finger skin and weapon grip until:
     - Fingertips rest within `0–2 mm` of the grip surface without penetrating (`min_signed_dist >= -0.0005 m`).
     - Trigger finger (if firearm) keeps `>= 1.5 mm` clearance around trigger guard and rests cleanly on trigger shoe.
   - Store the clean hand grip pose in a dedicated Pose Asset / Action (`AN_Hand_Grip_<WeaponType>`).
5. **Inspect multi-angle visuals**:
   - `look(mode="angles", target=["<Weapon>", "<Body>"], shading="solid")`
   - `look(mode="angles", target=["<Weapon>", "<Body>"], shading="xray")` to inspect internal bone/grip alignment.
