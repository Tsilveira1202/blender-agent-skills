# Humanoid Rig

## Required Bones (Minimum Game)

```
root → spine_01 → spine_02 → spine_03 → neck → head
spine_03 → L/R clavicle → upper_arm → lower_arm → hand
root → L/R upper_leg → lower_leg → foot → toe
```

Optional: fingers (3 segments), jaw, eyes (look-at).

## IK Setup

| Chain | IK Target | Pole Target |
|-------|-----------|-------------|
| Left leg | foot.L | knee.L (forward) |
| Right leg | foot.R | knee.R |
| Left arm | hand.L | elbow.L |
| Right arm | hand.R | elbow.R |

## Twist Bones

Split upper_arm/upper_leg into upper + twist + lower for clean deformation:
- `upper_arm_twist`: 33% weight from upper, 66% from lower

## Weight Paint Order

1. Automatic weights
2. Normalize all
3. Fix shoulders/hips (smooth)
4. Test T-pose, arms up, crouch
5. Limit influences to 4 per vertex

## Facial (Game Minimum)

- `jaw` bone: jaw open
- `eye.L/R`: blink (scale or separate lid bones)
- Optional shape keys for dialog hero

## Export

Armature + mesh in same FBX. Apply transforms. No scale keyframes.

## Roblox Notes (Experiences vs. Marketplace)

- **Custom Experience Rigs:** Non-humanoid/custom rigs do **NOT** require R6 or R15 bone layouts; bind to `Root` (origin `(0,0,0)` with **`0` vertex weights**) and drive via `AnimationController` + `Animator` in Studio.
- **R15 Avatars & Marketplace:** Standard R15 hierarchy uses `15` parts + `HumanoidRootPart` (plus up to `37` optional joints = `52` max; `< 50` facial bones recommended). Marketplace R15 total budget is `10,742` tris (`DynamicHead <= 4,000`, `Torso <= 1,750`, each Limb `<= 1,248`).
- **Adaptive Animation:** Preserve clean rest orientation for `HumanoidRigDescription` (`HRD`) and `DigitsRigDescription` (`DRD`, up to `15` hand joints/hand); export FBX with `add_leaf_bones=False` and `<= 4` influences/vertex.
