"""Architecture, installer failure recovery, and preservation regression tests."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_distribution as build
from bundle import MANIFEST, digest, json_bytes, relative_path, tree, validate_manifest

spec = importlib.util.spec_from_file_location("portable", ROOT / "install/portable.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)

ROUTER = ROOT / "dist/using-blender"
FULL = ROOT / "dist/full"
TMP = ROOT / ".test_tmp"


class TemporaryWorkspace(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(exist_ok=True)
        context = tempfile.TemporaryDirectory(dir=TMP)
        self.addCleanup(context.cleanup)
        self.work = Path(context.name)


class DistributionTests(TemporaryWorkspace):
    def test_inventory_and_reconstructed_paths(self):
        inventory = json.loads((ROOT / "docs/audit/upstream.json").read_bytes())
        catalog = json.loads((ROUTER / "references/catalog.json").read_bytes())
        self.assertEqual(set(inventory["skills"]), set(catalog) & set(inventory["skills"]))
        indexed = set()
        for file in (ROUTER / "references/indexes").glob("*.md"):
            indexed.update(line.split("[")[1].split("]")[0] for line in file.read_text(encoding="utf-8").splitlines()
                           if line.startswith("## ["))
        self.assertEqual(set(catalog), indexed)
        self.assertEqual(list(ROUTER.rglob("SKILL.md")), [ROUTER / "SKILL.md"])
        self.assertEqual(len(list(FULL.rglob("SKILL.md"))), len(catalog))
        full_changes, router_changes = set(), set()
        for name, checksum in inventory["sha256"].items():
            if not name.startswith("skills/"):
                continue
            relative = name.removeprefix("skills/")
            router_relative = relative.removesuffix("/SKILL.md") + "/specialist.md" if relative.endswith("/SKILL.md") else relative
            full_copy = FULL / relative
            router_copy = ROUTER / build.LIBRARY / router_relative
            if digest(full_copy.read_bytes()) != checksum:
                full_changes.add(relative)
            if digest(router_copy.read_bytes()) != checksum:
                router_changes.add(relative)
        maintained_scripts = {
            "blender-director/scripts/pipeline_state.py",
            "blender-director/scripts/prepare_mcp_script.py",
            "qa-review/scripts/run_qa_gate.py",
            "references/pipeline/tests/test_skills_core_regression.py",
        }
        self.assertEqual(
            full_changes,
            {"dream-weirdcore-style/SKILL.md", "blender-director/SKILL.md", "qa-review/SKILL.md"} | maintained_scripts,
        )
        self.assertEqual(router_changes, full_changes | {"procedural-modeling/SKILL.md", "sculpting/SKILL.md"})
        for relative in maintained_scripts:
            source = (ROOT / "skills" / relative).read_bytes()
            self.assertEqual((FULL / relative).read_bytes(), source)
            self.assertEqual((ROUTER / build.LIBRARY / relative).read_bytes(), source)
        for bundle in (FULL, ROUTER):
            validate_manifest(bundle)

    def test_generation_is_idempotent_and_check_is_read_only(self):
        files = build.distributions(ROOT)
        build.publish(self.work, files, False)
        original = tree(self.work)
        stamp = (self.work / "using-blender/SKILL.md").stat().st_mtime_ns
        build.publish(self.work, build.distributions(ROOT), False)
        build.publish(self.work, files, True)
        self.assertEqual(original, tree(self.work))
        self.assertEqual(stamp, (self.work / "using-blender/SKILL.md").stat().st_mtime_ns)
        target = self.work / "using-blender/SKILL.md"
        target.unlink()
        with self.assertRaisesRegex(ValueError, "Stale"):
            build.publish(self.work, files, True)
        self.assertFalse(target.exists())
        with self.assertRaisesRegex(ValueError, "differs"):
            build.publish(self.work, files, False)

    def test_character_delivery_links_required_specialists(self):
        cases = json.loads((ROOT / "benchmarks/cases.json").read_bytes())
        required = next(case["required"] for case in cases if case["id"] == "multidiscipline")
        entry = (ROUTER / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(references/character-delivery.md)", entry)
        route = (ROUTER / "references/character-delivery.md").read_text(encoding="utf-8")
        for specialist in required:
            with self.subTest(specialist=specialist):
                self.assertIn(f"(library/{specialist}/specialist.md)", route)

    def test_planning_reader_returns_source_excerpts_with_less_text(self):
        cases = json.loads((ROOT / "benchmarks/cases.json").read_bytes())
        names = dict.fromkeys(name for case in cases if case["id"] in {"fingers", "socket", "multidiscipline"}
                              for name in case["required"])
        output = self.command(ROUTER / "scripts/read-plan.py", *names)
        full_size = 0
        for name in names:
            relative = f"{build.LIBRARY}/{name}/specialist.md"
            with self.subTest(specialist=name):
                self.assertIn(f"# Source: {relative}", output)
                full_size += (ROUTER / relative).stat().st_size
        for content in ("Animation-Ready Requirements", "audit_deformation.py", "check_mesh_clearance.py",
                        "run_qa_gate.py", "VALIDATED_IN_ENGINE"):
            self.assertIn(content, output)
        self.assertLess(len(output.encode("utf-8")), full_size)

    def test_yaml_validation_and_unsafe_links(self):
        front = "---\nname: test\nmetadata:\n  author: Example\ndescription: >-\n  A folded\n  description\n---\n"
        self.assertEqual(build.parse_skill(front, "test")["description"], "A folded description")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            build.parse_skill(front.replace("name: test", "name: test\nname: test"), "test")
        for unsafe in ("../outside.py", "D:/outside.py", "file:///outside.py", "//host/path", "CON/x"):
            with self.subTest(unsafe=unsafe), self.assertRaises(ValueError):
                relative_path(unsafe)
        for unsafe in ("D:/outside.py", "file:///outside.py", "//host/path", "../../outside.md"):
            with self.subTest(unsafe=unsafe), self.assertRaises(ValueError):
                build.local_target("test/SKILL.md", unsafe, {})
        with self.assertRaisesRegex(ValueError, "broken"):
            build.local_target("test/SKILL.md", "./absent.md", {})

    def test_dependencies_fail_fast_and_optional_cycles_are_allowed(self):
        a = {"required": ["b"], "optional": []}
        b = {"required": [], "optional": ["a"]}
        build.check_dependencies({"a": a, "b": b})
        with self.assertRaisesRegex(ValueError, "cycle"):
            build.check_dependencies({"a": a, "b": {"required": ["a"], "optional": []}})
        with self.assertRaisesRegex(ValueError, "unknown"):
            build.check_dependencies({"a": a})

    def test_missing_source_detected(self):
        (self.work / "skills").mkdir()
        audit = self.work / "docs/audit"
        audit.mkdir(parents=True)
        (audit / "upstream.json").write_bytes(json_bytes({"sha256": {"skills/test/SKILL.md": "x"}}))
        with self.assertRaisesRegex(ValueError, "Missing audited source"):
            build.read_source(self.work)

    def test_payloads_and_profiles_from_both_modes(self):
        for library in (FULL, ROUTER / build.LIBRARY):
            prepare = library / "blender-director/scripts/prepare_mcp_script.py"
            check = self.command(prepare, "--action", "check-safe-mode")
            result = json.loads(check)
            self.assertTrue(result["ok"])
            self.assertEqual(result["checked_scripts"], 10)
            payload = self.command(
                prepare, "--action", "emit-mcp", "--script", "audit_source_model", "--profile", "pc_hero_character",
                env={**os.environ, "PYTHONIOENCODING": "cp1252"},
            )
            self.assertIn("—", payload)
            compile(payload, "<payload>", "exec")

    def command(self, path, *args, env=None):
        return subprocess.check_output([sys.executable, "-B", str(path), *args], text=True,
                                       cwd=self.work, encoding="utf-8", env=env)


class InstallationTests(TemporaryWorkspace):
    def setUp(self):
        super().setUp()
        self.target = self.work / ".agents/skills"
        self.root = installer.Installation(self.target)

    def command(self, *args, code=0, script=None, bytecode=False):
        script = script or ROOT / "install/portable.py"
        command = [sys.executable, str(script), *args, "--target", str(self.target)]
        if not bytecode:
            command.insert(1, "-B")
        proc = subprocess.run(command, text=True, encoding="utf-8", capture_output=True, cwd=self.work)
        self.assertEqual(proc.returncode, code, proc.stderr)
        return json.loads(proc.stdout) if code == 0 else proc.stderr

    def test_mode_changes_uninstall_and_rollback_preserve_other_skills(self):
        other = self.target / "other/SKILL.md"
        other.parent.mkdir(parents=True)
        other.write_text("third party", encoding="utf-8")
        self.assertTrue(self.command("install", "--dry-run")["dry_run"])
        self.assertFalse(self.root.state.exists())
        self.command("install")
        self.assertFalse(self.command("install")["changed"])
        switched = self.command("update", "--mode", "full")["transaction"]
        self.assertEqual(self.command("status")["mode"], "full")
        self.assertEqual(len(list(self.target.rglob("SKILL.md"))), 97)
        self.command("rollback", "--transaction", switched)
        self.assertEqual(self.command("status")["managed_items"], ["using-blender"])
        self.command("update", "--mode", "full")
        self.command("update", "--mode", "router")
        removed = self.command("uninstall")["transaction"]
        self.assertEqual(self.command("status")["managed_items"], [])
        self.command("rollback", "--transaction", removed)
        self.assertEqual(self.command("status")["mode"], "router")
        self.assertEqual(other.read_text(encoding="utf-8"), "third party")

    def test_standalone_install_and_updated_version(self):
        source = self.work / "bundle"
        shutil.copytree(ROUTER, source)
        script = source / "scripts/installer/portable.py"
        self.command("install", script=script, bytecode=True)
        self.assertEqual(tree(source), tree(ROUTER))
        manifest = validate_manifest(source)
        manifest["version"] = "0.1.1-test"
        (source / MANIFEST).write_bytes(json_bytes(manifest))
        self.command("update", "--bundle", str(source))
        self.assertEqual(self.command("status")["version"], "0.1.1-test")

    def test_modified_and_legacy_content_are_preserved(self):
        nested = self.target / "category/blender-director/SKILL.md"
        nested.parent.mkdir(parents=True)
        nested.write_text("legacy", encoding="utf-8")
        self.assertIn("Conflicting", self.command("install", code=1))
        nested.rename(nested.with_name("legacy.hold"))
        self.command("install")
        empty = self.target / "using-blender/keep-me"
        empty.mkdir()
        self.assertIn("empty directory", self.command("uninstall", code=1))
        self.assertTrue(empty.is_dir())
        empty.rmdir()
        marker = self.target / ".blender-skills-manifest.json"
        marker.write_text("legacy", encoding="utf-8")
        self.assertIn(str(marker), self.command("update", code=1))
        self.assertEqual(marker.read_text(encoding="utf-8"), "legacy")

    def test_conflict_checks_codex_parent_roots(self):
        parent = self.work / "project"
        child = parent / "components/web"
        child.mkdir(parents=True)
        (parent / ".git").write_text("gitdir: placeholder", encoding="utf-8")
        legacy = parent / ".agents/skills/rigging/SKILL.md"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("legacy", encoding="utf-8")
        target, others = installer.agent_paths("codex", "project", child)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            installer.check_conflicts(target, others, None, installer.from_bundle(ROUTER))

    def test_tampered_bundle_rejected_before_install(self):
        source = self.work / "bundle"
        shutil.copytree(ROUTER, source)
        (source / "SKILL.md").write_text("tampered", encoding="utf-8")
        self.assertIn("differs", self.command("install", "--bundle", str(source), code=1))
        self.assertFalse(self.target.exists())

    def test_recovers_from_interruption_mid_switch(self):
        self.command("install")
        old = self.root.current()
        desired = installer.from_bundle(FULL)
        sources = {name: FULL / name for name in desired["items"]}
        rename = os.rename

        def interrupt(src, dst):
            if Path(dst) == self.target / "asset-optimization":
                raise OSError("injected interruption")
            return rename(src, dst)

        with mock.patch.object(installer.os, "rename", side_effect=interrupt):
            with self.assertRaisesRegex(OSError, "injected"):
                self.root.begin(old, desired, sources)
        self.assertTrue(self.root.active.exists())
        self.assertEqual(self.command("recover", "--dry-run")["result"], "reverted")
        self.assertTrue(self.root.active.exists())
        self.command("recover")
        self.assertEqual(self.root.current(), old)
        self.assertEqual(self.command("status")["managed_items"], ["using-blender"])

    def test_recovers_after_commit_marker_before_receipt(self):
        self.command("install")
        old = self.root.current()
        atomic_json = installer.atomic_json

        def interrupt(path, payload):
            if path == self.root.receipt:
                raise OSError("injected receipt failure")
            return atomic_json(path, payload)

        with mock.patch.object(installer, "atomic_json", side_effect=interrupt):
            with self.assertRaisesRegex(OSError, "injected"):
                self.root.begin(old, installer.empty_receipt(old), {})
        self.assertEqual(self.command("recover")["result"], "committed")
        self.assertEqual(self.command("status")["managed_items"], [])

    def test_lock_excludes_another_process(self):
        self.root.state.mkdir(parents=True)
        with installer.exclusive_lock(self.root.state):
            self.assertIn("Another installer", self.command("install", code=1))
        self.assertFalse(self.target.exists())

    def test_universal_global_install_detects_agents_and_avoids_duplicates(self):
        fake_home = self.work / "fake_home"
        (fake_home / ".codex").mkdir(parents=True)
        (fake_home / ".gemini/config/skills").mkdir(parents=True)
        (fake_home / ".cursor").mkdir(parents=True)
        other = fake_home / ".claude/skills/other-skill/SKILL.md"
        other.parent.mkdir(parents=True)
        other.write_text("third party", encoding="utf-8")
        env = {**os.environ, "HOME": str(fake_home), "USERPROFILE": str(fake_home)}

        def run_global(*args):
            proc = subprocess.run(
                [sys.executable, "-B", str(ROOT / "install/portable.py"), *args],
                text=True,
                encoding="utf-8",
                capture_output=True,
                cwd=self.work,
                env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)

        installed = run_global("install")
        self.assertTrue(installed["universal_global"])
        self.assertEqual(installed["mode"], "router")
        targets = {Path(item["target"]) for item in installed["targets"]}
        self.assertEqual(targets, {fake_home / ".agents/skills", fake_home / ".claude/skills"})
        self.assertTrue((fake_home / ".agents/skills/using-blender/SKILL.md").is_file())
        self.assertEqual(len(json.loads((fake_home / ".agents/skills/using-blender/references/catalog.json").read_bytes())), 96)
        self.assertFalse((fake_home / ".gemini/config/skills/using-blender").exists())
        self.assertFalse((fake_home / ".cursor/skills/using-blender").exists())
        self.assertTrue((fake_home / ".claude/skills/using-blender/SKILL.md").is_file())
        self.assertEqual(other.read_text(encoding="utf-8"), "third party")

        status = run_global("status")
        self.assertEqual(len(status["targets"]), 2)
        updated = run_global("update")
        self.assertTrue(all(not item["changed"] for item in updated["targets"]))
        removed = run_global("uninstall")
        self.assertTrue(all(item["changed"] for item in removed["targets"]))
        self.assertFalse((fake_home / ".agents/skills/using-blender").exists())
        self.assertFalse((fake_home / ".claude/skills/using-blender").exists())
        self.assertEqual(other.read_text(encoding="utf-8"), "third party")

    def test_probe_telemetry_and_batch_resolve_deps(self):
        probe_out = json.loads(
            subprocess.check_output(
                [sys.executable, "-B", str(ROUTER / "scripts/probe.py"), "--check-version", "--engine", "godot"],
                text=True, encoding="utf-8", cwd=self.work,
            )
        )
        self.assertIn("blender_compatibility", probe_out)
        self.assertIn("engine_compatibility", probe_out)
        self.assertEqual(probe_out["engine_compatibility"]["engine"], "godot")

        tlog = self.work / "telemetry.jsonl"
        plan_out = subprocess.check_output(
            [
                sys.executable, "-B", str(ROUTER / "scripts/read-plan.py"),
                "--resolve-deps", "--tier", "lite", "--telemetry-out", str(tlog),
                "unity-export", "unity-export",
            ],
            text=True, encoding="utf-8", cwd=self.work,
        )
        self.assertIn("# Source: references/library/export-pipeline/specialist.md", plan_out)
        self.assertIn("# Source: references/library/unity-export/specialist.md", plan_out)
        self.assertEqual(plan_out.count("# Source: references/library/unity-export/specialist.md"), 1)

        summary = json.loads(
            subprocess.check_output(
                [sys.executable, "-B", str(ROUTER / "scripts/telemetry.py"), "summary", "--log", str(tlog)],
                text=True, encoding="utf-8", cwd=self.work,
            )
        )
        self.assertEqual(summary["events"], 1)
        self.assertEqual(summary["specialists"], ["export-pipeline", "unity-export"])

    def test_verify_glb_positive_and_negative_frozen_animation(self):
        import struct

        def make_glb(out_path: Path, rot_delta: float) -> None:
            # Minimal valid GLB with 1 mesh (JOINTS_0 + WEIGHTS_0), 1 skin, 1 animation 'Walk'
            # BIN layout: pos (36B) + joints (12B) + weights (48B) + times (8B) + rots (32B) = 136B
            bin_data = bytearray()
            bin_data.extend(struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0))  # 3 verts = 36B
            bin_data.extend(struct.pack("<12B", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))  # 12B
            bin_data.extend(struct.pack("<12f", 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0))  # 48B
            bin_data.extend(struct.pack("<2f", 0.0, 1.0))  # 8B
            bin_data.extend(struct.pack("<8f", 0.0, 0.0, 0.0, 1.0, rot_delta, 0.0, 0.0, 1.0))  # 32B
            gltf = {
                "asset": {"version": "2.0"},
                "scenes": [{"nodes": [0, 1]}],
                "nodes": [{"mesh": 0, "skin": 0}, {"name": "Bone"}],
                "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "JOINTS_0": 1, "WEIGHTS_0": 2}}]}],
                "skins": [{"joints": [1]}],
                "animations": [{"name": "Walk", "channels": [{"sampler": 0, "target": {"node": 1, "path": "rotation"}}], "samplers": [{"input": 3, "output": 4}]}],
                "bufferViews": [
                    {"buffer": 0, "byteOffset": 0, "byteLength": 36},
                    {"buffer": 0, "byteOffset": 36, "byteLength": 12},
                    {"buffer": 0, "byteOffset": 48, "byteLength": 48},
                    {"buffer": 0, "byteOffset": 96, "byteLength": 8},
                    {"buffer": 0, "byteOffset": 104, "byteLength": 32},
                ],
                "accessors": [
                    {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                    {"bufferView": 1, "componentType": 5121, "count": 3, "type": "VEC4"},
                    {"bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC4"},
                    {"bufferView": 3, "componentType": 5126, "count": 2, "type": "SCALAR"},
                    {"bufferView": 4, "componentType": 5126, "count": 2, "type": "VEC4"},
                ],
                "buffers": [{"byteLength": len(bin_data)}],
            }
            jbytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
            jpad = (4 - len(jbytes) % 4) % 4
            jbytes += b" " * jpad
            bpad = (4 - len(bin_data) % 4) % 4
            bin_data.extend(b"\x00" * bpad)
            total = 12 + 8 + len(jbytes) + 8 + len(bin_data)
            out_path.write_bytes(
                struct.pack("<III", 0x46546C67, 2, total)
                + struct.pack("<II", len(jbytes), 0x4E4F534A) + jbytes
                + struct.pack("<II", len(bin_data), 0x004E4942) + bytes(bin_data)
            )

        good_glb = self.work / "good.glb"
        frozen_glb = self.work / "frozen.glb"
        make_glb(good_glb, 0.45)
        make_glb(frozen_glb, 0.0)

        ok_proc = subprocess.run(
            [sys.executable, "-B", str(ROUTER / "scripts/verify_glb.py"), str(good_glb), "--require-skin", "--require-anims", "Walk"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stdout)

        bad_proc = subprocess.run(
            [sys.executable, "-B", str(ROUTER / "scripts/verify_glb.py"), str(frozen_glb), "--require-skin", "--require-anims", "Walk"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(bad_proc.returncode, 1)
        self.assertIn("FROZEN_ANIMATION:Walk", bad_proc.stdout)

        # Negative routing slug check
        neg_plan = subprocess.run(
            [sys.executable, "-B", str(ROUTER / "scripts/read-plan.py"), "nonexistent-skill-slug"],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertNotEqual(neg_plan.returncode, 0)


if __name__ == "__main__":
    unittest.main()
