# REQUIRES_HELPERS: blender_common_helpers
"""Create/update a bone-parented SOCKET_* or Roblox *_Att / *Attachment empty and attach a rigid accessory.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: mutate).
Supports SOCKET_PARENT, BONE_PARENT, CHILD_OF, and optional secondary SOCKET_OffHand.
"""

import bpy
import mathutils
import math
import json

PARAMS = {}


def attach_accessory(params):
    arm_name = params.get("armature_name", "")
    bone_name = params.get("bone_name", "")
    sock_name = params.get("socket_name", "SOCKET_Hand_R")
    acc_name = params.get("accessory_name", None)
    attach_mode = params.get("attach_mode", "SOCKET_PARENT")
    offset_m = params.get("offset_m", [0.0, 0.0, 0.0])
    euler_deg = params.get("euler_deg", [0.0, 0.0, 0.0])
    use_bone_head = bool(params.get("use_bone_head", True))
    offhand_spec = params.get("offhand_socket", None)

    findings = []
    unverified = []
    limitations = []

    arm = bpy.data.objects.get(arm_name)
    if arm is None or arm.type != "ARMATURE":
        findings.append(
            make_finding(
                "FIT_ARMATURE_NOT_FOUND",
                "BLOCKER",
                "structural",
                "PROVEN",
                "script_params",
                "armature_name",
                arm_name,
                "existing armature",
                f"Armature not found: '{arm_name}'.",
            )
        )
        return make_report("create_and_align_socket", "2.0.0", "mutate", params, {}, findings, unverified, limitations)

    if not scale_is_unit(arm.scale):
        findings.append(
            make_finding(
                "FIT_ARMATURE_SCALE_BLOCKER",
                "BLOCKER",
                "structural",
                "PROVEN",
                "rigging",
                "armature_scale",
                vec3_round(arm.scale, 4),
                [1.0, 1.0, 1.0],
                f"Armature '{arm.name}' lacks unit scale (1,1,1); aborted without mutating.",
            )
        )
        return make_report("create_and_align_socket", "2.0.0", "mutate", params, {}, findings, unverified, limitations)

    pb = arm.pose.bones.get(bone_name)
    if pb is None:
        findings.append(
            make_finding(
                "FIT_BONE_NOT_FOUND",
                "BLOCKER",
                "structural",
                "PROVEN",
                "script_params",
                "bone_name",
                bone_name,
                "existing bone",
                f"Bone '{bone_name}' not found on '{arm.name}'.",
            )
        )
        return make_report("create_and_align_socket", "2.0.0", "mutate", params, {}, findings, unverified, limitations)

    acc = None
    if acc_name:
        acc = bpy.data.objects.get(acc_name)
        if acc is None:
            findings.append(
                make_finding(
                    "FIT_ACCESSORY_NOT_FOUND",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "script_params",
                    "accessory_name",
                    acc_name,
                    "existing object",
                    f"Accessory '{acc_name}' not found.",
                )
            )
            return make_report("create_and_align_socket", "2.0.0", "mutate", params, {}, findings, unverified, limitations)
        if not scale_is_unit(acc.scale):
            findings.append(
                make_finding(
                    "FIT_ACCESSORY_SCALE_BLOCKER",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "source_model",
                    "accessory_scale",
                    vec3_round(acc.scale, 4),
                    [1.0, 1.0, 1.0],
                    f"Accessory '{acc.name}' lacks unit scale (1,1,1); aborted without mutating.",
                )
            )
            return make_report("create_and_align_socket", "2.0.0", "mutate", params, {}, findings, unverified, limitations)

    sock_col = get_or_create_collection("COL_Sockets")
    is_rbx_att = sock_name.endswith("_Att") or sock_name.endswith("Attachment")
    sock = bpy.data.objects.get(sock_name)
    if sock is None:
        sock = bpy.data.objects.new(sock_name, None)
        sock.empty_display_type = "ARROWS"
        sock.empty_display_size = 0.05 if is_rbx_att else 0.08
        sock_col.objects.link(sock)
    elif sock_col not in sock.users_collection:
        unlink_from_all_collections(sock)
        sock_col.objects.link(sock)

    sock.parent = arm
    sock.parent_type = "BONE"
    sock.parent_bone = pb.name
    sock.matrix_parent_inverse = mathutils.Matrix.Identity(4)
    bpy.context.view_layer.update()

    bone_world = arm.matrix_world @ pb.matrix
    _loc, bone_rot, _sc = bone_world.decompose()
    anchor_pt = arm.matrix_world @ (pb.head if use_bone_head else pb.tail)
    euler_rad = mathutils.Euler(
        (math.radians(float(euler_deg[0])), math.radians(float(euler_deg[1])), math.radians(float(euler_deg[2]))),
        "XYZ",
    )
    offset_mtx = mathutils.Matrix.Translation(mathutils.Vector(offset_m)) @ euler_rad.to_matrix().to_4x4()
    desired_world = mathutils.Matrix.LocRotScale(anchor_pt, bone_rot, mathutils.Vector((1.0, 1.0, 1.0))) @ offset_mtx

    sock.matrix_world = desired_world
    sock.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    limitations.append(
        "Blender BONE parenting anchors locally to bone tail internally; verify child Transform offset when exporting to FBX engines."
    )

    acc_result = None
    if acc is not None:
        if attach_mode == "SOCKET_PARENT":
            acc.parent = sock
            acc.parent_type = "OBJECT"
            acc.matrix_parent_inverse = mathutils.Matrix.Identity(4)
            acc.location = (0.0, 0.0, 0.0)
            acc.rotation_euler = (0.0, 0.0, 0.0)
            acc.scale = (1.0, 1.0, 1.0)
        elif attach_mode == "BONE_PARENT":
            acc.parent = arm
            acc.parent_type = "BONE"
            acc.parent_bone = pb.name
            acc.matrix_parent_inverse = mathutils.Matrix.Identity(4)
            bpy.context.view_layer.update()
            acc.matrix_world = sock.matrix_world.copy()
            acc.scale = (1.0, 1.0, 1.0)
        elif attach_mode == "CHILD_OF":
            acc.parent = None
            acc.matrix_world = sock.matrix_world.copy()
            con_name = f"CON_ChildOf_{sock.name}"
            existing = acc.constraints.get(con_name)
            if existing is not None:
                acc.constraints.remove(existing)
            con = acc.constraints.new(type="CHILD_OF")
            con.name = con_name
            con.target = arm
            con.subtarget = pb.name
            con.use_location_x = True
            con.use_location_y = True
            con.use_location_z = True
            con.use_rotation_x = True
            con.use_rotation_y = True
            con.use_rotation_z = True
            con.use_scale_x = False
            con.use_scale_y = False
            con.use_scale_z = False
            bpy.context.view_layer.update()
            con.inverse_matrix = (arm.matrix_world @ pb.matrix).inverted()
        else:
            findings.append(
                make_finding(
                    "FIT_UNSUPPORTED_MODE",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "script_params",
                    "attach_mode",
                    attach_mode,
                    "SOCKET_PARENT | BONE_PARENT | CHILD_OF",
                    f"Unsupported attach_mode '{attach_mode}'.",
                )
            )
            return make_report("create_and_align_socket", "2.0.0", "mutate", params, {}, findings, unverified, limitations)

        bpy.context.view_layer.update()
        acc_result = {
            "name": acc.name,
            "attach_mode": attach_mode,
            "world_location": vec3_round(acc.matrix_world.to_translation(), 5),
            "scale": vec3_round(acc.scale, 4),
        }

    offhand_res = None
    if offhand_spec is not None:
        oh_parent = acc if acc is not None else sock
        oh_name = offhand_spec.get("name", "SOCKET_OffHand")
        oh = bpy.data.objects.get(oh_name)
        if oh is None:
            oh = bpy.data.objects.new(oh_name, None)
            oh.empty_display_type = "ARROWS"
            oh.empty_display_size = 0.06
            sock_col.objects.link(oh)
        elif sock_col not in oh.users_collection:
            unlink_from_all_collections(oh)
            sock_col.objects.link(oh)
        oh.parent = oh_parent
        oh.parent_type = "OBJECT"
        oh.matrix_parent_inverse = mathutils.Matrix.Identity(4)
        oh.location = tuple(offhand_spec.get("local_loc", [0.0, 0.3, 0.0]))
        oe = offhand_spec.get("local_euler_deg", [0.0, 0.0, 0.0])
        oh.rotation_euler = (math.radians(float(oe[0])), math.radians(float(oe[1])), math.radians(float(oe[2])))
        oh.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()
        offhand_res = {
            "name": oh.name,
            "parent": oh_parent.name,
            "local_location": vec3_round(oh.location, 5),
            "world_location": vec3_round(oh.matrix_world.to_translation(), 5),
        }

    # Socket placement alone does NOT validate clearance or grip!
    unverified.append(
        {
            "id": "FIT_CLEARANCE_NOT_YET_RUN",
            "mandatory": False,
            "reason": "Socket created/aligned; run check_mesh_clearance.py and look() before approving fit.",
        }
    )

    metrics = {
        "socket": {
            "name": sock.name,
            "convention": "roblox_attachment" if is_rbx_att else "standard_socket",
            "parent": arm.name,
            "parent_bone": pb.name,
            "local_location": vec3_round(sock.location, 5),
            "local_euler_deg": [round_num(math.degrees(a), 2) for a in sock.rotation_euler],
            "world_location": vec3_round(sock.matrix_world.to_translation(), 5),
            "scale": vec3_round(sock.scale, 4),
        },
        "accessory": acc_result,
        "offhand_socket": offhand_res,
    }
    return make_report("create_and_align_socket", "2.1.0", "mutate", params, metrics, findings, unverified, limitations)


print(json.dumps(attach_accessory(PARAMS), indent=2))
