# REQUIRES_HELPERS: blender_common_helpers
"""Audit polycount budgets, material/VRAM usage, LODs, colliders, naming, and weights.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
Enforces configurable profile thresholds rather than arbitrary universal limits.
"""

import bpy
import bmesh
import mathutils
import json

PARAMS = {}


def _default_thresholds():
    return {
        "polycount": {"ideal_min": 500, "ideal_max": 100000, "warn_max": 130000, "blocker_max": 220000},
        "materials": {"max_slots": 6, "max_tex_res": 4096, "max_vram_mb": 256.0},
        "rigging": {"max_influences": 4},
        "optimization": {"require_lods": False, "require_collision": False},
    }


def _bbox_size(obj):
    corners = [obj.matrix_world @ mathutils.Vector(pt) for pt in obj.bound_box]
    bmin = [corners[0][0], corners[0][1], corners[0][2]]
    bmax = [corners[0][0], corners[0][1], corners[0][2]]
    for c in corners[1:]:
        for i in (0, 1, 2):
            if c[i] < bmin[i]:
                bmin[i] = c[i]
            if c[i] > bmax[i]:
                bmax[i] = c[i]
    return [bmax[i] - bmin[i] for i in (0, 1, 2)]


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


def run_audit(params):
    defaults = _default_thresholds()
    thresholds = deep_merge_dict(defaults, params.get("thresholds", {}))
    poly_cfg = thresholds["polycount"]
    mat_cfg = thresholds["materials"]
    rig_cfg = thresholds["rigging"]
    opt_cfg = thresholds["optimization"]
    plat_cfg = thresholds.get("platform_hard_limits", {})
    is_roblox = plat_cfg.get("engine") == "roblox"
    stud_m = float(plat_cfg.get("stud_to_meter", 0.28))

    target_names = params.get("target_meshes", [])
    check_lods = bool(params.get("check_lods", opt_cfg.get("require_lods", False)))
    check_collision = bool(params.get("check_collision", opt_cfg.get("require_collision", False)))
    check_naming = bool(params.get("check_naming", True))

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

    findings = []
    unverified = []
    limitations = []

    total_verts = 0
    total_tris = 0
    used_mats = {}
    used_imgs = {}
    max_inf = int(rig_cfg.get("max_influences", 4))
    lod0_objs = []
    lod_objs = []
    col_objs = []
    per_obj = []
    bad_names = []
    cages_seen = {}
    r15_bucket_tris = {}

    for obj in mesh_objs:
        nm = obj.name
        is_cage = nm.endswith("_InnerCage") or nm.endswith("_OuterCage")
        if nm.endswith("_InnerCage"):
            bn = nm[:-len("_InnerCage")]
            if bn not in cages_seen:
                cages_seen[bn] = {"inner": None, "outer": None}
            cages_seen[bn]["inner"] = nm
        elif nm.endswith("_OuterCage"):
            bn = nm[:-len("_OuterCage")]
            if bn not in cages_seen:
                cages_seen[bn] = {"inner": None, "outer": None}
            cages_seen[bn]["outer"] = nm

        if "_LOD" in nm:
            lod_objs.append(obj)
            if nm.endswith("_LOD0"):
                lod0_objs.append(obj)
        is_col = nm.startswith("UCX_") or nm.startswith("UBX_") or nm.endswith("_COL")
        for col in obj.users_collection:
            if col.name == "COL_Collision":
                is_col = True
        if is_col:
            col_objs.append(obj)

        if check_naming:
            valid_pref = nm.startswith("SM_") or nm.startswith("UCX_") or nm.startswith("UBX_") or nm.endswith("_COL")
            if is_roblox and not valid_pref:
                if is_cage or _classify_r15_part(nm) != "Other" or nm == "HumanoidRootPart":
                    valid_pref = True
            if not valid_pref:
                bad_names.append(nm)

        me = obj.data
        bm = bmesh.new()
        bm.from_mesh(me)
        tris_obj = 0
        used_slot_idxs = {}
        for f in bm.faces:
            nv = len(f.verts)
            tris_obj += 1 if nv == 3 else (2 if nv == 4 else nv - 2)
            used_slot_idxs[f.material_index] = True
        v_obj = len(bm.verts)
        uv_out_cnt = 0
        if is_roblox and not is_col and not is_cage and len(me.uv_layers) > 0:
            uv_lay = bm.loops.layers.uv.active
            if uv_lay is not None:
                for f in bm.faces:
                    for lp in f.loops:
                        uv_xy = lp[uv_lay].uv
                        if uv_xy.x < -0.001 or uv_xy.x > 1.001 or uv_xy.y < -0.001 or uv_xy.y > 1.001:
                            uv_out_cnt += 1
        bm.free()

        if not is_col and not is_cage and ("_LOD" not in nm or nm.endswith("_LOD0")):
            total_verts += v_obj
            total_tris += tris_obj
            if is_roblox and plat_cfg.get("require_r15_marketplace_parts", False):
                rcat = _classify_r15_part(nm)
                if rcat != "Other":
                    r15_bucket_tris[rcat] = r15_bucket_tris.get(rcat, 0) + tris_obj

        if is_roblox and not is_col and not is_cage:
            has_tex_img = False
            for slot in obj.material_slots:
                smat = slot.material
                if smat is not None and smat.node_tree is not None:
                    for nd in smat.node_tree.nodes:
                        if nd.type == "TEX_IMAGE" and nd.image is not None:
                            for osock in nd.outputs:
                                if osock.is_linked:
                                    has_tex_img = True
                                    break
                            if has_tex_img:
                                break
            max_mp_tris = int(plat_cfg.get("max_tris_per_meshpart", 20000))
            if max_mp_tris > 0 and tris_obj > max_mp_tris:
                findings.append(
                    make_finding(
                        f"OPT_RBX_MESHPART_TRIS_OVER_LIMIT_{nm}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "asset_optimization",
                        "meshpart_triangles",
                        tris_obj,
                        f"<= {max_mp_tris}",
                        f"Roblox MeshPart '{nm}' ({tris_obj} tris) exceeds per-MeshPart limit ({max_mp_tris}).",
                    )
                )
            max_mp_verts = int(plat_cfg.get("max_verts_per_meshpart", 65535))
            if max_mp_verts > 0 and v_obj > max_mp_verts:
                findings.append(
                    make_finding(
                        f"OPT_RBX_MESHPART_VERTS_OVER_LIMIT_{nm}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "asset_optimization",
                        "meshpart_vertices",
                        v_obj,
                        f"<= {max_mp_verts}",
                        f"Roblox MeshPart '{nm}' ({v_obj} verts) exceeds per-MeshPart vertex cap ({max_mp_verts}).",
                    )
                )
            max_mats_mp = int(plat_cfg.get("max_materials_per_meshpart", 1))
            active_mats_cnt = len([s for s in obj.material_slots if s.material is not None])
            slot_max = active_mats_cnt if active_mats_cnt > len(used_slot_idxs) else len(used_slot_idxs)
            if max_mats_mp > 0 and slot_max > max_mats_mp:
                findings.append(
                    make_finding(
                        f"OPT_RBX_MULTI_MATERIAL_MESHPART_{nm}",
                        "BLOCKER",
                        "structural",
                        "PROVEN",
                        "asset_optimization",
                        "materials_per_meshpart",
                        slot_max,
                        max_mats_mp,
                        f"Roblox MeshPart '{nm}' has {slot_max} materials (strictly 1 material / SurfaceAppearance allowed).",
                    )
                )
            if plat_cfg.get("require_uv_in_0_1", False) and uv_out_cnt > 0:
                if plat_cfg.get("marketplace_mode", False) or has_tex_img:
                    findings.append(
                        make_finding(
                            f"OPT_RBX_UV_OUT_OF_0_1_{nm}",
                            "BLOCKER",
                            "geometric",
                            "PROVEN",
                            "asset_optimization",
                            "uv_out_of_0_1_loops",
                            uv_out_cnt,
                            0,
                            f"Roblox MeshPart '{nm}' has {uv_out_cnt} UV loop(s) outside [0,1] for SurfaceAppearance.",
                        )
                    )
                else:
                    findings.append(
                        make_finding(
                            f"OPT_RBX_UV_OUT_OF_0_1_MATERIALVARIANT_NOTE_{nm}",
                            "NOTE",
                            "geometric",
                            "PROVEN",
                            "asset_optimization",
                            "uv_out_of_0_1_loops",
                            uv_out_cnt,
                            0,
                            f"Mesh '{nm}' has {uv_out_cnt} UV loop(s) outside [0,1]; acceptable only for Studio MaterialVariant (StudsPerTile) workflows — SurfaceAppearance requires [0,1] UVs.",
                        )
                    )
            bdims = _bbox_size(obj)
            dims_studs = [round_num(bdims[ax] / stud_m, 4) for ax in (0, 1, 2)]
            min_vis_s = float(plat_cfg.get("min_meshpart_visual_size_studs", 0.001))
            min_phys_s = float(plat_cfg.get("min_meshpart_physics_size_studs", 0.05))
            max_s = float(plat_cfg.get("max_meshpart_size_studs", 2048.0))
            oob_vis = False
            sub_phys = False
            for sd in dims_studs:
                if sd < min_vis_s or sd > max_s:
                    oob_vis = True
                elif sd < min_phys_s:
                    sub_phys = True
            if oob_vis:
                findings.append(
                    make_finding(
                        f"OPT_RBX_MESHPART_SIZE_OUT_OF_BOUNDS_{nm}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "asset_optimization",
                        "meshpart_size_studs",
                        dims_studs,
                        [min_vis_s, max_s],
                        f"Roblox MeshPart '{nm}' dimensions ({dims_studs} studs) violate visual limits [{min_vis_s}, {max_s}].",
                    )
                )
            elif sub_phys:
                findings.append(
                    make_finding(
                        f"OPT_RBX_PHYSICS_MIN_SIZE_NOTE_{nm}",
                        "NOTE",
                        "functional",
                        "PROVEN",
                        "asset_optimization",
                        "meshpart_size_studs",
                        dims_studs,
                        [min_phys_s, max_s],
                        f"Roblox MeshPart '{nm}' has axis < {min_phys_s} studs ({dims_studs}); renders visually down to {min_vis_s} studs, but physics simulates collision as {min_phys_s} studs.",
                    )
                )

        # Material slots & linked images
        for slot in obj.material_slots:
            if slot.material is not None:
                mat = slot.material
                used_mats[mat.name] = mat
                if mat.node_tree is not None:
                    for nd in mat.node_tree.nodes:
                        if nd.type == "TEX_IMAGE" and nd.image is not None:
                            used_imgs[nd.image.name] = nd.image

        # Bone influence check on skinned objects
        over_inf = 0
        has_arm = False
        for mod in obj.modifiers:
            if mod.type == "ARMATURE":
                has_arm = True
        if has_arm or len(obj.vertex_groups) > 0:
            for v in me.vertices:
                cnt = 0
                for g in v.groups:
                    if g.weight > 0.0001:
                        cnt += 1
                if cnt > max_inf:
                    over_inf += 1
        if over_inf > 0:
            findings.append(
                make_finding(
                    f"OPT_OVER_INFLUENCES_{nm}",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "skinning",
                    "verts_over_max_influences",
                    over_inf,
                    0,
                    f"Mesh '{nm}' has {over_inf} vertices exceeding max {max_inf} influences.",
                )
            )

        if not scale_is_unit(obj.scale):
            findings.append(
                make_finding(
                    f"OPT_UNAPPLIED_SCALE_{nm}",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "asset_optimization",
                    "object_scale",
                    vec3_round(obj.scale, 4),
                    [1.0, 1.0, 1.0],
                    f"Mesh '{nm}' has unapplied non-unit scale.",
                )
            )

        per_obj.append({"name": nm, "verts": v_obj, "tris": tris_obj, "materials": len(obj.material_slots), "over_inf_verts": over_inf})

    # Polycount budget evaluation
    if total_tris > poly_cfg["blocker_max"]:
        findings.append(
            make_finding(
                "OPT_POLYCOUNT_BLOCKER",
                "BLOCKER",
                "geometric",
                "PROVEN",
                "asset_optimization",
                "total_triangles",
                total_tris,
                f"<= {poly_cfg['blocker_max']}",
                f"Total LOD0 triangles ({total_tris}) exceed profile blocker limit ({poly_cfg['blocker_max']}).",
            )
        )
    elif total_tris > poly_cfg["warn_max"]:
        findings.append(
            make_finding(
                "OPT_POLYCOUNT_OVER_WARN",
                "MAJOR",
                "geometric",
                "PROVEN",
                "asset_optimization",
                "total_triangles",
                total_tris,
                f"<= {poly_cfg['warn_max']} (ideal <= {poly_cfg['ideal_max']})",
                f"Total LOD0 triangles ({total_tris}) exceed profile target ({poly_cfg['ideal_max']}) and warning cap ({poly_cfg['warn_max']}).",
            )
        )

    # Material & texture VRAM audit
    if not is_roblox and len(used_mats) > mat_cfg["max_slots"]:
        findings.append(
            make_finding(
                "OPT_MATERIAL_SLOTS_HIGH",
                "MAJOR",
                "structural",
                "PROVEN",
                "asset_optimization",
                "material_count",
                len(used_mats),
                f"<= {mat_cfg['max_slots']}",
                f"Unique materials ({len(used_mats)}) exceed profile budget ({mat_cfg['max_slots']}).",
            )
        )

    est_vram_mb = 0.0
    max_res_seen = 0
    hard_oversize_imgs = []
    oversize_imgs = []
    unpacked_imgs = []
    orphaned_imgs = []
    max_tex_hard = int(plat_cfg.get("max_tex_res_hard", 0))
    for img in bpy.data.images:
        if img.name in ("Render Result", "Viewer Node"):
            continue
        w = int(img.size[0])
        h = int(img.size[1])
        if w > max_res_seen:
            max_res_seen = w
        if h > max_res_seen:
            max_res_seen = h
        # Estimate RGBA8 uncompressed + mipmaps (~1.33x)
        est_vram_mb += (float(w) * float(h) * 4.0 * 1.33) / (1024.0 * 1024.0)
        if max_tex_hard > 0 and (w > max_tex_hard or h > max_tex_hard):
            hard_oversize_imgs.append({"name": img.name, "size": [w, h]})
        elif w > mat_cfg["max_tex_res"] or h > mat_cfg["max_tex_res"]:
            oversize_imgs.append({"name": img.name, "size": [w, h]})
        if img.packed_file is None:
            unpacked_imgs.append(img.name)
        if img.name not in used_imgs:
            orphaned_imgs.append(img.name)

    if est_vram_mb > float(mat_cfg["max_vram_mb"]):
        findings.append(
            make_finding(
                "OPT_TEXTURE_VRAM_HIGH",
                "MAJOR",
                "structural",
                "PROVEN",
                "asset_optimization",
                "estimated_vram_mb",
                round_num(est_vram_mb, 1),
                f"<= {mat_cfg['max_vram_mb']} MB",
                f"Estimated uncompressed texture footprint ({est_vram_mb:.1f} MB) exceeds profile VRAM budget ({mat_cfg['max_vram_mb']} MB).",
            )
        )
    if hard_oversize_imgs:
        findings.append(
            make_finding(
                "OPT_RBX_TEXTURE_HARD_CAP_EXCEEDED",
                "BLOCKER",
                "structural",
                "PROVEN",
                "asset_optimization",
                "hard_oversize_textures",
                hard_oversize_imgs,
                f"<= {max_tex_hard}px",
                f"Textures exceed Roblox hard resolution ceiling ({max_tex_hard}px): {hard_oversize_imgs}.",
            )
        )
    if oversize_imgs:
        findings.append(
            make_finding(
                "OPT_TEXTURE_RES_EXCEEDED",
                "MAJOR",
                "structural",
                "PROVEN",
                "asset_optimization",
                "oversize_textures",
                oversize_imgs,
                f"<= {mat_cfg['max_tex_res']}px",
                f"Textures exceed max resolution ({mat_cfg['max_tex_res']}px): {oversize_imgs}.",
            )
        )
    if orphaned_imgs:
        findings.append(
            make_finding(
                "OPT_ORPHANED_IMAGES",
                "MINOR",
                "structural",
                "PROVEN",
                "asset_optimization",
                "orphaned_images",
                orphaned_imgs,
                [],
                f"Scene contains unused image datablocks: {orphaned_imgs}.",
            )
        )

    # LOD & collision checks
    if check_lods and len(lod_objs) == 0:
        findings.append(
            make_finding(
                "OPT_MISSING_LODS",
                "MAJOR",
                "structural",
                "PROVEN",
                "asset_optimization",
                "lod_mesh_count",
                0,
                ">= 2 (_LOD0.._LODN)",
                "Profile requires LOD chain (_LOD0, _LOD1, ...), but zero LOD meshes were found.",
            )
        )
    elif len(lod0_objs) > 0:
        ref_dims = _bbox_size(lod0_objs[0])
        for lo in lod_objs:
            if not lo.name.endswith("_LOD0"):
                ldims = _bbox_size(lo)
                for ax in (0, 1, 2):
                    if ref_dims[ax] > 0.01:
                        diff_pct = abs(ldims[ax] - ref_dims[ax]) / ref_dims[ax] * 100.0
                        if diff_pct > 15.0:
                            findings.append(
                                make_finding(
                                    f"OPT_LOD_SILHOUETTE_DRIFT_{lo.name}",
                                    "MAJOR",
                                    "visual",
                                    "PROVEN",
                                    "asset_optimization",
                                    "lod_bbox_drift_pct",
                                    round_num(diff_pct, 1),
                                    "<= 15%",
                                    f"LOD mesh '{lo.name}' bounding box drifted {diff_pct:.1f}% from LOD0 (silhouette preservation failed).",
                                )
                            )
                            break

    if check_collision and len(col_objs) == 0:
        findings.append(
            make_finding(
                "OPT_MISSING_COLLIDERS",
                "MAJOR",
                "functional",
                "PROVEN",
                "asset_optimization",
                "collider_count",
                0,
                ">= 1",
                "Profile requires simplified collision proxy meshes (COL_Collision / UCX_ / _COL), but none exist.",
            )
        )

    if bad_names:
        findings.append(
            make_finding(
                "OPT_NAMING_VIOLATIONS",
                "MINOR",
                "structural",
                "PROVEN",
                "asset_optimization",
                "non_conforming_names",
                bad_names,
                [],
                f"Meshes not matching SM_/UCX_/UBX_/_COL naming convention: {bad_names}.",
            )
        )

    rbx_opt_metrics = {}
    if is_roblox:
        complete_cages = 0
        for bn in sorted(cages_seen):
            pd = cages_seen[bn]
            if pd["inner"] and pd["outer"]:
                complete_cages += 1
            else:
                findings.append(
                    make_finding(
                        f"OPT_RBX_INCOMPLETE_CAGE_PAIR_{bn}",
                        "BLOCKER",
                        "structural",
                        "PROVEN",
                        "asset_optimization",
                        "cage_pair_complete",
                        pd,
                        "both _InnerCage and _OuterCage",
                        f"Roblox Layered Clothing '{bn}' is missing matching _InnerCage/_OuterCage pair.",
                    )
                )
        if plat_cfg.get("require_cage_pair", False) and complete_cages == 0:
            findings.append(
                make_finding(
                    "OPT_RBX_MISSING_CAGE_PAIR",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "asset_optimization",
                    "complete_cage_pairs",
                    0,
                    ">= 1",
                    "Roblox Layered Clothing profile requires complete _InnerCage + _OuterCage pair.",
                )
            )
        mkt_tot_cap = int(plat_cfg.get("marketplace_total_max_tris", 0))
        if plat_cfg.get("marketplace_mode", False) and mkt_tot_cap > 0 and total_tris > mkt_tot_cap:
            findings.append(
                make_finding(
                    "OPT_RBX_MARKETPLACE_TOTAL_OVER_LIMIT",
                    "BLOCKER",
                    "geometric",
                    "PROVEN",
                    "asset_optimization",
                    "marketplace_total_triangles",
                    total_tris,
                    f"<= {mkt_tot_cap}",
                    f"Roblox Marketplace total triangles ({total_tris}) exceed hard cap ({mkt_tot_cap}).",
                )
            )
        if plat_cfg.get("require_r15_marketplace_parts", False):
            r15_caps = plat_cfg.get("r15_part_max_tris", {})
            for rcat, rcap in r15_caps.items():
                act_t = r15_bucket_tris.get(rcat, 0)
                if act_t > int(rcap):
                    findings.append(
                        make_finding(
                            f"OPT_RBX_R15_PART_OVER_LIMIT_{rcat}",
                            "BLOCKER",
                            "geometric",
                            "PROVEN",
                            "asset_optimization",
                            f"r15_{rcat}_triangles",
                            act_t,
                            f"<= {rcap}",
                            f"Roblox Marketplace R15 '{rcat}' triangles ({act_t}) exceed cap ({rcap}).",
                        )
                    )
        rbx_opt_metrics = {
            "marketplace_mode": bool(plat_cfg.get("marketplace_mode", False)),
            "studio_lod_mode": opt_cfg.get("studio_lod_mode", "RenderFidelity_Automatic"),
            "complete_cage_pairs": complete_cages,
            "r15_bucket_tris": r15_bucket_tris,
        }

    metrics = {
        "profile_name": params.get("profile_name", "default"),
        "total_vertices": total_verts,
        "total_triangles": total_tris,
        "material_count": len(used_mats),
        "max_texture_res": max_res_seen,
        "estimated_vram_mb": round_num(est_vram_mb, 1),
        "unpacked_images": unpacked_imgs,
        "orphaned_images": orphaned_imgs,
        "lod_count": len(lod_objs),
        "collider_count": len(col_objs),
        "objects": per_obj,
        "roblox": rbx_opt_metrics,
    }
    return make_report("audit_asset_optimization", "1.2.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(run_audit(PARAMS), indent=2))
