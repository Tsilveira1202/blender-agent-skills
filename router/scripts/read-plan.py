#!/usr/bin/env python3
"""Read selected sections from the actual specialist files for a read-only plan."""

import argparse
from pathlib import Path
import re
import sys


SECTIONS = {
    "blender-director": ("Core Architecture (V2.1)", "9-Stage Gated Production Pipeline", "2. Prepare & Run Safe-Mode Blender Scripts"),
    "rigging": ("Core Doctrine", "Required Validation Scripts"),
    "accessory-fitting": ("Core Doctrine", "Fitting Pipeline (Stage 5)"),
    "character-artist": ("Animation-Ready Requirements", "Constraints"),
    "animation": ("Core Doctrine",),
    "asset-optimization": ("Workflow", "Constraints"),
    "qa-review": ("Core Doctrine", "Visual Inspection Rules (`look`)"),
    "export-pipeline": ("Export Maturity Model (Mandatory)", "Pre-Export Gate & Formats"),
    "unity-export": ("Export Maturity Model (Unity)", "Unity-Specific Risk Checks"),
}
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def headings(lines):
    """Yield real Markdown headings while skipping examples inside code fences."""
    fence = None
    for index, line in enumerate(lines):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker[1]
            if fence is None:
                fence = token
            elif token.startswith(fence):
                fence = None
            continue
        heading = HEADING.match(line) if fence is None else None
        if heading:
            yield index, len(heading[1]), heading[2]


def planning_excerpt(root, skill):
    relative = Path("references/library") / skill / "specialist.md"
    path = (root / relative).resolve(strict=True)
    if path != root / relative:
        raise ValueError(f"Expected a regular specialist path: {relative.as_posix()}")
    lines = path.read_text(encoding="utf-8").splitlines()
    sections = list(headings(lines))
    requested = set(SECTIONS[skill])
    output = [f"# Source: {relative.as_posix()}"]
    for position, (index, level, title) in enumerate(sections):
        if title not in requested:
            continue
        end = next((i for i, depth, _ in sections[position + 1:] if depth <= level), len(lines))
        output.extend([f"\nLines {index + 1}–{end}", *lines[index:end]])
        requested.remove(title)
    if requested:
        raise ValueError(f"Read {relative.as_posix()} directly. Missing sections: {', '.join(sorted(requested))}")
    return "\n".join(output).rstrip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("specialists", nargs="+", choices=sorted(SECTIONS))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        output = "\n\n".join(planning_excerpt(root, name) for name in dict.fromkeys(args.specialists))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    sys.stdout.buffer.write((output + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
