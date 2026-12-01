"""Report local executables and bpy discoverability without starting Blender."""

import argparse
import importlib.util
import json
import shutil
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender-exe", type=Path)
    args = parser.parse_args()
    blender = None
    if args.blender_exe is not None:
        if not args.blender_exe.is_file():
            parser.error("--blender-exe must point to an existing file")
        blender = str(args.blender_exe.resolve())
    print(json.dumps({
        "python": sys.version.split()[0],
        "blender_cli": blender or shutil.which("blender"),
        "bpy_module_discoverable": importlib.util.find_spec("bpy") is not None,
        "agent_capabilities": "Check MCP, filesystem, permissions, screenshot and engine tools in the host.",
    }, indent=2))


if __name__ == "__main__":
    main()
