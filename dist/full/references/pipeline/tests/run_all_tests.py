#!/usr/bin/env python3
"""Cross-platform test runner for Blender Skills.

Supports fast targeted runs (`--static-only`, `--only ...`) as well as `--mode full`.
Always runs Python without bytecode cache to avoid __pycache__ clutter inside skills.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SKILLS_ROOT = TESTS_DIR.parents[2]
CORE_TEST = TESTS_DIR / "test_skills_core_regression.py"
ROBLOX_TEST = TESTS_DIR / "test_roblox_integration.py"


def _run_suite(script: Path, extra_args: list[str]) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-B", str(script)] + extra_args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return proc.returncode, proc.stdout, proc.stderr


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Blender Skills test suites (targeted or full).")
    parser.add_argument("--mode", choices=["targeted", "full"], default="targeted")
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--core-only", default="", help="Comma-separated targets for test_skills_core_regression.py")
    parser.add_argument("--roblox-only", default="", help="Comma-separated targets for test_roblox_integration.py")
    parser.add_argument("--blender-exe", default=None)
    parser.add_argument("--skills-manifest", default=None, help="Optional explicit Antigravity skills.json path for isolated verification")
    parser.add_argument("--claude-skills-dir", default=None, help="Optional explicit Claude skills junction directory for isolated verification")
    args = parser.parse_args()

    common = ["--blender-exe", args.blender_exe] if args.blender_exe else []
    core_args = list(common)
    if args.skills_manifest:
        core_args.extend(["--skills-manifest", args.skills_manifest])
    if args.claude_skills_dir:
        core_args.extend(["--claude-skills-dir", args.claude_skills_dir])
    rbx_args = list(common)

    if args.static_only:
        core_args.append("--static-only")
        rbx_args.append("--static-only")
    elif args.mode == "targeted" and not args.core_only and not args.roblox_only:
        # Default targeted smoke covers fast static checks + QA persistence gate without heavy Blender re-runs
        core_args.extend(["--only", "static,suite_f"])
        rbx_args.extend(["--only", "static,rbx7"])
    else:
        if args.core_only:
            core_args.extend(["--only", args.core_only])
        if args.roblox_only:
            rbx_args.extend(["--only", args.roblox_only])

    runs = [("core_regression", CORE_TEST, core_args), ("roblox_integration", ROBLOX_TEST, rbx_args)]
    summary = {"ok": True, "mode": "static_only" if args.static_only else args.mode, "suites": {}}

    overall_rc = 0
    for label, spath, sargs in runs:
        rc, out, err = _run_suite(spath, sargs)
        summary["suites"][label] = {"exit_code": rc, "ok": rc == 0}
        if rc != 0:
            summary["ok"] = False
            overall_rc = rc
            sys.stderr.write(f"\n--- {label} FAILED (exit {rc}) ---\n{out}\n{err}\n")

    pycaches = [str(p) for p in SKILLS_ROOT.rglob("__pycache__") if p.is_dir()]
    summary["pycache_dirs_in_skills"] = len(pycaches)
    if pycaches:
        summary["ok"] = False
        overall_rc = 1

    print(json.dumps(summary, indent=2))
    return overall_rc


if __name__ == "__main__":
    raise SystemExit(main())
