#!/usr/bin/env python3
"""Standardized parameter bundler, Safe-Mode AST checker, and Blender runner.

Usage examples:
  python prepare_mcp_script.py --action list
  python prepare_mcp_script.py --action check-safe-mode
  python prepare_mcp_script.py --action emit-mcp --script audit_source_model --profile pc_hero_character
  python prepare_mcp_script.py --action run-cli --script audit_source_model --blend scene.blend --profile pc_hero_character --save-result out.json
"""

from __future__ import annotations

import argparse
import ast
import builtins
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parents[2]
PIPELINE_DIR = SKILLS_ROOT / "references" / "pipeline"
HELPERS_PATH = PIPELINE_DIR / "blender_common_helpers.py"
PROFILES_PATH = PIPELINE_DIR / "profiles.json"

SCRIPT_REGISTRY: dict[str, dict[str, str]] = {
    "audit_source_model": {
        "skill": "asset-optimization",
        "path": "asset-optimization/scripts/audit_source_model.py",
        "mode": "inspect",
        "description": "Audit source meshes for topology, fused parts, scale, orientation, and materials before rigging.",
    },
    "audit_rig_and_weights": {
        "skill": "rigging",
        "path": "rigging/scripts/audit_rig_and_weights.py",
        "mode": "inspect",
        "description": "Audit bone containment, proportions, axes, control constraints, weight continuity, and cross-bleed.",
    },
    "audit_deformation": {
        "skill": "rigging",
        "path": "rigging/scripts/audit_deformation.py",
        "mode": "inspect",
        "description": "Audit real evaluated mesh deformation (edge stretch, face distortion, rigid strain, joint ROM) across poses.",
    },
    "inspect_rig_and_bounds": {
        "skill": "accessory-fitting",
        "path": "accessory-fitting/scripts/inspect_rig_and_bounds.py",
        "mode": "inspect",
        "description": "Inspect armature bones, roles, local axes/rolls, unit scale, world bounds, open edges, and sockets.",
    },
    "create_and_align_socket": {
        "skill": "accessory-fitting",
        "path": "accessory-fitting/scripts/create_and_align_socket.py",
        "mode": "mutate",
        "description": "Create or update SOCKET_* empties and attach rigid accessories (SOCKET_PARENT, BONE_PARENT, CHILD_OF).",
    },
    "check_mesh_clearance": {
        "skill": "accessory-fitting",
        "path": "accessory-fitting/scripts/check_mesh_clearance.py",
        "mode": "inspect",
        "description": "Audit BVH overlap, per-region distance distributions/coverage, anchor gaps, open-mesh caveats, and stretch.",
    },
    "transfer_accessory_weights": {
        "skill": "accessory-fitting",
        "path": "accessory-fitting/scripts/transfer_accessory_weights.py",
        "mode": "mutate",
        "description": "Transfer vertex weights via DATA_TRANSFER, normalize, cap influences, pin rigid islands, and audit continuity.",
    },
    "audit_animation_temporal": {
        "skill": "animation",
        "path": "animation/scripts/audit_animation_temporal.py",
        "mode": "inspect",
        "description": "Audit keyframes + intermediate frames for collisions, foot sink/slide, accessory drift, popping, and loops.",
    },
    "audit_asset_optimization": {
        "skill": "asset-optimization",
        "path": "asset-optimization/scripts/audit_asset_optimization.py",
        "mode": "inspect",
        "description": "Audit polycount, materials, VRAM, unused/orphaned textures, LODs, colliders, and weights vs profile.",
    },
    "audit_export_readiness": {
        "skill": "export-pipeline",
        "path": "export-pipeline/scripts/audit_export_readiness.py",
        "mode": "inspect",
        "description": "Audit Blender export prerequisites and report export maturity ceiling (PREPARED_FOR_EXPORT only).",
    },
}

ALLOWED_SAFE_IMPORTS = {"bpy", "bmesh", "mathutils", "math", "cmath", "random", "colorsys", "json"}
FORBIDDEN_CALLS = {
    "open",
    "eval",
    "exec",
    "compile",
    "__import__",
    "globals",
    "locals",
    "getattr",
    "setattr",
    "delattr",
    "hasattr",
    "vars",
    "dir",
    "breakpoint",
    "driver_add",
}
FORBIDDEN_ATTRS = {"driver_add", "handlers", "timers"}
BUILTIN_NAMES = set(dir(builtins)) - {"True", "False", "None"}


def validate_safe_mode_ast(source_code: str, label: str = "<script>") -> list[str]:
    """Validate Python source against strict BLENDER_MCP_SAFE_MODE=1 AST rules."""
    errors: list[str] = []
    try:
        tree = ast.parse(source_code, filename=label)
    except SyntaxError as exc:
        return [f"SyntaxError in {label} line {exc.lineno}: {exc.msg}"]

    def _check_target_names(node: ast.AST, lineno: int) -> None:
        if isinstance(node, ast.Name):
            if node.id in BUILTIN_NAMES:
                errors.append(f"Line {lineno}: variable shadows Python builtin '{node.id}'")
        elif isinstance(node, (ast.Tuple, ast.List)):
            for elt in node.elts:
                _check_target_names(elt, lineno)

    for node in ast.walk(tree):
        lineno = getattr(node, "lineno", 0)
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname is not None:
                    errors.append(f"Line {lineno}: 'import {alias.name} as {alias.asname}' not allowed in Safe Mode")
                top = alias.name.split(".")[0]
                if top not in ALLOWED_SAFE_IMPORTS:
                    errors.append(f"Line {lineno}: forbidden import '{alias.name}'")
        elif isinstance(node, ast.ImportFrom):
            errors.append(f"Line {lineno}: 'from {node.module} import ...' not allowed in Safe Mode")
        elif isinstance(node, ast.ClassDef):
            errors.append(f"Line {lineno}: class definition '{node.name}' not allowed in Safe Mode")
        elif isinstance(node, ast.Lambda):
            errors.append(f"Line {lineno}: lambda expression not allowed in Safe Mode")
        elif isinstance(node, ast.FunctionDef):
            if node.decorator_list:
                errors.append(f"Line {lineno}: decorators on '{node.name}' not allowed in Safe Mode")
            if node.name in BUILTIN_NAMES:
                errors.append(f"Line {lineno}: function name shadows builtin '{node.name}'")
            all_args = list(node.args.posonlyargs) + list(node.args.args) + list(node.args.kwonlyargs)
            if node.args.vararg:
                all_args.append(node.args.vararg)
            if node.args.kwarg:
                all_args.append(node.args.kwarg)
            for arg in all_args:
                if arg.arg in BUILTIN_NAMES:
                    errors.append(f"Line {lineno}: parameter '{arg.arg}' in '{node.name}' shadows builtin")
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                _check_target_names(tgt, lineno)
        elif isinstance(node, ast.AnnAssign):
            _check_target_names(node.target, lineno)
        elif isinstance(node, ast.AugAssign):
            _check_target_names(node.target, lineno)
        elif isinstance(node, ast.For):
            _check_target_names(node.target, lineno)
        elif isinstance(node, ast.comprehension):
            _check_target_names(node.target, lineno)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                errors.append(f"Line {lineno}: forbidden call '{node.func.id}()'")
            elif isinstance(node.func, ast.Attribute) and node.func.attr in FORBIDDEN_CALLS:
                errors.append(f"Line {lineno}: forbidden method call '.{node.func.attr}()'")
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_ATTRS:
                errors.append(f"Line {lineno}: forbidden attribute access '.{node.attr}'")
            elif node.attr == "expression":
                # Warn/block driver expressions specifically
                errors.append(f"Line {lineno}: '.expression' attribute not allowed in Safe Mode")
    return errors


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_profiles() -> dict:
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def _strip_header_boilerplate(src: str) -> str:
    """Keep top-level Safe-Mode imports unified and strip PARAMS = {} placeholder."""
    out_lines: list[str] = []
    seen_imports: set[str] = set()
    for line in src.splitlines():
        stripped = line.strip()
        if stripped.startswith("# REQUIRES_HELPERS:"):
            continue
        if stripped in {"PARAMS = {}", "PARAMS = {}"}:
            continue
        if stripped in {f"import {m}" for m in ALLOWED_SAFE_IMPORTS}:
            if stripped in seen_imports:
                continue
            seen_imports.add(stripped)
        out_lines.append(line)
    return "\n".join(out_lines)


def build_bundled_script(script_id: str, profile_name: str | None, params_override: dict) -> tuple[str, str, dict]:
    if script_id not in SCRIPT_REGISTRY:
        raise KeyError(f"Unknown script_id '{script_id}'. Valid IDs: {', '.join(sorted(SCRIPT_REGISTRY))}")

    meta = SCRIPT_REGISTRY[script_id]
    script_path = SKILLS_ROOT / meta["path"]
    if not script_path.is_file():
        raise FileNotFoundError(f"Script not found: {script_path}")

    helpers_src = HELPERS_PATH.read_text(encoding="utf-8") if HELPERS_PATH.is_file() else ""
    script_src = script_path.read_text(encoding="utf-8")

    # Merge profile thresholds if specified
    injected_params: dict = {}
    if profile_name:
        profiles_data = load_profiles()
        asset_profiles = profiles_data.get("asset_profiles", {})
        if profile_name not in asset_profiles:
            raise KeyError(f"Unknown profile '{profile_name}'. Valid: {', '.join(sorted(asset_profiles))}")
        prof = asset_profiles[profile_name]
        injected_params["profile_name"] = profile_name
        injected_params["thresholds"] = prof

    if params_override:
        injected_params = _deep_merge(injected_params, params_override)

    # Combine without duplicate imports and inject PARAMS cleanly before main body
    combined_raw = helpers_src + "\n\n# === TARGET SCRIPT: " + script_id + " ===\n"
    cleaned_script = _strip_header_boilerplate(script_src)

    # Deduplicate helper imports vs script imports cleanly
    import_lines: list[str] = []
    body_lines: list[str] = []
    seen_imp: set[str] = set()
    for line in (combined_raw + "\n" + cleaned_script).splitlines():
        st = line.strip()
        if st.startswith("import ") and st.split()[1] in ALLOWED_SAFE_IMPORTS and len(st.split()) == 2:
            if st not in seen_imp:
                seen_imp.add(st)
                import_lines.append(st)
        else:
            body_lines.append(line)

    params_literal = json.dumps(injected_params, ensure_ascii=True, indent=2)
    # Replace JSON booleans/null cleanly by loading via json.loads on safe escaped string!
    params_json_str = json.dumps(json.dumps(injected_params, ensure_ascii=True))
    header = "\n".join(import_lines)
    params_block = f"\nPARAMS = json.loads({params_json_str})\n"

    final_body_parts = [header, params_block] + body_lines
    final_code_without_sig = "\n".join(final_body_parts) + "\n"
    sha256 = hashlib.sha256(final_code_without_sig.encode("utf-8")).hexdigest()
    sig_comment = (
        f"# PREPARED_BY: prepare_mcp_script.py | SCRIPT_ID: {script_id} | "
        f"MODE: {meta['mode']} | PROFILE: {profile_name or 'custom'} | SHA256: {sha256}\n"
    )
    final_code = sig_comment + final_code_without_sig
    return final_code, sha256, injected_params


def find_blender_executable(explicit_path: str | None = None) -> str | None:
    if explicit_path:
        p = Path(explicit_path)
        return str(p) if p.is_file() else None
    env_p = os.environ.get("BLENDER_EXE")
    if env_p and Path(env_p).is_file():
        return env_p
    which_p = shutil.which("blender")
    if which_p:
        return which_p
    patterns: list[str] = []
    if sys.platform == "win32":
        prog_files = os.environ.get("ProgramFiles")
        prog_files_x86 = os.environ.get("ProgramFiles(x86)")
        if prog_files:
            patterns.append(str(Path(prog_files) / "Blender Foundation" / "*" / "blender.exe"))
        if prog_files_x86:
            patterns.append(str(Path(prog_files_x86) / "Steam" / "steamapps" / "common" / "Blender" / "blender.exe"))
    elif sys.platform == "darwin":
        patterns.append("/Applications/Blender.app/Contents/MacOS/Blender")
    else:
        patterns.extend(["/usr/bin/blender", "/usr/local/bin/blender"])
    matches: list[str] = []
    for pat in patterns:
        matches.extend(glob.glob(pat))
    matches = [m for m in matches if Path(m).is_file()]
    if not matches:
        return None
    matches.sort(reverse=True)
    return matches[0]


def extract_canonical_json(stdout_text: str) -> dict | None:
    decoder = json.JSONDecoder()
    idx = 0
    last_valid: dict | None = None
    while idx < len(stdout_text):
        pos = stdout_text.find("{", idx)
        if pos == -1:
            break
        try:
            obj, end_pos = decoder.raw_decode(stdout_text, pos)
            if isinstance(obj, dict) and "schema_version" in obj and "status" in obj:
                last_valid = obj
            idx = end_pos
        except json.JSONDecodeError:
            idx = pos + 1
    return last_valid


def main() -> int:
    parser = argparse.ArgumentParser(description="Bundle, Safe-Mode verify, and execute Blender skill scripts.")
    parser.add_argument("--action", required=True, choices=["list", "check-safe-mode", "emit-mcp", "run-cli"])
    parser.add_argument("--script", help="Script ID from registry")
    parser.add_argument("--profile", help="Asset profile key from profiles.json")
    parser.add_argument("--params", help="Inline JSON parameter overrides")
    parser.add_argument("--params-file", help="Path to JSON parameter override file")
    parser.add_argument("--out", help="Output file path for emit-mcp")
    parser.add_argument("--blend", help="Target .blend file for run-cli")
    parser.add_argument("--save-result", help="Path to write parsed canonical JSON result")
    parser.add_argument("--blender-exe", help="Explicit path to Blender executable")
    args = parser.parse_args()

    if args.action == "list":
        print(json.dumps({"skills_root": str(SKILLS_ROOT), "scripts": SCRIPT_REGISTRY}, indent=2))
        return 0

    if args.action == "check-safe-mode":
        all_ok = True
        report: dict[str, dict] = {}
        # Check helpers file itself too
        helpers_errs = validate_safe_mode_ast(HELPERS_PATH.read_text(encoding="utf-8"), str(HELPERS_PATH))
        report["blender_common_helpers"] = {"ok": len(helpers_errs) == 0, "errors": helpers_errs}
        if helpers_errs:
            all_ok = False
        for sid in sorted(SCRIPT_REGISTRY):
            code, sha256, _ = build_bundled_script(sid, None, {})
            errs = validate_safe_mode_ast(code, sid)
            report[sid] = {"ok": len(errs) == 0, "sha256": sha256, "errors": errs}
            if errs:
                all_ok = False
        print(json.dumps({"ok": all_ok, "checked_scripts": len(SCRIPT_REGISTRY), "results": report}, indent=2))
        return 0 if all_ok else 2

    if not args.script:
        print("Error: --script is required for emit-mcp and run-cli", file=sys.stderr)
        return 1

    params_override: dict = {}
    if args.params_file:
        params_override = json.loads(Path(args.params_file).read_text(encoding="utf-8"))
    if args.params:
        params_override = _deep_merge(params_override, json.loads(args.params))

    code, sha256, merged_params = build_bundled_script(args.script, args.profile, params_override)
    ast_errors = validate_safe_mode_ast(code, args.script)
    if ast_errors:
        print(json.dumps({"ok": False, "script": args.script, "ast_errors": ast_errors}, indent=2), file=sys.stderr)
        return 2

    if args.action == "emit-mcp":
        if args.out:
            Path(args.out).write_text(code, encoding="utf-8")
            print(json.dumps({"ok": True, "script": args.script, "sha256": sha256, "out": args.out, "params": merged_params}, indent=2))
        else:
            sys.stdout.buffer.write(code.encode("utf-8"))
        return 0

    if args.action == "run-cli":
        if not args.blend:
            print("Error: --blend is required for run-cli", file=sys.stderr)
            return 1
        blend_path = Path(args.blend)
        if not blend_path.is_file():
            print(f"Error: .blend file not found: {blend_path}", file=sys.stderr)
            return 1
        blender_exe = find_blender_executable(args.blender_exe)
        if not blender_exe:
            print("Error: Blender executable not found. Pass --blender-exe or set BLENDER_EXE.", file=sys.stderr)
            return 1

        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        try:
            proc = subprocess.run(
                [blender_exe, "--background", str(blend_path), "--python-exit-code", "1", "--python", tmp_path],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

        parsed = extract_canonical_json(proc.stdout)
        if parsed is not None:
            parsed["provenance"] = {
                "runner": "prepare_mcp_script.py",
                "script_sha256": sha256,
                "blender_exe": blender_exe,
                "blender_exit_code": proc.returncode,
            }
            out_str = json.dumps(parsed, indent=2)
            if args.save_result:
                save_p = Path(args.save_result)
                save_p.parent.mkdir(parents=True, exist_ok=True)
                save_p.write_text(out_str, encoding="utf-8")
            print(out_str)
            st = parsed.get("status", "FAIL")
            if st == "FAIL":
                return 2
            if st == "PARTIAL":
                return 1
            return 0 if proc.returncode == 0 else 2

        # Fallback: failed before emitting canonical JSON
        print(
            json.dumps(
                {
                    "ok": False,
                    "script": args.script,
                    "blender_exit_code": proc.returncode,
                    "stdout_tail": proc.stdout[-2500:],
                    "stderr_tail": proc.stderr[-2500:],
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
