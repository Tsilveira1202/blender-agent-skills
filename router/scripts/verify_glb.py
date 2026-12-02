#!/usr/bin/env python3
"""Deterministic GLB validator: verifies meshes, skinning, and non-frozen animation keyframes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import sys


def inspect_glb(path: Path, require_skin: bool = False, require_anims: list[str] | None = None, allow_static: set[str] | None = None) -> dict:
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError(f"Invalid GLB header: {path}")

    jlen, jtype = struct.unpack_from("<II", data, 12)
    if jtype != 0x4E4F534A:  # JSON
        raise ValueError("Missing JSON chunk in GLB")
    gltf = json.loads(data[20 : 20 + jlen].decode("utf-8"))

    bin_offset = 20 + jlen
    bin_chunk = b""
    if bin_offset + 8 <= len(data):
        blen, btype = struct.unpack_from("<II", data, bin_offset)
        if btype == 0x004E4942:  # BIN
            bin_chunk = data[bin_offset + 8 : bin_offset + 8 + blen]

    meshes = gltf.get("meshes", [])
    skins = gltf.get("skins", [])
    animations = gltf.get("animations", [])
    accessors = gltf.get("accessors", [])
    buffer_views = gltf.get("bufferViews", [])

    has_joints = False
    has_weights = False
    total_verts = 0
    for m in meshes:
        for prim in m.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "POSITION" in attrs:
                total_verts += accessors[attrs["POSITION"]].get("count", 0)
            if "JOINTS_0" in attrs:
                has_joints = True
            if "WEIGHTS_0" in attrs:
                has_weights = True

    anim_reports = []
    frozen_anims = []
    allow_static_l = {s.lower() for s in (allow_static or set())}

    for anim in animations:
        name = anim.get("name", "")
        channels = anim.get("channels", [])
        samplers = anim.get("samplers", [])
        moving_samplers = 0
        for s in samplers:
            acc = accessors[s["output"]]
            if acc.get("componentType") != 5126:  # FLOAT
                continue
            bv = buffer_views[acc["bufferView"]]
            off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            stride = bv.get("byteStride", 0)
            comp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}.get(acc.get("type", ""), 0)
            count = acc.get("count", 0)
            if comp == 0 or count < 2 or not bin_chunk:
                continue
            if stride == 0:
                vals = struct.unpack_from(f"<{count * comp}f", bin_chunk, off)
            else:
                vals = []
                for k in range(count):
                    vals.extend(struct.unpack_from(f"<{comp}f", bin_chunk, off + k * stride))
            frames = [vals[i * comp : (i + 1) * comp] for i in range(count)]
            if any(max(abs(f[k] - frames[0][k]) for f in frames) > 1e-3 for k in range(comp)):
                moving_samplers += 1

        is_frozen = len(channels) > 0 and moving_samplers == 0
        anim_reports.append({
            "name": name,
            "channels": len(channels),
            "samplers": len(samplers),
            "moving_samplers": moving_samplers,
            "frozen": is_frozen,
        })
        if is_frozen and name.lower() not in allow_static_l:
            frozen_anims.append(name)

    errors = []
    if not meshes or total_verts == 0:
        errors.append("NO_MESH_VERTICES")
    if require_skin and (not skins or not has_joints or not has_weights):
        errors.append("MISSING_SKIN_OR_WEIGHTS")
    if require_anims:
        present = {a["name"].lower() for a in anim_reports}
        for req in require_anims:
            if req.lower() not in present:
                errors.append(f"MISSING_ANIMATION:{req}")
    if frozen_anims:
        errors.append(f"FROZEN_ANIMATION:{','.join(frozen_anims)}")

    return {
        "ok": len(errors) == 0,
        "path": str(path),
        "bytes": len(data),
        "meshes": len(meshes),
        "total_vertices": total_verts,
        "skins": len(skins),
        "has_joints": has_joints,
        "has_weights": has_weights,
        "animations": anim_reports,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("glb", type=Path, help="Path to exported .glb file")
    parser.add_argument("--require-skin", action="store_true", help="Require skin, JOINTS_0, and WEIGHTS_0")
    parser.add_argument("--require-anims", nargs="*", default=[], help="Required animation clip names (case-insensitive)")
    parser.add_argument("--allow-static", nargs="*", default=["idle"], help="Animation names allowed to be static (default: idle)")
    args = parser.parse_args()

    if not args.glb.is_file():
        print(json.dumps({"ok": False, "errors": [f"FILE_NOT_FOUND:{args.glb}"]}, indent=2))
        return 1

    try:
        report = inspect_glb(
            args.glb,
            require_skin=args.require_skin,
            require_anims=args.require_anims,
            allow_static=set(args.allow_static),
        )
    except (OSError, ValueError, struct.error, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "errors": [f"INVALID_GLB:{exc}"]}, indent=2))
        return 1

    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
