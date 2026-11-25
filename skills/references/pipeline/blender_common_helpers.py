"""Shared Safe-Mode compatible helper library for Blender validation and fitting scripts.

Prepended automatically by `blender-director/scripts/prepare_mcp_script.py` before MCP
or headless Blender execution. Strictly avoids blocked Safe-Mode imports, classes,
lambdas, decorators, dynamic reflection calls, and Python builtin shadowing.
"""

import bpy
import bmesh
import mathutils
import math
import json


def deep_merge_dict(base_d, over_d):
    out = {}
    for k in base_d:
        v = base_d[k]
        if isinstance(v, dict):
            out[k] = deep_merge_dict(v, {})
        elif isinstance(v, type([])):
            out[k] = [x for x in v]
        else:
            out[k] = v
    if over_d:
        for k in over_d:
            v = over_d[k]
            if k in out and isinstance(out[k], dict) and isinstance(v, dict):
                out[k] = deep_merge_dict(out[k], v)
            elif isinstance(v, type([])):
                out[k] = [x for x in v]
            else:
                out[k] = v
    return out


def scale_is_unit(scale_vec, tol=0.0005):
    dx = scale_vec[0] - 1.0
    dy = scale_vec[1] - 1.0
    dz = scale_vec[2] - 1.0
    if dx < 0.0:
        dx = -dx
    if dy < 0.0:
        dy = -dy
    if dz < 0.0:
        dz = -dz
    return dx < tol and dy < tol and dz < tol


def vec3_round(vec, digits=5):
    factor = 10.0 ** digits
    res = []
    for idx in (0, 1, 2):
        val = float(vec[idx])
        scaled = val * factor
        if scaled >= 0.0:
            rval = float(int(scaled + 0.5)) / factor
        else:
            rval = float(int(scaled - 0.5)) / factor
        res.append(rval)
    return res


def round_num(val, digits=4):
    factor = 10.0 ** digits
    fval = float(val)
    scaled = fval * factor
    if scaled >= 0.0:
        return float(int(scaled + 0.5)) / factor
    return float(int(scaled - 0.5)) / factor


def calc_percentile(sorted_vals, frac):
    cnt = len(sorted_vals)
    if cnt == 0:
        return 0.0
    pos = int((cnt - 1) * frac)
    if pos < 0:
        pos = 0
    if pos >= cnt:
        pos = cnt - 1
    return float(sorted_vals[pos])


def make_finding(
    finding_id,
    severity,
    category,
    certainty,
    origin_hint,
    metric_name,
    actual_val,
    threshold_val,
    message,
    evidence_data=None,
):
    return {
        "id": finding_id,
        "severity": severity,
        "category": category,
        "certainty": certainty,
        "origin_hint": origin_hint,
        "metric": metric_name,
        "actual": actual_val,
        "threshold": threshold_val,
        "message": message,
        "evidence": evidence_data if evidence_data is not None else {},
    }


def compute_overall_status(findings_list, unverified_list):
    has_blocker = False
    has_major = False
    has_minor_or_note = False
    for fnd in findings_list:
        sev = fnd["severity"]
        if sev == "BLOCKER":
            has_blocker = True
        elif sev == "MAJOR":
            has_major = True
        elif sev == "MINOR" or sev == "NOTE":
            has_minor_or_note = True

    if has_blocker:
        return "FAIL"

    has_mandatory_unverified = False
    for uv in unverified_list:
        if uv.get("mandatory", True):
            has_mandatory_unverified = True
            break

    if has_mandatory_unverified:
        return "PARTIAL"
    if has_major or has_minor_or_note or len(unverified_list) > 0:
        return "PASS_WITH_NOTES"
    return "PASS"


def make_report(
    script_id,
    script_ver,
    script_mode,
    params_used,
    metrics_dict,
    findings_list,
    unverified_list,
    limitations_list,
):
    counts = {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0, "NOTE": 0}
    for fnd in findings_list:
        sev = fnd["severity"]
        if sev in counts:
            counts[sev] = counts[sev] + 1
    status = compute_overall_status(findings_list, unverified_list)
    return {
        "schema_version": "1.0.0",
        "script": script_id,
        "script_version": script_ver,
        "mode": script_mode,
        "blender_version": [int(v) for v in bpy.app.version],
        "params_used": params_used,
        "status": status,
        "summary_counts": counts,
        "metrics": metrics_dict,
        "findings": findings_list,
        "unverified": unverified_list,
        "limitations": limitations_list,
    }


def iter_action_fcurves(action_obj):
    out_curves = []
    if action_obj is None:
        return out_curves
    layers_obj = None
    try:
        layers_obj = action_obj.layers
    except AttributeError:
        layers_obj = None

    if layers_obj is not None:
        for lay in layers_obj:
            for st in lay.strips:
                for cb in st.channelbags:
                    for fc in cb.fcurves:
                        out_curves.append(fc)
        return out_curves

    try:
        legacy_fc = action_obj.fcurves
    except AttributeError:
        legacy_fc = None
    if legacy_fc is not None:
        for fc in legacy_fc:
            out_curves.append(fc)
    return out_curves


def build_world_bvh(obj, depsgraph, do_triangulate=True, use_evaluated=True):
    if use_evaluated:
        target_obj = obj.evaluated_get(depsgraph)
        mesh_data = target_obj.to_mesh()
        mtx = target_obj.matrix_world
    else:
        target_obj = obj
        mesh_data = obj.data
        mtx = obj.matrix_world

    bm = bmesh.new()
    bdy_count = 0
    non_man_count = 0
    verts_world = []
    tree = None
    try:
        bm.from_mesh(mesh_data)
        bm.transform(mtx)
        for edge in bm.edges:
            if edge.is_boundary:
                bdy_count += 1
            if not edge.is_manifold:
                non_man_count += 1
        if do_triangulate and len(bm.faces) > 0:
            bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.normal_update()
        tree = mathutils.bvhtree.BVHTree.FromBMesh(bm)
        verts_world = [v.co.copy() for v in bm.verts]
    finally:
        bm.free()
        if use_evaluated:
            target_obj.to_mesh_clear()
    return tree, verts_world, bdy_count, non_man_count


def is_point_inside_bvh_raycast(bvh_tree, pt_vec):
    dirs = (
        mathutils.Vector((1.0, 0.0, 0.0)),
        mathutils.Vector((0.0, 1.0, 0.0)),
        mathutils.Vector((0.0, 0.0, 1.0)),
    )
    inside_votes = 0
    for dvec in dirs:
        hits = 0
        cur_pt = pt_vec.copy()
        step_idx = 0
        while step_idx < 32:
            loc, _norm, _fidx, _dist = bvh_tree.ray_cast(cur_pt, dvec)
            if loc is None:
                break
            hits += 1
            cur_pt = loc + dvec * 0.0001
            step_idx += 1
        if hits % 2 == 1:
            inside_votes += 1
    return inside_votes >= 2


def get_or_create_collection(col_name):
    col = bpy.data.collections.get(col_name)
    if col is None:
        col = bpy.data.collections.new(col_name)
        bpy.context.scene.collection.children.link(col)
    return col


def unlink_from_all_collections(obj):
    for col in [c for c in obj.users_collection]:
        col.objects.unlink(obj)


def backup_object_to_collection(src_obj, col_name="COL_Backup", suffix="_BAK"):
    bak_col = get_or_create_collection(col_name)
    bak_col.hide_viewport = True
    bak_col.hide_render = True
    dup = src_obj.copy()
    if src_obj.data is not None:
        dup.data = src_obj.data.copy()
    dup.name = f"{src_obj.name}{suffix}"
    bak_col.objects.link(dup)
    dup.hide_set(True)
    dup.hide_render = True
    return dup.name


def get_active_vertex_groups_map(obj):
    vg_idx_to_name = {}
    for vg in obj.vertex_groups:
        vg_idx_to_name[vg.index] = vg.name
    return vg_idx_to_name


def is_backup_object(obj):
    for col in obj.users_collection:
        if col.name == "COL_Backup" or col.name.endswith("_Backup"):
            return True
    if obj.name.endswith("_BAK") or obj.name.endswith("_RAW_BAK"):
        return True
    return False
