# Matrix Math, Parenting, and Constraints in Blender

## 1. Core Transform Equation

In Blender, an object's world matrix satisfies:

```text
obj.matrix_world = parent_transform @ obj.matrix_parent_inverse @ obj.matrix_basis
```

Where:
- `obj.matrix_basis` comes from `obj.location`, `obj.rotation_euler` (or `rotation_quaternion`), and `obj.scale`.
- When `parent_type == 'BONE'`:

```text
parent_transform = armature.matrix_world @ pose_bone.matrix
```

*(Note: `pose_bone.matrix` is in **armature object space** and already includes the bone's rest matrix plus pose transform! Never confuse `pose_bone.matrix` with `pose_bone.matrix_basis`, which is local to the bone's rest frame.)*

## 2. Clean `SOCKET_*` Bone Parenting

To create a socket empty aligned exactly to a bone (or a bone-relative offset) with **identity `matrix_parent_inverse`** and **unit scale**:

```python
import bpy
import mathutils

arm = bpy.data.objects["ARM_Character"]
pb = arm.pose.bones["DEF-hand.R"]

sock = bpy.data.objects.new("SOCKET_Hand_R", None)
sock.empty_display_type = 'ARROWS'
sock.empty_display_size = 0.08
bpy.data.collections["COL_Sockets"].objects.link(sock)

sock.parent = arm
sock.parent_type = 'BONE'
sock.parent_bone = pb.name
sock.matrix_parent_inverse = mathutils.Matrix.Identity(4)

# Local offset relative to the bone's tail/origin (depends on use_relative_parent)
# Setting matrix_world directly after depsgraph update avoids bone-tail convention ambiguity:
bpy.context.view_layer.update()
target_world = arm.matrix_world @ pb.matrix
sock.matrix_world = target_world  # now location/rotation express exact offset from parent_transform
```

> **Pitfall:** In Blender, `parent_type = 'BONE'` defaults `bone.use_relative_parent = False`, meaning the child attaches to the bone **tail** rather than its **head** unless `matrix_parent_inverse` compensates or `use_relative_parent` is understood. Setting `sock.matrix_parent_inverse = mathutils.Matrix.Identity(4)` and then assigning `sock.matrix_world = desired_world_matrix` (after `view_layer.update()`) lets Blender compute exact `matrix_basis` cleanly with zero hidden inverse drift.

## 3. Enforcing Unit Scale `(1, 1, 1)` Safely

Never parent an accessory to a socket or bone carrying non-uniform scale — it shears rotations during animation.

Strip scale when building a placement matrix:

```python
loc, rot, _scale = world_mtx.decompose()
clean_mtx = mathutils.Matrix.LocRotScale(loc, rot, mathutils.Vector((1.0, 1.0, 1.0)))
```

If an accessory mesh currently has unapplied object scale `(sx, sy, sz) != (1, 1, 1)`:
- Bake scale into mesh data (`obj.data.transform(mathutils.Matrix.Diagonal((sx, sy, sz, 1.0)))`) and reset `obj.scale = (1.0, 1.0, 1.0)` (if single-user mesh data), or run `bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)` via `temp_override`.

## 4. Gram-Schmidt Basis Construction (Palm / Surface Alignment)

When placing `SOCKET_Hand_R` from anatomical landmarks `(origin, forward_vec, side_hint)`:

```python
y_axis = forward_vec.normalized()
z_axis = side_hint - y_axis * side_hint.dot(y_axis)
z_axis.normalize()
x_axis = y_axis.cross(z_axis).normalized()
z_axis = x_axis.cross(y_axis).normalized()

rot_mtx = mathutils.Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
socket_world = mathutils.Matrix.Translation(origin) @ rot_mtx
```

Always verify `rot_mtx.determinant() > 0` (`+1.0` right-handed orthonormal frame — never mirrored `-1.0`).

## 5. `Child Of` Constraint Without UI Operators

`bpy.ops.constraint.childof_set_inverse()` fails or depends on active UI context. Compute `inverse_matrix` mathematically in Python:

```python
con = acc_obj.constraints.new(type='CHILD_OF')
con.name = "CON_Attach_Hand_R"
con.target = arm
con.subtarget = "DEF-hand.R"
con.use_location_x = con.use_location_y = con.use_location_z = True
con.use_rotation_x = con.use_rotation_y = con.use_rotation_z = True
con.use_scale_x = con.use_scale_y = con.use_scale_z = False  # avoid scale inheritance bugs

bpy.context.view_layer.update()
target_world = arm.matrix_world @ arm.pose.bones["DEF-hand.R"].matrix
# Keeps acc_obj at its current world transform at influence = 1.0:
con.inverse_matrix = target_world.inverted()
```

Or if you want `acc_obj`'s local origin `(0, 0, 0)` to snap directly to a `SOCKET_*` empty's world transform:
- Parent `acc_obj` directly to `SOCKET_*` (`acc_obj.parent = sock`, `acc_obj.matrix_parent_inverse = Identity(4)`, `acc_obj.matrix_basis = Identity(4)`), OR use `COPY_TRANSFORMS` targeting `SOCKET_*`.

## 6. Choosing Between Bone Parent, Empty Socket, and `Child Of`

| Criterion | Bone Parent (`BONE`) | Empty `SOCKET_*` Parent | `Child Of` Constraint |
|---|---|---|---|
| **Static equip / game socket export** | Good (internal) | **Best** (explicit node exported to Unity/Godot/UE) | Poor (constraints don't export cleanly unless baked) |
| **Dynamic weapon swap / holster animation** | Poor (cannot keyframe switch) | Poor | **Best** (keyframe `con.influence` 0→1) |
| **Transform clarity in scene** | Offset depends on bone tail | Explicit clean `Loc/Rot` in `COL_Sockets` | Hidden inside `inverse_matrix` |
