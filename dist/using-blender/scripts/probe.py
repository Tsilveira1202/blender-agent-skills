"""Report local executables, bpy discoverability, and optional API/engine compatibility."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def _parse_blender_version(blender_exe: str | None) -> dict:
    if not blender_exe:
        return {"available": False}
    try:
        proc = subprocess.run(
            [blender_exe, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "error": str(exc)}
    first_line = (proc.stdout or "").strip().splitlines()[:1]
    raw = first_line[0] if first_line else ""
    match = re.search(r"Blender\s+(\d+)\.(\d+)(?:\.(\d+))?", raw)
    if not match:
        return {"available": proc.returncode == 0, "raw": raw}
    major, minor, patch = int(match[1]), int(match[2]), int(match[3] or 0)
    notes = []
    if major >= 4:
        notes.append("Blender 4+: Principled BSDF uses 'Specular IOR Level'/'Coat Weight'; Armature uses Bone Collections instead of bone layers.")
    if major >= 5:
        notes.append("Blender 5+: Verify EEVEE/Geometry Nodes/FBX deprecations against 5.x release notes.")
    if major < 4:
        notes.append("Blender 3.x: Legacy Principled BSDF socket names and armature layers apply.")
    return {
        "available": True,
        "version": f"{major}.{minor}.{patch}",
        "major": major,
        "minor": minor,
        "raw": raw,
        "api_notes": notes,
    }


def _probe_engine(engine: str) -> dict:
    commands = {
        "godot": ("godot", "godot4"),
        "unity": ("unity", "Unity"),
        "unreal": ("UnrealEditor-Cmd", "UE4Editor-Cmd"),
        "roblox": ("rojo",),
    }
    for cmd in commands.get(engine, ()):
        found = shutil.which(cmd)
        if found:
            return {"engine": engine, "cli": found, "available": True}
    return {"engine": engine, "cli": None, "available": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender-exe", type=Path)
    parser.add_argument("--check-version", action="store_true", help="Inspect Blender CLI/bpy version and API notes")
    parser.add_argument("--engine", choices=("unity", "godot", "unreal", "roblox"), help="Check target engine CLI")
    args = parser.parse_args()
    blender = None
    if args.blender_exe is not None:
        if not args.blender_exe.is_file():
            parser.error("--blender-exe must point to an existing file")
        blender = str(args.blender_exe.resolve())
    resolved_blender = blender or shutil.which("blender")
    bpy_spec = importlib.util.find_spec("bpy")
    payload = {
        "python": sys.version.split()[0],
        "os": os.name,
        "blender_cli": resolved_blender,
        "bpy_module_discoverable": bpy_spec is not None,
        "agent_capabilities": "Check MCP, filesystem, permissions, screenshot and engine tools in the host.",
    }
    if args.check_version:
        payload["blender_compatibility"] = _parse_blender_version(resolved_blender)
        if bpy_spec is not None:
            try:
                import bpy  # type: ignore

                payload["bpy_version"] = ".".join(str(x) for x in bpy.app.version)
            except Exception as exc:  # pragma: no cover
                payload["bpy_version_error"] = str(exc)
    if args.engine:
        payload["engine_compatibility"] = _probe_engine(args.engine)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
