# REQUIRES_HELPERS: blender_common_helpers
"""Audit Blender-side export readiness and enforce Export Maturity Model ceilings.

Executed via `blender-director/scripts/prepare_mcp_script.py` (mode: inspect).
Verifies Blender invariants only; NEVER declares EXPORTED, IMPORTED_IN_ENGINE,
or VALIDATED_IN_ENGINE without actual export/engine execution records.
"""

import bpy
import bmesh
import mathutils
import math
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
    target_engine = params.get("target_engine", "blend_only")
    arm_name = params.get("armature_name", "")
    mesh_names = params.get("target_meshes", [])
    socket_names = params.get("socket_names", [])
    plat_cfg = params.get("thresholds", {}).get("platform_hard_limits", {})
    is_roblox = target_engine in ("roblox_experience", "roblox_marketplace") or plat_cfg.get("engine") == "roblox"
    is_rbx_mkt = target_engine == "roblox_marketplace" or bool(plat_cfg.get("marketplace_mode", False))

    findings = []
    unverified = []
    limitations = []

    scene = bpy.context.scene
    unit_scale = float(scene.unit_settings.scale_length)
    if abs(unit_scale - 1.0) > 0.0005:
        findings.append(
            make_finding(
                "EXP_SCENE_UNIT_SCALE",
                "BLOCKER",
                "structural",
                "PROVEN",
                "scene",
                "unit_scale_length",
                round_num(unit_scale, 4),
                1.0,
                f"Scene unit_settings.scale_length is {unit_scale} (expected 1.0 meter scale).",
            )
        )

    mesh_objs = []
    if mesh_names:
        for nm in mesh_names:
            o = bpy.data.objects.get(nm)
            if o is not None and o.type == "MESH":
                mesh_objs.append(o)
    else:
        for o in bpy.data.objects:
            if o.type == "MESH" and not is_backup_object(o):
                mesh_objs.append(o)

    arm_obj = bpy.data.objects.get(arm_name) if arm_name else None
    if arm_obj is None:
        for o in bpy.data.objects:
            if o.type == "ARMATURE" and not is_backup_object(o):
                arm_obj = o
                break

    if socket_names:
        sock_objs = [bpy.data.objects.get(sn) for sn in socket_names if bpy.data.objects.get(sn) is not None]
    else:
        sock_objs = [
            o for o in bpy.data.objects
            if o.type == "EMPTY" and (o.name.startswith("SOCKET_") or o.name.endswith("_Att") or o.name.endswith("Attachment"))
        ]

    # Check transforms on export objects
    check_objs = list(mesh_objs) + list(sock_objs)
    if arm_obj is not None:
        check_objs.append(arm_obj)

    for obj in check_objs:
        if not scale_is_unit(obj.scale):
            findings.append(
                make_finding(
                    f"EXP_NON_UNIT_SCALE_{obj.name}",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "export_prep",
                    "object_scale",
                    vec3_round(obj.scale, 4),
                    [1.0, 1.0, 1.0],
                    f"Export object '{obj.name}' lacks unit scale (1,1,1).",
                )
            )
        if obj.type in ("MESH", "ARMATURE"):
            if abs(obj.rotation_euler[0]) > 0.001 or abs(obj.rotation_euler[1]) > 0.001 or abs(obj.rotation_euler[2]) > 0.001:
                findings.append(
                    make_finding(
                        f"EXP_UNAPPLIED_ROTATION_{obj.name}",
                        "MINOR",
                        "structural",
                        "PROVEN",
                        "export_prep",
                        "object_rotation",
                        vec3_round(obj.rotation_euler, 4),
                        [0.0, 0.0, 0.0],
                        f"Object '{obj.name}' has unapplied object rotation before export.",
                    )
                )

    # Socket BONE parent & scale check
    bone_parent_sockets = []
    for sock in sock_objs:
        if sock.parent_type == "BONE":
            bone_parent_sockets.append({"socket": sock.name, "parent_bone": sock.parent_bone})
    if bone_parent_sockets and target_engine in ("unity_humanoid", "unity_generic", "unreal5_fbx"):
        findings.append(
            make_finding(
                "EXP_FBX_BONE_PARENT_SOCKET_CAVEAT",
                "NOTE",
                "functional",
                "PROVEN",
                "export_prep",
                "bone_parent_sockets",
                bone_parent_sockets,
                "verify in target engine FBX hierarchy",
                "Sockets use Blender BONE parenting (internally anchored at bone tail); verify child Transform offsets and Optimize Game Objects Transform exposure in engine.",
            )
        )

    # PBR channel compatibility checks across used materials
    for obj in mesh_objs:
        for slot in obj.material_slots:
            mat = slot.material
            if mat is None or mat.node_tree is None:
                continue
            bsdf = None
            for nd in mat.node_tree.nodes:
                if nd.type == "BSDF_PRINCIPLED":
                    bsdf = nd
                    break
            if bsdf is not None:
                met_linked = bsdf.inputs.get("Metallic") is not None and bsdf.inputs["Metallic"].is_linked
                rgh_linked = bsdf.inputs.get("Roughness") is not None and bsdf.inputs["Roughness"].is_linked
                if met_linked and rgh_linked and "unity" in target_engine:
                    findings.append(
                        make_finding(
                            f"EXP_UNITY_SEPARATE_METALLIC_ROUGHNESS_{mat.name}",
                            "MINOR",
                            "visual",
                            "PROVEN",
                            "export_prep",
                            "separate_metallic_roughness_maps",
                            True,
                            "Smoothness in Metallic Alpha or URP/HDRP conversion",
                            f"Material '{mat.name}' links separate Metallic and Roughness maps; Unity Built-in/URP expects Smoothness in Metallic Alpha unless converted on import.",
                        )
                    )
                    break

    # Armature Unity Humanoid T-pose warning & scale keyframes
    if arm_obj is not None:
        if arm_obj.animation_data is not None and arm_obj.animation_data.action is not None:
            act = arm_obj.animation_data.action
            for fc in iter_action_fcurves(act):
                if fc.data_path.endswith(".scale"):
                    findings.append(
                        make_finding(
                            "EXP_SCALE_FCURVES_IN_ACTION",
                            "BLOCKER",
                            "functional",
                            "PROVEN",
                            "animation",
                            "scale_fcurves",
                            True,
                            False,
                            f"Action '{act.name}' contains bone scale keyframes that break game engine rigs.",
                        )
                    )
                    break

        if target_engine == "unity_humanoid":
            for side in ("Left", "Right"):
                ua = arm_obj.data.bones.get(f"{side}UpperArm")
                if ua is not None:
                    uvec = (ua.tail_local - ua.head_local).normalized()
                    elev_deg = math.degrees(math.asin(max(-1.0, min(1.0, uvec[2]))))
                    if abs(elev_deg) > 35.0:
                        findings.append(
                            make_finding(
                                f"EXP_UNITY_HUMANOID_A_POSE_WARNING_{side}",
                                "MINOR",
                                "functional",
                                "SUSPECTED",
                                "rigging",
                                "rest_arm_elevation_deg",
                                round_num(elev_deg, 1),
                                "T-pose near 0 deg preferred",
                                f"{side}UpperArm rests at {elev_deg:.1f} deg from horizontal; verify Enforce T-Pose in Unity Avatar Configuration.",
                            )
                        )

    # Always enforce Export Maturity Model ceiling for Blender-only checks!
    rbx_metrics = {}
    if is_roblox:
        stud_m = float(plat_cfg.get("stud_to_meter", 0.28))
        min_vis_s = float(plat_cfg.get("min_meshpart_visual_size_studs", 0.001))
        min_phys_s = float(plat_cfg.get("min_meshpart_physics_size_studs", 0.05))
        max_studs = float(plat_cfg.get("max_meshpart_size_studs", 2048.0))
        max_mp_tris = int(plat_cfg.get("max_tris_per_meshpart", 4000 if is_rbx_mkt else 20000))
        max_mp_verts = int(plat_cfg.get("max_verts_per_meshpart", 65535))
        max_mats_mp = int(plat_cfg.get("max_materials_per_meshpart", 1))
        max_tex_hard = int(plat_cfg.get("max_tex_res_hard", 2048 if is_rbx_mkt else 4096))
        req_cage_pair = bool(plat_cfg.get("require_cage_pair", False))
        req_att_obj = bool(plat_cfg.get("require_attachment_object", False))
        req_r15_mkt = bool(plat_cfg.get("require_r15_marketplace_parts", False))
        r15_caps = plat_cfg.get(
            "r15_part_max_tris",
            {"DynamicHead": 4000, "Torso": 1750, "LeftArm": 1248, "RightArm": 1248, "LeftLeg": 1248, "RightLeg": 1248},
        )
        r15_total_cap = int(plat_cfg.get("marketplace_total_max_tris", 10742))

        cages_seen = {}
        r15_bucket_tris = {}
        total_body_tris = 0
        over_inf_total = 0
        root_weighted_total = 0
        proc_mats = []

        root_bone_names = {}
        if arm_obj is not None:
            for b in arm_obj.data.bones:
                blc = b.name.lower()
                if blc in ("root", "humanoidrootpart", "humanoidrootnode") or (b.parent is None and "root" in blc):
                    root_bone_names[b.name] = True

        for obj in mesh_objs:
            nm = obj.name
            if nm.endswith("_InnerCage"):
                bn = nm[:-len("_InnerCage")]
                if bn not in cages_seen:
                    cages_seen[bn] = {"inner": None, "outer": None}
                cages_seen[bn]["inner"] = nm
                continue
            if nm.endswith("_OuterCage"):
                bn = nm[:-len("_OuterCage")]
                if bn not in cages_seen:
                    cages_seen[bn] = {"inner": None, "outer": None}
                cages_seen[bn]["outer"] = nm
                continue

            me = obj.data
            bm = bmesh.new()
            bm.from_mesh(me)
            tris_obj = 0
            used_slots = {}
            for f in bm.faces:
                nv = len(f.verts)
                tris_obj += 1 if nv == 3 else (2 if nv == 4 else nv - 2)
                used_slots[f.material_index] = True

            uv_out_cnt = 0
            uv_cnt = len(me.uv_layers)
            if uv_cnt == 0:
                findings.append(
                    make_finding(
                        f"EXP_RBX_MISSING_UV_{nm}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "export_prep",
                        "uv_layers",
                        0,
                        1,
                        f"Roblox MeshPart '{nm}' has 0 UV maps (1 UV map inside [0,1] required).",
                    )
                )
            else:
                uv_lay = bm.loops.layers.uv.active
                if uv_lay is not None:
                    for f in bm.faces:
                        for lp in f.loops:
                            uv_xy = lp[uv_lay].uv
                            if uv_xy.x < -0.001 or uv_xy.x > 1.001 or uv_xy.y < -0.001 or uv_xy.y > 1.001:
                                uv_out_cnt += 1
                if uv_out_cnt > 0:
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
                    if is_rbx_mkt or has_tex_img:
                        findings.append(
                            make_finding(
                                f"EXP_RBX_UV_OUT_OF_0_1_{nm}",
                                "BLOCKER",
                                "geometric",
                                "PROVEN",
                                "export_prep",
                                "uv_out_of_0_1_loops",
                                uv_out_cnt,
                                0,
                                f"Roblox MeshPart '{nm}' has {uv_out_cnt} UV loop(s) outside [0,1] for SurfaceAppearance.",
                            )
                        )
                    else:
                        findings.append(
                            make_finding(
                                f"EXP_RBX_UV_OUT_OF_0_1_MATERIALVARIANT_NOTE_{nm}",
                                "NOTE",
                                "geometric",
                                "PROVEN",
                                "export_prep",
                                "uv_out_of_0_1_loops",
                                uv_out_cnt,
                                0,
                                f"Mesh '{nm}' has {uv_out_cnt} UV loop(s) outside [0,1]; acceptable only for Studio MaterialVariant (StudsPerTile) workflows — SurfaceAppearance requires [0,1] UVs.",
                            )
                        )
            bm.free()

            if max_mp_verts > 0 and len(me.vertices) > max_mp_verts:
                findings.append(
                    make_finding(
                        f"EXP_RBX_MESHPART_VERTS_OVER_LIMIT_{nm}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "export_prep",
                        "meshpart_vertices",
                        len(me.vertices),
                        f"<= {max_mp_verts}",
                        f"Roblox MeshPart '{nm}' has {len(me.vertices)} vertices, exceeding limit ({max_mp_verts}).",
                    )
                )

            if tris_obj > max_mp_tris:
                findings.append(
                    make_finding(
                        f"EXP_RBX_MESHPART_OVER_TRIS_{nm}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "export_prep",
                        "meshpart_triangles",
                        tris_obj,
                        f"<= {max_mp_tris}",
                        f"Roblox MeshPart '{nm}' has {tris_obj} tris, exceeding cap ({max_mp_tris}).",
                    )
                )

            if req_r15_mkt:
                total_body_tris += tris_obj
                cat = _classify_r15_part(nm)
                if cat != "Other":
                    r15_bucket_tris[cat] = r15_bucket_tris.get(cat, 0) + tris_obj

            corners = [obj.matrix_world @ mathutils.Vector(pt) for pt in obj.bound_box]
            bmin = [corners[0][0], corners[0][1], corners[0][2]]
            bmax = [corners[0][0], corners[0][1], corners[0][2]]
            for c in corners[1:]:
                for ax in (0, 1, 2):
                    if c[ax] < bmin[ax]:
                        bmin[ax] = c[ax]
                    if c[ax] > bmax[ax]:
                        bmax[ax] = c[ax]
            dims_studs = [round_num((bmax[ax] - bmin[ax]) / stud_m, 4) for ax in (0, 1, 2)]
            oob_vis = False
            sub_phys = False
            for sd in dims_studs:
                if sd < min_vis_s or sd > max_studs:
                    oob_vis = True
                elif sd < min_phys_s:
                    sub_phys = True
            if oob_vis:
                findings.append(
                    make_finding(
                        f"EXP_RBX_SIZE_OUT_OF_BOUNDS_{nm}",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "export_prep",
                        "meshpart_size_studs",
                        dims_studs,
                        [min_vis_s, max_studs],
                        f"Roblox MeshPart '{nm}' extent in studs ({dims_studs}) violates visual range [{min_vis_s}, {max_studs}] (1 stud = {stud_m}m).",
                    )
                )
            elif sub_phys:
                findings.append(
                    make_finding(
                        f"EXP_RBX_PHYSICS_MIN_SIZE_NOTE_{nm}",
                        "NOTE",
                        "functional",
                        "PROVEN",
                        "export_prep",
                        "meshpart_size_studs",
                        dims_studs,
                        [min_phys_s, max_studs],
                        f"Roblox MeshPart '{nm}' has axis < {min_phys_s} studs ({dims_studs}); renders down to {min_vis_s} studs, physics collision simulates as {min_phys_s} studs.",
                    )
                )

            active_mats = [s.material for s in obj.material_slots if s.material is not None]
            if len(active_mats) > max_mats_mp or len(used_slots) > max_mats_mp:
                findings.append(
                    make_finding(
                        f"EXP_RBX_MULTI_MATERIAL_MESHPART_{nm}",
                        "BLOCKER",
                        "structural",
                        "PROVEN",
                        "export_prep",
                        "materials_per_meshpart",
                        max(len(active_mats), len(used_slots)),
                        max_mats_mp,
                        f"Roblox MeshPart '{nm}' uses multiple materials ({max(len(active_mats), len(used_slots))}); split MeshParts or bake to 1 SurfaceAppearance.",
                    )
                )

            for mat in active_mats:
                if mat.node_tree is not None and mat.name not in proc_mats:
                    has_proc = False
                    for nd in mat.node_tree.nodes:
                        if nd.type in _RBX_PROC_NODES:
                            for osock in nd.outputs:
                                if osock.is_linked:
                                    has_proc = True
                                    break
                        if nd.type == "TEX_IMAGE" and nd.image is not None:
                            iw = int(nd.image.size[0])
                            ih = int(nd.image.size[1])
                            if iw > max_tex_hard or ih > max_tex_hard:
                                findings.append(
                                    make_finding(
                                        f"EXP_RBX_TEX_RES_OVER_LIMIT_{nd.image.name}",
                                        "BLOCKER",
                                        "visual",
                                        "PROVEN",
                                        "export_prep",
                                        "texture_resolution",
                                        [iw, ih],
                                        max_tex_hard,
                                        f"Texture '{nd.image.name}' ({iw}x{ih}) exceeds Roblox hard ceiling ({max_tex_hard}px).",
                                    )
                                )
                    if has_proc:
                        proc_mats.append(mat.name)
                        findings.append(
                            make_finding(
                                f"EXP_RBX_UNBAKED_PROCEDURAL_SHADER_{mat.name}",
                                "BLOCKER",
                                "visual",
                                "PROVEN",
                                "export_prep",
                                "unbaked_procedural_nodes",
                                True,
                                False,
                                f"Material '{mat.name}' contains unbaked procedural Blender nodes that cannot export to Roblox SurfaceAppearance.",
                            )
                        )

            # Weight checks on skinned MeshPart
            vmap = get_active_vertex_groups_map(obj)
            if arm_obj is not None and len(vmap) > 0:
                for vert in me.vertices:
                    inf_cnt = 0
                    for g in vert.groups:
                        if float(g.weight) > 0.0001:
                            inf_cnt += 1
                            gn = vmap.get(g.group, "")
                            if gn in root_bone_names:
                                root_weighted_total += 1
                    if inf_cnt > 4:
                        over_inf_total += 1

        if root_weighted_total > 0:
            findings.append(
                make_finding(
                    "EXP_RBX_ROOT_BONE_WEIGHTED",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "rigging",
                    "root_bone_weighted_verts",
                    root_weighted_total,
                    0,
                    f"Roblox rig has {root_weighted_total} vertex weight assignment(s) on Root bone; Root bone MUST hold 0 vertex weights.",
                )
            )
        if over_inf_total > 0:
            findings.append(
                make_finding(
                    "EXP_RBX_OVER_4_INFLUENCES",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "rigging",
                    "verts_over_4_influences",
                    over_inf_total,
                    0,
                    f"Roblox rig has {over_inf_total} vertices exceeding 4 bone influences.",
                )
            )

        complete_cages = 0
        for bn in sorted(cages_seen):
            pd = cages_seen[bn]
            if pd["inner"] and pd["outer"]:
                complete_cages += 1
            else:
                findings.append(
                    make_finding(
                        f"EXP_RBX_INCOMPLETE_CAGE_PAIR_{bn}",
                        "BLOCKER",
                        "structural",
                        "PROVEN",
                        "export_prep",
                        "cage_pair_complete",
                        pd,
                        "both _InnerCage and _OuterCage",
                        f"Roblox Layered Clothing '{bn}' is missing a complete _InnerCage/_OuterCage pair.",
                    )
                )
        if req_cage_pair and complete_cages == 0:
            findings.append(
                make_finding(
                    "EXP_RBX_MISSING_CAGE_PAIR",
                    "BLOCKER",
                    "structural",
                    "PROVEN",
                    "export_prep",
                    "complete_cage_pairs",
                    0,
                    ">= 1",
                    "Profile requires complete Layered Clothing _InnerCage + _OuterCage pair, but none were found.",
                )
            )
        if req_att_obj and len(sock_objs) == 0:
            strict_att = bool(params.get("strict_blender_attachment", False))
            att_sev = "BLOCKER" if strict_att else "MAJOR"
            findings.append(
                make_finding(
                    "EXP_RBX_MISSING_ATTACHMENT_EMPTY",
                    att_sev,
                    "structural",
                    "PROVEN",
                    "export_prep",
                    "attachment_empty_count",
                    0,
                    ">= 1 or Studio Accessory Fitting Tool",
                    "No Blender Attachment Empty (*_Att or SOCKET_*) found; create one in Blender or generate/configure attachments via Roblox Studio Accessory Fitting Tool (AFT).",
                )
            )

        if req_r15_mkt:
            if total_body_tris > r15_total_cap:
                findings.append(
                    make_finding(
                        "EXP_RBX_MKT_R15_TOTAL_OVER_LIMIT",
                        "BLOCKER",
                        "geometric",
                        "PROVEN",
                        "export_prep",
                        "r15_total_triangles",
                        total_body_tris,
                        f"<= {r15_total_cap}",
                        f"Marketplace R15 Avatar body triangles ({total_body_tris}) exceed {r15_total_cap} cap.",
                    )
                )
            for rcat, rcap in r15_caps.items():
                actual_t = r15_bucket_tris.get(rcat, 0)
                if actual_t > int(rcap):
                    findings.append(
                        make_finding(
                            f"EXP_RBX_MKT_R15_PART_OVER_LIMIT_{rcat}",
                            "BLOCKER",
                            "geometric",
                            "PROVEN",
                            "export_prep",
                            f"r15_{rcat}_triangles",
                            actual_t,
                            f"<= {rcap}",
                            f"Marketplace R15 '{rcat}' triangles ({actual_t}) exceed {rcap} cap.",
                        )
                    )

        if len(bpy.data.actions) > 1:
            findings.append(
                make_finding(
                    "EXP_RBX_MULTI_ACTION_FBX_NOTE",
                    "NOTE",
                    "functional",
                    "PROVEN",
                    "export_prep",
                    "action_count",
                    len(bpy.data.actions),
                    "1 animation track per FBX",
                    f"Scene contains {len(bpy.data.actions)} Actions; Roblox FBX supports only 1 animation track per file (export separate FBX files per clip).",
                )
            )

        findings.append(
            make_finding(
                "EXP_RBX_EXPORT_SETTINGS_NOTE",
                "NOTE",
                "functional",
                "PROVEN",
                "export_prep",
                "export_settings",
                {
                    "apply_scalings": "FBX_SCALE_UNITS",
                    "add_leaf_bones": False,
                    "path_mode": "COPY",
                    "embed_textures": True,
                    "use_selection": True,
                    "bake_anim": False,
                    "stud_to_meter": stud_m,
                    "marketplace": is_rbx_mkt,
                },
                "ApplyScalings=FBX Unit Scale, AddLeafBones=False, PathMode=Copy, EmbedTextures=On, SelectedObjects=On",
                f"Roblox pre-flight checked (1 stud={stud_m}m, marketplace_mode={is_rbx_mkt}). Export FBX with Apply Scalings=FBX Unit Scale, Add Leaf Bones OFF, Path Mode=Copy, Embed Textures ON, Selected Objects ON, Bake Anim OFF unless exporting 1 clip (or glTF .glb).",
            )
        )
        rbx_metrics = {
            "marketplace_mode": is_rbx_mkt,
            "root_bone_weighted_verts": root_weighted_total,
            "over_4_influence_verts": over_inf_total,
            "complete_cage_pairs": complete_cages,
            "r15_bucket_tris": r15_bucket_tris,
        }

    if target_engine != "blend_only":
        unverified.append(
            {
                "id": "EXP_ACTUAL_FILE_EXPORT_NOT_VERIFIED_BY_BLENDER_ONLY",
                "mandatory": True,
                "reason": f"Blender readiness check passed up to PREPARED_FOR_EXPORT; actual exported artifact for '{target_engine}' must be generated and verified on host.",
            }
        )
        unverified.append(
            {
                "id": "EXP_ENGINE_IMPORT_AND_RUNTIME_NOT_VERIFIED",
                "mandatory": True,
                "reason": f"Engine import and runtime validation in '{target_engine}' were NOT executed inside Blender and remain UNVERIFIED.",
            }
        )

    limitations.append(
        "Blender-side export readiness cannot prove engine import, shader conversion, Avatar mapping, or runtime animation fidelity; engine validation must run in the target engine."
    )

    metrics = {
        "target_engine": target_engine,
        "export_maturity_ceiling": "PREPARED_FOR_EXPORT",
        "scene_unit_scale": round_num(unit_scale, 4),
        "armature": arm_obj.name if arm_obj else None,
        "meshes_checked": [o.name for o in mesh_objs],
        "sockets_found": [o.name for o in sock_objs],
        "roblox": rbx_metrics,
    }
    return make_report("audit_export_readiness", "1.2.0", "inspect", params, metrics, findings, unverified, limitations)


print(json.dumps(run_audit(PARAMS), indent=2))
