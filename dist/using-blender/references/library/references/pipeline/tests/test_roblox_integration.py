#!/usr/bin/env python3
"""Portable, dynamic test suite for Roblox Studio integration across Blender Skills.

Zero hardcoded paths, machine directories, or fixed catalog counts.
Supports targeted verification via `--static-only` or `--only static,rbx1,rbx2,rbx5,rbx7`.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parents[3]
PREPARE_SCRIPT = SKILLS_ROOT / "blender-director" / "scripts" / "prepare_mcp_script.py"
STATE_SCRIPT = SKILLS_ROOT / "blender-director" / "scripts" / "pipeline_state.py"
QA_SCRIPT = SKILLS_ROOT / "qa-review" / "scripts" / "run_qa_gate.py"
PROFILES_PATH = SKILLS_ROOT / "references" / "pipeline" / "profiles.json"

EXPECTED_ROBLOX_PROFILES = [
    "roblox_hero_character",
    "roblox_npc_character",
    "roblox_custom_rig_character",
    "roblox_r15_avatar_marketplace",
    "roblox_rigid_accessory_experience",
    "roblox_rigid_accessory_marketplace",
    "roblox_deformable_accessory_experience",
    "roblox_layered_clothing_marketplace",
    "roblox_interactive_equipment",
    "roblox_scenery_prop",
    "roblox_modular_environment",
    "roblox_mobile_experience",
    "roblox_pc_experience",
]

MINIMAL_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\xf8\x0f"
    b"\x00\x01\x04\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _load_prepare_module():
    spec = importlib.util.spec_from_file_location("prepare_mcp_script", str(PREPARE_SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def resolve_blender_exe(explicit: str | None = None) -> str:
    mod = _load_prepare_module()
    exe = mod.find_blender_executable(explicit)
    if not exe:
        raise FileNotFoundError("Blender executable not found via --blender-exe, BLENDER_EXE, PATH, or OS fallback.")
    return exe


def run_cmd(cmd: list[str], expect_codes: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if proc.returncode not in expect_codes:
        raise AssertionError(
            f"Command failed (rc={proc.returncode}, expected={expect_codes}): {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def make_synthetic_blend(tmp_dir: Path, name: str, builder_code: str, blender_exe: str) -> Path:
    blend_path = tmp_dir / f"{name}.blend"
    script_path = tmp_dir / f"build_{name}.py"
    full_code = builder_code + f"\nbpy.ops.wm.save_as_mainfile(filepath=r'{str(blend_path)}')\n"
    script_path.write_text(full_code, encoding="utf-8")
    run_cmd([blender_exe, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script_path)], (0,))
    return blend_path


def run_skill_cli(
    script_id: str,
    blend_path: Path,
    blender_exe: str,
    profile: str | None = None,
    params: dict | None = None,
    expect_codes: tuple[int, ...] = (0, 1, 2),
) -> tuple[int, dict]:
    cmd = [
        sys.executable,
        "-B",
        str(PREPARE_SCRIPT),
        "--action",
        "run-cli",
        "--script",
        script_id,
        "--blend",
        str(blend_path),
        "--blender-exe",
        blender_exe,
    ]
    if profile:
        cmd.extend(["--profile", profile])
    if params is not None:
        cmd.extend(["--params", json.dumps(params)])
    proc = run_cmd(cmd, expect_codes=expect_codes)
    return proc.returncode, json.loads(proc.stdout)


def finding_ids(rep: dict) -> set[str]:
    return {f["id"] for f in rep.get("findings", [])}


def _builder_mat_helper() -> str:
    return """
import bpy, bmesh, mathutils

def add_clean_packed_mat(obj, mat_name="MAT_Clean", tex_size=64, procedural=False, linked_proc=True):
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if procedural:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        if linked_proc:
            nt.links.new(noise.outputs["Fac"], bsdf.inputs["Base Color"])
    else:
        img = bpy.data.images.new(mat_name + "_BC", width=tex_size, height=tex_size)
        img.pack()
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    obj.data.materials.append(mat)
    return mat
"""


def test_static(results: list[dict]) -> None:
    print("\n=== ROBLOX STATIC, SCHEMA & PORTABILITY TESTS ===")
    prep_mod = _load_prepare_module()
    reg = prep_mod.SCRIPT_REGISTRY

    py_files = sorted(SKILLS_ROOT.rglob("*.py"))
    with tempfile.TemporaryDirectory(prefix="rbx_pyc_") as td:
        td_p = Path(td)
        for pf in py_files:
            py_compile.compile(str(pf), cfile=str(td_p / (pf.name + "c")), doraise=True)
            ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))

    sm_data = json.loads(run_cmd([sys.executable, "-B", str(PREPARE_SCRIPT), "--action", "check-safe-mode"], (0,)).stdout)
    assert sm_data["ok"] is True and sm_data["checked_scripts"] == len(reg)

    profiles_data = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    ap = profiles_data["asset_profiles"]
    for rp in EXPECTED_ROBLOX_PROFILES:
        assert rp in ap, f"Missing Roblox profile '{rp}'"
        phl = ap[rp]["platform_hard_limits"]
        assert phl["engine"] == "roblox"
        assert phl["min_meshpart_visual_size_studs"] == 0.001
        assert phl["min_meshpart_physics_size_studs"] == 0.05
        assert phl["max_verts_per_meshpart"] == 65535
        assert ap[rp]["optimization"]["require_lods"] is False
    for tt in ("rigid_accessory_asset", "layered_clothing_asset"):
        assert tt in profiles_data["task_types"]
    for ep in ("roblox_experience", "roblox_marketplace"):
        assert ep in profiles_data["engine_profiles"]

    assert (SKILLS_ROOT / "roblox-export" / "SKILL.md").is_file()
    md_files = list((SKILLS_ROOT / "roblox-export").rglob("*.md")) + [
        SKILLS_ROOT / "materials" / "SKILL.md",
        SKILLS_ROOT / "export-pipeline" / "SKILL.md",
        SKILLS_ROOT / "export-pipeline" / "references" / "engine-import.md",
        SKILLS_ROOT / "references" / "validation-checklist.md",
        SKILLS_ROOT / "references" / "polycount-budgets.md",
    ]
    all_skill_filenames = {p.name for p in SKILLS_ROOT.rglob("*") if p.is_file()}
    checked_links = 0
    for mf in md_files:
        txt = mf.read_text(encoding="utf-8")
        for m in re.finditer(r"`([A-Za-z0-9_.\-/]+\.(?:py|md|json))`", txt):
            rel = m.group(1)
            if "*" in rel or rel.startswith(("AN_", "SM_", "T_")) or rel in ("mcp_config.json", "manifest.json", "state.json", "qa_report.json", "qa_report.md", "scene.blend"):
                continue
            if "/" in rel:
                assert (mf.parent / rel).resolve().exists() or (SKILLS_ROOT / rel).resolve().exists(), f"Broken link `{rel}` in {mf}"
            else:
                assert rel in all_skill_filenames, f"Missing referenced file `{rel}` in {mf}"
            checked_links += 1

    pycaches = [str(p) for p in SKILLS_ROOT.rglob("__pycache__") if p.is_dir()]
    assert not pycaches, f"__pycache__ clutter found: {pycaches}"
    results.append({"test": "roblox_static_and_profiles", "passed": True, "roblox_profiles": len(EXPECTED_ROBLOX_PROFILES), "links_checked": checked_links})


def test_rbx1(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== RBX-1: EXPERIENCE LIMITS, SUB-0.05 STUD NOTE, MULTI-MESHPART & MATERIALVARIANT ===")
    # Positive: clean crate + sub-0.05-stud visual thin fin (0.025 studs = 0.007m thick) + multi-MeshPart 2 mats + untextured MaterialVariant UV >1 + disconnected Noise node
    pos_b = make_synthetic_blend(
        tmp_dir,
        "rbx1_pos",
        _builder_mat_helper()
        + """
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.5))
c1 = bpy.context.active_object
c1.name = "SM_Prop_Crate"
add_clean_packed_mat(c1, "MAT_Crate", 64, False)

# Thin decorative fin (0.007m = 0.025 studs thickness -> >=0.001 visual OK, <0.05 physics NOTE)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2.0, 0, 0.5))
thin = bpy.context.active_object
thin.name = "SM_ThinCard"
thin.scale = (0.007, 1.0, 1.0)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
add_clean_packed_mat(thin, "MAT_Thin_DisconnectedProc", 64, procedural=True, linked_proc=False)

# Untextured MaterialVariant tiling mesh with UV > 1.0 in Experience (should emit NOTE, not BLOCKER!)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.0, 0, 0.5))
tile_m = bpy.context.active_object
tile_m.name = "SM_MaterialVariantWall"
mat_mv = bpy.data.materials.new("MAT_MatVariant")
mat_mv.use_nodes = True
tile_m.data.materials.append(mat_mv)
uv_lay = tile_m.data.uv_layers.active.data
for i in range(len(uv_lay)):
    uv_lay[i].uv = (2.5, 2.5)
""",
        blender_exe,
    )
    _, r_src = run_skill_cli("audit_source_model", pos_b, blender_exe, profile="roblox_scenery_prop")
    _, r_opt = run_skill_cli("audit_asset_optimization", pos_b, blender_exe, profile="roblox_scenery_prop")
    _, r_exp = run_skill_cli("audit_export_readiness", pos_b, blender_exe, profile="roblox_scenery_prop", params={"target_engine": "roblox_experience"})
    sids = finding_ids(r_src)
    assert r_src["summary_counts"]["BLOCKER"] == 0, r_src
    assert "SRC_TOO_MANY_MATERIALS" not in sids, "False blocker SRC_TOO_MANY_MATERIALS fired across separate MeshParts!"
    assert "SRC_RBX_PHYSICS_MIN_SIZE_NOTE_SM_ThinCard" in sids
    assert "SRC_RBX_UV_OUT_OF_0_1_MATERIALVARIANT_NOTE_SM_MaterialVariantWall" in sids
    assert r_opt["summary_counts"]["BLOCKER"] == 0, r_opt
    assert r_exp["summary_counts"]["BLOCKER"] == 0 and r_exp["status"] == "PARTIAL", r_exp

    # Negative: >20k tris, 2 materials on 1 MeshPart, SurfaceAppearance UV >1, <0.001 stud microscopic mesh (0.0001m), linked procedural node
    neg_b = make_synthetic_blend(
        tmp_dir,
        "rbx1_neg",
        _builder_mat_helper()
        + """
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=96, radius=0.5, location=(0, 0, 0.5))
hi = bpy.context.active_object
hi.name = "SM_OverTris"
add_clean_packed_mat(hi, "MAT_Hi", 64, False)

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2, 0, 0.5))
two = bpy.context.active_object
two.name = "SM_TwoMats_TexUVOut"
add_clean_packed_mat(two, "MAT_One", 64, False)
add_clean_packed_mat(two, "MAT_Two", 64, False)
two.data.polygons[0].material_index = 1
uv_lay = two.data.uv_layers.active.data
for i in range(len(uv_lay)):
    uv_lay[i].uv = (1.5, 1.5)

bpy.ops.mesh.primitive_cube_add(size=0.0001, location=(4, 0, 0.1))
micro = bpy.context.active_object
micro.name = "SM_BelowVisualMin"
add_clean_packed_mat(micro, "MAT_Micro", 64, False)

bpy.ops.mesh.primitive_cube_add(size=0.8, location=(-2, 0, 0.5))
proc = bpy.context.active_object
proc.name = "SM_ProcLinked"
add_clean_packed_mat(proc, "MAT_ProcLinked", 64, procedural=True, linked_proc=True)
""",
        blender_exe,
    )
    _, n_src = run_skill_cli("audit_source_model", neg_b, blender_exe, profile="roblox_scenery_prop")
    _, n_opt = run_skill_cli("audit_asset_optimization", neg_b, blender_exe, profile="roblox_scenery_prop")
    _, n_exp = run_skill_cli("audit_export_readiness", neg_b, blender_exe, profile="roblox_scenery_prop", params={"target_engine": "roblox_experience"})
    assert n_src["status"] == "FAIL" and n_opt["status"] == "FAIL" and n_exp["status"] == "FAIL"
    for eid in (
        "SRC_RBX_MESHPART_TRIS_OVER_LIMIT_SM_OverTris",
        "SRC_RBX_MULTI_MATERIAL_MESHPART_SM_TwoMats_TexUVOut",
        "SRC_RBX_UV_OUT_OF_BOUNDS_SM_TwoMats_TexUVOut",
        "SRC_RBX_MESHPART_SIZE_OUT_OF_BOUNDS_SM_BelowVisualMin",
        "SRC_RBX_UNBAKED_PROCEDURAL_SHADER_MAT_ProcLinked",
    ):
        assert eid in finding_ids(n_src), eid
    for eid in (
        "EXP_RBX_MESHPART_OVER_TRIS_SM_OverTris",
        "EXP_RBX_MULTI_MATERIAL_MESHPART_SM_TwoMats_TexUVOut",
        "EXP_RBX_UV_OUT_OF_0_1_SM_TwoMats_TexUVOut",
        "EXP_RBX_SIZE_OUT_OF_BOUNDS_SM_BelowVisualMin",
        "EXP_RBX_UNBAKED_PROCEDURAL_SHADER_MAT_ProcLinked",
    ):
        assert eid in finding_ids(n_exp), eid
    results.append({"test": "RBX_1_precision_limits_and_false_blocker_fixes", "passed": True})


def test_rbx2(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== RBX-2: EXPERIENCE VS MARKETPLACE BRANCHING ===")
    helm_b = make_synthetic_blend(
        tmp_dir,
        "rbx2_helmet",
        _builder_mat_helper()
        + """
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=56, radius=0.18, location=(0, 0, 0.2))
helm = bpy.context.active_object
helm.name = "SM_Acc_Helmet"
add_clean_packed_mat(helm, "MAT_Helmet", 64, False)
att = bpy.data.objects.new("HatAttachment", None)
bpy.context.scene.collection.objects.link(att)
""",
        blender_exe,
    )
    _, e_src = run_skill_cli("audit_source_model", helm_b, blender_exe, profile="roblox_rigid_accessory_experience")
    _, m_src = run_skill_cli("audit_source_model", helm_b, blender_exe, profile="roblox_rigid_accessory_marketplace")
    assert e_src["summary_counts"]["BLOCKER"] == 0
    assert m_src["status"] == "FAIL" and "SRC_RBX_MESHPART_TRIS_OVER_LIMIT_SM_Acc_Helmet" in finding_ids(m_src)

    tex_b = make_synthetic_blend(
        tmp_dir,
        "rbx2_tex",
        _builder_mat_helper()
        + """
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0, 0, 0.15))
acc = bpy.context.active_object
acc.name = "SM_Acc_Badge"
add_clean_packed_mat(acc, "MAT_BigTex", 2560, False)
att = bpy.data.objects.new("BodyFront_Att", None)
bpy.context.scene.collection.objects.link(att)
""",
        blender_exe,
    )
    _, te_opt = run_skill_cli("audit_asset_optimization", tex_b, blender_exe, profile="roblox_pc_experience")
    _, tm_opt = run_skill_cli("audit_asset_optimization", tex_b, blender_exe, profile="roblox_rigid_accessory_marketplace")
    assert te_opt["summary_counts"]["BLOCKER"] == 0
    assert tm_opt["status"] == "FAIL" and "OPT_RBX_TEXTURE_HARD_CAP_EXCEEDED" in finding_ids(tm_opt)
    results.append({"test": "RBX_2_experience_vs_marketplace", "passed": True})


def test_rbx3(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== RBX-3: CUSTOM NON-R15 RIG ===")
    setup = _builder_mat_helper() + """
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.6))
body = bpy.context.active_object
body.name = "SM_Custom_Creature"
body.scale = (0.4, 0.4, 1.2)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
add_clean_packed_mat(body, "MAT_Creature", 64, False)
arm_d = bpy.data.armatures.new("ARM_Creature")
arm = bpy.data.objects.new("ARM_Creature", arm_d)
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
rb = arm_d.edit_bones.new("Root"); rb.head = (0,0,0); rb.tail = (0,0,0.08); rb.use_deform = False
b1 = arm_d.edit_bones.new("Spine_A"); b1.head = (0,0,0.15); b1.tail = (0,0,0.55); b1.parent = rb
b2 = arm_d.edit_bones.new("Spine_B"); b2.head = (0,0,0.55); b2.tail = (0,0,1.05); b2.parent = b1
ik = arm_d.edit_bones.new("CTRL_IK"); ik.head = (0,0.2,1.05); ik.tail = (0,0.3,1.05); ik.use_deform = False
pl = arm_d.edit_bones.new("CTRL_Pole"); pl.head = (0,-0.3,0.55); pl.tail = (0,-0.4,0.55); pl.use_deform = False
bpy.ops.object.mode_set(mode='POSE')
c = arm.pose.bones["Spine_B"].constraints.new("IK"); c.target = arm; c.subtarget = "CTRL_IK"; c.pole_target = arm; c.pole_subtarget = "CTRL_Pole"; c.chain_count = 2
bpy.ops.object.mode_set(mode='OBJECT')
mod = body.modifiers.new("Armature", "ARMATURE"); mod.object = arm
vg1 = body.vertex_groups.new(name="Spine_A"); vg2 = body.vertex_groups.new(name="Spine_B")
for v in body.data.vertices:
    vg1.add([v.index], 0.5, 'REPLACE'); vg2.add([v.index], 0.5, 'REPLACE')
"""
    pos_b = make_synthetic_blend(tmp_dir, "rbx3_pos", setup, blender_exe)
    _, r_rig = run_skill_cli("audit_rig_and_weights", pos_b, blender_exe, profile="roblox_custom_rig_character", params={"target_engine": "roblox_experience"})
    assert r_rig["summary_counts"]["BLOCKER"] == 0 and r_rig["metrics"]["root_bone_weighted_verts"] == 0

    neg_b = make_synthetic_blend(tmp_dir, "rbx3_neg", setup + "\nvg_r = body.vertex_groups.new(name='Root')\nvg_r.add([0, 1], 0.5, 'ADD')\n", blender_exe)
    _, n_rig = run_skill_cli("audit_rig_and_weights", neg_b, blender_exe, profile="roblox_custom_rig_character", params={"target_engine": "roblox_experience"})
    assert n_rig["status"] == "FAIL" and "SKIN_ROOT_BONE_WEIGHTED" in finding_ids(n_rig)
    results.append({"test": "RBX_3_custom_non_r15_rig", "passed": True})


def test_rbx4(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== RBX-4: MARKETPLACE R15 AVATAR ===")
    builder = _builder_mat_helper() + """
bpy.ops.wm.read_factory_settings(use_empty=True)
parts = [("DynamicHead", (0,0,1.55), 0.24, "Head"), ("UpperTorso", (0,0,1.2), 0.32, "UpperTorso"), ("LowerTorso", (0,0,0.9), 0.28, "LowerTorso")]
arm_d = bpy.data.armatures.new("ARM_R15"); arm = bpy.data.objects.new("ARM_R15", arm_d)
bpy.context.scene.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
hrp = arm_d.edit_bones.new("HumanoidRootPart"); hrp.head = (0,0,0); hrp.tail = (0,0,0.1); hrp.use_deform = False
for _, pos, sz, bn in parts:
    eb = arm_d.edit_bones.new(bn); eb.head = (pos[0], pos[1], pos[2]-sz*0.2); eb.tail = (pos[0], pos[1], pos[2]+sz*0.2); eb.parent = hrp
bpy.ops.object.mode_set(mode='OBJECT')
mat = bpy.data.materials.new("MAT_R15"); mat.use_nodes = True
img = bpy.data.images.new("T_R15_BC", 64, 64); img.pack()
tx = mat.node_tree.nodes.new("ShaderNodeTexImage"); tx.image = img
mat.node_tree.links.new(tx.outputs["Color"], mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
for pname, pos, sz, bn in parts:
    bpy.ops.mesh.primitive_cube_add(size=sz, location=pos)
    ob = bpy.context.active_object; ob.name = pname; ob.data.materials.append(mat)
    mod = ob.modifiers.new("Armature", "ARMATURE"); mod.object = arm
    ob.vertex_groups.new(name=bn).add([v.index for v in ob.data.vertices], 1.0, 'REPLACE')
"""
    pos_b = make_synthetic_blend(tmp_dir, "rbx4_pos", builder, blender_exe)
    _, p_rig = run_skill_cli("audit_rig_and_weights", pos_b, blender_exe, profile="roblox_r15_avatar_marketplace", params={"target_engine": "roblox_marketplace"})
    assert p_rig["summary_counts"]["BLOCKER"] == 0

    neg_b = make_synthetic_blend(
        tmp_dir,
        "rbx4_neg",
        builder
        + """
bpy.data.objects.remove(bpy.data.objects["DynamicHead"], do_unlink=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=0.14, location=(0,0,1.55))
nh = bpy.context.active_object; nh.name = "DynamicHead"; nh.data.materials.append(mat)
mod = nh.modifiers.new("Armature", "ARMATURE"); mod.object = arm
nh.vertex_groups.new(name="Head").add([v.index for v in nh.data.vertices], 1.0, 'REPLACE')
""",
        blender_exe,
    )
    _, n_rig = run_skill_cli("audit_rig_and_weights", neg_b, blender_exe, profile="roblox_r15_avatar_marketplace", params={"target_engine": "roblox_marketplace"})
    assert n_rig["status"] == "FAIL" and "RBX_MKT_R15_PART_OVER_LIMIT_DynamicHead" in finding_ids(n_rig)
    results.append({"test": "RBX_4_marketplace_r15_avatar", "passed": True})


def test_rbx5(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== RBX-5: ATTACHMENTS (AFT VS STRICT) & LAYERED CLOTHING CAGES ===")
    lc_builder = _builder_mat_helper() + """
bpy.ops.wm.read_factory_settings(use_empty=True)
arm_d = bpy.data.armatures.new("ARM_LC"); arm = bpy.data.objects.new("ARM_LC", arm_d)
bpy.context.scene.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
rb = arm_d.edit_bones.new("Root"); rb.head = (0,0,0); rb.tail = (0,0,0.1); rb.use_deform = False
tb = arm_d.edit_bones.new("UpperTorso"); tb.head = (0,0,0.9); tb.tail = (0,0,1.3); tb.parent = rb
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.mesh.primitive_cube_add(size=0.45, location=(0,0,1.1))
jk = bpy.context.active_object; jk.name = "SM_Cloth_Jacket"; add_clean_packed_mat(jk, "MAT_Jacket", 64, False)
mod = jk.modifiers.new("Armature", "ARMATURE"); mod.object = arm
jk.vertex_groups.new(name="UpperTorso").add([v.index for v in jk.data.vertices], 1.0, 'REPLACE')
bpy.ops.mesh.primitive_cube_add(size=0.42, location=(0,0,1.1)); bpy.context.active_object.name = "Jacket_InnerCage"
bpy.ops.mesh.primitive_cube_add(size=0.50, location=(0,0,1.1)); bpy.context.active_object.name = "Jacket_OuterCage"
att = bpy.data.objects.new("BodyFront_Att", None); bpy.context.scene.collection.objects.link(att)
"""
    pos_b = make_synthetic_blend(tmp_dir, "rbx5_pos", lc_builder, blender_exe)
    _, r_ins = run_skill_cli("inspect_rig_and_bounds", pos_b, blender_exe, profile="roblox_layered_clothing_marketplace")
    _, r_exp = run_skill_cli("audit_export_readiness", pos_b, blender_exe, profile="roblox_layered_clothing_marketplace", params={"target_engine": "roblox_marketplace"})
    assert r_ins["metrics"]["attachments_count"] == 1 and r_ins["metrics"]["cages"][0]["pair_complete"] is True
    assert r_exp["summary_counts"]["BLOCKER"] == 0 and r_exp["metrics"]["roblox"]["complete_cage_pairs"] == 1

    # Negative cage
    neg_cage = make_synthetic_blend(tmp_dir, "rbx5_neg_cage", lc_builder + '\nbpy.data.objects.remove(bpy.data.objects["Jacket_OuterCage"], do_unlink=True)\n', blender_exe)
    _, nc_exp = run_skill_cli("audit_export_readiness", neg_cage, blender_exe, profile="roblox_layered_clothing_marketplace", params={"target_engine": "roblox_marketplace"})
    assert nc_exp["status"] == "FAIL" and "EXP_RBX_MISSING_CAGE_PAIR" in finding_ids(nc_exp)

    # Marketplace rigid accessory missing Blender *_Att -> MAJOR by default (Studio AFT option), BLOCKER only if strict_blender_attachment=True
    no_att_b = make_synthetic_blend(
        tmp_dir,
        "rbx5_no_att",
        _builder_mat_helper()
        + """
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0,0,0.2))
cr = bpy.context.active_object; cr.name = "SM_Acc_Crown"; add_clean_packed_mat(cr, "MAT_Crown", 64, False)
""",
        blender_exe,
    )
    _, na_def = run_skill_cli("audit_export_readiness", no_att_b, blender_exe, profile="roblox_rigid_accessory_marketplace", params={"target_engine": "roblox_marketplace"})
    f_def = [f for f in na_def["findings"] if f["id"] == "EXP_RBX_MISSING_ATTACHMENT_EMPTY"]
    assert len(f_def) == 1 and f_def[0]["severity"] == "MAJOR" and na_def["summary_counts"]["BLOCKER"] == 0

    _, na_strict = run_skill_cli("audit_export_readiness", no_att_b, blender_exe, profile="roblox_rigid_accessory_marketplace", params={"target_engine": "roblox_marketplace", "strict_blender_attachment": True})
    assert na_strict["status"] == "FAIL" and "EXP_RBX_MISSING_ATTACHMENT_EMPTY" in finding_ids(na_strict)

    results.append({"test": "RBX_5_attachments_aft_and_cages", "passed": True})


def test_rbx6(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== RBX-6: ANIMATION TEMPORAL + SCALE F-CURVE & MULTI-ACTION ===")
    anim_setup = _builder_mat_helper() + """
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0,0,0.35))
ob = bpy.context.active_object; ob.name = "SM_AnimChar"; add_clean_packed_mat(ob, "MAT_Anim", 64, False)
arm_d = bpy.data.armatures.new("ARM_Anim"); arm = bpy.data.objects.new("ARM_Anim", arm_d)
bpy.context.scene.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
rb = arm_d.edit_bones.new("Root"); rb.head = (0,0,0); rb.tail = (0,0,0.1); rb.use_deform = False
fb = arm_d.edit_bones.new("LeftFoot"); fb.head = (0,0,0.2); fb.tail = (0,0,0.45); fb.parent = rb
bpy.ops.object.mode_set(mode='OBJECT')
mod = ob.modifiers.new("Armature", "ARMATURE"); mod.object = arm
ob.vertex_groups.new(name="LeftFoot").add([v.index for v in ob.data.vertices], 1.0, 'REPLACE')
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='POSE')
pb = arm.pose.bones["LeftFoot"]; arm.animation_data_create(); arm.animation_data.action = bpy.data.actions.new("AN_Idle")
for fr, zoff in ((1, 0.0), (10, 0.05), (20, 0.0)):
    bpy.context.scene.frame_set(fr); pb.location = (0.0, 0.0, zoff); pb.keyframe_insert("location", frame=fr)
bpy.ops.object.mode_set(mode='OBJECT')
"""
    neg_b = make_synthetic_blend(
        tmp_dir,
        "rbx6_neg",
        anim_setup
        + """
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='POSE')
pb = arm.pose.bones["LeftFoot"]
bpy.context.scene.frame_set(5); pb.location = (0,0,-0.35); pb.keyframe_insert("location", frame=5)
pb.scale = (1.2, 1.0, 1.0); pb.keyframe_insert("scale", frame=3)
bpy.ops.object.mode_set(mode='OBJECT')
extra = bpy.data.actions.new("AN_Attack"); extra.use_fake_user = True
""",
        blender_exe,
    )
    _, n_ani = run_skill_cli("audit_animation_temporal", neg_b, blender_exe, profile="roblox_hero_character", params={"frame_start": 1, "frame_end": 20, "floor_z": 0.0, "is_loop": True})
    _, n_exp = run_skill_cli("audit_export_readiness", neg_b, blender_exe, profile="roblox_hero_character", params={"target_engine": "roblox_experience"})
    assert n_ani["status"] == "FAIL" and n_exp["status"] == "FAIL"
    assert "EXP_SCALE_FCURVES_IN_ACTION" in finding_ids(n_exp) and "EXP_RBX_MULTI_ACTION_FBX_NOTE" in finding_ids(n_exp)
    results.append({"test": "RBX_6_animation_scale_and_multiaction", "passed": True})


def test_rbx7(tmp_dir: Path, results: list[dict]) -> None:
    print("\n=== RBX-7: ROBLOX QA GATE & PORTABLE EXPORT EVIDENCE ===")
    wd = tmp_dir / "qa_workdir"; wd.mkdir()
    res_dir = tmp_dir / "raw_res"; res_dir.mkdir()
    png_file = tmp_dir / "capture.png"; png_file.write_bytes(MINIMAL_PNG_BYTES)
    dummy_fbx = tmp_dir / "asset_export.fbx"; dummy_fbx.write_bytes(b"Kaydara FBX dummy")

    def write_res(fname: str, sid: str, mode: str, status: str, findings: list, metrics: dict, unverified: list | None = None) -> Path:
        p = res_dir / fname
        p.write_text(
            json.dumps(
                {
                    "schema_version": "1.0.0",
                    "script": sid,
                    "script_version": "1.2.0",
                    "mode": mode,
                    "status": status,
                    "summary_counts": {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0, "NOTE": 0},
                    "metrics": metrics,
                    "findings": findings,
                    "unverified": unverified or [],
                    "limitations": [],
                }
            ),
            encoding="utf-8",
        )
        return p

    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(wd), "--task-id", "rbx_exp", "--task-type", "static_prop", "--profile", "roblox_scenery_prop", "--engine", "roblox_experience"])
    r_src = write_res("src.json", "audit_source_model", "inspect", "PASS", [], {"total_triangles": 400})
    r_opt = write_res("opt.json", "audit_asset_optimization", "inspect", "PASS", [], {"total_triangles": 400})
    r_exp = write_res("exp.json", "audit_export_readiness", "inspect", "PARTIAL", [], {"export_maturity_ceiling": "PREPARED_FOR_EXPORT", "roblox": {"marketplace_mode": False, "complete_cage_pairs": 0}}, [{"id": "EXP_ENGINE_IMPORT_AND_RUNTIME_NOT_VERIFIED", "mandatory": True, "reason": "No Studio MCP"}])
    for stg, rp in ((1, r_src), (7, r_opt), (9, r_exp)):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(wd), "--task-id", "rbx_exp", "--stage", str(stg), "--result-json", str(rp)])
    for ang in ("front", "right", "three_quarter"):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-visual", "--workdir", str(wd), "--task-id", "rbx_exp", "--angle", ang, "--shading", "material", "--image", str(png_file)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-export-status", "--workdir", str(wd), "--task-id", "rbx_exp", "--maturity", "EXPORTED", "--artifact-path", str(dummy_fbx)])
    q1 = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(wd), "--task-id", "rbx_exp"], expect_codes=(1,)).stdout)
    assert q1["verdict"] == "PARTIAL" and any(u["id"] == "QA_ENGINE_VALIDATION_NOT_EXECUTED" for u in q1["unverified"])

    # Attempt forging VALIDATED_IN_ENGINE without file -> exit 2
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-export-status", "--workdir", str(wd), "--task-id", "rbx_exp", "--maturity", "VALIDATED_IN_ENGINE", "--evidence-file", str(tmp_dir / "missing_studio.log")], expect_codes=(2,))

    # Verify contradiction detector catches bypassed Root bone / missing cage pair
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(wd), "--task-id", "rbx_contra", "--task-type", "layered_clothing_asset", "--profile", "roblox_layered_clothing_marketplace", "--engine", "roblox_marketplace"])
    c_rig = write_res("c_rig.json", "audit_rig_and_weights", "inspect", "PASS", [], {"root_bone_weighted_verts": 8, "unweighted_vertices": 0, "vertices_over_max_influences": 0})
    c_def = write_res("c_def.json", "audit_deformation", "inspect", "PASS", [], {"worst_edge_stretch": 1.1, "blocker_frames": 0})
    c_ins = write_res("c_ins.json", "inspect_rig_and_bounds", "inspect", "PASS", [], {})
    c_clr = write_res("c_clr.json", "check_mesh_clearance", "inspect", "PASS", [], {"frames": []})
    c_opt = write_res("c_opt.json", "audit_asset_optimization", "inspect", "PASS", [], {"total_triangles": 5200})
    c_exp = write_res("c_exp.json", "audit_export_readiness", "inspect", "PASS", [], {"roblox": {"complete_cage_pairs": 0}})
    for stg, rp in ((1, r_src), (3, c_rig), (4, c_def), (5, c_ins), (5, c_clr), (7, c_opt), (9, c_exp)):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(wd), "--task-id", "rbx_contra", "--stage", str(stg), "--result-json", str(rp)])
    q2 = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(wd), "--task-id", "rbx_contra"], expect_codes=(2,)).stdout)
    assert q2["verdict"] == "FAIL" and "CONTRADICTION_ROBLOX_PLATFORM_LIMIT_BYPASS" in {c["id"] for c in q2["contradictions"]}
    results.append({"test": "RBX_7_qa_gate_and_export_maturity", "passed": True})


def main() -> int:
    parser = argparse.ArgumentParser(description="Portable Roblox integration suite for Blender Skills.")
    parser.add_argument("--blender-exe", default=None)
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--only", default="", help="Comma-separated subset: static,rbx1,rbx2,rbx3,rbx4,rbx5,rbx6,rbx7")
    args = parser.parse_args()

    all_targets = ["static", "rbx1", "rbx2", "rbx3", "rbx4", "rbx5", "rbx6", "rbx7"]
    if args.static_only:
        targets = ["static"]
    elif args.only:
        targets = [t.strip() for t in args.only.split(",") if t.strip()]
        invalid = [t for t in targets if t not in all_targets]
        if invalid:
            print(f"Invalid --only targets: {invalid}. Valid: {all_targets}", file=sys.stderr)
            return 2
    else:
        targets = all_targets

    needs_blender = any(t in ("rbx1", "rbx2", "rbx3", "rbx4", "rbx5", "rbx6") for t in targets)
    blender_exe = resolve_blender_exe(args.blender_exe) if needs_blender else ""
    results: list[dict] = []

    try:
        if "static" in targets:
            test_static(results)
        with tempfile.TemporaryDirectory(prefix="rbx_qa_") as td:
            tmp_dir = Path(td)
            if "rbx1" in targets:
                test_rbx1(tmp_dir, blender_exe, results)
            if "rbx2" in targets:
                test_rbx2(tmp_dir, blender_exe, results)
            if "rbx3" in targets:
                test_rbx3(tmp_dir, blender_exe, results)
            if "rbx4" in targets:
                test_rbx4(tmp_dir, blender_exe, results)
            if "rbx5" in targets:
                test_rbx5(tmp_dir, blender_exe, results)
            if "rbx6" in targets:
                test_rbx6(tmp_dir, blender_exe, results)
            if "rbx7" in targets:
                test_rbx7(tmp_dir, results)

        print(json.dumps({"ok": True, "targets": targets, "passed_count": len(results), "results": results}, indent=2))
        return 0
    except Exception as exc:
        traceback.print_exc()
        print(json.dumps({"ok": False, "targets": targets, "partial_results": results, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
