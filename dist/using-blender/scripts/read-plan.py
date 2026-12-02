#!/usr/bin/env python3
"""Read selected sections from specialist files for a single-step batch plan."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import time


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
VALID_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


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


def resolve_dependencies(root: Path, slugs: list[str]) -> list[str]:
    """Expand required dependencies from references/catalog.json while preserving order and deduplicating."""
    ordered = list(dict.fromkeys(slugs))
    catalog_path = root / "references" / "catalog.json"
    if not catalog_path.is_file():
        return ordered
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    resolved: list[str] = []
    seen: set[str] = set()

    def visit(slug: str) -> None:
        if slug in seen:
            return
        seen.add(slug)
        entry = catalog.get(slug)
        if entry:
            for dep in entry.get("required", []):
                visit(dep)
        resolved.append(slug)

    for slug in ordered:
        visit(slug)
    return resolved


def planning_excerpt(root: Path, skill: str, tier: str = "standard") -> str:
    if not VALID_SLUG.fullmatch(skill):
        raise ValueError(f"Invalid specialist slug: {skill!r}")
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
        fallback = ("Core Doctrine", "Workflow") if tier == "lite" else ("Core Doctrine", "Workflow", "Constraints")
        matched = False
        for position, (index, level, title) in enumerate(sections):
            if title in fallback:
                end = next((i for i, depth, _ in sections[position + 1:] if depth <= level), len(lines))
                output.extend([f"\nLines {index + 1}–{end}", *lines[index:end]])
                matched = True
        if not matched:
            end = min(len(lines), 30 if tier == "lite" else 45)
            output.extend([f"\nLines 1–{end}", *lines[:end]])
    return "\n".join(output).rstrip()


def bound_excerpts(excerpts: list[str], max_chars: int) -> str:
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
    start = time.perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("specialists", nargs="+")
    parser.add_argument("--max-chars", type=int, default=18000, help="Max stdout chars (0 = unlimited, default 18000)")
    parser.add_argument("--tier", choices=("lite", "standard", "production"), default="standard")
    parser.add_argument("--resolve-deps", action="store_true", help="Include required dependencies from catalog.json")
    parser.add_argument("--telemetry-out", type=Path, help="Optional JSONL file to append batch telemetry")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        names = resolve_dependencies(root, args.specialists) if args.resolve_deps else list(dict.fromkeys(args.specialists))
        excerpts = [planning_excerpt(root, name, tier=args.tier) for name in names]
        output = bound_excerpts(excerpts, args.max_chars)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    encoded = (output + "\n").encode("utf-8")
    if args.telemetry_out is not None:
        args.telemetry_out.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "event": "batch_read_plan",
            "tier": args.tier,
            "specialists": names,
            "context_bytes": len(encoded),
            "context_chars": len(output),
            "context_tokens_approx": round(len(output) / 4),
            "duration_ms": round((time.perf_counter() - start) * 1000, 2),
        }
        with args.telemetry_out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    sys.stdout.buffer.write(encoded)


if __name__ == "__main__":
    main()
