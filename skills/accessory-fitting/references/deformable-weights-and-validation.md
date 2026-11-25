# Deformable Weight Transfer & Quantitative Clearance Validation

## 1. Deformable Accessory Weight Transfer Workflow

For clothing, coats, vests, gloves, boots, and soft armor that must deform with the character skeleton:

1. **Pre-conditions**:
   - Body mesh (`SM_Char_Body`) and accessory (`SM_Char_Cloth_*`) sit in the **exact same rest pose** and world position.
   - Both objects and the Armature have `scale == (1, 1, 1)` and clean rotation.
   - Accessory mesh has sufficient edge loops across joints (shoulders, elbows, waist, knees) to bend without collapsing into the underlying body.
   - Duplicate original accessory into `COL_Backup` before modifying modifiers/groups.

2. **Weight Transfer Setup (`scripts/transfer_accessory_weights.py`)**:
   - Parent accessory to Armature (`ARMATURE` modifier pointing to the rig; `use_vertex_groups = True`).
   - Add temporary `DATA_TRANSFER` modifier:
     - `object = body_mesh`
     - `use_vert_data = True`
     - `data_types_verts = {'VGROUP_WEIGHTS'}`
     - `vert_mapping = 'POLYINTERP_NEAREST'` (smooth interpolation across body surface faces)
     - Call `bpy.ops.object.datalayout_transfer(modifier=...)` before applying `modifier_apply`.
   - Normalize and cap influences for game engines:
     - `bpy.ops.object.vertex_group_normalize_all(lock_active=False)`
     - `bpy.ops.object.vertex_group_limit_total(limit=4)`
     - `bpy.ops.object.vertex_group_normalize_all(lock_active=False)` (re-normalize after pruning!).

3. **Rigid Hardware Islands on Deformable Gear**:
   - Buckles, metal chest plates, belt holsters, and badges attached to cloth meshes stretch badly under `POLYINTERP_NEAREST`.
   - Fix by isolating those vertex islands (separate mesh or vertex group mask), assigning **100% weight to a single dominant spine/hip bone** (or detaching as a rigid `SOCKET_*` child).

4. **Multi-layer Clothing Offset**:
   - Maintain progressive radial spacing: Skin → Underlayer (`+1.5 to +3 mm`) → Outer coat/armor (`+3 to +6 mm`).
   - If the body beneath heavy opaque armor is **never unequipped**, optional hidden-face culling saves polygons and eliminates clipping; if gear **is swappable**, keep body intact and enforce positive clearance across extreme poses.

## 2. Quantitative Clearance & Interpenetration Analysis (`scripts/check_mesh_clearance.py`)

### Why Visual Inspection Alone Fails
- Small clipping (`1–3 mm`) inside armpits, elbows, or behind backpacks is invisible from a single 3/4 camera angle.
- Conversely, a script returning `exit 0` only proves Python ran — never that vertices didn't invert or overlap.

### How `check_mesh_clearance.py` Evaluates Geometry
1. Reads **evaluated meshes** from `bpy.context.evaluated_depsgraph_get()` (`obj.evaluated_get(depsgraph)`), capturing live **Armature, Subdivision, Solidify, Shrinkwrap, and Constraint** deformation on every tested frame.
2. Transforms vertices into world space (`obj.matrix_world @ v.co`) so parented bones and `Child Of` offsets are respected.
3. Runs two complementary checks:
   - **BVH Triangle Overlap (`BVHTree.overlap`)**: exact face-to-face intersection count between accessory and target body.
   - **Signed Vertex-to-Surface Distance (`BVHTree.find_nearest`)**:
     - Computes vector `delta = acc_world_pt - hit_location`.
     - Projects onto target hit normal (`signed_dist = delta.dot(hit_normal)`).
     - Negative values (`< 0 mm`) indicate vertices inside the target mesh; positive values (`> 0 mm`) indicate outside clearance.

### Important Mathematical Limitations (Must Report Honestly)
- **Open or non-manifold target meshes**: at open boundary rims (e.g., severed neck/wrist cuffs, single-sided cloth planes), `delta.dot(hit_normal)` can invert sign if the nearest surface is an open edge or back-facing polygon.
- **Double-sided or flipped normals**: inverted target normals invert `signed_dist`. Always run `Recalculate Outside Normals` before trusting signed clearance!
- **Thin blades / hollow meshes**: fast sparse sampling can miss edge-to-edge pokes if only vertices are tested — always combine vertex signed distance with **`BVHTree.overlap()`** and **`look(mode="angles")`**!

## 3. Extreme-Pose & Animation Validation Battery

Test every rigged or attached accessory across at least:
1. **Rest / Bind pose**
2. **Arm Overhead (`+140°` shoulder raise)** — exposes pauldron, backpack strap, and sleeve armpit clipping
3. **Cross-Body / Aim Reach** — exposes chest plate, holster, and two-hand weapon clipping
4. **Deep Crouch (`90°` hip/knee flex)** — exposes belt, scabbard, skirt, and thigh holster penetration
5. **Torso Twist (`±40°`) + Head Tilt (`±30°`)** — exposes collar, helmet, cape, and backpack collision
6. **Active Animation Sample** — sample keyframes (e.g. `1, 8, 16, 24...`) via `check_mesh_clearance.py` AND `look(mode="frames")`

## 4. Fit Validation Report Template

```markdown
## Accessory Fit Report: [Accessory Name] → [Character/Rig]

**Class:** Rigid / Deformable / Hybrid
**Attachment:** SOCKET_* + Bone Parent / Child Of / Armature + Data Transfer
**Scope Tested:** Rest pose + [poses/frames tested, or "Static only"]
**Verdict:** PASS / PASS WITH NOTES / PARTIAL / FAIL

### Quantitative Metrics
| Pose / Frame | Overlap Pairs | Penetrating Verts (%) | Min Signed (mm) | P5 (mm) | Median (mm) | Max (mm) |
|---|---|---|---|---|---|---|
| Rest | ... | ... | ... | ... | ... | ... |

### Weight Audit (Deformable Only)
- Unweighted vertices: 0
- Vertices > 4 influences: 0

### Visual Inspection (`look`)
- Angles checked: front, back, left, right, 3/4, xray
- Motion frames checked: [frames or N/A]

### Limitations / Gaps
- [Explicitly list any untested animations, open-mesh caveats, or remaining minor gaps]
```
