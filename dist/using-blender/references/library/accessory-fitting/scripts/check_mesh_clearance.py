# REQUIRES_HELPERS: blender_common_helpers
"""Measure BVH mesh overlap, per-region contact distributions, anchor gaps, and stretch.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
Never approves a fit from zero overlap or global min_mm alone.
"""

import bpy
import bmesh
import mathutils
import json

PARAMS = {}


def _default_thresholds():
    return {
        "accessory": {
            "penetration_tol_mm": 0.5,
            "expected_contact_max_mm": 3.0,
            "min_contact_coverage_pct": 35.0,
            "max_contact_median_mm": 10.0,
            "max_gap_mm": 25.0,
        },
        "deformation": {
            "min_edge_len_mm": 1.0,
            "edge_stretch_major": 2.2,
            "edge_stretch_blocker": 3.5,
        },
    }


def _find_body_mesh(name_hint):
    if name_hint:
        obj = bpy.data.objects.get(name_hint)
        if obj is not None and obj.type == "MESH":
            return obj
        return None
    for obj in bpy.data.objects:
        if obj.type == "MESH" and not is_backup_object(obj):
            for mod in obj.modifiers:
                if mod.type == "ARMATURE":
                    return obj
    return None


def _build_combined_bvh(obj_list, depsgraph):
    bm = bmesh.new()
    bdy_total = 0
    nman_total = 0
    for obj in obj_list:
        ev = obj.evaluated_get(depsgraph)
        me_ev = ev.to_mesh()
        bm_tmp = bmesh.new()
        try:
            bm_tmp.from_mesh(me_ev)
            bm_tmp.transform(ev.matrix_world)
            for edge in bm_tmp.edges:
                if edge.is_boundary:
                    bdy_total += 1
                if not edge.is_manifold:
                    nman_total += 1
            bmesh.ops.triangulate(bm_tmp, faces=bm_tmp.faces)
            vmap = {}
            for v in bm_tmp.verts:
                vmap[v.index] = bm.verts.new(v.co)
            for f in bm_tmp.faces:
                fvs = [vmap[v.index] for v in f.verts]
                bm.faces.new(fvs)
        finally:
            bm_tmp.free()
            ev.to_mesh_clear()
    bm.normal_update()
    tree = mathutils.bvhtree.BVHTree.FromBMesh(bm)
    bm.free()
    return tree, bdy_total, nman_total


def _build_region_subset_bvh(eval_mesh, world_mtx, vset):
    bm = bmesh.new()
    bm.from_mesh(eval_mesh)
    bm.transform(world_mtx)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()

    bm_sub = bmesh.new()
    vmap = {}
    pts_sub = []
    for f in bm.faces:
        has_v = False
        for v in f.verts:
            if v.index in vset:
                has_v = True
                break
        if has_v:
            fvs = []
            for v in f.verts:
                if v.index not in vmap:
                    nv = bm_sub.verts.new(v.co)
                    vmap[v.index] = nv
                    if v.index in vset:
                        pts_sub.append(v.co.copy())
                fvs.append(vmap[v.index])
            bm_sub.faces.new(fvs)
    bm.free()
    bm_sub.normal_update()
    tree = mathutils.bvhtree.BVHTree.FromBMesh(bm_sub)
    bm_sub.free()
    return tree, pts_sub


def _collect_vset_for_prefixes(mesh_data, vgroups, prefixes, thresh=0.30):
    res = {}
    for v in mesh_data.vertices:
        tot = 0.0
        for g in v.groups:
            gn = vgroups.get(g.group, "")
            for pref in prefixes:
                if gn.startswith(pref):
                    tot += g.weight
                    break
        if tot >= thresh:
            res[v.index] = True
    return res


def run_clearance(params):
    defaults = _default_thresholds()
    thresholds = deep_merge_dict(defaults, params.get("thresholds", {}))
    acc_cfg = thresholds["accessory"]
    def_cfg = thresholds["deformation"]

    body_obj = _find_body_mesh(params.get("target_body_name", ""))
    acc_names = params.get("accessory_names", [])
    if not acc_names and params.get("accessory_name", ""):
        acc_names = [params.get("accessory_name")]
    acc_objs = []
    for nm in acc_names:
        found = bpy.data.objects.get(nm)
        if found is not None and found.type == "MESH":
            acc_objs.append(found)

    findings = []
    unverified = []
    limitations = []

    if body_obj is None or len(acc_objs) == 0:
        findings.append(
            make_finding(
                "FIT_CLEARANCE_MISSING_OBJECTS",
                "BLOCKER",
                "structural",
                "PROVEN",
                "script_params",
                "objects_resolved",
                {"body": body_obj.name if body_obj else None, "accessories": [o.name for o in acc_objs]},
                "valid body and >=1 accessory",
                "Target body mesh or accessory mesh(es) not found.",
            )
        )
        return make_report("check_mesh_clearance", "2.0.0", "inspect", params, {}, findings, unverified, limitations)

    arm_obj = None
    arm_name = params.get("armature_name", "")
    if arm_name:
        arm_obj = bpy.data.objects.get(arm_name)
    if arm_obj is None:
        for mod in body_obj.modifiers:
            if mod.type == "ARMATURE" and mod.object is not None:
                arm_obj = mod.object
                break

    scene = bpy.context.scene
    orig_frame = scene.frame_current
    test_frames = params.get("test_frames", [])
    if not test_frames:
        test_frames = [orig_frame]
    require_multi_pose = bool(params.get("require_multi_pose", True))

    vgroups = get_active_vertex_groups_map(body_obj)
    contact_specs = params.get("contact_regions", [])
    if not contact_specs and len(vgroups) > 0:
        # Sensible automatic split between hand grip vs rest of body if standard humanoid names exist
        has_rh = any(gn.startswith("RightHand") or gn.startswith("RightIndex") for gn in vgroups.values())
        has_lh = any(gn.startswith("LeftHand") or gn.startswith("LeftIndex") for gn in vgroups.values())
        all_hands = {}
        if has_rh:
            rh_p = ["RightHand", "RightThumb", "RightIndex", "RightMiddle", "RightRing", "RightLittle"]
            rh_vs = _collect_vset_for_prefixes(body_obj.data, vgroups, rh_p, 0.30)
            for k in rh_vs:
                all_hands[k] = True
            contact_specs.append(
                {
                    "name": "RightHand_Auto",
                    "vgroup_prefixes": rh_p,
                    "expected_contact": True,
                    "expected_max_mm": acc_cfg["expected_contact_max_mm"],
                    "min_coverage_pct": acc_cfg["min_contact_coverage_pct"],
                    "max_median_mm": acc_cfg["max_contact_median_mm"],
                    "max_allowed_overlap": 4,
                }
            )
        if has_lh:
            lh_p = ["LeftHand", "LeftThumb", "LeftIndex", "LeftMiddle", "LeftRing", "LeftLittle"]
            lh_vs = _collect_vset_for_prefixes(body_obj.data, vgroups, lh_p, 0.30)
            for k in lh_vs:
                all_hands[k] = True
            contact_specs.append(
                {
                    "name": "LeftHand_Auto",
                    "vgroup_prefixes": lh_p,
                    "expected_contact": False,
                    "max_allowed_overlap": 2,
                }
            )
        non_hand_vs = {}
        for idx in range(len(body_obj.data.vertices)):
            if idx not in all_hands:
                non_hand_vs[idx] = True
        contact_specs.append(
            {
                "name": "BodyCore_Auto",
                "explicit_vset": non_hand_vs,
                "expected_contact": False,
                "max_allowed_overlap": 0,
            }
        )

    # Pre-resolve vertex sets for contact regions + prebuild rest edges for post-fit stretch check
    check_stretch = bool(params.get("check_post_fit_stretch", True))
    rest_co = [v.co.copy() for v in body_obj.data.vertices]
    min_edge_m = float(def_cfg["min_edge_len_mm"]) / 1000.0
    st_blocker = float(def_cfg["edge_stretch_blocker"])
    st_major = float(def_cfg["edge_stretch_major"])
    rest_edges = []
    if check_stretch:
        for edge in body_obj.data.edges:
            v0 = edge.vertices[0]
            v1 = edge.vertices[1]
            rl = (rest_co[v0] - rest_co[v1]).length
            if rl >= min_edge_m:
                rest_edges.append((v0, v1, rl))

    resolved_regions = []
    contact_v_union = {}
    for cspec in contact_specs:
        if "explicit_vset" in cspec:
            vset = cspec["explicit_vset"]
        else:
            vset = _collect_vset_for_prefixes(body_obj.data, vgroups, cspec.get("vgroup_prefixes", []), 0.30)
        if cspec.get("expected_contact", False):
            for k in vset:
                contact_v_union[k] = True
        resolved_regions.append((cspec, vset))

    anchor_specs = params.get("anchor_gap_checks", [])
    pen_tol_mm = float(acc_cfg["penetration_tol_mm"])
    max_gap_mm = float(acc_cfg["max_gap_mm"])

    frame_results = []
    signed_reliable_overall = True

    try:
        for fr in test_frames:
            if fr != scene.frame_current:
                scene.frame_set(fr)
            depsgraph = bpy.context.evaluated_depsgraph_get()

            bvh_acc_full, acc_open, acc_nman = _build_combined_bvh(acc_objs, depsgraph)
            bvh_body_full, _bverts, body_open, body_nman = build_world_bvh(body_obj, depsgraph, do_triangulate=True, use_evaluated=True)
            body_closed = body_open == 0 and body_nman == 0
            acc_closed = acc_open == 0 and acc_nman == 0
            signed_reliable = body_closed and acc_closed
            if not signed_reliable:
                signed_reliable_overall = False

            global_overlap = len(bvh_acc_full.overlap(bvh_body_full))

            ev_body = body_obj.evaluated_get(depsgraph)
            me_body_eval = ev_body.to_mesh()
            body_mtx = ev_body.matrix_world

            # Post-fit stretch inside expected-contact regions
            contact_stretch_max = 1.0
            contact_stretch_blocker_cnt = 0
            if check_stretch and len(contact_v_union) > 0:
                ev_co = [v.co.copy() for v in me_body_eval.vertices]
                for v0, v1, rl in rest_edges:
                    if v0 in contact_v_union or v1 in contact_v_union:
                        pl = (ev_co[v0] - ev_co[v1]).length
                        ratio = pl / rl
                        if ratio > contact_stretch_max:
                            contact_stretch_max = ratio
                        if ratio >= st_blocker:
                            contact_stretch_blocker_cnt += 1
                if contact_stretch_blocker_cnt > 0 or contact_stretch_max >= st_major:
                    sev_s = "BLOCKER" if contact_stretch_blocker_cnt > 0 else "MAJOR"
                    findings.append(
                        make_finding(
                            f"FIT_CONTACT_MESH_STRETCH_F{fr}",
                            sev_s,
                            "geometric",
                            "PROVEN",
                            "accessory_fitting",
                            "contact_region_max_stretch",
                            round_num(contact_stretch_max, 2),
                            f"< {st_major}x",
                            f"Frame {fr}: posing contact region produced severe mesh stretching ({contact_stretch_max:.2f}x, {contact_stretch_blocker_cnt} edges >= {st_blocker}x).",
                        )
                    )

            region_reports = []
            for rspec, vset in resolved_regions:
                rname = rspec.get("name", "region")
                if len(vset) == 0:
                    continue
                target_accs = rspec.get("accessory_names", [])
                if target_accs:
                    sub_objs = [o for o in acc_objs if o.name in target_accs]
                    bvh_target_acc, t_acc_open, _t_nman = _build_combined_bvh(sub_objs, depsgraph)
                else:
                    bvh_target_acc = bvh_acc_full
                    t_acc_open = acc_open

                bvh_reg, pts_reg = _build_region_subset_bvh(me_body_eval, body_mtx, vset)
                ov_pairs = len(bvh_reg.overlap(bvh_target_acc))

                exp_contact = bool(rspec.get("expected_contact", False))
                exp_max_mm = float(rspec.get("expected_max_mm", acc_cfg["expected_contact_max_mm"]))
                min_cov = float(rspec.get("min_coverage_pct", acc_cfg["min_contact_coverage_pct"]))
                max_med_mm = float(rspec.get("max_median_mm", acc_cfg["max_contact_median_mm"]))
                max_ov = int(rspec.get("max_allowed_overlap", 2 if exp_contact else 0))

                # Subsample safely only if huge (> 4000 pts)
                step = 1
                if len(pts_reg) > 4000:
                    step = (len(pts_reg) + 3999) // 4000

                unsigned_dists = []
                in_contact_cnt = 0
                pen_ray_cnt = 0
                sample_idx = 0
                sampled_n = 0
                while sample_idx < len(pts_reg):
                    pt = pts_reg[sample_idx]
                    sampled_n += 1
                    _hl, _hn, _fi, dist_m = bvh_target_acc.find_nearest(pt)
                    d_mm = dist_m * 1000.0
                    unsigned_dists.append(d_mm)
                    if d_mm <= exp_max_mm:
                        in_contact_cnt += 1
                    if t_acc_open == 0 and is_point_inside_bvh_raycast(bvh_target_acc, pt) and d_mm > pen_tol_mm:
                        pen_ray_cnt += 1
                    sample_idx += step

                unsigned_dists.sort()
                cov_pct = (in_contact_cnt / sampled_n * 100.0) if sampled_n > 0 else 0.0
                d_min = unsigned_dists[0] if sampled_n > 0 else 0.0
                d_p10 = calc_percentile(unsigned_dists, 0.10)
                d_med = calc_percentile(unsigned_dists, 0.50)
                d_p90 = calc_percentile(unsigned_dists, 0.90)
                d_max = unsigned_dists[-1] if sampled_n > 0 else 0.0

                reg_class = "ACCEPTABLE_CLEARANCE"
                has_overlap = ov_pairs > max_ov or pen_ray_cnt > 0
                has_floating = exp_contact and (cov_pct < min_cov or d_med > max_med_mm)
                if has_overlap and has_floating:
                    reg_class = "INTERPENETRATING_AND_FLOATING"
                elif has_overlap:
                    reg_class = "UNDUE_INTERPENETRATION"
                elif has_floating:
                    reg_class = "FLOATING_EXPECTED_CONTACT"
                elif exp_contact:
                    reg_class = "EXPECTED_CONTACT_OK"

                if has_overlap:
                    findings.append(
                        make_finding(
                            f"FIT_OVERLAP_{rname}_F{fr}",
                            "BLOCKER",
                            "geometric",
                            "PROVEN",
                            "accessory_fitting",
                            "bvh_overlap_pairs",
                            {"overlap_pairs": ov_pairs, "raycast_penetrating_verts": pen_ray_cnt},
                            f"overlap_pairs <= {max_ov} and raycast_penetrating == 0",
                            f"Frame {fr} region '{rname}': undue interpenetration detected (overlap_pairs={ov_pairs}, raycast_pen={pen_ray_cnt}).",
                        )
                    )
                if has_floating:
                    findings.append(
                        make_finding(
                            f"FIT_FLOATING_CONTACT_{rname}_F{fr}",
                            "BLOCKER",
                            "anatomical",
                            "PROVEN",
                            "accessory_fitting",
                            "contact_coverage_and_median_mm",
                            {"coverage_pct": round_num(cov_pct, 1), "median_mm": round_num(d_med, 2), "min_mm": round_num(d_min, 2)},
                            f"coverage >= {min_cov}% and median <= {max_med_mm} mm",
                            f"Frame {fr} region '{rname}': expected contact region is floating (min={d_min:.2f} mm hid median={d_med:.2f} mm, coverage={cov_pct:.1f}% < {min_cov}%).",
                        )
                    )

                region_reports.append(
                    {
                        "name": rname,
                        "expected_contact": exp_contact,
                        "classification": reg_class,
                        "sampled_verts": sampled_n,
                        "bvh_overlap_pairs": ov_pairs,
                        "raycast_penetrating_verts": pen_ray_cnt if t_acc_open == 0 else None,
                        "unsigned_min_mm": round_num(d_min, 2),
                        "unsigned_p10_mm": round_num(d_p10, 2),
                        "unsigned_median_mm": round_num(d_med, 2),
                        "unsigned_p90_mm": round_num(d_p90, 2),
                        "unsigned_max_mm": round_num(d_max, 2),
                        "contact_coverage_pct": round_num(cov_pct, 1),
                    }
                )

            ev_body.to_mesh_clear()

            # Optional anatomical/ergonomic anchor gap checks (e.g., palm web to grip, buttstock to shoulder)
            anchor_reports = []
            if arm_obj is not None:
                for aspec in anchor_specs:
                    aname = aspec.get("name", "anchor_gap")
                    b_a = arm_obj.pose.bones.get(aspec.get("bone_a", ""))
                    if b_a is None:
                        continue
                    pt_a = arm_obj.matrix_world @ b_a.head
                    if aspec.get("bone_b", ""):
                        b_b = arm_obj.pose.bones.get(aspec["bone_b"])
                        if b_b is not None:
                            t_lerp = float(aspec.get("lerp_t", 0.5))
                            pt_a = pt_a.lerp(arm_obj.matrix_world @ b_b.head, t_lerp)
                    acc_local_pt = aspec.get("accessory_point_local", None)
                    if acc_local_pt is not None:
                        target_acc_name = aspec.get("accessory_name", acc_objs[0].name)
                        t_acc = bpy.data.objects.get(target_acc_name) or acc_objs[0]
                        pt_b = t_acc.matrix_world @ mathutils.Vector(acc_local_pt)
                        gap_mm = (pt_a - pt_b).length * 1000.0
                    else:
                        _hl, _hn, _fi, dm = bvh_acc_full.find_nearest(pt_a)
                        gap_mm = dm * 1000.0
                    max_allowed_gap = float(aspec.get("max_dist_mm", max_gap_mm))
                    anchor_reports.append({"name": aname, "gap_mm": round_num(gap_mm, 2), "max_dist_mm": max_allowed_gap})
                    if gap_mm > max_allowed_gap:
                        findings.append(
                            make_finding(
                                f"FIT_ANCHOR_GAP_{aname}_F{fr}",
                                "MAJOR",
                                "anatomical",
                                "PROVEN",
                                "accessory_fitting",
                                "anchor_gap_mm",
                                round_num(gap_mm, 2),
                                f"<= {max_allowed_gap} mm",
                                f"Frame {fr} anchor '{aname}' gap is {gap_mm:.1f} mm (> {max_allowed_gap} mm), indicating detached ergonomic placement.",
                            )
                        )

            frame_results.append(
                {
                    "frame": fr,
                    "global_overlap_pairs": global_overlap,
                    "body_open_edges": body_open,
                    "accessory_open_edges": acc_open,
                    "signed_distance_reliable": signed_reliable,
                    "contact_region_max_stretch": round_num(contact_stretch_max, 2),
                    "regions": region_reports,
                    "anchor_gaps": anchor_reports,
                }
            )
    finally:
        if scene.frame_current != orig_frame:
            scene.frame_set(orig_frame)

    if not signed_reliable_overall:
        limitations.append(
            "One or more meshes contain open boundary or non-manifold edges; signed normal inside/outside checks are unreliable and replaced by BVHTree.overlap + unsigned distributions + 3-axis raycast (where closed)."
        )

    if require_multi_pose and len(test_frames) <= 1:
        unverified.append(
            {
                "id": "FIT_STATIC_SINGLE_POSE_ONLY",
                "mandatory": True,
                "reason": "Clearance evaluated on a single static frame; multi-pose/extreme-pose validation missing.",
            }
        )

    metrics = {
        "target_body": body_obj.name,
        "accessories": [o.name for o in acc_objs],
        "frames_tested": test_frames,
        "signed_distance_reliable": signed_reliable_overall,
        "frames": frame_results,
    }
    return make_report("check_mesh_clearance", "2.0.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(run_clearance(PARAMS), indent=2))
