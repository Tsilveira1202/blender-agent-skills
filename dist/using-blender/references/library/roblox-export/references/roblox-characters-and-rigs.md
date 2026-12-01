# Roblox Characters, Custom Rigs & R15 Specifications

Guide for authoring Roblox characters, custom creatures/vehicles, facial rigs, and animations in Blender cleanly.

## 1. Choose the Right Rig Type (Experiences vs. Marketplace)

### Custom Rigs (Experiences ONLY — Never Force R6/R15)
- Non-humanoid creatures, stylized monsters, multi-limbed bosses, vehicles, and articulated props do **NOT** require R6 or R15 bone names or segmented body splits.
- Driven at runtime in Studio by **`AnimationController` + `Animator`** (`Animator:LoadAnimation()` — never deprecated `Humanoid:LoadAnimation()`).
- **Mandatory invariants still apply:**
  - Single Root bone (`Root` or `HumanoidRootNode` at `(0, 0, 0)`) with **`0` vertex weights** and applied transforms (`scale=(1,1,1)`).
  - **`<= 4` bone influences per vertex** (`limit_total(4)` + `normalize_all`).
  - Each `MeshPart` stays **`<= 20,000` tris**, **`1` material**, and **`[0, 1]` UV**.
  - Zero bone `.scale` F-curves on exported animations.

### R15 Standard Avatars & Marketplace Bodies
- **Parts (`15` + Root):** `HumanoidRootPart`, `Head` (or `DynamicHead`), `UpperTorso`, `LowerTorso`, `LeftUpperArm`, `LeftLowerArm`, `LeftHand`, `RightUpperArm`, `RightLowerArm`, `RightHand`, `LeftUpperLeg`, `LeftLowerLeg`, `LeftFoot`, `RightUpperLeg`, `RightLowerLeg`, `RightFoot`.
- Optional standard auxiliary joints up to **`52` joints total** (`37` optional joints + `15` base parts).
- **Dynamic Head & Facial Rigs:** Keep facial bones **`< 50`** cleanly mapped to FACS poses when building expressive heads; Marketplace `DynamicHead` budget is **`<= 4,000` tris**.
- **Marketplace R15 Per-Region Triangle Caps (`10,742` total):**
  - Head / `DynamicHead`: `4,000`
  - Torso (`UpperTorso` + `LowerTorso`): `1,750`
  - Each Arm / Each Leg: `1,248`
  - **R6 Legacy:** `6` rigid parts (`Head`, `Torso`, `Left Arm`, `Right Arm`, `Left Leg`, `Right Leg` + `HumanoidRootPart`); skinned deformation does not target legacy R6.

## 2. Adaptive Animation & Hand Retargeting (`HRD` / `DRD`)

- Cross-proportion retargeting in Studio uses **`HumanoidRigDescription` (`HRD`)** paired with **`AnimatorRetargetingMode`** (`Default`, `Enabled`, `Disabled`).
- Articulated fingers/thumbs map through **`DigitsRigDescription` (`DRD`)**, supporting up to **`15` joints per hand** (3 phalanges × 5 digits).
- Preserve neutral rest poses (standard T-pose or clean A-pose with consistent finger roll axes) and freeze scale/rotation (`Ctrl+A -> Rotation & Scale`) before skinning so Studio retargeting matches bone vectors accurately.

## 3. Animation Track Export Rules

- **FBX Single-Track Rule:** Roblox Studio imports **only 1 animation track per `.fbx` file** cleanly.
  - Mesh/Rig export FBX: set `bake_anim=False`.
  - Animation clip FBX: export one clip per file (`use_nla=False`, `use_all_actions=False`, active Action only).
- **Scale Curves Forbidden:** Strip `.scale` channels from every exported Action (`audit_export_readiness.py` raises `BLOCKER` on bone `.scale` F-curves).
- Keep non-armature objects clear of stray Actions (`Take 001` hijackers).
