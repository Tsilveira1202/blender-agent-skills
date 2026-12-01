---
name: animation
description: Game-ready animation in Blender including walk/run/idle cycles, combat, mechanical animation, camera animation, constraints, Graph Editor, and NLA workflows via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.1.0"
  domain: blender
  role: specialist
  triggers: animation, animate, walk cycle, run cycle, idle, combat, NLA, graph editor, keyframe
  related-skills: rigging, accessory-fitting, blender-modeler, export-pipeline, roblox-export, qa-review
---

# Animation

Game-ready motion verified across ALL frames and transitions — never keyframes alone.

## Core Doctrine

1. **Keyframes Never Prove Motion Safety**: Bezier/Euler interpolation frequently hides underground foot sinking, mid-motion weapon-through-limb collisions, and popping strictly *between* keyframes.
2. **Temporal Validation Script Required (`scripts/audit_animation_temporal.py`)**: Execute via `../blender-director/scripts/prepare_mcp_script.py` at Stage 6:
   - Evaluates **every integer frame** when clip length `<= full_eval_max_frames` (profile default `120`).
   - Evaluates uniform stride + **every keyframe** + **every exact midpoint between adjacent keyframes** on longer clips.
   - Detects non-armature stray Actions (`Take 001` hijackers), bone `.scale` F-curves, intermediate `BVHTree.overlap` collisions, floor sinking, grounded foot sliding, rigid accessory tracking drift, angular velocity popping, and loop start/end mismatches.

## Workflow & Timing

```
Reference & Contacts → IK/FK Block Stepped → Splining (Bezier/Euler clean)
  → audit_animation_temporal.py (all frames / midpoints) → Fix Intermediate Clips & Foot Contacts
  → look(mode="frames") → NLA Strip Prep → Stage 6 Gate
```

| Cycle | Key Poses | Typical Frames (30fps) | Key Checks |
|---|---|---|---|
| Walk | Contact, Down, Pass, Up × 2 | 24–32 | Loop seam <= 2° / 5 mm, zero foot slide |
| Run | Contact, Drive, Flight, Recovery | 16–24 | Ground clearance in flight, tight arm swing |
| Idle | Breathe, weight shift, micro-motion | 60–120 loop | Subtle motion, zero weapon clipping |
| Validation / Pose Battery | Rest, Low-Ready, Aim, Overhead (>=150°), Crouch (~90° knee), Twist (>=40°) | 30–60 | Intermediate arm/weapon clearance & floor Z >= 0 |

## Blender 5.x Action Slots & Clean Data Rules

- Use `keyframe_insert(...)` for authoring and `iter_action_fcurves(action)` (`action.layers -> strips -> channelbags` with `<4.4` fallback; note `Action.fcurves` was removed in Blender 5.0 and `Action.id_root` does not exist on 5.x slots).
- **Strip stray Actions**: Delete imported `Take 001` Actions from non-armature objects (`SM_Weapon_*`, props, empties) so object transforms never snap away on timeline evaluation.
- **Zero Bone Scale F-Curves**: Never keyframe bone `.scale` on exported skeletal clips.
- **Roblox Export Track Rule**: Roblox `.fbx` supports strictly **1 animation track per file** (export separate `.fbx` per clip with `bake_anim=True` and `add_leaf_bones=False`). In Studio, load tracks via **`Animator:LoadAnimation()`** (avoid deprecated `Humanoid:LoadAnimation()`), and keep rest poses clean for `HumanoidRigDescription` / `DigitsRigDescription` retargeting.

## Constraints

### MUST DO
- Run `scripts/audit_animation_temporal.py` via `prepare_mcp_script.py` across full clip or keyframe midpoints
- Inspect continuous motion visually via `look(mode="frames")`
- Verify loop seams when `is_loop` is enabled, and verify `BVHTree.overlap` on intermediate transitions whenever accessories are attached
- Document root motion convention (in-place vs root motion) and NLA strip assignments

### MUST NOT DO
- Judge an animation from keyframe snapshots alone while ignoring intermediate frames
- Leave `.scale` F-curves on deform bones or stray Actions on non-armature accessories
- Mix Euler interpolation transitions across large rotations without checking arm/leg pathing or IK constraints

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Temporal Animation Validator | `scripts/audit_animation_temporal.py` | Stage 6 gate |
| Walk Cycle Breakdown | `references/walk-cycle.md` | Locomotion |
| Combat Timing | `references/combat-animation.md` | Combat clips |
| Shared Profiles | `../references/pipeline/profiles.json` | Foot sink/slide/popping budgets |
