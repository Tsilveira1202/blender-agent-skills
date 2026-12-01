# REQUIRES_HELPERS: blender_common_helpers
"""Audit source meshes prior to rigging or optimization.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
Inspects topology, n-gons on deforming meshes, non-manifold/open edges, duplicate
vertices, zero-area faces, fused appendage bridges, monolithic islands, scale/orientation,
polycount vs configurable profile, dimensional clearances, and PBR material/texture wiring.
"""

import bpy
import bmesh
import mathutils
import json

PARAMS = {}

_RBX_PROC_NODES = {
    "TEX_NOISE": True,
    "TEX_VORONOI": True,
    "TEX_MUSGRAVE": True,
    "TEX_WAVE": True,
    "TEX_CHECKER": True,
    "TEX_BRICK": True,
    "TEX_MAGIC": True,
    "TEX_GRADIENT": True,
    "TEX_WHITE_NOISE": True,
    "VALTORGB": True,
    "BEVEL": True,
    "AMBIENT_OCCLUSION": True,
    "MIX_SHADER": True,
    "ADD_SHADER": True,
}


def _default_thresholds():
    return {
        "category": "character",
        "polycount": {"ideal_min": 5000, "ideal_max": 100000, "warn_max": 130000, "blocker_max": 220000},
        "materials": {"max_slots": 6, "max_tex_res": 4096, "max_vram_mb": 256.0},
        "topology": {
            "allow_ngons_on_deforming": False,
            "max_ngons_deforming": 0,
            "max_non_manifold_edges": 0,
            "max_open_boundary_edges": 32,
            "duplicate_merge_mm": 0.1,
        },
    }


def _check_fused_region(bm, reg_spec):
    bmin = reg_spec.get("bbox_min", [-10.0, -10.0, -10.0])
    bmax = reg_spec.get("bbox_max", [10.0, 10.0, 10.0])
    axis_name = reg_spec.get("split_axis", "Y")
    axis_idx = 1
    if axis_name == "X":
        axis_idx = 0
    elif axis_name == "Z":
        axis_idx = 2
    expected_segs = reg_spec.get("expected_segments", 4)
    min_gap_m = reg_spec.get("min_gap_mm", 2.0) / 1000.0

    region_vids = {}
    axis_vals = []
    for v in bm.verts:
        co = v.co
        if (
            bmin[0] <= co[0] <= bmax[0]
            and bmin[1] <= co[1] <= bmax[1]
            and bmin[2] <= co[2] <= bmax[2]
        ):
            region_vids[v.index] = co
            axis_vals.append((co[axis_idx], v.index))

    if len(axis_vals) < 6:
        return {
            "name": reg_spec.get("name", "region"),
            "verts_in_box": len(axis_vals),
            "clusters_found": 0,
            "bridge_edges": 0,
            "status": "NO_VERTS",
        }

    axis_vals.sort()
    clusters = []
    cur_cluster = {axis_vals[0][1]}
    prev_a = axis_vals[0][0]
    cluster_bounds = [[prev_a, prev_a]]
    for val, vid in axis_vals[1:]:
        if val - prev_a > min_gap_m:
            clusters.append(cur_cluster)
            cur_cluster = {vid}
            cluster_bounds.append([val, val])
        else:
            cur_cluster.add(vid)
            cluster_bounds[-1][1] = val
        prev_a = val
    clusters.append(cur_cluster)

    vert_to_cluster = {}
    for cidx in range(len(clusters)):
        for vid in clusters[cidx]:
            vert_to_cluster[vid] = cidx

    bridge_count = 0
    for edge in bm.edges:
        v0 = edge.verts[0].index
        v1 = edge.verts[1].index
        if v0 in vert_to_cluster and v1 in vert_to_cluster:
            if vert_to_cluster[v0] != vert_to_cluster[v1]:
                bridge_count += 1

    # Also test topological connected components inside the bounding box
    visited = {}
    sub_islands = 0
    for vid in region_vids:
        if vid in visited:
            continue
        sub_islands += 1
        stack = [bm.verts[vid]]
        visited[vid] = True
        while stack:
            cur_v = stack.pop()
            for edge in cur_v.link_edges:
                ov = edge.other_vert(cur_v)
                if ov.index in region_vids and ov.index not in visited:
                    visited[ov.index] = True
                    stack.append(ov)

    return {
        "name": reg_spec.get("name", "region"),
        "verts_in_box": len(axis_vals),
        "geometric_clusters_found": len(clusters),
        "expected_segments": expected_segs,
        "topological_islands_in_box": sub_islands,
        "bridge_edges_across_gaps": bridge_count,
    }


def _collect_bbox_points(obj, region_bbox):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.normal_update()
    if region_bbox is None:
        return bm, [v.co.copy() for v in bm.verts]
    bmin = region_bbox[0]
    bmax = region_bbox[1]
    bm_sub = bmesh.new()
    vmap = {}
    for f in bm.faces:
        c = f.calc_center_median()
        if (
            bmin[0] <= c[0] <= bmax[0]
            and bmin[1] <= c[1] <= bmax[1]
            and bmin[2] <= c[2] <= bmax[2]
        ):
            fverts = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = bm_sub.verts.new(v.co)
                fverts.append(vmap[v.index])
            bm_sub.faces.new(fverts)
    bm.free()
    bm_sub.normal_update()
    pts = [v.co.copy() for v in bm_sub.verts]
    return bm_sub, pts


def run_audit(params):
    defaults = _default_thresholds()
    thresholds = deep_merge_dict(defaults, params.get("thresholds", {}))
    category = thresholds.get("category", "character")
    poly_cfg = thresholds["polycount"]
    mat_cfg = thresholds["materials"]
    topo_cfg = thresholds["topology"]
    plat_cfg = thresholds.get("platform_hard_limits", {})
    is_roblox = plat_cfg.get("engine") == "roblox"
    stud_m = float(plat_cfg.get("stud_to_meter", 0.28))

    target_names = params.get("target_meshes", [])
    deforming_list = params.get("deforming_meshes", [])
    assume_deforming = params.get("assume_deforming", category == "character")
    expected_height = params.get("expected_height_range_m", None)
    if expected_height is None and category == "character" and "custom" not in params.get("profile_name", "").lower():
        expected_height = [1.2, 2.3]
    fused_specs = params.get("check_fused_regions", [])
    clearance_specs = params.get("clearance_checks", [])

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
    mesh_reports = []
    total_tris = 0
    seen_mats = {}
    retopo_needed = False

    if len(mesh_objs) == 0:
        findings.append(
            make_finding(
                "SRC_NO_TARGET_MESHES",
                "BLOCKER",
                "structural",
                "PROVEN",
                "scene",
                "target_mesh_count",
                0,
                ">= 1",
                "No target mesh objects found to audit.",
            )
        )

    dup_dist_m = float(topo_cfg.get("duplicate_merge_mm", 0.1)) / 1000.0
    max_non_man = int(topo_cfg.get("max_non_manifold_edges", 0))
    max_open_bdy = int(topo_cfg.get("max_open_boundary_edges", 32))
    allow_ngons_def = bool(topo_cfg.get("allow_ngons_on_deforming", False))
    max_ngons_def = int(topo_cfg.get("max_ngons_deforming", 0))

    for obj in mesh_objs:
        me = obj.data
        has_arm_mod = False
        for m in obj.modifiers:
            if m.type == "ARMATURE":
                has_arm_mod = True
                break
        is_deforming = (obj.name in deforming_list) or has_arm_mod or assume_deforming

        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        vert_cnt = len(bm.verts)
        tri_polys = 0
        quad_polys = 0
        ngon_polys = 0
        tri_equiv = 0
        zero_area_faces = 0
        for f in bm.faces:
            nv = len(f.verts)
            if nv == 3:
                tri_polys += 1
                tri_equiv += 1
            elif nv == 4:
                quad_polys += 1
                tri_equiv += 2
            else:
                ngon_polys += 1
                tri_equiv += nv - 2
            if f.calc_area() < 1e-10:
                zero_area_faces += 1
        total_tris += tri_equiv

        non_man_edges = 0
        boundary_edges = 0
        wire_edges = 0
        for edge in bm.edges:
            if not edge.is_manifold:
                non_man_edges += 1
            if edge.is_boundary:
                boundary_edges += 1
            if edge.is_wire:
                wire_edges += 1

        loose_verts = 0
        for v in bm.verts:
            if len(v.link_edges) == 0:
                loose_verts += 1

        # Duplicate vertices check via KDTree
        dup_verts = 0
        if vert_cnt > 1:
            kd = mathutils.kdtree.KDTree(vert_cnt)
            for idx in range(vert_cnt):
                kd.insert(bm.verts[idx].co, idx)
            kd.balance()
            seen_dup = {}
            for idx in range(vert_cnt):
                if idx in seen_dup:
                    continue
                hits = kd.find_range(bm.verts[idx].co, dup_dist_m)
                if len(hits) > 1:
                    for _co, hidx, _dist in hits:
                        if hidx != idx and hidx not in seen_dup:
                            seen_dup[hidx] = True
                            dup_verts += 1

        # Connected islands
        visited = {}
        island_count = 0
        for v in bm.verts:
            if v.index in visited:
                continue
            island_count += 1
            stack = [v]
            visited[v.index] = True
            while stack:
                cur_v = stack.pop()
                for edge in cur_v.link_edges:
                    ov = edge.other_vert(cur_v)
                    if ov.index not in visited:
                        visited[ov.index] = True
                        stack.append(ov)

        # World bounds
        corners = [obj.matrix_world @ mathutils.Vector(pt) for pt in obj.bound_box]
        w_min = [corners[0][0], corners[0][1], corners[0][2]]
        w_max = [corners[0][0], corners[0][1], corners[0][2]]
        for c in corners[1:]:
            for ax in (0, 1, 2):
                if c[ax] < w_min[ax]:
                    w_min[ax] = c[ax]
                if c[ax] > w_max[ax]:
                    w_max[ax] = c[ax]
        dims_m = [w_max[0] - w_min[0], w_max[1] - w_min[1], w_max[2] - w_min[2]]

        unit_ok = scale_is_unit(obj.scale)
        rot_applied = (
            abs(obj.rotation_euler[0]) < 0.001
            and abs(obj.rotation_euler[1]) < 0.001
            and abs(obj.rotation_euler[2]) < 0.001
        )
        uv_count = len(me.uv_layers)

        # Degenerate UV check (triangles with ~0 UV area) & [0,1] bounds
        zero_uv_faces = 0
        uv_out_of_bounds_loops = 0
        if uv_count > 0:
            uv_lay = bm.loops.layers.uv.active
            if uv_lay is not None:
                for f in bm.faces:
                    if len(f.loops) >= 3:
                        u0 = f.loops[0][uv_lay].uv
                        u1 = f.loops[1][uv_lay].uv
                        u2 = f.loops[2][uv_lay].uv
                        area_uv = abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y)) * 0.5
                        if area_uv < 1e-12:
                            zero_uv_faces += 1
                    for lp in f.loops:
                        uv_xy = lp[uv_lay].uv
                        if uv_xy.x < -0.001 or uv_xy.x > 1.001 or uv_xy.y < -0.001 or uv_xy.y > 1.001:
                            uv_out_of_bounds_loops += 1

        # Unused material slots
        used_slot_idxs = {}
        for f in bm.faces:
            used_slot_idxs[f.material_index] = True
        unused_mat_slots = 0
        for sidx in range(len(obj.material_slots)):
            slot = obj.material_slots[sidx]
            if slot.material is not None:
                seen_mats[slot.material.name] = slot.material
            if sidx not in used_slot_idxs:
                unused_mat_slots += 1

        # Check fused regions if requested
        fused_results = []
        for fspec in fused_specs:
            fres = _check_fused_region(bm, fspec)
            fused_results.append(fres)
            topo_isl = fres.get("topological_islands_in_box", 0)
            exp_seg = fres.get("expected_segments", 4)
            bridge_cnt = fres.get("bridge_edges_across_gaps", 0)
            geom_clusters = fres.get("geometric_clusters_found", 0)
            if fres.get("verts_in_box", 0) >= 6:
                if bridge_cnt > 0 or (topo_isl < exp_seg and geom_clusters < exp_seg):
                    findings.append(
                        make_finding(
                            f"SRC_FUSED_APPENDAGE_{fres['name']}",
                            "BLOCKER",
                            "geometric",
                            "PROVEN" if (bridge_cnt > 0 or topo_isl < exp_seg) else "SUSPECTED",
                            "source_model",
                            "fused_region_islands_and_bridges",
                            {"islands": topo_isl, "bridges": bridge_cnt, "clusters": geom_clusters},
                            f"islands >= {exp_seg} and bridges == 0",
                            f"{obj.name} region '{fres['name']}' appears fused (islands={topo_isl}, expected={exp_seg}, bridge_edges={bridge_cnt}). Articulation of individual parts will tear mesh.",
                            fres,
                        )
                    )
                    retopo_needed = True

        bm.free()

        # Findings per mesh
        if not unit_ok:
            findings.append(
                make_finding(
                    f"SRC_UNAPPLIED_SCALE_{obj.name}",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "source_model",
                    "object_scale",
                    vec3_round(obj.scale, 4),
                    [1.0, 1.0, 1.0],
                    f"Object '{obj.name}' does not have unit scale (1,1,1). Apply scale before rigging/fitting.",
                )
            )
        if not rot_applied:
            findings.append(
                make_finding(
                    f"SRC_UNAPPLIED_ROTATION_{obj.name}",
                    "MINOR",
                    "structural",
                    "PROVEN",
                    "source_model",
                    "object_rotation",
                    vec3_round(obj.rotation_euler, 4),
                    [0.0, 0.0, 0.0],
                    f"Object '{obj.name}' has non-zero object rotation; verify intended orientation before rigging.",
                )
            )
        if is_deforming and not allow_ngons_def and ngon_polys > max_ngons_def:
            findings.append(
                make_finding(
                    f"SRC_DEFORMING_NGONS_{obj.name}",
                    "MAJOR",
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "ngon_count",
                    ngon_polys,
                    f"<= {max_ngons_def}",
                    f"Deforming mesh '{obj.name}' contains {ngon_polys} n-gons (>4 verts). Retopology or triangulation cleanup recommended.",
                )
            )
            retopo_needed = True
        if non_man_edges > max_non_man:
            sev = "MAJOR" if category == "character" else "MINOR"
            findings.append(
                make_finding(
                    f"SRC_NON_MANIFOLD_{obj.name}",
                    sev,
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "non_manifold_edges",
                    non_man_edges,
                    f"<= {max_non_man}",
                    f"Mesh '{obj.name}' has {non_man_edges} non-manifold edges (budget <= {max_non_man}).",
                )
            )
        if boundary_edges > max_open_bdy:
            sev = "MAJOR" if category == "character" else "MINOR"
            findings.append(
                make_finding(
                    f"SRC_OPEN_BOUNDARIES_{obj.name}",
                    sev,
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "open_boundary_edges",
                    boundary_edges,
                    f"<= {max_open_bdy}",
                    f"Mesh '{obj.name}' has {boundary_edges} open boundary edges (budget <= {max_open_bdy}); signed inside/outside checks are unreliable across holes.",
                )
            )
        if dup_verts > 0:
            findings.append(
                make_finding(
                    f"SRC_DUPLICATE_VERTS_{obj.name}",
                    "MAJOR" if dup_verts > 50 else "MINOR",
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "duplicate_vertices",
                    dup_verts,
                    0,
                    f"Mesh '{obj.name}' has {dup_verts} duplicate/coincident vertices within {topo_cfg.get('duplicate_merge_mm', 0.1)} mm.",
                )
            )
        if loose_verts > 0 or wire_edges > 0 or zero_area_faces > 0:
            findings.append(
                make_finding(
                    f"SRC_DEGENERATE_GEO_{obj.name}",
                    "MAJOR" if zero_area_faces > 0 else "MINOR",
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "degenerate_elements",
                    {"loose_verts": loose_verts, "wire_edges": wire_edges, "zero_area_faces": zero_area_faces},
                    {"loose_verts": 0, "wire_edges": 0, "zero_area_faces": 0},
                    f"Mesh '{obj.name}' has degenerate geometry (loose_verts={loose_verts}, wire_edges={wire_edges}, zero_area_faces={zero_area_faces}).",
                )
            )
        if uv_count == 0:
            findings.append(
                make_finding(
                    f"SRC_MISSING_UV_{obj.name}",
                    "BLOCKER",
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "uv_layers",
                    0,
                    ">= 1",
                    f"Mesh '{obj.name}' has no UV map.",
                )
            )
        elif zero_uv_faces > 0:
            findings.append(
                make_finding(
                    f"SRC_ZERO_AREA_UV_{obj.name}",
                    "MINOR",
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "zero_area_uv_faces",
                    zero_uv_faces,
                    0,
                    f"Mesh '{obj.name}' has {zero_uv_faces} faces with near-zero UV area.",
                )
            )
        if category == "character" and island_count == 1 and tri_equiv > 30000:
            findings.append(
                make_finding(
                    f"SRC_MONOLITHIC_SHELL_{obj.name}",
                    "MINOR",
                    "anatomical",
                    "SUSPECTED",
                    "source_model",
                    "connected_islands",
                    island_count,
                    "separated rigid accessories or rigid vertex pinning",
                    f"High-poly character mesh '{obj.name}' ({tri_equiv} tris) is a single monolithic island; rigid gear (helmets, armor, pouches, holsters) may be welded onto deforming cloth and require rigid bone pinning or separation.",
                )
            )
            limitations.append(
                f"Single-island mesh '{obj.name}': cannot prove automatic separation of rigid gear without inspecting bone-zone weights after rigging."
            )
        if unused_mat_slots > 0:
            findings.append(
                make_finding(
                    f"SRC_UNUSED_MAT_SLOTS_{obj.name}",
                    "MINOR",
                    "structural",
                    "PROVEN",
                    "source_model",
                    "unused_material_slots",
                    unused_mat_slots,
                    0,
                    f"Mesh '{obj.name}' has {unused_mat_slots} unused material slots.",
                )
            )

        is_cage = obj.name.endswith("_InnerCage") or obj.name.endswith("_OuterCage")
        dims_studs = [round_num(dims_m[ax] / stud_m, 4) for ax in (0, 1, 2)]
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
        if is_roblox and not is_cage:
            max_mp_tris = int(plat_cfg.get("max_tris_per_meshpart", 20000))
            if max_mp_tris > 0 and tri_equiv > max_mp_tris:
                findings.append(
                    make_finding(
                        f"SRC_RBX_MESHPART_TRIS_OVER_LIMIT_{obj.name}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "source_model",
                        "meshpart_triangles",
                        tri_equiv,
                        f"<= {max_mp_tris}",
                        f"Roblox MeshPart '{obj.name}' ({tri_equiv} tris) exceeds per-MeshPart hard cap ({max_mp_tris}).",
                    )
                )
            max_mp_verts = int(plat_cfg.get("max_verts_per_meshpart", 65535))
            if max_mp_verts > 0 and vert_cnt > max_mp_verts:
                findings.append(
                    make_finding(
                        f"SRC_RBX_MESHPART_VERTS_OVER_LIMIT_{obj.name}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "source_model",
                        "meshpart_vertices",
                        vert_cnt,
                        f"<= {max_mp_verts}",
                        f"Roblox MeshPart '{obj.name}' ({vert_cnt} verts) exceeds per-MeshPart vertex cap ({max_mp_verts}).",
                    )
                )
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
                        f"SRC_RBX_MESHPART_SIZE_OUT_OF_BOUNDS_{obj.name}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "source_model",
                        "meshpart_size_studs",
                        dims_studs,
                        [min_vis_s, max_s],
                        f"Roblox MeshPart '{obj.name}' dimensions ({dims_studs} studs) violate visual limits [{min_vis_s}, {max_s}] (1 stud = {stud_m}m; >2048 studs auto-scales down).",
                    )
                )
            elif sub_phys:
                findings.append(
                    make_finding(
                        f"SRC_RBX_PHYSICS_MIN_SIZE_NOTE_{obj.name}",
                        "NOTE",
                        "functional",
                        "PROVEN",
                        "source_model",
                        "meshpart_size_studs",
                        dims_studs,
                        [min_phys_s, max_s],
                        f"Roblox MeshPart '{obj.name}' has axis < {min_phys_s} studs ({dims_studs}); renders visually down to {min_vis_s} studs, but physics collision simulates as {min_phys_s} studs.",
                    )
                )
            max_mats_mp = int(plat_cfg.get("max_materials_per_meshpart", 1))
            active_mats_cnt = len([s for s in obj.material_slots if s.material is not None])
            slot_max = active_mats_cnt if active_mats_cnt > len(used_slot_idxs) else len(used_slot_idxs)
            if max_mats_mp > 0 and slot_max > max_mats_mp:
                findings.append(
                    make_finding(
                        f"SRC_RBX_MULTI_MATERIAL_MESHPART_{obj.name}",
                        "BLOCKER",
                        "structural",
                        "PROVEN",
                        "source_model",
                        "materials_per_meshpart",
                        slot_max,
                        max_mats_mp,
                        f"Roblox MeshPart '{obj.name}' assigns {slot_max} materials; strictly 1 material / SurfaceAppearance is allowed per MeshPart.",
                    )
                )
            if plat_cfg.get("require_uv_in_0_1", False) and uv_out_of_bounds_loops > 0:
                if plat_cfg.get("marketplace_mode", False) or has_tex_img:
                    findings.append(
                        make_finding(
                            f"SRC_RBX_UV_OUT_OF_BOUNDS_{obj.name}",
                            "BLOCKER",
                            "geometric",
                            "PROVEN",
                            "source_model",
                            "uv_out_of_0_1_loops",
                            uv_out_of_bounds_loops,
                            0,
                            f"Roblox MeshPart '{obj.name}' has {uv_out_of_bounds_loops} UV loop(s) outside [0,1] for SurfaceAppearance.",
                        )
                    )
                else:
                    findings.append(
                        make_finding(
                            f"SRC_RBX_UV_OUT_OF_0_1_MATERIALVARIANT_NOTE_{obj.name}",
                            "NOTE",
                            "geometric",
                            "PROVEN",
                            "source_model",
                            "uv_out_of_0_1_loops",
                            uv_out_of_bounds_loops,
                            0,
                            f"Mesh '{obj.name}' has {uv_out_of_bounds_loops} UV loop(s) outside [0,1]; acceptable only for Studio MaterialVariant (StudsPerTile) workflows — SurfaceAppearance requires [0,1] UVs.",
                        )
                    )
            if plat_cfg.get("require_watertight_marketplace", False) and (non_man_edges > 0 or boundary_edges > 0):
                findings.append(
                    make_finding(
                        f"SRC_RBX_MARKETPLACE_NOT_WATERTIGHT_{obj.name}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "source_model",
                        "open_or_non_manifold_edges",
                        {"non_manifold": non_man_edges, "open_boundary": boundary_edges},
                        {"non_manifold": 0, "open_boundary": 0},
                        f"Roblox Marketplace MeshPart '{obj.name}' must be watertight (0 non-manifold, 0 open boundaries).",
                    )
                )

        mesh_reports.append(
            {
                "name": obj.name,
                "is_deforming": is_deforming,
                "vertices": vert_cnt,
                "faces": tri_polys + quad_polys + ngon_polys,
                "tri_equiv": tri_equiv,
                "tris": tri_polys,
                "quads": quad_polys,
                "ngons": ngon_polys,
                "non_manifold_edges": non_man_edges,
                "open_boundary_edges": boundary_edges,
                "wire_edges": wire_edges,
                "loose_verts": loose_verts,
                "zero_area_faces": zero_area_faces,
                "duplicate_verts": dup_verts,
                "connected_islands": island_count,
                "uv_layers": uv_count,
                "zero_area_uv_faces": zero_uv_faces,
                "uv_out_of_0_1_loops": uv_out_of_bounds_loops,
                "unit_scale_ok": unit_ok,
                "world_min": vec3_round(w_min, 4),
                "world_max": vec3_round(w_max, 4),
                "world_dims_m": vec3_round(dims_m, 4),
                "world_dims_studs": dims_studs,
                "fused_region_checks": fused_results,
            }
        )

    # Height check across character meshes
    if expected_height is not None and len(mesh_reports) > 0:
        max_h = 0.0
        for mr in mesh_reports:
            if mr["world_dims_m"][2] > max_h:
                max_h = mr["world_dims_m"][2]
        if max_h < expected_height[0] or max_h > expected_height[1]:
            findings.append(
                make_finding(
                    "SRC_HEIGHT_OUT_OF_RANGE",
                    "MAJOR",
                    "geometric",
                    "PROVEN",
                    "source_model",
                    "height_m",
                    round_num(max_h, 3),
                    expected_height,
                    f"Max mesh height {max_h:.3f} m falls outside expected range {expected_height} m (possible cm/mm unit mismatch).",
                )
            )

    # Total polycount check vs profile
    if total_tris > poly_cfg["blocker_max"]:
        findings.append(
            make_finding(
                "SRC_POLYCOUNT_BLOCKER",
                "BLOCKER",
                "geometric",
                "PROVEN",
                "source_model",
                "total_triangles",
                total_tris,
                f"<= {poly_cfg['blocker_max']}",
                f"Total triangle count ({total_tris}) exceeds profile blocker limit ({poly_cfg['blocker_max']}). Retopology/decimation required.",
            )
        )
        retopo_needed = True
    elif total_tris > poly_cfg["warn_max"]:
        findings.append(
            make_finding(
                "SRC_POLYCOUNT_HIGH",
                "MAJOR",
                "geometric",
                "PROVEN",
                "source_model",
                "total_triangles",
                total_tris,
                f"<= {poly_cfg['warn_max']} (ideal <= {poly_cfg['ideal_max']})",
                f"Total triangle count ({total_tris}) exceeds profile warning threshold ({poly_cfg['warn_max']}); consider LOD/retopology.",
            )
        )
        retopo_needed = True

    # Material & texture audit
    mat_reports = []
    max_slots = int(mat_cfg["max_slots"])
    if not is_roblox and len(seen_mats) > max_slots:
        findings.append(
            make_finding(
                "SRC_TOO_MANY_MATERIALS",
                "MAJOR",
                "structural",
                "PROVEN",
                "source_model",
                "material_count",
                len(seen_mats),
                f"<= {max_slots}",
                f"Scene uses {len(seen_mats)} materials across target meshes (budget <= {max_slots}).",
            )
        )

    for mname in seen_mats:
        mat = seen_mats[mname]
        nt = mat.node_tree
        if nt is None:
            findings.append(
                make_finding(
                    f"SRC_MAT_NO_NODES_{mname}",
                    "MAJOR",
                    "visual",
                    "PROVEN",
                    "source_model",
                    "material_has_nodes",
                    False,
                    True,
                    f"Material '{mname}' has no shader node tree.",
                )
            )
            continue

        bsdf = None
        for node in nt.nodes:
            if node.type == "BSDF_PRINCIPLED":
                bsdf = node
                break

        img_nodes = []
        orphan_tex = []
        missing_imgs = []
        wrong_cs = []
        proc_nodes = []
        spec_metallic = False

        for node in nt.nodes:
            if node.type in _RBX_PROC_NODES:
                out_linked = False
                for osock in node.outputs:
                    if osock.is_linked:
                        out_linked = True
                        break
                if out_linked:
                    proc_nodes.append(node.type)

        if bsdf is not None:
            spec_sock = bsdf.inputs.get("Specular IOR Level")
            if spec_sock is not None and spec_sock.is_linked:
                from_nd = spec_sock.links[0].from_node
                if from_nd.type == "TEX_IMAGE" and from_nd.image is not None:
                    nm_lc = (from_nd.image.name + " " + from_nd.image.filepath).lower()
                    if "metal" in nm_lc:
                        spec_metallic = True

        for node in nt.nodes:
            if node.type == "TEX_IMAGE":
                has_out = False
                for out_sock in node.outputs:
                    if out_sock.is_linked:
                        has_out = True
                        break
                img = node.image
                img_name = img.name if img is not None else None
                cs_name = img.colorspace_settings.name if img is not None else None
                packed = bool(img is not None and img.packed_file is not None)
                sz = [int(img.size[0]), int(img.size[1])] if img is not None else [0, 0]
                img_nodes.append(
                    {
                        "node": node.name,
                        "image": img_name,
                        "size": sz,
                        "colorspace": cs_name,
                        "packed": packed,
                        "linked": has_out,
                    }
                )
                if img is None or sz[0] == 0 or sz[1] == 0:
                    missing_imgs.append(node.name)
                else:
                    if not has_out:
                        orphan_tex.append(img_name)
                    # Verify non-color on Normal / Roughness / Metallic / AO targets
                    non_color_target = False
                    for out_sock in node.outputs:
                        for lk in out_sock.links:
                            to_nm = lk.to_socket.name.lower()
                            to_nd_type = lk.to_node.type
                            if to_nd_type == "NORMAL_MAP" or "normal" in to_nm or "rough" in to_nm or "metal" in to_nm:
                                non_color_target = True
                    img_lc = (img_name + " " + img.filepath).lower()
                    if "normal" in img_lc or "rough" in img_lc or "metal" in img_lc or "_ao" in img_lc:
                        non_color_target = True
                    if non_color_target and cs_name == "sRGB":
                        wrong_cs.append(img_name)

        if missing_imgs:
            findings.append(
                make_finding(
                    f"SRC_MISSING_TEX_DATA_{mname}",
                    "BLOCKER",
                    "visual",
                    "PROVEN",
                    "source_model",
                    "missing_image_nodes",
                    missing_imgs,
                    [],
                    f"Material '{mname}' has image nodes with missing/unloaded images (0x0): {missing_imgs}.",
                )
            )
        if spec_metallic:
            findings.append(
                make_finding(
                    f"SRC_METALLIC_IN_SPECULAR_{mname}",
                    "MAJOR",
                    "visual",
                    "PROVEN",
                    "source_model",
                    "metallic_linked_to_specular",
                    True,
                    False,
                    f"Material '{mname}' has Metallic map linked to 'Specular IOR Level' instead of 'Metallic' (common FBX import bug).",
                )
            )
        if wrong_cs:
            findings.append(
                make_finding(
                    f"SRC_WRONG_COLORSPACE_{mname}",
                    "MAJOR",
                    "visual",
                    "PROVEN",
                    "source_model",
                    "srgb_on_data_maps",
                    wrong_cs,
                    [],
                    f"Material '{mname}' uses sRGB colorspace on data texture(s) that require Non-Color: {wrong_cs}.",
                )
            )
        if orphan_tex:
            findings.append(
                make_finding(
                    f"SRC_UNCONNECTED_TEX_{mname}",
                    "MINOR",
                    "visual",
                    "PROVEN",
                    "source_model",
                    "unconnected_image_nodes",
                    orphan_tex,
                    [],
                    f"Material '{mname}' contains unconnected image texture(s): {orphan_tex}.",
                )
            )
        if is_roblox and plat_cfg.get("require_baked_pbr", False) and proc_nodes:
            findings.append(
                make_finding(
                    f"SRC_RBX_UNBAKED_PROCEDURAL_SHADER_{mname}",
                    "BLOCKER",
                    "visual",
                    "PROVEN",
                    "source_model",
                    "procedural_shader_nodes",
                    proc_nodes,
                    [],
                    f"Material '{mname}' uses unbaked Blender procedural nodes {proc_nodes}; bake to ColorMap/NormalMap/RoughnessMap/MetalnessMap before Roblox export.",
                )
            )

        mat_reports.append({"name": mname, "textures": img_nodes, "procedural_nodes": proc_nodes})

    # Optional cross-mesh dimensional clearance checks
    dim_clearance_results = []
    for cspec in clearance_specs:
        ma = bpy.data.objects.get(cspec.get("mesh_a", ""))
        mb = bpy.data.objects.get(cspec.get("mesh_b", ""))
        if ma is None or mb is None:
            unverified.append(
                {
                    "id": f"SRC_CLEARANCE_MISSING_{cspec.get('name', 'check')}",
                    "mandatory": False,
                    "reason": "Specified mesh_a or mesh_b not found in scene.",
                }
            )
            continue
        bma, pts_a = _collect_bbox_points(ma, cspec.get("region_a_bbox"))
        bmb, pts_b = _collect_bbox_points(mb, cspec.get("region_b_bbox"))
        if len(pts_a) == 0 or len(pts_b) == 0:
            bma.free()
            bmb.free()
            unverified.append(
                {
                    "id": f"SRC_CLEARANCE_EMPTY_{cspec.get('name', 'check')}",
                    "mandatory": False,
                    "reason": "One of the specified dimensional regions contains 0 vertices.",
                }
            )
            continue

        # Measure bounding extent across tightest dimension of each piece
        a_min = [pts_a[0][0], pts_a[0][1], pts_a[0][2]]
        a_max = [pts_a[0][0], pts_a[0][1], pts_a[0][2]]
        for p in pts_a[1:]:
            for ax in (0, 1, 2):
                if p[ax] < a_min[ax]:
                    a_min[ax] = p[ax]
                if p[ax] > a_max[ax]:
                    a_max[ax] = p[ax]
        b_min = [pts_b[0][0], pts_b[0][1], pts_b[0][2]]
        b_max = [pts_b[0][0], pts_b[0][1], pts_b[0][2]]
        for p in pts_b[1:]:
            for ax in (0, 1, 2):
                if p[ax] < b_min[ax]:
                    b_min[ax] = p[ax]
                if p[ax] > b_max[ax]:
                    b_max[ax] = p[ax]
        dims_a_mm = sorted([round_num((a_max[i] - a_min[i]) * 1000.0, 2) for i in (0, 1, 2)])
        dims_b_mm = sorted([round_num((b_max[i] - b_min[i]) * 1000.0, 2) for i in (0, 1, 2)])
        bma.free()
        bmb.free()
        min_clear_req = float(cspec.get("min_clearance_mm", 2.0))
        rec_c = {
            "name": cspec.get("name", "clearance"),
            "mesh_a_dims_sorted_mm": dims_a_mm,
            "mesh_b_dims_sorted_mm": dims_b_mm,
            "min_clearance_mm_req": min_clear_req,
        }
        dim_clearance_results.append(rec_c)
        # Compare smallest cross-section thickness of A vs mid-axis opening of B
        if dims_a_mm[0] + min_clear_req > dims_b_mm[1]:
            findings.append(
                make_finding(
                    f"SRC_DIMENSIONAL_INCOMPATIBILITY_{cspec.get('name', 'fit')}",
                    "MAJOR",
                    "geometric",
                    "SUSPECTED",
                    "source_model",
                    "part_thickness_vs_opening_mm",
                    {"part_a_sorted_mm": dims_a_mm, "part_b_sorted_mm": dims_b_mm},
                    f"A_min + {min_clear_req}mm <= B_opening",
                    f"Dimensional incompatibility suspected for '{cspec.get('name', 'fit')}': A extent ({dims_a_mm[0]} mm) may not fit inside B opening ({dims_b_mm[1]} mm) with {min_clear_req} mm clearance.",
                    rec_c,
                )
            )

    metrics = {
        "profile_name": params.get("profile_name", "default"),
        "mesh_count": len(mesh_reports),
        "total_triangles": total_tris,
        "material_count": len(seen_mats),
        "retopology_recommended": retopo_needed,
        "meshes": mesh_reports,
        "materials": mat_reports,
        "dimensional_clearances": dim_clearance_results,
    }
    return make_report("audit_source_model", "1.2.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(run_audit(PARAMS), indent=2))
