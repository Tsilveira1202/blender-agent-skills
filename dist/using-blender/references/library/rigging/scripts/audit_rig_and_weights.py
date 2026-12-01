# REQUIRES_HELPERS: blender_common_helpers
"""Audit armature anatomy, bone containment, proportions, axes, constraints, and skin weights.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
Never approves rigging solely because weights are normalized and unweighted verts == 0.
"""

import bpy
import bmesh
import mathutils
import math
import json

PARAMS = {}


def _default_thresholds():
    return {
        "max_influences": 4,
        "require_ik_controls": True,
        "max_edge_weight_jump": 0.45,
        "max_rigid_zone_bleed_pct": 1.0,
        "max_cross_region_bleed_verts": 0,
        "arm_upper_to_lower_ratio_range": [0.92, 1.38],
        "leg_upper_to_lower_ratio_range": [0.92, 1.35],
        "max_tpose_arm_deviation_deg": 40.0,
        "max_bone_outside_mesh_mm": 2.0,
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


def _find_all_skinned_meshes(arm_obj):
    out = []
    for obj in bpy.data.objects:
        if obj.type == "MESH" and not is_backup_object(obj):
            for mod in obj.modifiers:
                if mod.type == "ARMATURE" and mod.object == arm_obj:
                    out.append(obj)
                    break
    return out


def _classify_r15_part(name_str):
    lc = name_str.lower()
    if "dynamichead" in lc or lc == "head" or lc.endswith("_head"):
        return "DynamicHead"
    if "uppertorso" in lc or "lowertorso" in lc or lc == "torso" or lc.endswith("_torso"):
        return "Torso"
    if "leftupperarm" in lc or "leftlowerarm" in lc or "lefthand" in lc or "leftarm" in lc:
        return "LeftArm"
    if "rightupperarm" in lc or "rightlowerarm" in lc or "righthand" in lc or "rightarm" in lc:
        return "RightArm"
    if "leftupperleg" in lc or "leftlowerleg" in lc or "leftfoot" in lc or "leftleg" in lc:
        return "LeftLeg"
    if "rightupperleg" in lc or "rightlowerleg" in lc or "rightfoot" in lc or "rightleg" in lc:
        return "RightLeg"
    return "Other"


def _match_bone(arm_data, candidates):
    by_lower = {}
    for b in arm_data.bones:
        by_lower[b.name.lower()] = b
    for cand in candidates:
        lc = cand.lower()
        if lc in by_lower:
            return by_lower[lc]
    for cand in candidates:
        lc = cand.lower()
        for bname_lc in by_lower:
            if bname_lc.endswith(lc):
                return by_lower[bname_lc]
    return None


def _prefix_match(bname, prefixes):
    for p in prefixes:
        if bname.startswith(p):
            return True
    return False


def _detect_finger_chains(arm_data):
    chains = []
    for side in ("Left", "Right"):
        for fshort in ("Thumb", "Index", "Middle", "Ring", "Little", "Pinky"):
            p1 = _match_bone(arm_data, [f"{side}{fshort}Proximal", f"DEF-f_{fshort.lower()}.01.{side[0]}", f"{side[0]}_{fshort.lower()}_01"])
            p2 = _match_bone(arm_data, [f"{side}{fshort}Intermediate", f"DEF-f_{fshort.lower()}.02.{side[0]}", f"{side[0]}_{fshort.lower()}_02"])
            p3 = _match_bone(arm_data, [f"{side}{fshort}Distal", f"DEF-f_{fshort.lower()}.03.{side[0]}", f"{side[0]}_{fshort.lower()}_03"])
            if p1 is not None and p2 is not None and p3 is not None:
                chains.append({"label": f"{side}{fshort}", "side": side, "bones": [p1.name, p2.name, p3.name]})
    return chains


def run_audit(params):
    defaults = _default_thresholds()
    rig_over = params.get("thresholds", {}).get("rigging", params.get("thresholds", {}))
    cfg = deep_merge_dict(defaults, rig_over)
    plat_cfg = params.get("thresholds", {}).get("platform_hard_limits", {})

    arm_obj = _find_armature(params.get("armature_name", ""))
    mesh_obj = _find_skinned_mesh(arm_obj, params.get("mesh_name", "")) if arm_obj is not None else None
    all_bound_meshes = _find_all_skinned_meshes(arm_obj) if arm_obj is not None else []
    if mesh_obj is not None and mesh_obj not in all_bound_meshes:
        all_bound_meshes.insert(0, mesh_obj)
    target_engine = params.get("target_engine", "generic")
    require_ik = params.get("require_ik_controls", cfg["require_ik_controls"])
    rigid_zones = params.get("rigid_zones", [])
    custom_excl = params.get("mutually_exclusive_groups", [])

    findings = []
    unverified = []
    limitations = []

    if arm_obj is None:
        findings.append(
            make_finding(
                "RIG_NO_ARMATURE",
                "BLOCKER",
                "structural",
                "PROVEN",
                "rigging",
                "armature_found",
                False,
                True,
                "No armature object found in scene.",
            )
        )
        return make_report("audit_rig_and_weights", "1.0.0", "inspect", params, {}, findings, unverified, limitations)

    arm_data = arm_obj.data
    if not scale_is_unit(arm_obj.scale):
        findings.append(
            make_finding(
                "RIG_ARMATURE_NON_UNIT_SCALE",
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

    total_bones = len(arm_data.bones)
    deform_bones = [b for b in arm_data.bones if b.use_deform]
    non_deform_bones = [b for b in arm_data.bones if not b.use_deform]
    orphan_deform = [
        b.name for b in deform_bones
        if b.parent is None and "hips" not in b.name.lower() and "pelvis" not in b.name.lower() and "root" not in b.name.lower()
    ]

    root_bones = [
        b for b in arm_data.bones
        if b.name.lower() in ("root", "humanoidrootpart", "humanoidrootnode") or (b.parent is None and "root" in b.name.lower())
    ]
    if plat_cfg.get("forbid_root_bone_weights", False):
        for rb in root_bones:
            if rb.head_local.length > 0.005:
                findings.append(
                    make_finding(
                        f"RIG_ROOT_BONE_NOT_AT_ORIGIN_{rb.name}",
                        "MAJOR",
                        "structural",
                        "PROVEN",
                        "rigging",
                        "root_bone_origin_offset_m",
                        round_num(rb.head_local.length, 4),
                        0.0,
                        f"Root bone '{rb.name}' should sit at armature origin (0,0,0) for Roblox rigs.",
                    )
                )

    if len(deform_bones) == 0:
        findings.append(
            make_finding(
                "RIG_NO_DEFORM_BONES",
                "BLOCKER",
                "structural",
                "PROVEN",
                "rigging",
                "deform_bone_count",
                0,
                ">= 1",
                "Armature has zero deform bones.",
            )
        )
    if orphan_deform:
        findings.append(
            make_finding(
                "RIG_ORPHAN_DEFORM_BONES",
                "MAJOR",
                "structural",
                "PROVEN",
                "rigging",
                "orphan_deform_bones",
                orphan_deform,
                [],
                f"Deform bones lack a parent bone (not hips/pelvis): {orphan_deform}.",
            )
        )

    # Pose constraints & rotation mode audit
    ik_constraints = 0
    pole_targets = 0
    limit_constraints = 0
    euler_no_limit_bones = []
    for pb in arm_obj.pose.bones:
        has_lim = False
        for con in pb.constraints:
            if con.type == "IK":
                ik_constraints += 1
                if con.pole_target is not None:
                    pole_targets += 1
            elif con.type == "LIMIT_ROTATION":
                limit_constraints += 1
                has_lim = True
        if pb.rotation_mode == "XYZ" and not has_lim and pb.bone.use_deform:
            euler_no_limit_bones.append(pb.name)

    if require_ik and ik_constraints == 0:
        findings.append(
            make_finding(
                "RIG_NO_IK_CONTROLS",
                "MAJOR",
                "functional",
                "PROVEN",
                "rigging",
                "ik_constraint_count",
                0,
                ">= 1",
                "Rig relies solely on FK without any IK constraints or pole targets; limb planting and two-handed aiming are prone to drift/sinking.",
            )
        )
    elif ik_constraints > 0 and pole_targets == 0:
        findings.append(
            make_finding(
                "RIG_IK_NO_POLE_TARGETS",
                "MAJOR",
                "functional",
                "PROVEN",
                "rigging",
                "ik_pole_targets",
                0,
                f"== {ik_constraints}",
                f"Armature has {ik_constraints} IK constraints without pole targets; knee/elbow flip risk.",
            )
        )

    # Anatomical proportions & rest-pose T-Pose angle checks
    limb_metrics = {}
    for side in ("Left", "Right"):
        ua = _match_bone(arm_data, [f"{side}UpperArm", f"DEF-upper_arm.{side[0]}", f"{side}Arm"])
        la = _match_bone(arm_data, [f"{side}LowerArm", f"DEF-forearm.{side[0]}", f"{side}ForeArm"])
        if ua is not None and la is not None and la.length > 1e-5:
            ratio = ua.length / la.length
            rmin, rmax = cfg["arm_upper_to_lower_ratio_range"]
            vec_u = (ua.tail_local - ua.head_local).normalized()
            vec_l = (la.tail_local - la.head_local).normalized()
            elev_deg = math.degrees(math.asin(max(-1.0, min(1.0, vec_u[2]))))
            elbow_bend = math.degrees(vec_u.angle(vec_l))
            limb_metrics[f"{side}Arm"] = {
                "upper_len_m": round_num(ua.length, 4),
                "lower_len_m": round_num(la.length, 4),
                "upper_to_lower_ratio": round_num(ratio, 3),
                "elev_from_horizontal_deg": round_num(elev_deg, 1),
                "elbow_bend_deg": round_num(elbow_bend, 1),
            }
            if ratio < rmin or ratio > rmax:
                findings.append(
                    make_finding(
                        f"RIG_ARM_PROPORTION_RATIO_{side}",
                        "MAJOR",
                        "anatomical",
                        "PROVEN",
                        "rigging",
                        "upper_to_lower_arm_ratio",
                        round_num(ratio, 3),
                        [rmin, rmax],
                        f"{side} arm ratio (upper={ua.length*100:.1f}cm / lower={la.length*100:.1f}cm = {ratio:.2f}) violates configured range {[rmin, rmax]} (joint placed off anatomical elbow).",
                    )
                )
            abs_elev = elev_deg if elev_deg >= 0.0 else -elev_deg
            if "unity_humanoid" in target_engine and abs_elev > cfg["max_tpose_arm_deviation_deg"]:
                findings.append(
                    make_finding(
                        f"RIG_REST_TPOSE_DEVIATION_{side}",
                        "MINOR",
                        "functional",
                        "PROVEN",
                        "rigging",
                        "arm_elevation_deg",
                        round_num(abs_elev, 1),
                        f"<= {cfg['max_tpose_arm_deviation_deg']}",
                        f"{side}UpperArm rests at {elev_deg:.1f} deg from T-pose horizontal (elbow bend {elbow_bend:.1f} deg); Unity Humanoid Avatar mapping may require Enforce T-Pose adjustment.",
                    )
                )

        ul = _match_bone(arm_data, [f"{side}UpperLeg", f"DEF-thigh.{side[0]}", f"{side}UpLeg"])
        ll = _match_bone(arm_data, [f"{side}LowerLeg", f"DEF-shin.{side[0]}", f"{side}Leg"])
        if ul is not None and ll is not None and ll.length > 1e-5:
            lratio = ul.length / ll.length
            lrmin, lrmax = cfg["leg_upper_to_lower_ratio_range"]
            limb_metrics[f"{side}Leg"] = {
                "upper_len_m": round_num(ul.length, 4),
                "lower_len_m": round_num(ll.length, 4),
                "upper_to_lower_ratio": round_num(lratio, 3),
            }
            if lratio < lrmin or lratio > lrmax:
                findings.append(
                    make_finding(
                        f"RIG_LEG_PROPORTION_RATIO_{side}",
                        "MAJOR",
                        "anatomical",
                        "PROVEN",
                        "rigging",
                        "upper_to_lower_leg_ratio",
                        round_num(lratio, 3),
                        [lrmin, lrmax],
                        f"{side} leg ratio (upper={ul.length*100:.1f}cm / lower={ll.length*100:.1f}cm = {lratio:.2f}) violates configured range {[lrmin, lrmax]}.",
                    )
                )

    # Finger local axis consistency check (Index/Middle/Ring/Little per side)
    finger_chains = _detect_finger_chains(arm_data)
    axis_inconsistencies = []
    for side in ("Left", "Right"):
        four_x = []
        for fc in finger_chains:
            if fc["side"] == side and "Thumb" not in fc["label"]:
                b1 = arm_data.bones[fc["bones"][0]]
                x_axis_w = (arm_obj.matrix_world.to_3x3() @ b1.matrix_local.to_3x3() @ mathutils.Vector((1.0, 0.0, 0.0))).normalized()
                four_x.append((fc["label"], x_axis_w))
        if len(four_x) >= 2:
            ref_lbl, ref_v = four_x[0]
            for lbl, xvec in four_x[1:]:
                ang_d = math.degrees(ref_v.angle(xvec))
                if ang_d > 30.0:
                    axis_inconsistencies.append({"side": side, "ref": ref_lbl, "bone": lbl, "x_axis_diff_deg": round_num(ang_d, 1)})
    if axis_inconsistencies:
        findings.append(
            make_finding(
                "RIG_INCONSISTENT_FINGER_AXES",
                "MAJOR",
                "anatomical",
                "PROVEN",
                "rigging",
                "finger_local_x_diff_deg",
                axis_inconsistencies,
                "<= 30 deg",
                f"Sibling fingers have divergent local X axes (>30 deg): {axis_inconsistencies}.",
            )
        )

    if mesh_obj is None:
        unverified.append({"id": "RIG_NO_SKINNED_MESH", "mandatory": True, "reason": "No skinned mesh attached to armature for containment and weight audit."})
        metrics_only = {"armature": arm_obj.name, "total_bones": total_bones, "deform_bones": len(deform_bones), "ik_constraints": ik_constraints, "limb_metrics": limb_metrics}
        return make_report("audit_rig_and_weights", "1.0.0", "inspect", params, metrics_only, findings, unverified, limitations)

    # Build rest BVH(s) across body mesh(es) for bone-in-mesh 3-axis raycast check
    depsgraph = bpy.context.evaluated_depsgraph_get()
    body_meshes = [bm_obj for bm_obj in all_bound_meshes if not (bm_obj.name.endswith("_InnerCage") or bm_obj.name.endswith("_OuterCage"))]
    if not body_meshes:
        body_meshes = [mesh_obj]
    bvh_list = []
    for bm_obj in body_meshes:
        bvh_i, _rverts, bdy_edges, _nman = build_world_bvh(bm_obj, depsgraph, do_triangulate=True, use_evaluated=False)
        bvh_list.append(bvh_i)
        if bdy_edges > 0:
            limitations.append(f"Mesh '{bm_obj.name}' has {bdy_edges} open boundary edges; bone containment uses 3-axis parity raycasting.")

    outside_bones = []
    max_out_mm = float(cfg["max_bone_outside_mesh_mm"])
    arm_mtx = arm_obj.matrix_world
    root_name_set = {rb.name: True for rb in root_bones}
    for b in deform_bones:
        if b.name in root_name_set:
            continue
        pts_check = (
            ("head", arm_mtx @ b.head_local),
            ("mid", arm_mtx @ ((b.head_local + b.tail_local) * 0.5)),
            ("tail", arm_mtx @ b.tail_local),
        )
        for tag, pt in pts_check:
            is_in = False
            best_dist_m = 1e9
            for bvh_i in bvh_list:
                if is_point_inside_bvh_raycast(bvh_i, pt):
                    is_in = True
                    break
                _loc, _norm, _idx, d_m = bvh_i.find_nearest(pt)
                if d_m < best_dist_m:
                    best_dist_m = d_m
            if not is_in:
                dist_mm = round_num(best_dist_m * 1000.0, 2)
                if dist_mm > max_out_mm:
                    outside_bones.append({"bone": b.name, "joint": tag, "outside_mm": dist_mm, "pos": vec3_round(pt, 4)})

    if outside_bones:
        findings.append(
            make_finding(
                "RIG_BONES_OUTSIDE_MESH",
                "BLOCKER",
                "anatomical",
                "PROVEN",
                "rigging",
                "bones_protruding_outside_mesh",
                len(outside_bones),
                0,
                f"{len(outside_bones)} deform bone landmark(s) lie > {max_out_mm} mm outside rest mesh surface (e.g. {outside_bones[:4]}).",
                {"samples": outside_bones[:15]},
            )
        )

    # Weights audit across all bound meshes (supports multi-MeshPart Roblox R15 & single-mesh rigs)
    deform_names = {b.name: True for b in deform_bones}
    max_inf = int(cfg["max_influences"])
    unweighted_cnt = 0
    over_inf_cnt = 0
    root_weighted_verts = 0
    non_deform_group_verts = {}
    forbid_root_w = bool(plat_cfg.get("forbid_root_bone_weights", False))

    vert_weights = []
    scan_meshes = all_bound_meshes if all_bound_meshes else [mesh_obj]
    for bm_obj in scan_meshes:
        vgroups = get_active_vertex_groups_map(bm_obj)
        collect_primary = (bm_obj == mesh_obj)
        for vert in bm_obj.data.vertices:
            wdict = {}
            active_cnt = 0
            total_w = 0.0
            has_root_w = False
            for g in vert.groups:
                w = float(g.weight)
                if w > 0.0001:
                    gn = vgroups.get(g.group, "")
                    if gn in root_name_set:
                        has_root_w = True
                    if gn in deform_names:
                        wdict[gn] = w
                        active_cnt += 1
                        total_w += w
                    else:
                        non_deform_group_verts[gn] = non_deform_group_verts.get(gn, 0) + 1
            if total_w <= 0.0001:
                unweighted_cnt += 1
            if active_cnt > max_inf:
                over_inf_cnt += 1
            if has_root_w:
                root_weighted_verts += 1
            if collect_primary:
                vert_weights.append(wdict)

    if forbid_root_w and root_weighted_verts > 0:
        findings.append(
            make_finding(
                "SKIN_ROOT_BONE_WEIGHTED",
                "BLOCKER",
                "structural",
                "PROVEN",
                "skinning",
                "root_bone_weighted_verts",
                root_weighted_verts,
                0,
                f"Root bone has {root_weighted_verts} weighted vertices; Roblox requires 0 weights on Root bone.",
            )
        )

    r15_summary = {}
    if plat_cfg.get("require_r15_marketplace_parts", False):
        r15_caps = plat_cfg.get(
            "r15_part_max_tris",
            {"DynamicHead": 4000, "Torso": 1750, "LeftArm": 1248, "RightArm": 1248, "LeftLeg": 1248, "RightLeg": 1248},
        )
        r15_total_cap = int(plat_cfg.get("marketplace_total_max_tris", 10742))
        bucket_tris = {}
        tot_body_tris = 0
        for bm_obj in body_meshes:
            t_cnt = 0
            for poly in bm_obj.data.polygons:
                nv = len(poly.vertices)
                t_cnt += 1 if nv == 3 else (2 if nv == 4 else nv - 2)
            tot_body_tris += t_cnt
            rcat = _classify_r15_part(bm_obj.name)
            if rcat != "Other":
                bucket_tris[rcat] = bucket_tris.get(rcat, 0) + t_cnt
        r15_summary = {"total_triangles": tot_body_tris, "part_triangles": bucket_tris, "caps": r15_caps}
        if tot_body_tris > r15_total_cap:
            findings.append(
                make_finding(
                    "RBX_MKT_R15_TOTAL_OVER_LIMIT",
                    "BLOCKER",
                    "geometric",
                    "PROVEN",
                    "rigging",
                    "r15_total_triangles",
                    tot_body_tris,
                    f"<= {r15_total_cap}",
                    f"Roblox Marketplace R15 Avatar total triangles ({tot_body_tris}) exceed {r15_total_cap} cap.",
                )
            )
        for rcat, rcap in r15_caps.items():
            act_t = bucket_tris.get(rcat, 0)
            if act_t > int(rcap):
                findings.append(
                    make_finding(
                        f"RBX_MKT_R15_PART_OVER_LIMIT_{rcat}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "rigging",
                        f"r15_{rcat}_triangles",
                        act_t,
                        f"<= {rcap}",
                        f"Roblox Marketplace R15 '{rcat}' triangles ({act_t}) exceed {rcap} cap.",
                    )
                )
        max_fac = int(plat_cfg.get("max_facial_bones_recommended", 50))
        fac_bones = [
            b.name for b in arm_data.bones
            if any(tok in b.name.lower() for tok in ("face", "jaw", "eye", "lid", "lip", "brow", "cheek", "tongue", "chin", "nose"))
        ]
        if len(fac_bones) >= max_fac:
            findings.append(
                make_finding(
                    "RBX_MKT_FACIAL_BONE_COUNT_HIGH",
                    "MAJOR",
                    "structural",
                    "PROVEN",
                    "rigging",
                    "facial_bone_count",
                    len(fac_bones),
                    f"< {max_fac}",
                    f"Facial bone count ({len(fac_bones)}) reaches/exceeds Roblox recommendation (< {max_fac}).",
                )
            )

    if unweighted_cnt > 0:
        findings.append(
            make_finding(
                "SKIN_UNWEIGHTED_VERTS",
                "BLOCKER",
                "structural",
                "PROVEN",
                "skinning",
                "unweighted_vertices",
                unweighted_cnt,
                0,
                f"Mesh '{mesh_obj.name}' has {unweighted_cnt} unweighted vertices.",
            )
        )
    if over_inf_cnt > 0:
        findings.append(
            make_finding(
                "SKIN_EXCEEDS_MAX_INFLUENCES",
                "BLOCKER",
                "structural",
                "PROVEN",
                "skinning",
                "vertices_over_max_influences",
                over_inf_cnt,
                0,
                f"Mesh '{mesh_obj.name}' has {over_inf_cnt} vertices exceeding {max_inf} bone influences.",
            )
        )
    if non_deform_group_verts:
        findings.append(
            make_finding(
                "SKIN_NON_DEFORM_GROUP_WEIGHTS",
                "MAJOR",
                "structural",
                "PROVEN",
                "skinning",
                "non_deform_vertex_groups",
                non_deform_group_verts,
                {},
                f"Vertices hold weights on non-deform or missing bones: {non_deform_group_verts}.",
            )
        )

    # Edge weight-jump cliff check
    max_jump_allowed = float(cfg["max_edge_weight_jump"])
    cliff_count = 0
    max_jump_seen = 0.0
    cliff_samples = []
    for edge in mesh_obj.data.edges:
        v0 = edge.vertices[0]
        v1 = edge.vertices[1]
        w0 = vert_weights[v0]
        w1 = vert_weights[v1]
        edge_max = 0.0
        for gname in w0:
            diff = w0[gname] - w1.get(gname, 0.0)
            if diff < 0.0:
                diff = -diff
            if diff > edge_max:
                edge_max = diff
        for gname in w1:
            if gname not in w0:
                diff = w1[gname]
                if diff > edge_max:
                    edge_max = diff
        if edge_max > max_jump_seen:
            max_jump_seen = edge_max
        if edge_max > max_jump_allowed:
            cliff_count += 1
            if len(cliff_samples) < 10:
                cliff_samples.append(
                    {
                        "jump": round_num(edge_max, 3),
                        "v0_pos": vec3_round(mesh_obj.data.vertices[v0].co, 4),
                        "v1_pos": vec3_round(mesh_obj.data.vertices[v1].co, 4),
                    }
                )

    if cliff_count > 10 and max_jump_seen >= 0.70:
        findings.append(
            make_finding(
                "SKIN_SHARP_WEIGHT_CLIFFS",
                "BLOCKER",
                "anatomical",
                "PROVEN",
                "skinning",
                "edge_weight_cliff_count",
                {"cliffs": cliff_count, "max_jump": round_num(max_jump_seen, 3)},
                f"max_jump <= {max_jump_allowed}",
                f"Found {cliff_count} single-edge weight discontinuities up to {max_jump_seen:.2f} (threshold {max_jump_allowed}), causing mesh tearing on rotation.",
                {"samples": cliff_samples},
            )
        )
    elif cliff_count > 0:
        findings.append(
            make_finding(
                "SKIN_WEIGHT_JUMPS_MINOR",
                "MAJOR" if cliff_count > 5 else "MINOR",
                "anatomical",
                "PROVEN",
                "skinning",
                "edge_weight_cliff_count",
                {"cliffs": cliff_count, "max_jump": round_num(max_jump_seen, 3)},
                f"max_jump <= {max_jump_allowed}",
                f"Found {cliff_count} edge weight jumps > {max_jump_allowed} (max {max_jump_seen:.2f}).",
                {"samples": cliff_samples[:5]},
            )
        )

    # Cross-region bleeding check (auto L/R legs + sibling fingers + custom)
    excl_pairs = []
    for cp in custom_excl:
        excl_pairs.append({"name": "+".join(cp[0][:1]) + "_vs_" + "+".join(cp[1][:1]), "a": cp[0], "b": cp[1]})
    if not excl_pairs:
        excl_pairs.append({"name": "LeftLeg_vs_RightLeg", "a": ["LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftToes"], "b": ["RightUpperLeg", "RightLowerLeg", "RightFoot", "RightToes"]})
        for side in ("Left", "Right"):
            froots = [f"{side}Thumb", f"{side}Index", f"{side}Middle", f"{side}Ring", f"{side}Little"]
            for i in range(len(froots) - 1):
                excl_pairs.append({"name": f"{froots[i]}_vs_{froots[i+1]}", "a": [froots[i]], "b": [froots[i + 1]]})

    max_bleed = int(cfg["max_cross_region_bleed_verts"])
    cross_bleed_summary = {}
    for pair in excl_pairs:
        pa = pair["a"]
        pb_list = pair["b"]
        bleed_cnt = 0
        for wdict in vert_weights:
            has_a = False
            has_b = False
            for bname in wdict:
                if wdict[bname] > 0.05:
                    if _prefix_match(bname, pa):
                        has_a = True
                    if _prefix_match(bname, pb_list):
                        has_b = True
            if has_a and has_b:
                bleed_cnt += 1
        cross_bleed_summary[pair["name"]] = bleed_cnt
        if bleed_cnt > max_bleed:
            findings.append(
                make_finding(
                    f"SKIN_CROSS_REGION_BLEED_{pair['name']}",
                    "BLOCKER" if bleed_cnt >= 25 else "MAJOR",
                    "anatomical",
                    "PROVEN",
                    "skinning",
                    "cross_region_bleed_verts",
                    bleed_cnt,
                    f"<= {max_bleed}",
                    f"Found {bleed_cnt} vertices influenced (>0.05) simultaneously by mutually exclusive regions '{pair['name']}'.",
                )
            )

    # Rigid-zone bone purity check
    rigid_reports = []
    for rz in rigid_zones:
        rname = rz.get("name", "rigid_zone")
        bmin = rz["bbox_min"]
        bmax = rz["bbox_max"]
        allowed = {bn: True for bn in rz.get("allowed_bones", [])}
        max_rz_pct = float(rz.get("max_bleed_pct", cfg["max_rigid_zone_bleed_pct"]))
        tot_v = 0
        bad_v = 0
        bad_bones = {}
        for vidx in range(len(mesh_obj.data.vertices)):
            co = mesh_obj.matrix_world @ mesh_obj.data.vertices[vidx].co
            if bmin[0] <= co[0] <= bmax[0] and bmin[1] <= co[1] <= bmax[1] and bmin[2] <= co[2] <= bmax[2]:
                tot_v += 1
                wdict = vert_weights[vidx]
                v_bad = False
                for bn in wdict:
                    if wdict[bn] > 0.05 and bn not in allowed:
                        v_bad = True
                        bad_bones[bn] = bad_bones.get(bn, 0) + 1
                if v_bad:
                    bad_v += 1
        bleed_pct = (bad_v / tot_v * 100.0) if tot_v > 0 else 0.0
        rz_rec = {"name": rname, "verts": tot_v, "disallowed_verts": bad_v, "bleed_pct": round_num(bleed_pct, 2), "disallowed_bones": bad_bones}
        rigid_reports.append(rz_rec)
        if tot_v > 0 and bleed_pct > max_rz_pct:
            findings.append(
                make_finding(
                    f"SKIN_RIGID_ZONE_BLEED_{rname}",
                    "BLOCKER",
                    "anatomical",
                    "PROVEN",
                    "skinning",
                    "rigid_zone_bleed_pct",
                    round_num(bleed_pct, 2),
                    f"<= {max_rz_pct}%",
                    f"Rigid zone '{rname}' has {bleed_pct:.1f}% ({bad_v}/{tot_v}) vertices influenced by disallowed bones {bad_bones}.",
                    rz_rec,
                )
            )

    metrics = {
        "armature": arm_obj.name,
        "skinned_mesh": mesh_obj.name,
        "total_bones": total_bones,
        "deform_bones": len(deform_bones),
        "non_deform_bones": len(non_deform_bones),
        "ik_constraints": ik_constraints,
        "pole_targets": pole_targets,
        "limit_rotation_constraints": limit_constraints,
        "limb_metrics": limb_metrics,
        "outside_mesh_bone_landmarks": outside_bones,
        "unweighted_vertices": unweighted_cnt,
        "vertices_over_max_influences": over_inf_cnt,
        "root_bone_weighted_verts": root_weighted_verts,
        "roblox_marketplace_r15": r15_summary,
        "edge_weight_cliffs": cliff_count,
        "max_edge_weight_jump": round_num(max_jump_seen, 3),
        "cross_region_bleed": cross_bleed_summary,
        "rigid_zones": rigid_reports,
    }
    return make_report("audit_rig_and_weights", "1.1.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(run_audit(PARAMS), indent=2))
