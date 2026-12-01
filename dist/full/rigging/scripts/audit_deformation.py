# REQUIRES_HELPERS: blender_common_helpers
"""Audit evaluated mesh deformation across poses or keyframes.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
Measures real-edge stretching/compression, collapsed faces, rigid-zone internal
strain, finger physiological ROM, and extreme-pose coverage on evaluated geometry.
"""

import bpy
import bmesh
import mathutils
import math
import json

PARAMS = {}


def _default_thresholds():
    return {
        "min_edge_len_mm": 1.0,
        "edge_stretch_warn": 1.6,
        "edge_stretch_major": 2.2,
        "edge_stretch_blocker": 3.5,
        "edge_compress_blocker": 0.2,
        "max_edges_over_major": 25,
        "max_rigid_strain_pct": 2.5,
        "finger_mcp_abduction_max_deg": 28.0,
        "finger_axial_twist_max_deg": 20.0,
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


def _find_skinned_mesh(arm_obj, mesh_name):
    if mesh_name:
        obj = bpy.data.objects.get(mesh_name)
        if obj is not None and obj.type == "MESH":
            return obj
        return None
    for obj in bpy.data.objects:
        if obj.type == "MESH" and not is_backup_object(obj):
            for mod in obj.modifiers:
                if mod.type == "ARMATURE" and mod.object == arm_obj:
                    return obj
    return None


def _dominant_bone_label(mesh_data, vgroups, v_idx):
    best_name = "NONE"
    best_w = 0.0
    for g in mesh_data.vertices[v_idx].groups:
        if g.weight > best_w:
            best_w = g.weight
            best_name = vgroups.get(g.group, "NONE")
    return best_name


def _detect_finger_rom_issues(arm_obj, cfg):
    max_abd = float(cfg["finger_mcp_abduction_max_deg"])
    max_twist = float(cfg["finger_axial_twist_max_deg"])
    issues = []
    for side in ("Left", "Right"):
        for fname in ("Thumb", "Index", "Middle", "Ring", "Little"):
            for seg_idx, seg in ((0, "Proximal"), (1, "Intermediate"), (2, "Distal")):
                bname = f"{side}{fname}{seg}"
                pb = arm_obj.pose.bones.get(bname)
                rb = arm_obj.data.bones.get(bname)
                if pb is None or rb is None:
                    continue
                if pb.parent is not None:
                    parent_local = pb.parent.bone.matrix_local
                    cur_local = rb.matrix_local
                    rest_rel = parent_local.inverted() @ cur_local
                    p_pose = arm_obj.pose.bones[pb.parent.name].matrix
                    c_pose = pb.matrix
                    pose_rel = p_pose.inverted() @ c_pose
                else:
                    rest_rel = rb.matrix_local
                    pose_rel = pb.matrix
                delta_mtx = rest_rel.inverted() @ pose_rel
                eul = delta_mtx.to_euler("XYZ")
                rx = math.degrees(eul[0])
                ry = math.degrees(eul[1])
                rz = math.degrees(eul[2])

                # Proximal MCP check (ignore Thumb CMC wide saddle cone up to 55 deg)
                if seg_idx == 0 and fname != "Thumb":
                    abs_y = ry if ry >= 0.0 else -ry
                    abs_z = rz if rz >= 0.0 else -rz
                    if abs_y > max_twist or abs_z > max_abd:
                        issues.append(
                            {
                                "bone": bname,
                                "type": "EXCESS_MCP_TWIST_OR_ABDUCTION",
                                "flex_x_deg": round_num(rx, 1),
                                "twist_y_deg": round_num(ry, 1),
                                "abd_z_deg": round_num(rz, 1),
                            }
                        )
                elif seg_idx > 0 and fname != "Thumb":
                    # Intermediate / Distal hinge joints should flex positive (+X) or remain near neutral; severe negative twist/curl is non-physiological
                    abs_y = ry if ry >= 0.0 else -ry
                    abs_z = rz if rz >= 0.0 else -rz
                    if rx < -15.0 or abs_y > 18.0 or abs_z > 18.0:
                        issues.append(
                            {
                                "bone": bname,
                                "type": "NON_PHYSIOLOGICAL_PHALANX_ROT",
                                "flex_x_deg": round_num(rx, 1),
                                "twist_y_deg": round_num(ry, 1),
                                "abd_z_deg": round_num(rz, 1),
                            }
                        )
    return issues


def run_audit(params):
    defaults = _default_thresholds()
    def_over = params.get("thresholds", {}).get("deformation", params.get("thresholds", {}))
    cfg = deep_merge_dict(defaults, def_over)

    arm_obj = _find_armature(params.get("armature_name", ""))
    mesh_obj = _find_skinned_mesh(arm_obj, params.get("mesh_name", "")) if arm_obj is not None else None
    findings = []
    unverified = []
    limitations = []

    if arm_obj is None or mesh_obj is None:
        findings.append(
            make_finding(
                "DEF_MISSING_TARGETS",
                "BLOCKER",
                "structural",
                "PROVEN",
                "rigging",
                "targets_present",
                False,
                True,
                "Armature or skinned mesh not found for deformation audit.",
            )
        )
        return make_report("audit_deformation", "1.0.0", "inspect", params, {}, findings, unverified, limitations)

    scene = bpy.context.scene
    orig_frame = scene.frame_current
    test_frames = params.get("test_frames", [])
    if not test_frames:
        # Auto-discover action keyframes if action assigned, else current frame
        kf_set = {}
        if arm_obj.animation_data is not None and arm_obj.animation_data.action is not None:
            for fc in iter_action_fcurves(arm_obj.animation_data.action):
                for kp in fc.keyframe_points:
                    kf_set[int(kp.co[0] + 0.5)] = True
        if len(kf_set) > 0:
            test_frames = sorted(kf_set.keys())
        else:
            test_frames = [orig_frame]

    min_len_m = float(cfg["min_edge_len_mm"]) / 1000.0
    st_warn = float(cfg["edge_stretch_warn"])
    st_major = float(cfg["edge_stretch_major"])
    st_blocker = float(cfg["edge_stretch_blocker"])
    comp_blocker = float(cfg["edge_compress_blocker"])
    max_major_allowed = int(cfg["max_edges_over_major"])
    max_rigid_strain_pct = float(cfg["max_rigid_strain_pct"])
    do_rom = bool(params.get("rom_checks", True))
    rigid_zones = params.get("rigid_zones", [])
    extreme_targets = params.get("extreme_pose_targets", {})

    vgroups = get_active_vertex_groups_map(mesh_obj)
    rest_co = [v.co.copy() for v in mesh_obj.data.vertices]
    rest_edges = []
    for edge in mesh_obj.data.edges:
        v0 = edge.vertices[0]
        v1 = edge.vertices[1]
        rlen = (rest_co[v0] - rest_co[v1]).length
        if rlen >= min_len_m:
            rest_edges.append((v0, v1, rlen))

    # Build rest polygon area list for area distortion / collapse
    rest_poly_verts = []
    bm_rest = bmesh.new()
    bm_rest.from_mesh(mesh_obj.data)
    for f in bm_rest.faces:
        area = f.calc_area()
        if area > 1e-9:
            rest_poly_verts.append(([v.index for v in f.verts], area))
    bm_rest.free()

    # Prebuild rigid-zone edge pairs (internal edges + diameter chord pairs inside zone)
    rz_checks = []
    for rz in rigid_zones:
        bmin = rz["bbox_min"]
        bmax = rz["bbox_max"]
        in_v = {}
        in_list = []
        for idx in range(len(rest_co)):
            p = mesh_obj.matrix_world @ rest_co[idx]
            if bmin[0] <= p[0] <= bmax[0] and bmin[1] <= p[1] <= bmax[1] and bmin[2] <= p[2] <= bmax[2]:
                in_v[idx] = True
                in_list.append(idx)
        pairs = []
        for v0, v1, rlen in rest_edges:
            if v0 in in_v and v1 in in_v:
                pairs.append((v0, v1, rlen))
        # Also sample up to 64 chord pairs across the zone
        if len(in_list) >= 4:
            stride = max_s = int(len(in_list) / 12) if len(in_list) > 12 else 1
            sample_vs = in_list[::stride][:12]
            for a_i in range(len(sample_vs)):
                for b_i in range(a_i + 1, len(sample_vs)):
                    va = sample_vs[a_i]
                    vb = sample_vs[b_i]
                    d0 = (rest_co[va] - rest_co[vb]).length
                    if d0 >= min_len_m:
                        pairs.append((va, vb, d0))
        rz_checks.append({"name": rz.get("name", "rigid_zone"), "pairs": pairs, "max_strain_pct": float(rz.get("max_strain_pct", max_rigid_strain_pct))})

    frame_reports = []
    worst_stretch_overall = 1.0
    worst_compress_overall = 1.0
    total_blocker_frames = 0
    rom_violations_all = []
    observed_overhead_deg = 0.0
    observed_crouch_knee_deg = 0.0
    observed_torso_twist_deg = 0.0

    try:
        for fr in test_frames:
            if fr != scene.frame_current:
                scene.frame_set(fr)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            ev_obj = mesh_obj.evaluated_get(depsgraph)
            me_eval = ev_obj.to_mesh()
            eval_co = [v.co.copy() for v in me_eval.vertices]

            cnt_warn = 0
            cnt_major = 0
            cnt_blocker = 0
            cnt_comp_blocker = 0
            f_max_stretch = 1.0
            f_min_compress = 1.0
            worst_edges = []

            for v0, v1, rlen in rest_edges:
                plen = (eval_co[v0] - eval_co[v1]).length
                ratio = plen / rlen
                if ratio > f_max_stretch:
                    f_max_stretch = ratio
                if ratio < f_min_compress:
                    f_min_compress = ratio
                if ratio > st_warn:
                    cnt_warn += 1
                if ratio > st_major:
                    cnt_major += 1
                    if len(worst_edges) < 50:
                        worst_edges.append(
                            (
                                ratio,
                                rlen * 1000.0,
                                plen * 1000.0,
                                _dominant_bone_label(mesh_obj.data, vgroups, v0),
                                _dominant_bone_label(mesh_obj.data, vgroups, v1),
                            )
                        )
                if ratio >= st_blocker:
                    cnt_blocker += 1
                if ratio <= comp_blocker:
                    cnt_comp_blocker += 1

            worst_edges.sort(reverse=True)
            top10 = [
                {
                    "ratio": round_num(r, 2),
                    "rest_mm": round_num(rl, 1),
                    "posed_mm": round_num(pl, 1),
                    "b0": b0,
                    "b1": b1,
                }
                for r, rl, pl, b0, b1 in worst_edges[:10]
            ]

            # Face collapse / severe area distortion check
            collapsed_faces = 0
            bm_eval = bmesh.new()
            bm_eval.from_mesh(me_eval)
            bm_eval.faces.ensure_lookup_table()
            for fidx in range(len(rest_poly_verts)):
                if fidx < len(bm_eval.faces):
                    _vis, rarea = rest_poly_verts[fidx]
                    parea = bm_eval.faces[fidx].calc_area()
                    if parea / rarea < 0.05 or parea / rarea > 5.0:
                        collapsed_faces += 1
            bm_eval.free()
            ev_obj.to_mesh_clear()

            if f_max_stretch > worst_stretch_overall:
                worst_stretch_overall = f_max_stretch
            if f_min_compress < worst_compress_overall:
                worst_compress_overall = f_min_compress

            # Rigid-zone strain
            rz_frame = []
            for rzc in rz_checks:
                max_pct = 0.0
                for va, vb, rlen in rzc["pairs"]:
                    plen = (eval_co[va] - eval_co[vb]).length
                    diff = plen - rlen
                    if diff < 0.0:
                        diff = -diff
                    pct = (diff / rlen) * 100.0
                    if pct > max_pct:
                        max_pct = pct
                rz_frame.append({"name": rzc["name"], "max_strain_pct": round_num(max_pct, 2), "limit_pct": rzc["max_strain_pct"]})
                if max_pct > rzc["max_strain_pct"]:
                    findings.append(
                        make_finding(
                            f"DEF_RIGID_ZONE_STRAIN_{rzc['name']}_F{fr}",
                            "BLOCKER",
                            "anatomical",
                            "PROVEN",
                            "skinning",
                            "rigid_zone_strain_pct",
                            round_num(max_pct, 2),
                            f"<= {rzc['max_strain_pct']}%",
                            f"Frame {fr}: rigid zone '{rzc['name']}' deformed/stretched by {max_pct:.2f}% (limit <= {rzc['max_strain_pct']}%).",
                        )
                    )

            # ROM checks
            rom_frame = _detect_finger_rom_issues(arm_obj, cfg) if do_rom else []
            if rom_frame:
                rom_violations_all.append({"frame": fr, "issues": rom_frame})

            # Extreme pose coverage metrics
            for side in ("Left", "Right"):
                ua = arm_obj.pose.bones.get(f"{side}UpperArm")
                if ua is not None:
                    uvec = (arm_obj.matrix_world.to_3x3() @ (ua.tail - ua.head)).normalized()
                    ang_down = math.degrees(uvec.angle(mathutils.Vector((0.0, 0.0, -1.0))))
                    if ang_down > observed_overhead_deg:
                        observed_overhead_deg = ang_down
                ul = arm_obj.pose.bones.get(f"{side}UpperLeg")
                ll = arm_obj.pose.bones.get(f"{side}LowerLeg")
                if ul is not None and ll is not None:
                    kbend = math.degrees((ul.tail - ul.head).normalized().angle((ll.tail - ll.head).normalized()))
                    if kbend > observed_crouch_knee_deg:
                        observed_crouch_knee_deg = kbend
            sp_sum = 0.0
            for sb_name in ("Spine", "Chest", "UpperChest"):
                sb = arm_obj.pose.bones.get(sb_name)
                if sb is not None:
                    rb = arm_obj.data.bones[sb_name]
                    rel = rb.matrix_local.inverted() @ (arm_obj.pose.bones[sb.parent.name].matrix.inverted() @ sb.matrix if sb.parent else sb.matrix) if sb.parent is None else (arm_obj.data.bones[sb.parent.name].matrix_local.inverted() @ rb.matrix_local).inverted() @ (arm_obj.pose.bones[sb.parent.name].matrix.inverted() @ sb.matrix)
                    ang_s = math.degrees(rel.to_quaternion().angle)
                    sp_sum += ang_s
            if sp_sum > observed_torso_twist_deg:
                observed_torso_twist_deg = sp_sum

            frame_has_blocker = (cnt_blocker > 0) or (cnt_comp_blocker > 0) or (cnt_major > max_major_allowed)
            if frame_has_blocker:
                total_blocker_frames += 1
                findings.append(
                    make_finding(
                        f"DEF_MESH_TEARING_F{fr}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "skinning",
                        "max_edge_stretch_ratio",
                        {"max_stretch": round_num(f_max_stretch, 2), "min_compress": round_num(f_min_compress, 2), "edges_over_blocker": cnt_blocker, "edges_over_major": cnt_major},
                        f"stretch < {st_blocker}x, compress > {comp_blocker}x, major <= {max_major_allowed}",
                        f"Frame {fr}: severe mesh tearing/collapse (max_stretch={f_max_stretch:.2f}x, min_compress={f_min_compress:.2f}x, >blocker={cnt_blocker}, >major={cnt_major}).",
                        {"top_stretched_edges": top10},
                    )
                )
            elif cnt_major > 0:
                findings.append(
                    make_finding(
                        f"DEF_MODERATE_STRETCH_F{fr}",
                        "MAJOR",
                        "geometric",
                        "PROVEN",
                        "skinning",
                        "edges_over_major_stretch",
                        cnt_major,
                        0,
                        f"Frame {fr}: {cnt_major} real edges stretched > {st_major}x (max {f_max_stretch:.2f}x).",
                        {"top_stretched_edges": top10[:5]},
                    )
                )

            if collapsed_faces > 0:
                findings.append(
                    make_finding(
                        f"DEF_COLLAPSED_FACES_F{fr}",
                        "MAJOR" if collapsed_faces > 10 else "MINOR",
                        "geometric",
                        "PROVEN",
                        "skinning",
                        "severe_area_distorted_faces",
                        collapsed_faces,
                        0,
                        f"Frame {fr}: {collapsed_faces} polygons suffered severe area collapse (<0.05x) or explosion (>5.0x).",
                    )
                )

            frame_reports.append(
                {
                    "frame": fr,
                    "edges_over_warn": cnt_warn,
                    "edges_over_major": cnt_major,
                    "edges_over_blocker": cnt_blocker,
                    "edges_under_compress_blocker": cnt_comp_blocker,
                    "max_edge_stretch": round_num(f_max_stretch, 2),
                    "min_edge_compress": round_num(f_min_compress, 2),
                    "area_distorted_faces": collapsed_faces,
                    "rigid_zones": rz_frame,
                    "top_stretched_edges": top10,
                }
            )
    finally:
        if scene.frame_current != orig_frame:
            scene.frame_set(orig_frame)

    if rom_violations_all:
        findings.append(
            make_finding(
                "DEF_JOINT_ROM_VIOLATION",
                "BLOCKER",
                "anatomical",
                "PROVEN",
                "animation_or_pose",
                "finger_rom_violations",
                len(rom_violations_all),
                0,
                f"Detected non-physiological finger joint angles (excess abduction/twist or reverse bend) across {len(rom_violations_all)} frame(s).",
                {"samples": rom_violations_all[:5]},
            )
        )

    # Check extreme pose target coverage if specified
    if extreme_targets:
        ov_min = extreme_targets.get("overhead_min_deg", None)
        if ov_min is not None and observed_overhead_deg < ov_min:
            unverified.append(
                {
                    "id": "DEF_EXTREME_OVERHEAD_SHORTFALL",
                    "mandatory": True,
                    "reason": f"Max arm elevation reached {observed_overhead_deg:.1f} deg (< required {ov_min} deg).",
                }
            )
        ck_min = extreme_targets.get("crouch_knee_min_deg", None)
        if ck_min is not None and observed_crouch_knee_deg < ck_min:
            unverified.append(
                {
                    "id": "DEF_EXTREME_CROUCH_SHORTFALL",
                    "mandatory": True,
                    "reason": f"Max knee flex reached {observed_crouch_knee_deg:.1f} deg (< required {ck_min} deg).",
                }
            )
        tw_min = extreme_targets.get("torso_twist_min_deg", None)
        if tw_min is not None and observed_torso_twist_deg < tw_min:
            unverified.append(
                {
                    "id": "DEF_EXTREME_TWIST_SHORTFALL",
                    "mandatory": True,
                    "reason": f"Max cumulative spine rotation reached {observed_torso_twist_deg:.1f} deg (< required {tw_min} deg).",
                }
            )

    if len(test_frames) <= 1:
        unverified.append(
            {
                "id": "DEF_SINGLE_POSE_ONLY",
                "mandatory": True,
                "reason": "Deformation was evaluated on only <=1 frame; extreme poses not verified.",
            }
        )

    metrics = {
        "armature": arm_obj.name,
        "mesh": mesh_obj.name,
        "frames_tested": test_frames,
        "worst_edge_stretch": round_num(worst_stretch_overall, 2),
        "worst_edge_compress": round_num(worst_compress_overall, 2),
        "blocker_frames": total_blocker_frames,
        "max_arm_elevation_deg": round_num(observed_overhead_deg, 1),
        "max_knee_bend_deg": round_num(observed_crouch_knee_deg, 1),
        "max_spine_rot_deg": round_num(observed_torso_twist_deg, 1),
        "frames": frame_reports,
    }
    return make_report("audit_deformation", "1.0.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(run_audit(PARAMS), indent=2))
