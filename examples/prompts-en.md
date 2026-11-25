# Practical Prompt Examples (English)

Use natural language with **Google Antigravity**, **Claude Code**, or **OpenAI Codex**. You do not need to list every specialist skill manually — `blender-director` routes each request automatically across modeling, rigging, fitting, animation, optimization, QA, and engine export.

> **Tip:** Reference your working folder or Blender file path, desired target engine, and aesthetic goal. All examples below use generic sample assets.

---

### 1. 3D Model Import & Audit
> *"Import `./assets/hero_drone.fbx` into Blender, audit geometry, scale, normals, UV maps, materials, and non-manifold topology against the `standard_prop` profile, and report every blocker before making edits."*

### 2. Complete Game Character Preparation
> *"Prepare the rigged-ready humanoid mesh in `./characters/scout_base.glb` for a PC third-person game (`pc_hero_character` profile). Run cleanup, create a backup collection, rig it with clean deformation, optimize materials, and run the independent QA gate before export."*

### 3. Rigging & Skinning
> *"Create a game-ready humanoid armature with individual finger bones and IK/FK controls for `./characters/guardian_mesh.blend`. Verify bone containment, normalized <=4 vertex influences, zero cross-limb weight bleed, and run elbow/knee/wrist extreme pose deformation checks."*

### 4. Accessory Fitting (Weapons, Helmets & Gear)
> *"Fit `./props/plasma_carbine.fbx` into the right hand of our stylized scout character in Blender using a reusable socket anchor, curl the fingers for an ergonomic grip, verify offhand clearance, and audit BVH interpenetration and contact coverage across idle and aim poses."*

### 5. Animation Creation
> *"Author a looping 30-frame tactical jog cycle and a 24-frame combat idle for the currently open rigged character in Blender, keeping root motion clean, zero `.scale` F-curves, and feet planted above ground (`Z >= 0`)."*

### 6. Animation Validation
> *"Run full-frame temporal validation on the active character's `Jog_Loop` action (`1..60`) and verify every intermediate frame for foot sinking, foot sliding, socket drift on attached equipment, and angular velocity spikes."*

### 7. Asset Optimization
> *"Optimize `./props/modular_generator.blend` to stay within the `pc_standard_npc` / `hero_weapon_prop` polycount and texture memory budgets, generate clean LOD0–LOD2 chains and `UCX_` collision hulls, and verify zero draw-call bloat."*

### 8. Environment Preparation
> *"Assemble a stylized medieval courtyard modular wall and floor kit in Blender on a 2 m snap grid (`environment_module` profile), unify texel density across atlas trims, verify lighting and silhouettes, and prepare clean LODs and convex colliders."*

### 9. Export for Unity
> *"Validate and export our rigged hero character and `Idle` / `Walk` clips from Blender to `./export/unity_scout.fbx` using the `unity_humanoid` profile (`Apply Scalings = FBX All` / unit fix, `-Z` forward, `Y` up, max 4 weights/vertex), and record export readiness status."*

### 10. Export for Godot 4
> *"Prepare and export our modular stylized dungeon prop kit to `./export/godot_dungeon.glb` under `godot4_glb`, keeping mesh/material naming clean, `-col` / `UCX_` collider semantics documented, and PBR textures embedded for Godot 4."*

### 11. Export for Unreal Engine 5
> *"Audit and export our hard-surface sci-fi cargo crate with `LOD0..LOD2` and `UCX_` convex collision proxies to `./export/SM_CargoCrate.fbx` (`unreal5_fbx`, centimeter unit scale compatible, smoothing groups verified), and run Stage 8/9 readiness checks."*

### 12. Export for Roblox Studio
- **Experience Custom Creature / Boss:**
  > *"Prepare our stylized forest golem (`roblox_custom_rig_character` / `roblox_experience`) for Roblox Studio: check `<= 20,000` tris per `MeshPart`, `1 stud = 0.28 m`, `SurfaceAppearance` PBR textures, `0` root bone weights, and export FBX cleanly."*
- **Marketplace R15 Accessory / Layered Clothing:**
  > *"Fit `./accessories/cyber_visor.fbx` onto a standard R15 head (`roblox_rigid_accessory_marketplace`), configure the matching `_Att` attachment point and `_InnerCage`/`_OuterCage` bounds if deformable, and validate all Marketplace triangle, material, and `[0,1]` UV constraints."*

### 13. Independent Quality Audit (QA Gate)
> *"Run an independent Stage 8 QA Gate audit on `./work/scene_final.blend` using persisted pipeline results and multi-angle viewport captures. Do not assume numerical pass metrics equal visual quality — inspect silhouettes, hand/joint deformations, and classify honestly as PASS, PASS WITH NOTES, PARTIAL, or FAIL."*
