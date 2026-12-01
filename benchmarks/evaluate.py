"""Measure packaging overhead and score observed routing evidence by scenario."""

import argparse
import collections
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_distribution import parse_skill


def specification():
    cases = json.loads((ROOT / "benchmarks/cases.json").read_bytes())
    catalog = json.loads((ROOT / "dist/using-blender/references/catalog.json").read_bytes())
    if len(cases) < 40 or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Benchmark requires at least 40 scenarios with unique IDs.")
    for case in cases:
        required = set(case["required"])
        optional = set(case["optional"])
        if (required & optional) or ((required | optional) - catalog.keys()):
            raise ValueError(f"Invalid expected specialists for {case['id']}")
        for name in required:
            if not set(catalog[name]["required"]) <= required:
                raise ValueError(f"Mandatory dependency omitted for {case['id']}: {name}")
    return {case["id"]: case for case in cases}, catalog


def discovery():
    roots = (ROOT / "dist/using-blender", ROOT / "dist/full")
    stats = {}
    for mode, root in zip(("router", "full"), roots):
        documents = [parse_skill(path.read_text(encoding="utf-8"), path.parent.name) for path in root.rglob("SKILL.md")]
        metadata = "".join(f"{item['name']}\n{item['description']}\n" for item in documents)
        stats[mode] = {"entrypoints": len(documents), "metadata_utf8_bytes": len(metadata.encode("utf-8")),
                       "metadata_characters": len(metadata), "tokens_approx_chars_divided_by_4": round(len(metadata) / 4)}
    return stats


def score(cases, catalog, path):
    groups = collections.defaultdict(list)
    seen = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        mode, model, case_id = row["mode"], row["model"], row["case"]
        activation = row.get("activation", "automatic")
        key = (mode, model, activation, case_id)
        if key in seen or mode not in ("router", "full") or case_id not in cases or activation not in ("automatic", "explicit"):
            raise ValueError(f"Duplicate or invalid observation: {key}")
        seen.add(key)
        case = cases[case_id]
        consulted = set(row["consulted"])
        if consulted - catalog.keys():
            raise ValueError(f"Unknown observed specialist: {consulted - catalog.keys()}")
        missing = set(case["required"]) - consulted
        extra = consulted - set(case["required"]) - set(case["optional"])
        broken = {dep for name in consulted for dep in catalog[name]["required"]} - consulted
        correct_activation = (
            row["router_opened"] == bool(case["required"]) if mode == "router"
            else bool(consulted) == bool(case["required"])
        )
        groups[(mode, model, activation)].append({
            "case": case_id, "activation_correct": correct_activation if activation == "automatic" else None,
            "required_found": len(set(case["required"]) & consulted),
            "required_total": len(case["required"]),
            "unnecessary": sorted(extra), "missing": sorted(missing), "missing_dependencies": sorted(broken),
            **{key: row[key] for key in ("duration_ms", "reads", "input_tokens", "cached_input_tokens",
                                         "completion", "technical_quality", "evidence_quality", "pipeline_preserved")
               if key in row},
        })
    result = []
    for (mode, model, activation), rows in sorted(groups.items()):
        required = sum(row["required_total"] for row in rows)
        found = sum(row["required_found"] for row in rows)
        averages = {key: statistics.mean([row[key] for row in rows if key in row])
                    for key in ("duration_ms", "reads", "input_tokens", "cached_input_tokens")
                    if any(key in row for row in rows)}
        result.append({"mode": mode, "model": model, "activation": activation, "cases_run": len(rows),
                       "activation_accuracy": sum(row["activation_correct"] for row in rows) / len(rows)
                       if activation == "automatic" else None,
                       "required_recall": found / required if required else None,
                       "cases_without_unnecessary_reads": sum(not row["unnecessary"] for row in rows),
                       "averages_where_reported": averages, "cases": rows})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path)
    args = parser.parse_args()
    cases, catalog = specification()
    result = {"prepared_scenarios": len(cases), "structural_discovery": discovery(),
              "model_evaluations": score(cases, catalog, args.observations) if args.observations else []}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
