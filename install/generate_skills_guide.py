#!/usr/bin/env python3
"""Dynamically generate SKILLS_GUIDE.md directly from skills/*/SKILL.md frontmatter and links.

Zero manual catalog maintenance and zero external YAML dependencies.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO_ROOT / "skills"
OUT_PATH = REPO_ROOT / "SKILLS_GUIDE.md"


def parse_frontmatter(skill_md: Path) -> dict[str, str]:
    txt = skill_md.read_text(encoding="utf-8")
    if not txt.startswith("---"):
        raise ValueError(f"{skill_md} missing YAML frontmatter start")
    end_idx = txt.find("\n---", 3)
    if end_idx == -1:
        raise ValueError(f"{skill_md} missing YAML frontmatter end")
    fm_lines = txt[3:end_idx].splitlines()
    data: dict[str, str] = {}
    for line in fm_lines:
        m = re.match(r"^\s*([A-Za-z0-9_-]+)\s*:\s*(.+?)\s*$", line)
        if not m:
            continue
        k, v = m.group(1), m.group(2).strip()
        if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
            v = v[1:-1]
        data[k] = v

    # Extract concise reference & script dependencies directly from body links
    body = txt[end_idx + 4 :]
    refs = sorted(set(re.findall(r"(?:\.\./)?references/[A-Za-z0-9_.\-/]+\.(?:md|py|json)", body)))
    scripts = sorted(set(re.findall(r"scripts/[A-Za-z0-9_.\-]+\.py", body)))
    data["_refs"] = ", ".join(f"`{r}`" for r in refs[:4]) if refs else "—"
    data["_scripts"] = ", ".join(f"`{s}`" for s in scripts[:4]) if scripts else "—"
    return data


def classify_skill(name: str, role: str) -> str:
    if role == "orchestrator" or name == "blender-director":
        return "1. Pipeline Orchestration"
    if name in {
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
        "collision-proxy",
        "lod-pipeline",
    }:
        return "2. Production Core, Fitting & Engine Export"
    if name in {
        "blender-modeler",
        "character-artist",
        "creature-artist",
        "environment-artist",
        "hard-surface",
        "prop-artist",
        "vehicle-artist",
        "vegetation-artist",
        "sculpting",
        "retopology",
        "uv-workflow",
        "materials",
        "texture-workflow",
        "hair-groom",
        "cloth-sim",
        "physics-sim",
        "geometry-nodes",
        "procedural-modeling",
        "lighting",
        "lookdev",
        "camera-cinematography",
        "compositing",
        "rendering",
        "scene-assembly",
        "set-dressing",
        "archviz",
        "vfx-fx",
    }:
        return "3. Modeling, Lookdev, Simulation & Scene Specialists"
    if name.endswith("-style") or name in {
        "indie-horror-aesthetics",
        "analog-found-footage-horror",
        "cosmic-eldritch-horror",
        "mascot-puppet-horror",
        "neon-retrofuturism",
        "visual-console-eras",
    }:
        return "4. Art Direction & Visual Styles"
    if name.endswith("-worlds") or name.endswith("-mood") or name.startswith("genre-") or name == "character-archetypes":
        return "5. Worlds, Genres, Moods & Archetypes"
    return "6. Additional Specialists"


def build_markdown() -> str:
    skill_dirs = sorted(
        (d for d in SKILLS_DIR.iterdir() if d.is_dir() and d.name != "references" and (d / "SKILL.md").is_file()),
        key=lambda d: d.name.lower(),
    )
    groups: dict[str, list[dict[str, str]]] = {}
    for sd in skill_dirs:
        meta = parse_frontmatter(sd / "SKILL.md")
        name = meta.get("name", sd.name)
        role = meta.get("role", "specialist")
        cat = classify_skill(name, role)
        meta["_dir"] = sd.name
        meta["_category"] = cat
        groups.setdefault(cat, []).append(meta)

    lines = [
        "# Blender Skills Dynamic Catalog (`SKILLS_GUIDE.md`)",
        "",
        f"> **Auto-generated dynamically** from `skills/*/SKILL.md` frontmatter via [`install/generate_skills_guide.py`](./install/generate_skills_guide.py). Total active Blender Skills: **{len(skill_dirs)}** (shared `skills/references/` excluded from agent skill registration).",
        "",
        "## Summary by Category",
        "",
        "| Category | Skills Count |",
        "|---|---|",
    ]
    for cat in sorted(groups.keys()):
        lines.append(f"| {cat} | {len(groups[cat])} |")

    lines.extend(["", "---", ""])

    for cat in sorted(groups.keys()):
        lines.append(f"## {cat}")
        lines.append("")
        lines.append("| Name | Version | Purpose (`description`) | Triggers / Usage Situations | Related Skills & Key Dependencies |")
        lines.append("|---|---|---|---|---|")
        for m in sorted(groups[cat], key=lambda x: x.get("name", x["_dir"])):
            name = m.get("name", m["_dir"])
            ver = m.get("version", "1.0.0")
            desc = m.get("description", "").replace("|", "\\|")
            triggers = (m.get("triggers") or "General invocation for domain").replace("|", "\\|")
            rel_skills = (m.get("related-skills") or "—").replace("|", "\\|")
            deps_parts = [f"Skills: {rel_skills}"]
            if m["_refs"] != "—":
                deps_parts.append(f"Refs: {m['_refs']}")
            if m["_scripts"] != "—":
                deps_parts.append(f"Scripts: {m['_scripts']}")
            deps = "; ".join(deps_parts).replace("|", "\\|")
            lines.append(f"| [`{name}`](./skills/{m['_dir']}/SKILL.md) | `{ver}` | {desc} | {triggers} | {deps} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or verify SKILLS_GUIDE.md from SKILL.md metadata.")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if SKILLS_GUIDE.md is out of date.")
    args = parser.parse_args()

    rendered = build_markdown()
    if args.check:
        if not OUT_PATH.is_file() or OUT_PATH.read_text(encoding="utf-8") != rendered:
            sys.stderr.write("SKILLS_GUIDE.md is out of date. Run: python -B install/generate_skills_guide.py\n")
            return 1
        print("SKILLS_GUIDE.md is up to date.")
        return 0

    OUT_PATH.write_text(rendered, encoding="utf-8")
    print(f"Generated {OUT_PATH} successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
