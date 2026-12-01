#!/usr/bin/env python3
"""Portable, dynamic regression test suite for the Blender Skills pipeline.

Zero hardcoded user paths, machine directories, or fixed skill/file/junction counts.
Supports targeted test execution via `--static-only` or `--only suite_a,suite_f,...`.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
import py_compile
import re
import sys
import tempfile
import traceback
from pathlib import Path
import subprocess

SKILLS_ROOT = Path(__file__).resolve().parents[3]
PREPARE_SCRIPT = SKILLS_ROOT / "blender-director" / "scripts" / "prepare_mcp_script.py"
STATE_SCRIPT = SKILLS_ROOT / "blender-director" / "scripts" / "pipeline_state.py"
QA_SCRIPT = SKILLS_ROOT / "qa-review" / "scripts" / "run_qa_gate.py"
PROFILES_PATH = SKILLS_ROOT / "references" / "pipeline" / "profiles.json"

CORE_SKILLS = [
    "blender-director",
    "rigging",
    "accessory-fitting",
    "animation",
    "asset-optimization",
    "qa-review",
    "export-pipeline",
    "unity-export",
    "godot-export",
    "unreal-export",
    "roblox-export",
]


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
        raise FileNotFoundError("Blender executable not found via --blender-exe, BLENDER_EXE, PATH, or standard install paths.")
    return exe


def discover_skills(skills_root: Path, excludes: list[str]) -> list[Path]:
    out = []
    for p in sorted(skills_root.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_dir() or p.name.startswith(".") or p.name in excludes:
            continue
        if (p / "SKILL.md").is_file():
            out.append(p)
    return out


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
    save_path: Path | None = None,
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
        pfile = blend_path.parent / f"params_{script_id}_{abs(hash(json.dumps(params, sort_keys=True)))}.json"
        pfile.write_text(json.dumps(params), encoding="utf-8")
        cmd.extend(["--params-file", str(pfile)])
    if save_path is not None:
        cmd.extend(["--save-result", str(save_path)])
    proc = run_cmd(cmd, expect_codes)
    return proc.returncode, json.loads(proc.stdout)


def test_static(results: list[dict], skills_manifest: str | None = None, claude_skills_dir: str | None = None) -> None:
    print("\n=== CORE STATIC, PORTABILITY & DYNAMIC CATALOG TESTS ===")
    prep_mod = _load_prepare_module()
    reg = prep_mod.SCRIPT_REGISTRY

    # 1. Dynamic Python syntax + AST verification across all registered & orchestration scripts
    required_py = [
        SKILLS_ROOT / "references" / "pipeline" / "blender_common_helpers.py",
        PREPARE_SCRIPT,
        STATE_SCRIPT,
        QA_SCRIPT,
    ] + [SKILLS_ROOT / meta["path"] for meta in reg.values()]
    for req_p in required_py:
        assert req_p.is_file(), f"Missing required pipeline script: {req_p}"

    all_py = sorted(SKILLS_ROOT.rglob("*.py"))
    with tempfile.TemporaryDirectory(prefix="core_pyc_") as td:
        td_p = Path(td)
        for pf in all_py:
            py_compile.compile(str(pf), cfile=str(td_p / (pf.name + "c")), doraise=True)
            ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))
    results.append({"test": "static_py_compile_and_ast", "passed": True, "py_files_checked": len(all_py)})

    # 2. Safe Mode check across every script in SCRIPT_REGISTRY
    proc = run_cmd([sys.executable, "-B", str(PREPARE_SCRIPT), "--action", "check-safe-mode"], (0,))
    sm_data = json.loads(proc.stdout)
    assert sm_data["ok"] is True and sm_data["checked_scripts"] == len(reg)
    results.append({"test": "static_safe_mode_ast", "passed": True, "checked_scripts": sm_data["checked_scripts"]})

    # 3. Dynamic skills discovery & YAML frontmatter validation
    excludes = ["references"]
    manifest_p = Path(skills_manifest) if skills_manifest else (Path.home() / ".gemini" / "config" / "skills.json")
    if manifest_p.is_file():
        mdata = json.loads(manifest_p.read_text(encoding="utf-8"))
        matched_entry = False
        for ent in mdata.get("entries", []):
            if Path(ent.get("path", "")).resolve() == SKILLS_ROOT.resolve():
                matched_entry = True
                excludes = list(ent.get("exclude", excludes))
                assert "references" in excludes, "references/ directory must be excluded in skills.json"
        if skills_manifest:
            assert matched_entry, f"Explicit --skills-manifest {manifest_p} does not register {SKILLS_ROOT}"

    skill_dirs = discover_skills(SKILLS_ROOT, excludes)
    skill_names = {d.name for d in skill_dirs}
    for req_s in CORE_SKILLS:
        assert req_s in skill_names, f"Core skill missing from catalog: {req_s}"

    for sd in skill_dirs:
        txt = (sd / "SKILL.md").read_text(encoding="utf-8")
        assert txt.startswith("---\n"), f"{sd / 'SKILL.md'} missing YAML frontmatter start"
        end_idx = txt.find("\n---\n", 4)
        if end_idx == -1:
            end_idx = txt.find("\n---\r\n", 4)
        assert end_idx != -1, f"{sd / 'SKILL.md'} missing YAML frontmatter close"
        fm = txt[4:end_idx]
        assert "name:" in fm and "description:" in fm, f"{sd / 'SKILL.md'} missing name or description"

    profiles_data = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    assert len(profiles_data.get("asset_profiles", {})) >= 9
    assert len(profiles_data.get("task_types", {})) >= 7
    assert len(profiles_data.get("engine_profiles", {})) >= 5
    results.append({"test": "static_dynamic_catalog_and_profiles", "passed": True, "skills_discovered": len(skill_dirs)})

    # 4. Dynamic link/junction verification when checking an active linked installation or explicit --claude-skills-dir
    claude_dir = Path(claude_skills_dir) if claude_skills_dir else (Path.home() / ".claude" / "skills")
    should_check_claude = bool(claude_skills_dir) or (
        SKILLS_ROOT.resolve() == (Path.home() / ".agents" / "skills").resolve() and claude_dir.is_dir()
    )
    if should_check_claude:
        assert claude_dir.is_dir(), f"Claude skills directory not found: {claude_dir}"
        for sd in skill_dirs:
            link_p = claude_dir / sd.name
            assert link_p.exists(), f"Skill '{sd.name}' missing in {claude_dir}"
            assert link_p.resolve() == sd.resolve(), f"Link target mismatch for '{sd.name}': {link_p.resolve()} != {sd.resolve()}"
        results.append({"test": "static_dynamic_claude_junctions", "passed": True, "verified_links": len(skill_dirs)})

    # 5. Relative markdown path checks across core skills & references
    md_files = [SKILLS_ROOT / sk / "SKILL.md" for sk in CORE_SKILLS] + [
        SKILLS_ROOT / "qa-review" / "references" / "qa-verdict-template.md",
        SKILLS_ROOT / "references" / "asset-pipeline.md",
        SKILLS_ROOT / "references" / "validation-checklist.md",
        SKILLS_ROOT / "references" / "naming-conventions.md",
        SKILLS_ROOT / "references" / "polycount-budgets.md",
    ]
    all_skill_filenames = {p.name for p in SKILLS_ROOT.rglob("*") if p.is_file()}
    checked_links = 0
    for mf in md_files:
        txt = mf.read_text(encoding="utf-8")
        for m in re.finditer(r"`([A-Za-z0-9_.\-/]+\.(?:py|md|json))`", txt):
            rel = m.group(1)
            if "*" in rel or rel.startswith(("AN_", "SM_", "T_")) or rel in (
                "mcp_config.json",
                "manifest.json",
                "state.json",
                "qa_report.json",
                "qa_report.md",
                "scene.blend",
                "asset_export.fbx",
            ):
                continue
            if "/" in rel:
                cand = (mf.parent / rel).resolve()
                cand2 = (SKILLS_ROOT / rel).resolve()
                assert cand.exists() or cand2.exists(), f"Broken relative path `{rel}` in {mf}"
            else:
                assert rel in all_skill_filenames, f"Referenced file `{rel}` in {mf} missing under skills root"
            checked_links += 1
    results.append({"test": "static_relative_links", "passed": True, "checked_links": checked_links})

    # 6. Portability & cleanliness check (0 hardcoded Windows drive letters, 0 local user/home paths, 0 __pycache__)
    win_drive_rx = re.compile(r"(?<![A-Za-z])[A-Za-z]:" + chr(92) + chr(92))
    bad_path_tokens = ["/" + "Users/", "/" + "home/", "C:/" + "Users/"]
    portability_hits = []
    for fpath in SKILLS_ROOT.rglob("*"):
        rel_parts = fpath.relative_to(SKILLS_ROOT).parts
        if any(part.startswith(".") for part in rel_parts):
            continue
        if fpath.is_file() and fpath.suffix.lower() in (".md", ".py", ".json", ".txt"):
            content = fpath.read_text(encoding="utf-8", errors="ignore")
            if win_drive_rx.search(content):
                portability_hits.append((str(fpath.relative_to(SKILLS_ROOT)), "windows_drive_literal"))
            for tok in bad_path_tokens:
                if tok.lower() in content.lower():
                    portability_hits.append((str(fpath.relative_to(SKILLS_ROOT)), tok))
    assert not portability_hits, f"Non-portable path literals detected: {portability_hits}"

    pycaches = [str(p) for p in SKILLS_ROOT.rglob("__pycache__") if p.is_dir()]
    assert not pycaches, f"__pycache__ directories detected under skills root: {pycaches}"
    results.append({"test": "static_portability_and_no_pycache", "passed": True})


def test_suite_a(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== SUITE A: audit_source_model (+ / -) ===")
    b_pos = make_synthetic_blend(
        tmp_dir,
        "a_pos",
        """
import bpy, bmesh
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new("SM_CleanBody")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.4; v.co.y *= 0.3; v.co.z = (v.co.z + 0.5) * 1.8
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
uv_lay = bm.loops.layers.uv.new("UVMap")
for f in bm.faces:
    for li, loop in enumerate(f.loops):
        loop[uv_lay].uv = (0.1 + 0.8*(li in (1,2)), 0.1 + 0.8*(li in (2,3)))
bm.to_mesh(mesh); bm.free()
obj = bpy.data.objects.new("SM_CleanBody", mesh)
bpy.context.scene.collection.objects.link(obj)
mat = bpy.data.materials.new("MAT_Clean")
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
img_a = bpy.data.images.new("char_Albedo.png", 64, 64); img_a.pack()
img_n = bpy.data.images.new("char_Normal.png", 64, 64); img_n.colorspace_settings.name = "Non-Color"; img_n.pack()
ta = mat.node_tree.nodes.new("ShaderNodeTexImage"); ta.image = img_a
tn = mat.node_tree.nodes.new("ShaderNodeTexImage"); tn.image = img_n
nm = mat.node_tree.nodes.new("ShaderNodeNormalMap")
mat.node_tree.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])
mat.node_tree.links.new(tn.outputs["Color"], nm.inputs["Color"])
mat.node_tree.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
obj.data.materials.append(mat)
""",
        blender_exe,
    )
    rc, rep_pos = run_skill_cli(
        "audit_source_model",
        b_pos,
        blender_exe,
        profile="pc_hero_character",
        params={"target_meshes": ["SM_CleanBody"], "thresholds": {"polycount": {"ideal_min": 10}}},
    )
    assert rep_pos["status"] == "PASS" and rc == 0, rep_pos

    b_neg = make_synthetic_blend(
        tmp_dir,
        "a_neg",
        """
import bpy, bmesh
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new("SM_BrokenBody")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 0.4; v.co.y *= 0.3; v.co.z = (v.co.z + 0.5) * 1.8
bm.faces.ensure_lookup_table()
bm.faces.remove(bm.faces[0])
ng_vs = [bm.verts.new((0.1, 0.2, 0.5)), bm.verts.new((0.2, 0.2, 0.5)), bm.verts.new((0.25, 0.25, 0.5)), bm.verts.new((0.15, 0.3, 0.5)), bm.verts.new((0.05, 0.25, 0.5))]
bm.faces.new(ng_vs)
d1 = bm.verts.new((0.0, 0.0, 0.9)); d2 = bm.verts.new((0.00001, 0.0, 0.9)); d3 = bm.verts.new((0.0, 0.0, 0.9))
bm.faces.new([d1, d2, d3])
r1 = bmesh.ops.create_cube(bm, size=0.01)
for v in r1["verts"]: v.co += Vector((-0.5, 0.0, 0.9))
r2 = bmesh.ops.create_cube(bm, size=0.01)
for v in r2["verts"]: v.co += Vector((-0.5, 0.02, 0.9))
bm.edges.new([r1["verts"][0], r2["verts"][0]])
bm.loops.layers.uv.new("UVMap")
bm.to_mesh(mesh); bm.free()
obj = bpy.data.objects.new("SM_BrokenBody", mesh)
obj.scale = (1.25, 1.0, 1.0)
bpy.context.scene.collection.objects.link(obj)
mat = bpy.data.materials.new("MAT_Broken")
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
img_m = bpy.data.images.new("broken_Metallic.png", 64, 64); img_m.pack()
img_ao = bpy.data.images.new("broken_AO.png", 64, 64); img_ao.pack()
tm = mat.node_tree.nodes.new("ShaderNodeTexImage"); tm.image = img_m
tao = mat.node_tree.nodes.new("ShaderNodeTexImage"); tao.image = img_ao
mat.node_tree.links.new(tm.outputs["Color"], bsdf.inputs.get("Specular IOR Level"))
obj.data.materials.append(mat)
""",
        blender_exe,
    )
    rc_n, rep_neg = run_skill_cli(
        "audit_source_model",
        b_neg,
        blender_exe,
        profile="pc_hero_character",
        params={
            "target_meshes": ["SM_BrokenBody"],
            "check_fused_regions": [
                {"name": "Digits", "bbox_min": [-0.6, -0.05, 0.85], "bbox_max": [-0.4, 0.05, 0.95], "split_axis": "Y", "expected_segments": 2, "min_gap_mm": 3.0}
            ],
        },
        expect_codes=(2,),
    )
    fids = {f["id"] for f in rep_neg["findings"]}
    assert rc_n == 2 and "SRC_FUSED_APPENDAGE_Digits" in fids and "SRC_METALLIC_IN_SPECULAR_MAT_Broken" in fids
    results.append({"test": "suite_a_source_model", "passed": True})


def test_suite_b(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== SUITE B: audit_rig_and_weights & audit_deformation ===")
    b_pos = make_synthetic_blend(
        tmp_dir,
        "b_pos",
        """
import bpy, bmesh
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("SM_LimbPos")
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts: v.co.x *= 0.25; v.co.y *= 0.25; v.co.z = (v.co.z + 0.5) * 1.0
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
bm.to_mesh(me); bm.free()
m_obj = bpy.data.objects.new("SM_LimbPos", me); bpy.context.scene.collection.objects.link(m_obj)
arm_d = bpy.data.armatures.new("ARM_Pos"); arm_o = bpy.data.objects.new("ARM_Pos", arm_d)
bpy.context.scene.collection.objects.link(arm_o); bpy.context.view_layer.objects.active = arm_o
bpy.ops.object.mode_set(mode="EDIT")
b1 = arm_d.edit_bones.new("LeftUpperArm"); b1.head = (0,0,0.05); b1.tail = (0,0,0.50); b1.use_deform = True
b2 = arm_d.edit_bones.new("LeftLowerArm"); b2.head = (0,0,0.50); b2.tail = (0,0,0.95); b2.parent = b1; b2.use_deform = True
b_ik = arm_d.edit_bones.new("IK_Target"); b_ik.head = (0,-0.2,0.95); b_ik.tail = (0,-0.2,1.0); b_ik.use_deform = False
b_pole = arm_d.edit_bones.new("IK_Pole"); b_pole.head = (0,0.2,0.50); b_pole.tail = (0,0.2,0.55); b_pole.use_deform = False
bpy.ops.object.mode_set(mode="OBJECT")
con = arm_o.pose.bones["LeftLowerArm"].constraints.new("IK")
con.target = arm_o; con.subtarget = "IK_Target"; con.chain_count = 2; con.pole_target = arm_o; con.pole_subtarget = "IK_Pole"
vg1 = m_obj.vertex_groups.new(name="LeftUpperArm"); vg2 = m_obj.vertex_groups.new(name="LeftLowerArm")
for v in me.vertices:
    t = max(0.0, min(1.0, (v.co.z - 0.15) / 0.70))
    vg1.add([v.index], 1.0 - t, "REPLACE"); vg2.add([v.index], t, "REPLACE")
mod = m_obj.modifiers.new("Armature", "ARMATURE"); mod.object = arm_o
arm_o.pose.bones["IK_Target"].location = (0,0,0); arm_o.pose.bones["IK_Target"].keyframe_insert("location", frame=1)
arm_o.pose.bones["IK_Target"].location = (0,0.12,-0.05); arm_o.pose.bones["IK_Target"].keyframe_insert("location", frame=10)
""",
        blender_exe,
    )
    rc_r, _ = run_skill_cli("audit_rig_and_weights", b_pos, blender_exe, profile="pc_hero_character", params={"armature_name": "ARM_Pos", "mesh_name": "SM_LimbPos"})
    rc_d, _ = run_skill_cli("audit_deformation", b_pos, blender_exe, profile="pc_hero_character", params={"armature_name": "ARM_Pos", "mesh_name": "SM_LimbPos", "test_frames": [1, 10]})
    assert rc_r == 0 and rc_d == 0
    results.append({"test": "suite_b_rig_and_deformation", "passed": True})


def test_suite_c(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== SUITE C: accessory-fitting scripts ===")
    b_fit = make_synthetic_blend(
        tmp_dir,
        "c_fit",
        """
import bpy, bmesh
bpy.ops.wm.read_factory_settings(use_empty=True)
me_b = bpy.data.meshes.new("SM_HandBody"); bm = bmesh.new(); r1 = bmesh.ops.create_cube(bm, size=1.0)
for v in r1["verts"]: v.co.x *= 0.04; v.co.y = (v.co.y * 0.01) - 0.022; v.co.z = (v.co.z + 0.5) * 0.08
bm.to_mesh(me_b); bm.free()
b_obj = bpy.data.objects.new("SM_HandBody", me_b); bpy.context.scene.collection.objects.link(b_obj)
arm_d = bpy.data.armatures.new("ARM_Fit"); arm_o = bpy.data.objects.new("ARM_Fit", arm_d)
bpy.context.scene.collection.objects.link(arm_o); bpy.context.view_layer.objects.active = arm_o
bpy.ops.object.mode_set(mode="EDIT")
hb = arm_d.edit_bones.new("RightHand"); hb.head = (0,0,0); hb.tail = (0,0,0.06); hb.use_deform = True
bpy.ops.object.mode_set(mode="OBJECT")
vg = b_obj.vertex_groups.new(name="RightHand"); vg.add(list(range(len(me_b.vertices))), 1.0, "REPLACE")
mod = b_obj.modifiers.new("Armature", "ARMATURE"); mod.object = arm_o
me_a = bpy.data.meshes.new("SM_HandleGood"); bma = bmesh.new(); bmesh.ops.create_cube(bma, size=1.0)
for v in bma.verts: v.co.x *= 0.04; v.co.y = (v.co.y * 0.02) - 0.0385; v.co.z = (v.co.z + 0.5) * 0.08
bma.to_mesh(me_a); bma.free()
a_good = bpy.data.objects.new("SM_HandleGood", me_a); bpy.context.scene.collection.objects.link(a_good)
acc_group = a_good.vertex_groups.new(name="RightHand")
acc_group.add(list(range(len(me_a.vertices))), 1.0, "REPLACE")
acc_mod = a_good.modifiers.new("Armature", "ARMATURE")
acc_mod.object = arm_o
hand = arm_o.pose.bones["RightHand"]
hand.rotation_mode = "XYZ"
hand.keyframe_insert("rotation_euler", frame=1)
hand.rotation_euler.z = 0.5
hand.keyframe_insert("rotation_euler", frame=10)
""",
        blender_exe,
    )
    reg_cfg = [{"name": "HandContact", "vgroup_prefixes": ["RightHand"], "expected_contact": True, "expected_max_mm": 3.0, "min_coverage_pct": 35.0, "max_median_mm": 5.0, "max_allowed_overlap": 0}]
    params = {
        "target_body_name": "SM_HandBody",
        "accessory_names": ["SM_HandleGood"],
        "test_frames": [1, 10],
        "contact_regions": reg_cfg,
    }
    rc_c, rep_c = run_skill_cli("check_mesh_clearance", b_fit, blender_exe, profile="pc_hero_character", params=params)
    assert rc_c == 0 and rep_c["status"] == "PASS", rep_c
    assert [frame["frame"] for frame in rep_c["metrics"]["frames"]] == [1, 10]
    assert all(frame["regions"][0]["classification"] == "EXPECTED_CONTACT_OK"
               for frame in rep_c["metrics"]["frames"])

    rc_static, rep_static = run_skill_cli(
        "check_mesh_clearance", b_fit, blender_exe, profile="pc_hero_character",
        params={**params, "test_frames": [1]},
    )
    assert rc_static == 1 and rep_static["status"] == "PARTIAL", rep_static
    assert [item["id"] for item in rep_static["unverified"] if item["mandatory"]] == ["FIT_STATIC_SINGLE_POSE_ONLY"]
    results.append({"test": "suite_c_accessory_fitting", "passed": True})


def test_suite_d(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== SUITE D: audit_animation_temporal ===")
    b_pos = make_synthetic_blend(
        tmp_dir,
        "d_pos",
        """
import bpy, bmesh
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("SM_BodyAnim"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts: v.co.x *= 0.3; v.co.y *= 0.2; v.co.z = v.co.z + 0.5
bm.to_mesh(me); bm.free()
b_obj = bpy.data.objects.new("SM_BodyAnim", me); bpy.context.scene.collection.objects.link(b_obj)
arm_d = bpy.data.armatures.new("ARM_Anim"); arm_o = bpy.data.objects.new("ARM_Anim", arm_d)
bpy.context.scene.collection.objects.link(arm_o); bpy.context.view_layer.objects.active = arm_o
bpy.ops.object.mode_set(mode="EDIT")
hb = arm_d.edit_bones.new("Hips"); hb.head = (0,0,0.5); hb.tail = (0,0,0.8); hb.use_deform = True
bpy.ops.object.mode_set(mode="OBJECT")
vg = b_obj.vertex_groups.new(name="Hips"); vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
m = b_obj.modifiers.new("Armature", "ARMATURE"); m.object = arm_o
pb = arm_o.pose.bones["Hips"]; pb.rotation_mode = "XYZ"
pb.rotation_euler = (0,0,0); pb.keyframe_insert("rotation_euler", frame=1)
pb.rotation_euler = (0,0,0); pb.keyframe_insert("rotation_euler", frame=10)
""",
        blender_exe,
    )
    rc_d, rep_d = run_skill_cli("audit_animation_temporal", b_pos, blender_exe, profile="pc_hero_character", params={"armature_name": "ARM_Anim", "body_mesh_name": "SM_BodyAnim", "frame_start": 1, "frame_end": 10, "is_loop": True})
    assert rc_d == 0 and rep_d["status"] == "PASS"
    results.append({"test": "suite_d_animation_temporal", "passed": True})


def test_suite_e(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== SUITE E: audit_asset_optimization & audit_export_readiness ===")
    b_opt = make_synthetic_blend(
        tmp_dir,
        "e_opt",
        """
import bpy, bmesh
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("SM_DenseHero"); bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=6, radius=0.9)
bmesh.ops.create_icosphere(bm, subdivisions=6, radius=0.5)
bmesh.ops.create_icosphere(bm, subdivisions=6, radius=0.3)
bm.to_mesh(me); bm.free()
obj = bpy.data.objects.new("SM_DenseHero", me); bpy.context.scene.collection.objects.link(obj)
""",
        blender_exe,
    )
    rc_mob, rep_mob = run_skill_cli("audit_asset_optimization", b_opt, blender_exe, profile="mobile_hero_character", params={"check_lods": False, "check_collision": False}, expect_codes=(2,))
    assert rc_mob == 2 and "OPT_POLYCOUNT_BLOCKER" in {f["id"] for f in rep_mob["findings"]}
    rc_exp, rep_exp = run_skill_cli("audit_export_readiness", b_opt, blender_exe, params={"target_engine": "unity_humanoid"}, expect_codes=(1,))
    assert rc_exp == 1 and rep_exp["status"] == "PARTIAL"
    results.append({"test": "suite_e_opt_and_export", "passed": True})


def test_suite_f(tmp_dir: Path, results: list[dict]) -> None:
    print("\n=== SUITE F: portable pipeline_state & run_qa_gate ===")
    workdir = tmp_dir / "portable_project"
    workdir.mkdir(parents=True, exist_ok=True)
    png_file = tmp_dir / "dummy_view.png"
    png_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    engine_ev = tmp_dir / "unity_validation.log"
    engine_ev.write_text("Unity Play mode + Avatar Retargeting + Materials OK", encoding="utf-8")

    def write_res(fname: str, script_id: str, mode: str, status: str, findings: list, metrics: dict) -> Path:
        p = tmp_dir / fname
        counts = {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0, "NOTE": 0}
        for fnd in findings:
            counts[fnd["severity"]] += 1
        data = {
            "schema_version": "1.0.0",
            "script": script_id,
            "script_version": "1.0.0",
            "mode": mode,
            "blender_version": [5, 3, 0],
            "params_used": {},
            "status": status,
            "summary_counts": counts,
            "metrics": metrics,
            "findings": findings,
            "unverified": [],
            "limitations": [],
            "provenance": {"script_sha256": "deadbeef" * 8},
        }
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return p

    # F1: Blocker blocks advance-gate and forces QA FAIL
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "t_gate", "--task-type", "character_rig_with_accessories", "--profile", "pc_hero_character", "--engine", "blend_only"])
    bad_src = write_res("f1_bad.json", "audit_source_model", "inspect", "FAIL", [{"id": "SRC_BAD", "severity": "BLOCKER", "category": "geometric", "message": "Broken"}], {})
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_gate", "--stage", "1", "--result-json", str(bad_src)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "advance-gate", "--workdir", str(workdir), "--task-id", "t_gate", "--stage", "1"], expect_codes=(2,))
    assert json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_gate"], expect_codes=(2,)).stdout)["verdict"] == "FAIL"

    # F2: Complete static_prop targeting blend_only -> PASS (exit 0), verify zero host source_path leak
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "t_pass", "--task-type", "static_prop", "--profile", "hero_weapon_prop", "--engine", "blend_only"])
    p_src = write_res("p_src.json", "audit_source_model", "inspect", "PASS", [], {"total_triangles": 12000})
    p_opt = write_res("p_opt.json", "audit_asset_optimization", "inspect", "PASS", [], {"total_triangles": 12000})
    p_exp = write_res("p_exp.json", "audit_export_readiness", "inspect", "PASS", [], {"export_maturity_ceiling": "PREPARED_FOR_EXPORT"})
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_pass", "--stage", "1", "--result-json", str(p_src)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_pass", "--stage", "7", "--result-json", str(p_opt)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_pass", "--stage", "9", "--result-json", str(p_exp)])
    for ang in ("front", "right", "three_quarter"):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-visual", "--workdir", str(workdir), "--task-id", "t_pass", "--angle", ang, "--shading", "material", "--image", str(png_file), "--notes", "Verified silhouette and materials"])
    q_pass = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_pass"], expect_codes=(0,)).stdout)
    assert q_pass["verdict"] == "PASS" and q_pass["visual_evidence_inspected"] == 3
    st_json = json.loads((workdir / ".blender_pipeline" / "t_pass" / "state.json").read_text(encoding="utf-8"))
    assert "source_path" not in st_json["visual_evidence"][0] and st_json["visual_evidence"][0]["source_name"] == "dummy_view.png"

    # F3: Portable evidence_file copy into evidence/ works with run_qa_gate
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "t_eng", "--task-type", "static_prop", "--profile", "hero_weapon_prop", "--engine", "unity_generic"])
    for stg, rp in ((1, p_src), (7, p_opt), (9, p_exp)):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_eng", "--stage", str(stg), "--result-json", str(rp)])
    for ang in ("front", "right", "three_quarter"):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-visual", "--workdir", str(workdir), "--task-id", "t_eng", "--angle", ang, "--shading", "material", "--image", str(png_file), "--inspected"])
    dummy_fbx = tmp_dir / "hero_prop.fbx"
    dummy_fbx.write_bytes(b"Kaydara FBX Binary  \x00")
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-export-status", "--workdir", str(workdir), "--task-id", "t_eng", "--maturity", "EXPORTED", "--artifact-path", str(dummy_fbx)], expect_codes=(0,))
    rec_out = json.loads(
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-export-status", "--workdir", str(workdir), "--task-id", "t_eng", "--maturity", "VALIDATED_IN_ENGINE", "--evidence-file", str(engine_ev)], expect_codes=(0,)).stdout
    )
    assert rec_out["record"]["evidence_file"].startswith("evidence/export_validated_in_engine_")
    engine_ev.unlink()  # Delete original outside workdir; relative evidence copy must still resolve!
    q_eng = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_eng"], expect_codes=(0,)).stdout)
    assert q_eng["verdict"] == "PASS"

    # F4: Stage gates block out-of-order advance and PARTIAL results
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "t_hard", "--task-type", "static_prop", "--profile", "hero_weapon_prop", "--engine", "unity_generic"])
    p_part = write_res("p_part.json", "audit_source_model", "inspect", "PARTIAL", [], {})
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "1", "--result-json", str(p_part)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "advance-gate", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "1"], expect_codes=(2,))
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "7", "--result-json", str(p_opt)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "advance-gate", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "7"], expect_codes=(2,))

    # F5: Re-recording upstream stage invalidates downstream stage results and QA verdict
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "1", "--result-json", str(p_src)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "advance-gate", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "1"], expect_codes=(0,))
    st_hard = json.loads((workdir / ".blender_pipeline" / "t_hard" / "state.json").read_text(encoding="utf-8"))
    assert "audit_asset_optimization" not in st_hard["latest_results"]
    assert st_hard["stages"]["7"]["status"] == "PENDING"

    # F6 & F7: Pre-export QA passes before stage 9, while final QA requires stage 9 + engine validation
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "advance-gate", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "2"], expect_codes=(0,))
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "7", "--result-json", str(p_opt)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "advance-gate", "--workdir", str(workdir), "--task-id", "t_hard", "--stage", "7"], expect_codes=(0,))
    for ang in ("front", "right", "three_quarter"):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-visual", "--workdir", str(workdir), "--task-id", "t_hard", "--angle", ang, "--shading", "material", "--image", str(png_file), "--inspected"])
    q_pre = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_hard", "--phase", "pre_export"], expect_codes=(0,)).stdout)
    assert q_pre["verdict"] == "PASS" and q_pre["qa_phase"] == "pre_export"
    q_fin = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_hard", "--phase", "final"], expect_codes=(1,)).stdout)
    assert q_fin["verdict"] == "PARTIAL"

    # F8: Visual freshness check detects stale screenshots recorded before a newer script run
    st_hard_p = workdir / ".blender_pipeline" / "t_hard" / "state.json"
    st_hard = json.loads(st_hard_p.read_text(encoding="utf-8"))
    st_hard["visual_evidence"][0]["recorded_at"] = "2000-01-01T00:00:00+00:00"
    st_hard_p.write_text(json.dumps(st_hard, indent=2), encoding="utf-8")
    q_stale = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_hard", "--phase", "pre_export"], expect_codes=(1,)).stdout)
    assert any(uv["id"].startswith("QA_VISUAL_EVIDENCE_STALE_") for uv in q_stale["unverified"])

    # F9: Tampered result JSON is caught by SHA-256 integrity verification
    res_p = workdir / ".blender_pipeline" / "t_hard" / "results" / "stage1_audit_source_model.json"
    res_p.write_text(res_p.read_text(encoding="utf-8") + " ", encoding="utf-8")
    q_tamper = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_hard", "--phase", "pre_export"], expect_codes=(2,)).stdout)
    assert any(iss["id"] == "QA_RESULT_INTEGRITY_MISMATCH_audit_source_model" for iss in q_tamper["issues"])

    # F10: Export maturity blocks regression and blocks EXPORTED when audit_export_readiness fails
    p_exp_fail = write_res("p_exp_fail.json", "audit_export_readiness", "inspect", "FAIL", [{"id": "EXP_BAD", "severity": "BLOCKER", "category": "structural", "message": "Bad export"}], {})
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_eng", "--stage", "9", "--result-json", str(p_exp_fail)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-export-status", "--workdir", str(workdir), "--task-id", "t_eng", "--maturity", "EXPORTED", "--artifact-path", str(png_file)], expect_codes=(2,))

    # F11: Path traversal task_id is rejected
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "../escape", "--task-type", "static_prop", "--profile", "hero_weapon_prop"], expect_codes=(2,))
    run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "../escape"], expect_codes=(2,))

    # F12: Working asset modification invalidates prior audits without re-running any stage
    work_blend = workdir / "hero.blend"
    work_blend.write_bytes(b"BLENDER-v1")
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "t_asset", "--task-type", "static_prop", "--profile", "hero_weapon_prop", "--engine", "blend_only", "--working-asset", str(work_blend)])
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_asset", "--stage", "1", "--result-json", str(p_src)])
    work_blend.write_bytes(b"BLENDER-v2-modified")
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "advance-gate", "--workdir", str(workdir), "--task-id", "t_asset", "--stage", "1"], expect_codes=(2,))
    q_mod = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_asset"], expect_codes=(2,)).stdout)
    assert any(iss["id"] == "QA_WORKING_ASSET_MODIFIED_AFTER_AUDIT" for iss in q_mod["issues"])

    # F13: Export maturity prevents skipping EXPORTED before VALIDATED_IN_ENGINE
    ev_skip = tmp_dir / "skip_ev.log"
    ev_skip.write_text("engine ok", encoding="utf-8")
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-export-status", "--workdir", str(workdir), "--task-id", "t_asset", "--maturity", "VALIDATED_IN_ENGINE", "--evidence-file", str(ev_skip)], expect_codes=(2,))

    # F14: init refuses to overwrite existing task without --force
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "t_asset", "--task-type", "static_prop", "--profile", "hero_weapon_prop"], expect_codes=(2,))

    # F15: QA distinguishes visual file existence/integrity from effective visual evaluation
    run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "init", "--workdir", str(workdir), "--task-id", "t_vis", "--task-type", "static_prop", "--profile", "hero_weapon_prop", "--engine", "blend_only"])
    for stg, rp in ((1, p_src), (7, p_opt), (9, p_exp)):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-run", "--workdir", str(workdir), "--task-id", "t_vis", "--stage", str(stg), "--result-json", str(rp)])
    for ang in ("front", "right", "three_quarter"):
        run_cmd([sys.executable, "-B", str(STATE_SCRIPT), "record-visual", "--workdir", str(workdir), "--task-id", "t_vis", "--angle", ang, "--shading", "material", "--image", str(png_file)])
    q_uninsp = json.loads(run_cmd([sys.executable, "-B", str(QA_SCRIPT), "--workdir", str(workdir), "--task-id", "t_vis"], expect_codes=(1,)).stdout)
    assert q_uninsp["verdict"] == "PARTIAL"
    assert q_uninsp["visual_evidence_verified"] == 3 and q_uninsp["visual_evidence_inspected"] == 0
    assert any(uv["id"].startswith("QA_VISUAL_NOT_INSPECTED_") for uv in q_uninsp["unverified"])

    results.append({"test": "suite_f_portable_qa_gate", "passed": True})


def test_emit_mcp(tmp_dir: Path, blender_exe: str, results: list[dict]) -> None:
    print("\n=== EMIT-MCP SMOKE TEST ===")
    b_p = make_synthetic_blend(tmp_dir, "emit_smoke", "import bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\nbpy.ops.mesh.primitive_cube_add(size=1.5)\n", blender_exe)
    emitted_p = tmp_dir / "emitted_payload.py"
    run_cmd([sys.executable, "-B", str(PREPARE_SCRIPT), "--action", "emit-mcp", "--script", "audit_source_model", "--profile", "standard_prop", "--out", str(emitted_p)])
    proc = run_cmd([blender_exe, "--background", str(b_p), "--python-exit-code", "1", "--python", str(emitted_p)], (0,))
    assert '"schema_version": "1.0.0"' in proc.stdout
    results.append({"test": "emit_mcp_smoke", "passed": True})


def main() -> int:
    parser = argparse.ArgumentParser(description="Portable core regression suite for Blender Skills.")
    parser.add_argument("--blender-exe", default=None)
    parser.add_argument("--skills-manifest", default=None)
    parser.add_argument("--claude-skills-dir", default=None)
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--only", default="", help="Comma-separated subset: static,suite_a,suite_b,suite_c,suite_d,suite_e,suite_f,emit_mcp")
    args = parser.parse_args()

    all_targets = ["static", "suite_a", "suite_b", "suite_c", "suite_d", "suite_e", "suite_f", "emit_mcp"]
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

    results: list[dict] = []
    needs_blender = any(t in ("suite_a", "suite_b", "suite_c", "suite_d", "suite_e", "emit_mcp") for t in targets)
    blender_exe = resolve_blender_exe(args.blender_exe) if needs_blender else ""

    try:
        if "static" in targets:
            test_static(results, args.skills_manifest, args.claude_skills_dir)
        with tempfile.TemporaryDirectory(prefix="skills_core_qa_") as td:
            tmp_dir = Path(td)
            if "suite_a" in targets:
                test_suite_a(tmp_dir, blender_exe, results)
            if "suite_b" in targets:
                test_suite_b(tmp_dir, blender_exe, results)
            if "suite_c" in targets:
                test_suite_c(tmp_dir, blender_exe, results)
            if "suite_d" in targets:
                test_suite_d(tmp_dir, blender_exe, results)
            if "suite_e" in targets:
                test_suite_e(tmp_dir, blender_exe, results)
            if "suite_f" in targets:
                test_suite_f(tmp_dir, results)
            if "emit_mcp" in targets:
                test_emit_mcp(tmp_dir, blender_exe, results)

        print(json.dumps({"ok": True, "targets": targets, "passed_count": len(results), "results": results}, indent=2))
        return 0
    except Exception as exc:
        traceback.print_exc()
        print(json.dumps({"ok": False, "targets": targets, "partial_results": results, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
