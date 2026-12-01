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
    output = [f"# Source: {relative.as_posix()}"]
    if skill in SECTIONS:
        requested = set(SECTIONS[skill])
        for position, (index, level, title) in enumerate(sections):
            if title not in requested:
                continue
            end = next((i for i, depth, _ in sections[position + 1:] if depth <= level), len(lines))
            output.extend([f"\nLines {index + 1}–{end}", *lines[index:end]])
            requested.remove(title)
        if requested:
            raise ValueError(f"Read {relative.as_posix()} directly. Missing sections: {', '.join(sorted(requested))}")
    else:
        fallback = ("Core Doctrine", "Workflow", "Constraints")
        matched = False
        for position, (index, level, title) in enumerate(sections):
            if title in fallback:
                end = next((i for i, depth, _ in sections[position + 1:] if depth <= level), len(lines))
                output.extend([f"\nLines {index + 1}–{end}", *lines[index:end]])
                matched = True
        if not matched:
            end = min(len(lines), 45)
            output.extend([f"\nLines 1–{end}", *lines[:end]])
    return "\n".join(output).rstrip()


def bound_excerpts(excerpts, max_chars):
    """Bound combined output to max_chars so CLI stdout does not spill/truncate."""
    combined = "\n\n".join(excerpts)
    if max_chars <= 0 or len(combined) <= max_chars:
        return combined
    budget = max(250, (max_chars - 80 * len(excerpts)) // len(excerpts))
    trimmed = []
    for block in excerpts:
        if len(block) <= budget:
            trimmed.append(block)
        else:
            cut = block[:budget].rsplit("\n", 1)[0]
            trimmed.append(f"{cut}\n[... truncated to fit {max_chars} chars; read Source directly if needed]")
    return "\n\n".join(trimmed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("specialists", nargs="+")
    parser.add_argument("--max-chars", type=int, default=0, help="Optional max stdout chars (0 = unlimited)")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        excerpts = [planning_excerpt(root, name) for name in dict.fromkeys(args.specialists)]
        output = bound_excerpts(excerpts, args.max_chars)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    sys.stdout.buffer.write((output + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
