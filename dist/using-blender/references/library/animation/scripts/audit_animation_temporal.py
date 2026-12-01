# REQUIRES_HELPERS: blender_common_helpers
"""Audit animation timeline across keyframes and intermediate frames.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
Evaluates full clip (when <= full_eval_max_frames) or uniform + exact keyframe
midpoints, catching mid-motion clipping, foot sinking/sliding, accessory drift,
scale keyframes, stray non-armature actions, popping, and loop discontinuity.
"""

import bpy
import bmesh
import mathutils
import math
import json

PARAMS = {}


def _default_thresholds():
    return {
        "full_eval_max_frames": 120,
        "foot_sink_tol_mm": 5.0,
        "foot_slide_tol_mm": 15.0,
        "max_accessory_pos_drift_mm": 1.0,
        "max_accessory_rot_drift_deg": 0.5,
        "max_ang_vel_deg_per_frame": 45.0,
    }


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


def _find_body_mesh(arm_obj, body_name):
    if body_name:
        obj = bpy.data.objects.get(body_name)
        if obj is not None and obj.type == "MESH":
            return obj
        return None
    for obj in bpy.data.objects:
        if obj.type == "MESH" and not is_backup_object(obj):
            for mod in obj.modifiers:
                if mod.type == "ARMATURE" and mod.object == arm_obj:
                    return obj
    return None


def _build_acc_local_bvh(acc_objs, root_acc):
    bm = bmesh.new()
    root_inv = root_acc.matrix_world.inverted()
    for obj in acc_objs:
        bm_t = bmesh.new()
        bm_t.from_mesh(obj.data)
        bm_t.transform(root_inv @ obj.matrix_world)
        bmesh.ops.triangulate(bm_t, faces=bm_t.faces)
        vmap = {}
        for v in bm_t.verts:
            vmap[v.index] = bm.verts.new(v.co)
        for f in bm_t.faces:
            bm.faces.new([vmap[v.index] for v in f.verts])
        bm_t.free()
    bm.normal_update()
    tree = mathutils.bvhtree.BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def run_audit(params):
    defaults = _default_thresholds()
    anim_over = params.get("thresholds", {}).get("animation", params.get("thresholds", {}))
    cfg = deep_merge_dict(defaults, anim_over)

    arm_obj = _find_armature(params.get("armature_name", ""))
    body_obj = _find_body_mesh(arm_obj, params.get("body_mesh_name", "")) if arm_obj is not None else None
    acc_names = params.get("accessory_names", [])
    acc_objs = []
    for nm in acc_names:
        found = bpy.data.objects.get(nm)
        if found is not None and found.type == "MESH":
            acc_objs.append(found)

    anchor_bone_name = params.get("accessory_anchor_bone", "")
    is_loop = bool(params.get("is_loop", False))
    floor_z = float(params.get("floor_z", 0.0))
    foot_prefixes = params.get("foot_vgroup_prefixes", ["LeftFoot", "RightFoot", "LeftToes", "RightToes", "DEF-foot", "DEF-toe"])
    excluded_overlap_prefixes = params.get("exclude_overlap_vgroup_prefixes", ["RightHand", "RightThumb", "RightIndex", "RightMiddle", "RightRing", "RightLittle"])

    findings = []
    unverified = []
    limitations = []

    if arm_obj is None:
        findings.append(
            make_finding(
                "ANIM_NO_ARMATURE",
                "BLOCKER",
                "structural",
                "PROVEN",
                "rigging",
                "armature_present",
                False,
                True,
                "No armature found in scene.",
            )
        )
        return make_report("audit_animation_temporal", "1.0.0", "inspect", params, {}, findings, unverified, limitations)

    scene = bpy.context.scene
    orig_frame = scene.frame_current
    action_name = params.get("action_name", "")
    action_obj = bpy.data.actions.get(action_name) if action_name else (arm_obj.animation_data.action if arm_obj.animation_data else None)

    if action_obj is None:
        unverified.append(
            {
                "id": "ANIM_NO_ACTION_ASSIGNED",
                "mandatory": True,
                "reason": "No action assigned to armature; temporal animation checks could not run.",
            }
        )
        return make_report("audit_animation_temporal", "1.0.0", "inspect", params, {"armature": arm_obj.name}, findings, unverified, limitations)

    # Check non-armature stray actions on meshes / sockets
    non_arm_animated = []
    for obj in bpy.data.objects:
        if obj != arm_obj and not is_backup_object(obj):
            if obj.animation_data is not None and obj.animation_data.action is not None:
                non_arm_animated.append({"object": obj.name, "action": obj.animation_data.action.name})
    if non_arm_animated:
        findings.append(
            make_finding(
                "ANIM_NON_ARMATURE_ACTIONS",
                "BLOCKER",
                "functional",
                "PROVEN",
                "animation",
                "stray_object_actions",
                non_arm_animated,
                [],
                f"Non-armature objects carry active Actions that can hijack transforms: {non_arm_animated}.",
            )
        )

    # Audit F-Curves on active armature Action
    fcurves = iter_action_fcurves(action_obj)
    scale_fcurves = []
    keyframes_dict = {}
    interps = {}
    for fc in fcurves:
        if fc.data_path.endswith(".scale"):
            scale_fcurves.append(fc.data_path)
        for kp in fc.keyframe_points:
            kf_num = int(kp.co[0] + 0.5)
            keyframes_dict[kf_num] = True
            interps[kp.interpolation] = interps.get(kp.interpolation, 0) + 1

    if scale_fcurves:
        findings.append(
            make_finding(
                "ANIM_BONE_SCALE_FCURVES",
                "BLOCKER",
                "functional",
                "PROVEN",
                "animation",
                "scale_fcurves_count",
                len(scale_fcurves),
                0,
                f"Armature Action contains {len(scale_fcurves)} bone scale F-curves (incompatible with many game engines).",
                {"paths": scale_fcurves[:10]},
            )
        )

    keyframes_sorted = sorted(keyframes_dict.keys())
    f_start = int(params.get("frame_start", keyframes_sorted[0] if keyframes_sorted else scene.frame_start))
    f_end = int(params.get("frame_end", keyframes_sorted[-1] if keyframes_sorted else scene.frame_end))
    if f_end < f_start:
        f_end = f_start

    span = f_end - f_start + 1
    full_cap = int(cfg["full_eval_max_frames"])
    sampled_set = {}
    sampling_mode = "ALL_FRAMES"
    if span <= full_cap:
        for fr in range(f_start, f_end + 1):
            sampled_set[fr] = True
    else:
        sampling_mode = "KEYFRAMES_MIDPOINTS_AND_STRIDE"
        stride = (span + 59) // 60
        for fr in range(f_start, f_end + 1, stride):
            sampled_set[fr] = True
        for kf in keyframes_sorted:
            if f_start <= kf <= f_end:
                sampled_set[kf] = True
        for idx in range(len(keyframes_sorted) - 1):
            k0 = keyframes_sorted[idx]
            k1 = keyframes_sorted[idx + 1]
            if k1 - k0 >= 2:
                mid = int((k0 + k1) * 0.5)
                if f_start <= mid <= f_end:
                    sampled_set[mid] = True
        sampled_set[f_start] = True
        sampled_set[f_end] = True

    sampled_frames = sorted(sampled_set.keys())

    # Precompute vertex masks on body_obj if available
    v_excl_overlap = {}
    v_foot_left = []
    v_foot_right = []
    if body_obj is not None:
        vgroups = get_active_vertex_groups_map(body_obj)
        for v in body_obj.data.vertices:
            for g in v.groups:
                if g.weight >= 0.30:
                    gn = vgroups.get(g.group, "")
                    for ep in excluded_overlap_prefixes:
                        if gn.startswith(ep):
                            v_excl_overlap[v.index] = True
                    for fp in foot_prefixes:
                        if gn.startswith(fp):
                            if "left" in gn.lower() or gn.endswith(".L"):
                                v_foot_left.append(v.index)
                            elif "right" in gn.lower() or gn.endswith(".R"):
                                v_foot_right.append(v.index)

    sink_tol_mm = float(cfg["foot_sink_tol_mm"])
    slide_tol_mm = float(cfg["foot_slide_tol_mm"])
    max_pos_drift_mm = float(cfg["max_accessory_pos_drift_mm"])
    max_rot_drift_deg = float(cfg["max_accessory_rot_drift_deg"])
    max_ang_vel = float(cfg["max_ang_vel_deg_per_frame"])

    bvh_acc_local = None
    root_acc = acc_objs[0] if acc_objs else None
    if root_acc is not None:
        bvh_acc_local = _build_acc_local_bvh(acc_objs, root_acc)

    anchor_pb = arm_obj.pose.bones.get(anchor_bone_name) if anchor_bone_name else None
    rel_acc_ref = None

    worst_sink = {"frame": f_start, "sink_mm": 0.0}
    sunk_frames = []
    slide_events = []
    kf_overlaps = []
    mid_overlaps = []
    max_drift_pos_mm = 0.0
    max_drift_rot_deg = 0.0
    pop_events = []

    prev_foot_l_xy = None
    prev_foot_r_xy = None
    prev_bone_quats = None
    prev_fr = None
    first_pose_mats = None
    last_pose_mats = None

    try:
        for fr in sampled_frames:
            scene.frame_set(fr)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            is_key = fr in keyframes_dict

            # Bone angular velocity popping & loop pose capture
            cur_quats = {}
            cur_mats = {}
            for pb in arm_obj.pose.bones:
                if pb.bone.use_deform:
                    q = pb.matrix_basis.to_quaternion()
                    cur_quats[pb.name] = q
                    cur_mats[pb.name] = pb.matrix_basis.copy()
                    if prev_bone_quats is not None and pb.name in prev_bone_quats and prev_fr is not None:
                        d_fr = fr - prev_fr
                        if d_fr > 0:
                            ang_d = math.degrees(prev_bone_quats[pb.name].rotation_difference(q).angle) / float(d_fr)
                            if ang_d > max_ang_vel:
                                pop_events.append({"frame": fr, "bone": pb.name, "deg_per_frame": round_num(ang_d, 1)})
            if fr == f_start:
                first_pose_mats = cur_mats
            if fr == f_end:
                last_pose_mats = cur_mats
            prev_bone_quats = cur_quats
            prev_fr = fr

            # Accessory rigid tracking drift
            if root_acc is not None and anchor_pb is not None:
                bone_w = arm_obj.matrix_world @ anchor_pb.matrix
                acc_w = root_acc.matrix_world
                cur_rel = bone_w.inverted() @ acc_w
                if rel_acc_ref is None:
                    rel_acc_ref = cur_rel.copy()
                else:
                    delta_m = rel_acc_ref.inverted() @ cur_rel
                    dpos = delta_m.to_translation().length * 1000.0
                    drot = math.degrees(delta_m.to_quaternion().angle)
                    if dpos > max_drift_pos_mm:
                        max_drift_pos_mm = dpos
                    if drot > max_drift_rot_deg:
                        max_drift_rot_deg = drot

            if body_obj is not None:
                ev_b = body_obj.evaluated_get(depsgraph)
                me_b = ev_b.to_mesh()
                bmtx = ev_b.matrix_world
                ev_co_w = [bmtx @ v.co for v in me_b.vertices]

                # Foot sink check (whole body min_z <= floor - tol)
                min_z_w = ev_co_w[0][2] if ev_co_w else floor_z
                for pt in ev_co_w[1:]:
                    if pt[2] < min_z_w:
                        min_z_w = pt[2]
                sink_mm = (floor_z - min_z_w) * 1000.0
                if sink_mm > worst_sink["sink_mm"]:
                    worst_sink = {"frame": fr, "sink_mm": round_num(sink_mm, 2)}
                if sink_mm > sink_tol_mm:
                    sunk_frames.append({"frame": fr, "is_keyframe": is_key, "sink_mm": round_num(sink_mm, 2)})

                # Foot slide check when grounded
                if len(v_foot_left) > 0:
                    lz = min(ev_co_w[vi][2] for vi in v_foot_left)
                    if (lz - floor_z) * 1000.0 <= 12.0:
                        cx = 0.0
                        cy = 0.0
                        for vi in v_foot_left:
                            cx += ev_co_w[vi][0]
                            cy += ev_co_w[vi][1]
                        cx /= float(len(v_foot_left))
                        cy /= float(len(v_foot_left))
                        cur_xy = mathutils.Vector((cx, cy))
                        if prev_foot_l_xy is not None:
                            sd_mm = (cur_xy - prev_foot_l_xy).length * 1000.0
                            if sd_mm > slide_tol_mm:
                                slide_events.append({"frame": fr, "foot": "Left", "slide_mm": round_num(sd_mm, 1)})
                        prev_foot_l_xy = cur_xy
                    else:
                        prev_foot_l_xy = None

                if len(v_foot_right) > 0:
                    rz = min(ev_co_w[vi][2] for vi in v_foot_right)
                    if (rz - floor_z) * 1000.0 <= 12.0:
                        cx = 0.0
                        cy = 0.0
                        for vi in v_foot_right:
                            cx += ev_co_w[vi][0]
                            cy += ev_co_w[vi][1]
                        cx /= float(len(v_foot_right))
                        cy /= float(len(v_foot_right))
                        cur_xy = mathutils.Vector((cx, cy))
                        if prev_foot_r_xy is not None:
                            sd_mm = (cur_xy - prev_foot_r_xy).length * 1000.0
                            if sd_mm > slide_tol_mm:
                                slide_events.append({"frame": fr, "foot": "Right", "slide_mm": round_num(sd_mm, 1)})
                        prev_foot_r_xy = cur_xy
                    else:
                        prev_foot_r_xy = None

                # Body-vs-Accessory BVH overlap
                if bvh_acc_local is not None and root_acc is not None:
                    to_acc_local = root_acc.matrix_world.inverted() @ bmtx
                    bm_sub = bmesh.new()
                    bm_full = bmesh.new()
                    bm_full.from_mesh(me_b)
                    bm_full.transform(to_acc_local)
                    bmesh.ops.triangulate(bm_full, faces=bm_full.faces)
                    vmap = {}
                    for f in bm_full.faces:
                        skip_f = False
                        for v in f.verts:
                            if v.index in v_excl_overlap:
                                skip_f = True
                                break
                        if not skip_f:
                            fvs = []
                            for v in f.verts:
                                if v.index not in vmap:
                                    vmap[v.index] = bm_sub.verts.new(v.co)
                                fvs.append(vmap[v.index])
                            bm_sub.faces.new(fvs)
                    bm_full.free()
                    bvh_b = mathutils.bvhtree.BVHTree.FromBMesh(bm_sub)
                    bm_sub.free()
                    ov_cnt = len(bvh_b.overlap(bvh_acc_local))
                    if ov_cnt > 0:
                        rec_ov = {"frame": fr, "is_keyframe": is_key, "overlap_pairs": ov_cnt}
                        if is_key:
                            kf_overlaps.append(rec_ov)
                        else:
                            mid_overlaps.append(rec_ov)

                ev_b.to_mesh_clear()
    finally:
        if scene.frame_current != orig_frame:
            scene.frame_set(orig_frame)

    if sunk_frames:
        findings.append(
            make_finding(
                "ANIM_FOOT_SINKING",
                "BLOCKER",
                "functional",
                "PROVEN",
                "rigging_or_animation",
                "sunk_frames_count",
                {"count": len(sunk_frames), "worst": worst_sink},
                f"sink <= {sink_tol_mm} mm",
                f"Character sinks below floor Z={floor_z}m by >{sink_tol_mm} mm in {len(sunk_frames)}/{len(sampled_frames)} frames (worst {worst_sink['sink_mm']} mm at frame {worst_sink['frame']}).",
                {"samples": sunk_frames[:12]},
            )
        )
    if slide_events:
        findings.append(
            make_finding(
                "ANIM_FOOT_SLIDING",
                "MAJOR",
                "functional",
                "PROVEN",
                "animation",
                "foot_slide_events",
                len(slide_events),
                0,
                f"Detected {len(slide_events)} foot sliding step(s) > {slide_tol_mm} mm during grounded frames.",
                {"samples": slide_events[:10]},
            )
        )
    if kf_overlaps or mid_overlaps:
        findings.append(
            make_finding(
                "ANIM_TEMPORAL_ACCESSORY_COLLISION",
                "BLOCKER",
                "geometric",
                "PROVEN",
                "animation_or_rigging",
                "colliding_frames",
                {"keyframe_collisions": len(kf_overlaps), "intermediate_collisions": len(mid_overlaps)},
                {"keyframe_collisions": 0, "intermediate_collisions": 0},
                f"Body-vs-accessory collisions occurred on {len(kf_overlaps)} keyframe(s) and {len(mid_overlaps)} intermediate frame(s).",
                {"keyframes": kf_overlaps[:8], "intermediates": mid_overlaps[:10]},
            )
        )
    if root_acc is not None and anchor_pb is not None:
        if max_drift_pos_mm > max_pos_drift_mm or max_drift_rot_deg > max_rot_drift_deg:
            findings.append(
                make_finding(
                    "ANIM_ACCESSORY_TRACKING_DRIFT",
                    "BLOCKER",
                    "functional",
                    "PROVEN",
                    "accessory_fitting",
                    "max_tracking_drift",
                    {"pos_mm": round_num(max_drift_pos_mm, 3), "rot_deg": round_num(max_drift_rot_deg, 3)},
                    f"pos <= {max_pos_drift_mm} mm, rot <= {max_rot_drift_deg} deg",
                    f"Rigid accessory '{root_acc.name}' drifted relative to '{anchor_bone_name}' (pos={max_drift_pos_mm:.3f} mm, rot={max_drift_rot_deg:.3f} deg).",
                )
            )
    if pop_events:
        findings.append(
            make_finding(
                "ANIM_MOTION_POPPING",
                "MAJOR",
                "functional",
                "PROVEN",
                "animation",
                "high_angular_velocity_events",
                len(pop_events),
                0,
                f"Detected {len(pop_events)} frame-to-frame angular velocity spike(s) > {max_ang_vel} deg/frame.",
                {"samples": pop_events[:10]},
            )
        )

    # Loop seam check
    loop_max_rot = 0.0
    loop_max_loc_mm = 0.0
    if is_loop and first_pose_mats is not None and last_pose_mats is not None:
        for bn in first_pose_mats:
            if bn in last_pose_mats:
                dm = first_pose_mats[bn].inverted() @ last_pose_mats[bn]
                lpos = dm.to_translation().length * 1000.0
                lrot = math.degrees(dm.to_quaternion().angle)
                if lpos > loop_max_loc_mm:
                    loop_max_loc_mm = lpos
                if lrot > loop_max_rot:
                    loop_max_rot = lrot
        if loop_max_rot > 2.0 or loop_max_loc_mm > 5.0:
            findings.append(
                make_finding(
                    "ANIM_LOOP_SEAM_MISMATCH",
                    "MAJOR",
                    "functional",
                    "PROVEN",
                    "animation",
                    "loop_seam_delta",
                    {"pos_mm": round_num(loop_max_loc_mm, 2), "rot_deg": round_num(loop_max_rot, 2)},
                    "pos <= 5 mm, rot <= 2 deg",
                    f"Loop clip start/end mismatch (pos={loop_max_loc_mm:.2f} mm, rot={loop_max_rot:.2f} deg).",
                )
            )

    metrics = {
        "armature": arm_obj.name,
        "action": action_obj.name,
        "frame_range": [f_start, f_end],
        "sampling_mode": sampling_mode,
        "frames_evaluated_count": len(sampled_frames),
        "keyframes_count": len(keyframes_sorted),
        "interpolations": interps,
        "scale_fcurves_count": len(scale_fcurves),
        "non_armature_actions": non_arm_animated,
        "worst_sink": worst_sink,
        "sunk_frames_count": len(sunk_frames),
        "foot_slide_events_count": len(slide_events),
        "keyframe_collisions_count": len(kf_overlaps),
        "intermediate_collisions_count": len(mid_overlaps),
        "max_accessory_pos_drift_mm": round_num(max_drift_pos_mm, 4),
        "max_accessory_rot_drift_deg": round_num(max_drift_rot_deg, 4),
        "motion_pop_events_count": len(pop_events),
        "loop_checked": is_loop,
    }
    return make_report("audit_animation_temporal", "1.0.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(run_audit(PARAMS), indent=2))
