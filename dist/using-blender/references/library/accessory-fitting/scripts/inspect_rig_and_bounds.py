# REQUIRES_HELPERS: blender_common_helpers
"""Inspect armature bones, anatomical landmark candidates, transforms, open edges, and bounds.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
"""

import bpy
import bmesh
import mathutils
import math
import json

PARAMS = {}


def _find_armature(arm_name):
    if arm_name:
        obj = bpy.data.objects.get(arm_name)
        if obj is not None and obj.type == "ARMATURE":
            return obj
        return None
    for obj in bpy.data.objects:
        if obj.type == "ARMATURE" and not is_backup_object(obj):
            return obj
    return None


def _classify_bone(bone_name):
    lower = bone_name.lower()
    if "finger" in lower or "thumb" in lower or "index" in lower or "middle" in lower or "ring" in lower or "pinky" in lower or "little" in lower:
        return "finger"
    if "hand" in lower or "wrist" in lower:
        return "hand"
    if "forearm" in lower or "lower_arm" in lower or "lowerarm" in lower:
        return "forearm"
    if "upper_arm" in lower or "upperarm" in lower or ("arm" in lower and "fore" not in lower):
        return "upper_arm"
    if "clavicle" in lower or "shoulder" in lower:
        return "shoulder"
    if "head" in lower:
        return "head"
    if "neck" in lower:
        return "neck"
    if "spine" in lower or "chest" in lower or "pelvis" in lower or "hips" in lower or "root" in lower:
        return "torso"
    if "thigh" in lower or "upleg" in lower or "shin" in lower or "calf" in lower or "foot" in lower or "leg" in lower or "toe" in lower:
        return "leg"
    return "other"


def inspect_scene(params):
    arm_name = params.get("armature_name", "")
    target_names = params.get("target_names", [])
    bone_filter = params.get("bone_filter", "")

    depsgraph = bpy.context.evaluated_depsgraph_get()
    arm_obj = _find_armature(arm_name)
    findings = []
    unverified = []
    limitations = []

    arm_info = None
    if arm_obj is not None:
        arm_eval = arm_obj.evaluated_get(depsgraph)
        arm_mtx = arm_eval.matrix_world
        arm_unit_ok = scale_is_unit(arm_obj.scale)
        if not arm_unit_ok:
            findings.append(
                make_finding(
                    "FIT_ARM_NON_UNIT_SCALE",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "rigging",
                    "armature_scale",
                    vec3_round(arm_obj.scale, 4),
                    [1.0, 1.0, 1.0],
                    f"Armature '{arm_obj.name}' lacks unit scale (1,1,1).",
                )
            )
        bones_info = []
        grouped = {}
        filter_lc = bone_filter.lower()
        for pb in arm_eval.pose.bones:
            head_w = arm_mtx @ pb.head
            tail_w = arm_mtx @ pb.tail
            role_tag = _classify_bone(pb.name)
            if role_tag != "other":
                if role_tag not in grouped:
                    grouped[role_tag] = []
                grouped[role_tag].append(pb.name)
            if filter_lc and filter_lc not in pb.name.lower():
                continue
            if not filter_lc and role_tag == "other":
                continue
            x_w = (arm_mtx.to_3x3() @ pb.matrix.to_3x3() @ mathutils.Vector((1.0, 0.0, 0.0))).normalized()
            y_w = (arm_mtx.to_3x3() @ pb.matrix.to_3x3() @ mathutils.Vector((0.0, 1.0, 0.0))).normalized()
            z_w = (arm_mtx.to_3x3() @ pb.matrix.to_3x3() @ mathutils.Vector((0.0, 0.0, 1.0))).normalized()
            bones_info.append(
                {
                    "name": pb.name,
                    "role": role_tag,
                    "parent": pb.parent.name if pb.parent else None,
                    "head_world": vec3_round(head_w, 5),
                    "tail_world": vec3_round(tail_w, 5),
                    "length_m": round_num((tail_w - head_w).length, 4),
                    "local_axes_world": {"x": vec3_round(x_w, 3), "y": vec3_round(y_w, 3), "z": vec3_round(z_w, 3)},
                    "deform": bool(pb.bone.use_deform),
                }
            )
        arm_info = {
            "name": arm_obj.name,
            "scale": vec3_round(arm_obj.scale, 4),
            "unit_scale_ok": arm_unit_ok,
            "total_bones": len(arm_eval.pose.bones),
            "grouped_candidates": grouped,
            "filtered_bones": bones_info,
        }

    mesh_objs = []
    if target_names:
        for nm in target_names:
            found = bpy.data.objects.get(nm)
            if found is not None and found.type == "MESH":
                mesh_objs.append(found)
    else:
        for obj in bpy.data.objects:
            if obj.type == "MESH" and not is_backup_object(obj):
                mesh_objs.append(obj)

    meshes_report = []
    for obj in mesh_objs:
        eval_obj = obj.evaluated_get(depsgraph)
        corners = [eval_obj.matrix_world @ mathutils.Vector(pt) for pt in eval_obj.bound_box]
        b_min = [corners[0][0], corners[0][1], corners[0][2]]
        b_max = [corners[0][0], corners[0][1], corners[0][2]]
        for c in corners[1:]:
            for ax in (0, 1, 2):
                if c[ax] < b_min[ax]:
                    b_min[ax] = c[ax]
                if c[ax] > b_max[ax]:
                    b_max[ax] = c[ax]
        dims = [b_max[0] - b_min[0], b_max[1] - b_min[1], b_max[2] - b_min[2]]
        arm_mods = [m.object.name for m in obj.modifiers if m.type == "ARMATURE" and m.object]

        bm = bmesh.new()
        bm.from_mesh(obj.data)
        open_e = 0
        non_man_e = 0
        for edge in bm.edges:
            if edge.is_boundary:
                open_e += 1
            if not edge.is_manifold:
                non_man_e += 1
        bm.free()
        if open_e > 0:
            limitations.append(
                f"Mesh '{obj.name}' has {open_e} open boundary edges; clearance validation must rely on BVHTree.overlap + raycast/unsigned metrics."
            )

        unit_ok = scale_is_unit(obj.scale)
        if not unit_ok:
            findings.append(
                make_finding(
                    f"FIT_MESH_NON_UNIT_SCALE_{obj.name}",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "source_model",
                    "mesh_scale",
                    vec3_round(obj.scale, 4),
                    [1.0, 1.0, 1.0],
                    f"Mesh '{obj.name}' lacks unit scale (1,1,1).",
                )
            )
        meshes_report.append(
            {
                "name": obj.name,
                "vertices": len(obj.data.vertices),
                "polygons": len(obj.data.polygons),
                "open_boundary_edges": open_e,
                "non_manifold_edges": non_man_e,
                "scale": vec3_round(obj.scale, 4),
                "unit_scale_ok": unit_ok,
                "parent": obj.parent.name if obj.parent else None,
                "parent_bone": obj.parent_bone if obj.parent_type == "BONE" else None,
                "armature_modifiers": arm_mods,
                "vertex_groups_count": len(obj.vertex_groups),
                "world_bbox_min": vec3_round(b_min, 5),
                "world_bbox_max": vec3_round(b_max, 5),
                "world_dims_m": vec3_round(dims, 5),
            }
        )

    sockets_report = []
    cages_seen = {}
    for obj in bpy.data.objects:
        if obj.type == "MESH" and not is_backup_object(obj):
            if obj.name.endswith("_InnerCage"):
                base_n = obj.name[:-len("_InnerCage")]
                if base_n not in cages_seen:
                    cages_seen[base_n] = {"inner": None, "outer": None}
                cages_seen[base_n]["inner"] = obj.name
            elif obj.name.endswith("_OuterCage"):
                base_n = obj.name[:-len("_OuterCage")]
                if base_n not in cages_seen:
                    cages_seen[base_n] = {"inner": None, "outer": None}
                cages_seen[base_n]["outer"] = obj.name
        is_sock = obj.type == "EMPTY" and (
            obj.name.startswith("SOCKET_") or obj.name.endswith("_Att") or obj.name.endswith("Attachment")
        )
        if is_sock:
            s_ok = scale_is_unit(obj.scale)
            if not s_ok:
                findings.append(
                    make_finding(
                        f"FIT_SOCKET_NON_UNIT_SCALE_{obj.name}",
                        "BLOCKER",
                        "structural",
                        "PROVEN",
                        "accessory_fitting",
                        "socket_scale",
                        vec3_round(obj.scale, 4),
                        [1.0, 1.0, 1.0],
                        f"Socket/Attachment '{obj.name}' lacks unit scale (1,1,1).",
                    )
                )
            sock_kind = "socket" if obj.name.startswith("SOCKET_") else "roblox_attachment"
            sockets_report.append(
                {
                    "name": obj.name,
                    "kind": sock_kind,
                    "parent": obj.parent.name if obj.parent else None,
                    "parent_type": obj.parent_type,
                    "parent_bone": obj.parent_bone if obj.parent_type == "BONE" else None,
                    "world_location": vec3_round(obj.matrix_world.to_translation(), 5),
                    "local_location": vec3_round(obj.location, 5),
                    "local_euler_deg": [round_num(math.degrees(a), 2) for a in obj.rotation_euler],
                    "scale": vec3_round(obj.scale, 4),
                    "unit_scale_ok": s_ok,
                }
            )

    cages_report = []
    for base_n in sorted(cages_seen):
        pair_d = cages_seen[base_n]
        complete = bool(pair_d["inner"] and pair_d["outer"])
        cages_report.append(
            {"base": base_n, "inner_cage": pair_d["inner"], "outer_cage": pair_d["outer"], "pair_complete": complete}
        )
        if not complete:
            findings.append(
                make_finding(
                    f"RBX_CAGE_PAIR_INCOMPLETE_{base_n}",
                    "MAJOR",
                    "structural",
                    "PROVEN",
                    "accessory_fitting",
                    "cage_pair_complete",
                    pair_d,
                    "both _InnerCage and _OuterCage",
                    f"Layered Clothing cage pair for '{base_n}' is incomplete (inner={pair_d['inner']}, outer={pair_d['outer']}).",
                )
            )

    metrics = {
        "armature": arm_info,
        "meshes": meshes_report,
        "sockets": sockets_report,
        "attachments_count": len(sockets_report),
        "cages": cages_report,
    }
    return make_report("inspect_rig_and_bounds", "2.1.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(inspect_scene(PARAMS), indent=2))
