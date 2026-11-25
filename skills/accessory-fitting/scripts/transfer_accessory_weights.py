# REQUIRES_HELPERS: blender_common_helpers
"""Transfer skinning weights from a rigged body mesh onto a deformable accessory.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: mutate).
Includes reversible COL_Backup copy, rigid-island pinning, 4-influence cap,
normalization, and post-transfer weight continuity verification.
"""

import bpy
import json

PARAMS = {}


def transfer_weights(params):
    arm_name = params.get("armature_name", "")
    body_name = params.get("source_body_name", "")
    acc_name = params.get("accessory_name", "")
    max_inf = int(params.get("max_influences", 4))
    make_bak = bool(params.get("make_backup", True))
    replace_groups = bool(params.get("replace_existing_groups", True))
    rigid_vgroups = params.get("rigid_vgroups", {})
    max_jump = float(params.get("max_edge_weight_jump", 0.45))

    findings = []
    unverified = []
    limitations = []

    arm = bpy.data.objects.get(arm_name)
    body = bpy.data.objects.get(body_name)
    acc = bpy.data.objects.get(acc_name)

    if arm is None or arm.type != "ARMATURE" or body is None or body.type != "MESH" or acc is None or acc.type != "MESH":
        findings.append(
            make_finding(
                "FIT_TRANSFER_MISSING_OBJECTS",
                "BLOCKER",
                "structural",
                "PROVEN",
                "script_params",
                "objects_valid",
                False,
                True,
                f"Invalid armature/body/accessory names: ({arm_name}, {body_name}, {acc_name}).",
            )
        )
        return make_report("transfer_accessory_weights", "2.0.0", "mutate", params, {}, findings, unverified, limitations)

    for check_obj in (arm, body, acc):
        if not scale_is_unit(check_obj.scale):
            findings.append(
                make_finding(
                    f"FIT_TRANSFER_SCALE_{check_obj.name}",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "source_model",
                    "object_scale",
                    vec3_round(check_obj.scale, 4),
                    [1.0, 1.0, 1.0],
                    f"Object '{check_obj.name}' lacks unit scale (1,1,1); aborted without mutating.",
                )
            )
            return make_report("transfer_accessory_weights", "2.0.0", "mutate", params, {}, findings, unverified, limitations)

    # Snapshot any explicit rigid mask vertex indices before clearing groups
    pinned_masks = []
    if rigid_vgroups:
        src_vgs = get_active_vertex_groups_map(acc)
        for mask_vg_name in rigid_vgroups:
            target_bone = rigid_vgroups[mask_vg_name]
            vids = []
            for vert in acc.data.vertices:
                for g in vert.groups:
                    if src_vgs.get(g.group, "") == mask_vg_name and g.weight > 0.5:
                        vids.append(vert.index)
                        break
            if vids:
                pinned_masks.append((mask_vg_name, target_bone, vids))

    backup_name = backup_object_to_collection(acc, "COL_Backup", "_BAK") if make_bak else None

    if replace_groups:
        # Preserve mask groups only if not replacing all, otherwise already snapshotted above
        acc.vertex_groups.clear()

    arm_mod = None
    for mod in acc.modifiers:
        if mod.type == "ARMATURE":
            arm_mod = mod
            break
    if arm_mod is None:
        arm_mod = acc.modifiers.new(name="Armature", type="ARMATURE")
    arm_mod.object = arm
    arm_mod.use_vertex_groups = True

    if acc.parent is None:
        acc.parent = arm
        acc.parent_type = "OBJECT"

    dt_mod = acc.modifiers.new(name="_TMP_WeightTransfer", type="DATA_TRANSFER")
    dt_mod.object = body
    dt_mod.use_vert_data = True
    dt_mod.data_types_verts = {"VGROUP_WEIGHTS"}
    dt_mod.vert_mapping = "POLYINTERP_NEAREST"

    prev_mode = bpy.context.mode
    if prev_mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    acc.select_set(True)
    bpy.context.view_layer.objects.active = acc

    bpy.ops.object.datalayout_transfer(modifier=dt_mod.name)
    bpy.ops.object.modifier_apply(modifier=dt_mod.name)

    # Pin rigid hardware islands to 100% single bone before normalization
    for _mname, tbone, vids in pinned_masks:
        t_vg = acc.vertex_groups.get(tbone)
        if t_vg is None:
            t_vg = acc.vertex_groups.new(name=tbone)
        for vg in acc.vertex_groups:
            if vg.name != tbone:
                vg.remove(vids)
        t_vg.add(vids, 1.0, "REPLACE")

    try:
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        if len(acc.vertex_groups) > 0:
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)
            bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=max_inf)
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)
            bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.001, keep_single=True)
    finally:
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

    # Post-transfer audit
    deform_bones = {b.name: True for b in arm.data.bones if b.use_deform}
    vgroups = get_active_vertex_groups_map(acc)
    unweighted = 0
    over_limit = 0
    vert_weights = []
    for vert in acc.data.vertices:
        wdict = {}
        active_cnt = 0
        for g in vert.groups:
            if g.weight > 0.0001:
                gn = vgroups.get(g.group, "")
                wdict[gn] = float(g.weight)
                active_cnt += 1
        if active_cnt == 0:
            unweighted += 1
        elif active_cnt > max_inf:
            over_limit += 1
        vert_weights.append(wdict)

    group_names = [vg.name for vg in acc.vertex_groups]
    missing_bones = [gn for gn in group_names if gn not in deform_bones]

    # Continuity cliff check
    cliff_cnt = 0
    max_jump_seen = 0.0
    for edge in acc.data.edges:
        w0 = vert_weights[edge.vertices[0]]
        w1 = vert_weights[edge.vertices[1]]
        emax = 0.0
        for gn in w0:
            d = w0[gn] - w1.get(gn, 0.0)
            if d < 0.0:
                d = -d
            if d > emax:
                emax = d
        for gn in w1:
            if gn not in w0:
                if w1[gn] > emax:
                    emax = w1[gn]
        if emax > max_jump_seen:
            max_jump_seen = emax
        if emax > max_jump:
            cliff_cnt += 1

    if unweighted > 0:
        findings.append(
            make_finding(
                "FIT_TRANSFER_UNWEIGHTED",
                "BLOCKER",
                "structural",
                "PROVEN",
                "skinning",
                "unweighted_vertices",
                unweighted,
                0,
                f"Transferred accessory '{acc.name}' has {unweighted} unweighted vertices.",
            )
        )
    if over_limit > 0:
        findings.append(
            make_finding(
                "FIT_TRANSFER_OVER_LIMIT",
                "BLOCKER",
                "structural",
                "PROVEN",
                "skinning",
                "vertices_exceeding_max_influences",
                over_limit,
                0,
                f"Transferred accessory '{acc.name}' has {over_limit} vertices exceeding {max_inf} influences.",
            )
        )
    if cliff_cnt > 10 and max_jump_seen >= 0.70:
        findings.append(
            make_finding(
                "FIT_TRANSFER_WEIGHT_CLIFFS",
                "MAJOR",
                "anatomical",
                "PROVEN",
                "skinning",
                "edge_weight_cliffs",
                {"cliffs": cliff_cnt, "max_jump": round_num(max_jump_seen, 3)},
                f"max_jump <= {max_jump}",
                f"Weight transfer left {cliff_cnt} sharp edge weight cliffs (max {max_jump_seen:.2f}).",
            )
        )

    unverified.append(
        {
            "id": "FIT_POST_TRANSFER_DEFORMATION_NOT_RUN",
            "mandatory": False,
            "reason": "Weight transfer finished; run audit_deformation and check_mesh_clearance across poses before approving.",
        }
    )

    metrics = {
        "backup_created": backup_name,
        "accessory": acc.name,
        "vertex_count": len(acc.data.vertices),
        "vertex_groups_count": len(group_names),
        "unweighted_vertices": unweighted,
        "vertices_exceeding_max_influences": over_limit,
        "non_deform_group_names": missing_bones,
        "edge_weight_cliffs": cliff_cnt,
        "max_edge_weight_jump": round_num(max_jump_seen, 3),
        "pinned_islands": [{"mask": m, "bone": b, "verts": len(vs)} for m, b, vs in pinned_masks],
    }
    return make_report("transfer_accessory_weights", "2.0.0", "mutate", params, metrics, findings, unverified, limitations)


print(json.dumps(transfer_weights(PARAMS), indent=2))
