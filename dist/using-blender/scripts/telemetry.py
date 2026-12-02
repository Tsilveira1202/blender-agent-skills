#!/usr/bin/env python3
"""Lightweight telemetry logger and summarizer for using-blender routing and execution."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys


def record_event(
    log_path: Path,
    *,
    tier: str,
    specialists: list[str],
    context_bytes: int = 0,
    tool_calls: int = 0,
    failures: int = 0,
    attempts: int = 1,
    step: str = "route",
    duration_ms: float = 0.0,
    notes: str = "",
) -> dict:
    event = {
        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "step": step,
        "tier": tier,
        "specialists": list(dict.fromkeys(specialists)),
        "context_bytes": context_bytes,
        "context_tokens_approx": round(context_bytes / 4),
        "tool_calls": tool_calls,
        "failures": failures,
        "attempts": attempts,
        "duration_ms": round(duration_ms, 2),
        "notes": notes,
    }
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def summarize_log(log_path: Path) -> dict:
    if not log_path.is_file():
        return {"events": 0, "specialists": [], "total_context_bytes": 0, "total_tool_calls": 0, "total_failures": 0, "total_attempts": 0, "total_duration_ms": 0.0, "by_step": {}}
    events = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    specialists: list[str] = []
    by_step: dict[str, dict] = {}
    for ev in events:
        for s in ev.get("specialists", []):
            if s not in specialists:
                specialists.append(s)
        step = ev.get("step", "unknown")
        bucket = by_step.setdefault(step, {"count": 0, "duration_ms": 0.0, "failures": 0, "tool_calls": 0})
        bucket["count"] += 1
        bucket["duration_ms"] = round(bucket["duration_ms"] + float(ev.get("duration_ms", 0.0)), 2)
        bucket["failures"] += int(ev.get("failures", 0))
        bucket["tool_calls"] += int(ev.get("tool_calls", 0))
    total_bytes = sum(int(ev.get("context_bytes", 0)) for ev in events)
    return {
        "events": len(events),
        "tier": events[-1].get("tier") if events else None,
        "specialists": specialists,
        "total_context_bytes": total_bytes,
        "total_context_tokens_approx": round(total_bytes / 4),
        "total_tool_calls": sum(int(ev.get("tool_calls", 0)) for ev in events),
        "total_failures": sum(int(ev.get("failures", 0)) for ev in events),
        "total_attempts": sum(int(ev.get("attempts", 0)) for ev in events),
        "total_duration_ms": round(sum(float(ev.get("duration_ms", 0.0)) for ev in events), 2),
        "by_step": by_step,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    rec = sub.add_parser("record", help="Append a telemetry event")
    rec.add_argument("--log", type=Path, required=True)
    rec.add_argument("--tier", choices=("direct", "lite", "standard", "production"), required=True)
    rec.add_argument("--step", default="route")
    rec.add_argument("--specialists", nargs="*", default=[])
    rec.add_argument("--context-bytes", type=int, default=0)
    rec.add_argument("--tool-calls", type=int, default=0)
    rec.add_argument("--failures", type=int, default=0)
    rec.add_argument("--attempts", type=int, default=1)
    rec.add_argument("--duration-ms", type=float, default=0.0)
    rec.add_argument("--notes", default="")

    summ = sub.add_parser("summary", help="Summarize a telemetry JSONL log")
    summ.add_argument("--log", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "record":
        out = record_event(
            args.log,
            tier=args.tier,
            specialists=args.specialists,
            context_bytes=args.context_bytes,
            tool_calls=args.tool_calls,
            failures=args.failures,
            attempts=args.attempts,
            step=args.step,
            duration_ms=args.duration_ms,
            notes=args.notes,
        )
    else:
        out = summarize_log(args.log)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
