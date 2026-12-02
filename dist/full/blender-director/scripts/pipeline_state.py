#!/usr/bin/env python3
"""Persistent per-project pipeline state and context-loss recovery manager.

Stores task state strictly inside <workdir>/.blender_pipeline/<task_id>/ so any agent
(Antigravity, Claude Code, Codex) can resume cleanly after compaction or handoff.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parents[2]
PROFILES_PATH = SKILLS_ROOT / "references" / "pipeline" / "profiles.json"
SAFE_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SAFE_SCRIPT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
VALID_RESULT_STATUSES = ("PASS", "PASS_WITH_NOTES", "PARTIAL", "FAIL")
MATURITY_ORDER = {
    "NONE": 0,
    "PREPARED_FOR_EXPORT": 1,
    "EXPORTED": 2,
    "IMPORTED_IN_ENGINE": 3,
    "VALIDATED_IN_ENGINE": 4,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _validate_task_id(task_id: str) -> str:
    if not task_id or ".." in task_id or not SAFE_TASK_ID_RE.match(task_id):
        raise ValueError(f"Unsafe or invalid task_id '{task_id}'")
    return task_id


def _task_dir(workdir: str, task_id: str) -> Path:
    _validate_task_id(task_id)
    pipeline_root = (Path(workdir).resolve() / ".blender_pipeline").resolve()
    tdir = (pipeline_root / task_id).resolve()
    if not tdir.is_relative_to(pipeline_root) or tdir == pipeline_root:
        raise ValueError(f"Task directory escapes pipeline root: {tdir}")
    return tdir


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp_path, path)


@contextlib.contextmanager
def _task_lock(tdir: Path):
    tdir.mkdir(parents=True, exist_ok=True)
    lock_p = tdir / ".lock"
    with lock_p.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError(f"Another pipeline operation is active for '{tdir.name}'.") from exc
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _portable_path(p: Path, base_dir: Path | None = None) -> str:
    res = p.resolve()
    if base_dir is not None:
        try:
            return res.relative_to(base_dir.resolve()).as_posix()
        except ValueError:
            pass
    return res.as_posix()


def _file_snapshot(p: Path, base_dir: Path | None = None) -> dict:
    p_str = _portable_path(p, base_dir)
    if not p.exists():
        return {"path": p_str, "exists": False}
    if p.is_file():
        st = p.stat()
        h = hashlib.sha256(p.read_bytes()).hexdigest() if st.st_size < 100 * 1024 * 1024 else f"size:{st.st_size}"
        return {"path": p_str, "exists": True, "is_dir": False, "size": st.st_size, "mtime": st.st_mtime, "sha256": h}
    files = [x for x in p.rglob("*") if x.is_file()]
    return {"path": p_str, "exists": True, "is_dir": True, "file_count": len(files)}


def _detect_asset_changes(workdir: str, manifest: dict, state: dict) -> list[str]:
    wd_res = Path(workdir).resolve()
    changed: list[str] = []
    for snap in manifest.get("source_assets_snapshot", []):
        if snap.get("exists") and not snap.get("is_dir"):
            raw = snap.get("path", "")
            sp = Path(raw) if Path(raw).is_absolute() else (wd_res / raw)
            if not sp.is_file():
                changed.append(f"missing:{raw}")
            elif "sha256" in snap and not str(snap["sha256"]).startswith("size:"):
                if _sha256_file(sp) != snap["sha256"]:
                    changed.append(f"modified_source:{raw}")
    for raw, snap in state.get("working_asset_snapshots", {}).items():
        if snap.get("exists") and not snap.get("is_dir"):
            sp = Path(raw) if Path(raw).is_absolute() else (wd_res / raw)
            if not sp.is_file():
                changed.append(f"missing_working:{raw}")
            elif "sha256" in snap and not str(snap["sha256"]).startswith("size:"):
                if _sha256_file(sp) != snap["sha256"]:
                    changed.append(f"modified_working:{raw}")
    return changed


def cmd_init(args: argparse.Namespace) -> int:
    profiles = _load_json(PROFILES_PATH)
    task_types = profiles.get("task_types", {})
    asset_profiles = profiles.get("asset_profiles", {})
    engine_profiles = profiles.get("engine_profiles", {})
    stages_catalog = profiles.get("stages_catalog", {})

    task_type_aliases = {
        "character": "animated_character",
        "character_delivery": "animated_character",
        "animated_rig": "animated_character",
        "prop": "static_prop",
        "environment": "environment_kit",
        "accessory": "rigid_accessory_asset",
    }
    engine_aliases = {
        "web": "blend_only",
        "threejs": "blend_only",
        "three.js": "blend_only",
        "html5": "blend_only",
        "phaser": "blend_only",
        "pixijs": "blend_only",
        "glb": "blend_only",
        "gltf": "blend_only",
        "godot": "godot4_glb",
        "godot4": "godot4_glb",
        "unity": "unity_generic",
        "unreal": "unreal5_fbx",
        "unreal5": "unreal5_fbx",
        "roblox": "roblox_experience",
    }
    resolved_task_type = task_type_aliases.get(args.task_type, args.task_type)
    resolved_engine = engine_aliases.get(args.engine.lower(), args.engine)

    if resolved_task_type not in task_types:
        print(f"Error: unknown task_type '{args.task_type}'. Valid: {', '.join(sorted(task_types))}", file=sys.stderr)
        return 1
    if args.profile not in asset_profiles:
        print(f"Error: unknown profile '{args.profile}'. Valid: {', '.join(sorted(asset_profiles))}", file=sys.stderr)
        return 1
    if resolved_engine not in engine_profiles:
        print(f"Error: unknown engine '{args.engine}'. Valid: {', '.join(sorted(engine_profiles))}", file=sys.stderr)
        return 1

    tdir = _task_dir(args.workdir, args.task_id)
    with _task_lock(tdir):
        if ((tdir / "manifest.json").exists() or (tdir / "state.json").exists()) and not getattr(args, "force", False):
            print(f"Error: task '{args.task_id}' already exists in {tdir}. Use --force to overwrite.", file=sys.stderr)
            return 2

        (tdir / "results").mkdir(parents=True, exist_ok=True)
        (tdir / "evidence").mkdir(parents=True, exist_ok=True)

        tt = task_types[resolved_task_type]
        active_stages = tt["active_stages"]
        req_by_stage = tt["required_scripts_by_stage"]

        wd_res = Path(args.workdir).resolve()
        src_snapshots = []
        if args.source_assets:
            for item in args.source_assets.split(","):
                raw = item.strip()
                if raw:
                    src_snapshots.append(_file_snapshot(Path(raw), wd_res))

        working_snapshots: dict[str, dict] = {}
        if getattr(args, "working_asset", ""):
            for item in args.working_asset.split(","):
                raw = item.strip()
                if raw:
                    snap = _file_snapshot(Path(raw), wd_res)
                    working_snapshots[snap["path"]] = snap

        manifest = {
            "schema_version": "1.0.0",
            "task_id": args.task_id,
            "task_type": resolved_task_type,
            "requested_task_type": args.task_type,
            "profile": args.profile,
            "engine": resolved_engine,
            "requested_engine": args.engine,
            "goal": args.goal or "",
            "created_at": _now_iso(),
            "active_stages": active_stages,
            "required_scripts_by_stage": req_by_stage,
            "required_visual_angles": tt.get("required_visual_angles", []),
            "engine_validation_required": bool(tt.get("engine_validation_required", False) and resolved_engine != "blend_only"),
            "source_assets_snapshot": src_snapshots,
            "working_assets": sorted(working_snapshots.keys()),
        }

        stages_state: dict[str, dict] = {}
        for s_num in sorted(stages_catalog.keys(), key=int):
            sn = int(s_num)
            is_active = sn in active_stages
            stages_state[s_num] = {
                "name": stages_catalog[s_num],
                "status": "PENDING" if is_active else "NOT_APPLICABLE",
                "required_scripts": req_by_stage.get(s_num, []),
                "updated_at": _now_iso(),
            }

        first_stage = active_stages[0] if active_stages else 1
        stages_state[str(first_stage)]["status"] = "IN_PROGRESS"

        state = {
            "schema_version": "1.0.0",
            "task_id": args.task_id,
            "routing_tier": getattr(args, "tier", "production"),
            "current_stage": first_stage,
            "updated_at": _now_iso(),
            "stages": stages_state,
            "skills_used": [{"skill": "blender-director", "reason": "Pipeline initialization", "at": _now_iso()}],
            "executed_scripts": [],
            "latest_results": {},
            "working_asset_snapshots": working_snapshots,
            "visual_evidence": [],
            "pending_issues": [],
            "decisions": [],
            "export_maturity": "NONE",
            "export_records": [],
            "latest_qa_verdict": None,
            "telemetry_summary": {"events": 0, "total_context_bytes": 0, "total_tool_calls": 0, "total_failures": 0, "total_duration_ms": 0.0},
        }

        _save_json(tdir / "manifest.json", manifest)
        _save_json(tdir / "state.json", state)
    print(json.dumps({"ok": True, "task_dir": str(tdir), "current_stage": first_stage, "active_stages": active_stages}, indent=2))
    return 0


def cmd_record_telemetry(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    state_p = tdir / "state.json"
    state = _load_json(state_p)
    event = {
        "timestamp": _now_iso(),
        "step": args.step,
        "tier": args.tier or state.get("routing_tier", "production"),
        "specialists": list(dict.fromkeys(args.specialists or [])),
        "context_bytes": args.context_bytes,
        "context_tokens_approx": round(args.context_bytes / 4),
        "tool_calls": args.tool_calls,
        "failures": args.failures,
        "attempts": args.attempts,
        "duration_ms": round(args.duration_ms, 2),
    }
    tlog = tdir / "telemetry.jsonl"
    with tlog.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    summary = state.setdefault(
        "telemetry_summary",
        {"events": 0, "total_context_bytes": 0, "total_tool_calls": 0, "total_failures": 0, "total_duration_ms": 0.0},
    )
    summary["events"] += 1
    summary["total_context_bytes"] += args.context_bytes
    summary["total_tool_calls"] += args.tool_calls
    summary["total_failures"] += args.failures
    summary["total_duration_ms"] = round(summary["total_duration_ms"] + args.duration_ms, 2)
    state["updated_at"] = _now_iso()
    _save_json(state_p, state)
    print(json.dumps({"ok": True, "telemetry_summary": summary}, indent=2))
    return 0


def cmd_record_skill(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    state_p = tdir / "state.json"
    state = _load_json(state_p)
    existing = {x["skill"] for x in state["skills_used"]}
    if args.skill not in existing:
        state["skills_used"].append({"skill": args.skill, "reason": args.reason or "", "at": _now_iso()})
    state["updated_at"] = _now_iso()
    _save_json(state_p, state)
    print(json.dumps({"ok": True, "skills_used": [x["skill"] for x in state["skills_used"]]}, indent=2))
    return 0


def cmd_record_run(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    manifest = _load_json(tdir / "manifest.json")
    state = _load_json(tdir / "state.json")

    res_path = Path(args.result_json)
    if not res_path.is_file():
        print(f"Error: result JSON not found: {res_path}", file=sys.stderr)
        return 1
    result_data = _load_json(res_path)

    for req_key in ("schema_version", "script", "status", "summary_counts", "findings"):
        if req_key not in result_data:
            print(f"Error: invalid result JSON (missing '{req_key}')", file=sys.stderr)
            return 1

    script_id = str(result_data["script"])
    if not SAFE_SCRIPT_ID_RE.match(script_id):
        print(f"Error: unsafe script identifier '{script_id}'", file=sys.stderr)
        return 1
    if result_data["status"] not in VALID_RESULT_STATUSES:
        print(f"Error: invalid result status '{result_data['status']}'", file=sys.stderr)
        return 1
    if not isinstance(result_data.get("findings"), list) or not isinstance(result_data.get("summary_counts"), dict):
        print("Error: invalid result JSON ('findings' must be a list and 'summary_counts' a dict)", file=sys.stderr)
        return 1

    stage_str = str(args.stage)
    if stage_str not in state["stages"]:
        print(f"Error: invalid stage '{stage_str}'", file=sys.stderr)
        return 1

    # Store canonical copy in results/
    dest_name = f"stage{stage_str}_{script_id}.json"
    dest_path = tdir / "results" / dest_name
    _save_json(dest_path, result_data)
    result_sha256 = _sha256_file(dest_path)

    # Update working asset snapshot if tracked or passed
    wd_res = Path(args.workdir).resolve()
    working_snaps = dict(state.get("working_asset_snapshots", {}))
    if getattr(args, "working_asset", ""):
        for item in args.working_asset.split(","):
            raw = item.strip()
            if raw:
                snap = _file_snapshot(Path(raw), wd_res)
                working_snaps[snap["path"]] = snap
    else:
        for raw in list(working_snaps.keys()):
            working_snaps[raw] = _file_snapshot(Path(raw) if Path(raw).is_absolute() else (wd_res / raw), wd_res)
    state["working_asset_snapshots"] = working_snaps

    prov_sha = args.script_sha256 or result_data.get("provenance", {}).get("script_sha256", "")
    entry = {
        "stage": int(args.stage),
        "script": script_id,
        "script_version": result_data.get("script_version", "1.0.0"),
        "script_sha256": prov_sha,
        "result_sha256": result_sha256,
        "working_assets_sha256": {k: v.get("sha256", "") for k, v in working_snaps.items()},
        "mode": result_data.get("mode", "inspect"),
        "status": result_data["status"],
        "summary_counts": result_data["summary_counts"],
        "params_used": result_data.get("params_used", {}),
        "result_file": f"results/{dest_name}",
        "recorded_at": _now_iso(),
    }
    state["executed_scripts"].append(entry)
    state["latest_results"][script_id] = entry

    # Invalidate downstream results and stages if an earlier stage was re-recorded
    cur_stage = int(args.stage)
    stale_scripts = [sid for sid, meta in state["latest_results"].items() if int(meta.get("stage", 0)) > cur_stage]
    for sid in stale_scripts:
        del state["latest_results"][sid]
    for s_num in manifest.get("active_stages", []):
        if int(s_num) > cur_stage:
            s_key = str(s_num)
            if state["stages"][s_key]["status"] in ("PASSED", "PASSED_WITH_NOTES", "FAILED", "IN_PROGRESS"):
                state["stages"][s_key]["status"] = "PENDING"
                state["stages"][s_key]["updated_at"] = _now_iso()
    if cur_stage in manifest.get("active_stages", []) and cur_stage < int(state.get("current_stage", cur_stage)):
        state["current_stage"] = cur_stage
        state["stages"][stage_str]["status"] = "IN_PROGRESS"

    # Any new script run invalidates prior QA verdict
    state["latest_qa_verdict"] = None

    # Rebuild pending_issues cleanly from latest_results across all scripts
    new_pending = []
    for sid, latest_meta in state["latest_results"].items():
        rf = tdir / latest_meta["result_file"]
        if not rf.is_file():
            continue
        rdata = _load_json(rf)
        for fnd in rdata.get("findings", []):
            if fnd.get("severity") in ("BLOCKER", "MAJOR", "MINOR"):
                new_pending.append(
                    {
                        "source_script": sid,
                        "stage": latest_meta["stage"],
                        "id": fnd.get("id"),
                        "severity": fnd.get("severity"),
                        "category": fnd.get("category"),
                        "origin_hint": fnd.get("origin_hint"),
                        "message": fnd.get("message"),
                    }
                )
    state["pending_issues"] = new_pending

    if state["stages"][stage_str]["status"] == "PENDING":
        state["stages"][stage_str]["status"] = "IN_PROGRESS"
    state["stages"][stage_str]["updated_at"] = _now_iso()
    state["updated_at"] = _now_iso()
    _save_json(tdir / "state.json", state)

    print(
        json.dumps(
            {
                "ok": True,
                "stage": int(args.stage),
                "script": script_id,
                "status": result_data["status"],
                "invalidated_downstream_scripts": stale_scripts,
                "pending_issues_total": len(new_pending),
            },
            indent=2,
        )
    )
    return 0


def cmd_record_visual(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    state = _load_json(tdir / "state.json")

    img_p = Path(args.image)
    if not img_p.is_file() or img_p.stat().st_size == 0:
        print(f"Error: visual evidence image missing or empty: {img_p}", file=sys.stderr)
        return 2

    ev_dir = tdir / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    safe_angle = "".join(c if c.isalnum() or c in "-_" else "_" for c in args.angle)
    safe_shading = "".join(c if c.isalnum() or c in "-_" else "_" for c in args.shading)
    safe_suffix = "".join(c if c.isalnum() or c == "." else "" for c in img_p.suffix) or ".png"
    dest_name = f"{safe_angle}_{safe_shading}" + (f"_f{args.frame}" if args.frame is not None else "") + safe_suffix
    dest_p = ev_dir / dest_name
    shutil.copy2(img_p, dest_p)

    is_inspected = bool(getattr(args, "inspected", False) or (args.notes and args.notes.strip()))
    rec = {
        "angle": args.angle,
        "shading": args.shading,
        "frame": args.frame,
        "image_path": f"evidence/{dest_name}",
        "source_name": img_p.name,
        "size_bytes": dest_p.stat().st_size,
        "sha256": _sha256_file(dest_p),
        "inspected": is_inspected,
        "notes": args.notes or "",
        "recorded_at": _now_iso(),
    }
    state["visual_evidence"] = [
        v
        for v in state["visual_evidence"]
        if not (v.get("angle") == args.angle and v.get("shading") == args.shading and v.get("frame") == args.frame)
    ]
    state["visual_evidence"].append(rec)
    state["latest_qa_verdict"] = None
    state["updated_at"] = _now_iso()
    _save_json(tdir / "state.json", state)
    print(json.dumps({"ok": True, "recorded": rec}, indent=2))
    return 0


def cmd_record_decision(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    state = _load_json(tdir / "state.json")
    rec = {
        "stage": int(args.stage),
        "decision": args.decision,
        "rationale": args.rationale,
        "recorded_at": _now_iso(),
    }
    state["decisions"].append(rec)
    state["updated_at"] = _now_iso()
    _save_json(tdir / "state.json", state)
    print(json.dumps({"ok": True, "decisions_count": len(state["decisions"])}, indent=2))
    return 0


def cmd_record_export_status(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    state = _load_json(tdir / "state.json")
    maturity = args.maturity

    cur_maturity = state.get("export_maturity", "NONE")
    if MATURITY_ORDER[maturity] < MATURITY_ORDER.get(cur_maturity, 0):
        print(
            f"BLOCKED: Cannot regress export maturity from '{cur_maturity}' to '{maturity}'.",
            file=sys.stderr,
        )
        return 2

    exp_res = state.get("latest_results", {}).get("audit_export_readiness")
    if maturity in ("EXPORTED", "IMPORTED_IN_ENGINE", "VALIDATED_IN_ENGINE") and exp_res and exp_res.get("status") == "FAIL":
        print(
            f"BLOCKED: Cannot record {maturity} while audit_export_readiness status is FAIL.",
            file=sys.stderr,
        )
        return 2

    wd_res = Path(args.workdir).resolve()
    artifact_p = Path(args.artifact_path) if args.artifact_path else None
    ev_p = Path(args.evidence_file) if args.evidence_file else None
    has_exported_record = any(r.get("maturity") == "EXPORTED" for r in state.get("export_records", []))
    if maturity == "EXPORTED":
        if artifact_p is None or not artifact_p.is_file() or artifact_p.stat().st_size == 0:
            print("BLOCKED: Cannot record EXPORTED without an existing non-empty --artifact-path.", file=sys.stderr)
            return 2
    elif maturity in ("IMPORTED_IN_ENGINE", "VALIDATED_IN_ENGINE"):
        if not has_exported_record and (artifact_p is None or not artifact_p.is_file() or artifact_p.stat().st_size == 0):
            print(
                f"BLOCKED: Cannot record {maturity} without a prior EXPORTED record or an existing non-empty --artifact-path.",
                file=sys.stderr,
            )
            return 2
        if ev_p is None or not ev_p.is_file() or ev_p.stat().st_size == 0:
            print(
                f"BLOCKED: Cannot record {maturity} without a verifiable --evidence-file (engine import/test log or screenshot) on disk.",
                file=sys.stderr,
            )
            return 2

    ev_rel = ""
    ev_sha = ""
    if ev_p is not None and ev_p.is_file() and ev_p.stat().st_size > 0:
        ev_dir = tdir / "evidence"
        ev_dir.mkdir(parents=True, exist_ok=True)
        safe_ev_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in ev_p.name).lstrip(".") or "evidence.bin"
        ev_dest = ev_dir / f"export_{maturity.lower()}_{safe_ev_name}"
        shutil.copy2(ev_p, ev_dest)
        ev_rel = f"evidence/{ev_dest.name}"
        ev_sha = _sha256_file(ev_dest)

    artifact_sha = _sha256_file(artifact_p) if (artifact_p is not None and artifact_p.is_file()) else ""
    rec = {
        "maturity": maturity,
        "artifact_path": _portable_path(artifact_p, wd_res) if artifact_p else "",
        "artifact_sha256": artifact_sha,
        "evidence_file": ev_rel,
        "evidence_sha256": ev_sha,
        "notes": args.notes or "",
        "recorded_at": _now_iso(),
    }
    state["export_maturity"] = maturity
    state["export_records"].append(rec)
    state["latest_qa_verdict"] = None
    state["updated_at"] = _now_iso()
    _save_json(tdir / "state.json", state)
    print(json.dumps({"ok": True, "export_maturity": maturity, "record": rec}, indent=2))
    return 0


def cmd_advance_gate(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    manifest = _load_json(tdir / "manifest.json")
    state = _load_json(tdir / "state.json")
    stage_num = int(args.stage)
    stage_str = str(stage_num)

    if stage_str not in state["stages"]:
        print(f"Error: invalid stage '{stage_str}'", file=sys.stderr)
        return 1

    if stage_num not in manifest["active_stages"]:
        state["stages"][stage_str]["status"] = "NOT_APPLICABLE"
        _save_json(tdir / "state.json", state)
        print(json.dumps({"ok": True, "stage": stage_num, "status": "NOT_APPLICABLE"}, indent=2))
        return 0

    asset_changes = _detect_asset_changes(args.workdir, manifest, state)
    if asset_changes:
        state["latest_qa_verdict"] = None
        state["stages"][stage_str]["status"] = "FAILED"
        state["stages"][stage_str]["updated_at"] = _now_iso()
        _save_json(tdir / "state.json", state)
        print(
            json.dumps(
                {
                    "ok": False,
                    "gate_blocked": True,
                    "stage": stage_num,
                    "asset_changes": asset_changes,
                    "reason": "Tracked asset changed on disk after prior audit; re-run stage checks.",
                },
                indent=2,
            )
        )
        return 2

    blocked_prior = [
        stg
        for stg in manifest["active_stages"]
        if stg < stage_num and state["stages"][str(stg)]["status"] not in ("PASSED", "PASSED_WITH_NOTES")
    ]
    if blocked_prior:
        print(
            json.dumps(
                {
                    "ok": False,
                    "gate_blocked": True,
                    "stage": stage_num,
                    "blocked_prior_stages": blocked_prior,
                    "reason": f"Prior active stage(s) {blocked_prior} have not passed.",
                },
                indent=2,
            )
        )
        return 2

    req_scripts = manifest["required_scripts_by_stage"].get(stage_str, [])
    missing_scripts: list[str] = []
    failed_scripts: list[dict] = []
    has_notes = False

    for sid in req_scripts:
        if sid == "run_qa_gate":
            qv = state.get("latest_qa_verdict")
            qa_report_p = tdir / "qa_report.json"
            if not qv or qv.get("stale") or not qa_report_p.is_file():
                missing_scripts.append("run_qa_gate")
            elif qv.get("verdict") in ("FAIL", "PARTIAL"):
                failed_scripts.append({"script": "run_qa_gate", "status": qv.get("verdict")})
            elif qv.get("verdict") == "PASS WITH NOTES":
                has_notes = True
            continue

        latest = state["latest_results"].get(sid)
        if not latest or latest.get("stage") != stage_num:
            missing_scripts.append(sid)
            continue

        rpath = (tdir / latest.get("result_file", "")).resolve()
        if not rpath.is_relative_to(tdir) or not rpath.is_file():
            failed_scripts.append({"script": sid, "status": "CORRUPT_OR_MISSING_RESULT"})
            continue
        expected_sha = latest.get("result_sha256", "")
        if expected_sha and _sha256_file(rpath) != expected_sha:
            failed_scripts.append({"script": sid, "status": "RESULT_SHA256_MISMATCH"})
            continue

        st = latest["status"]
        blockers = latest.get("summary_counts", {}).get("BLOCKER", 0)
        if st in ("FAIL", "PARTIAL") or blockers > 0:
            failed_scripts.append({"script": sid, "status": st, "blockers": blockers})
        elif st == "PASS_WITH_NOTES":
            has_notes = True

    if missing_scripts or failed_scripts:
        state["stages"][stage_str]["status"] = "FAILED"
        state["stages"][stage_str]["updated_at"] = _now_iso()
        _save_json(tdir / "state.json", state)
        print(
            json.dumps(
                {
                    "ok": False,
                    "gate_blocked": True,
                    "stage": stage_num,
                    "missing_required_scripts": missing_scripts,
                    "failed_scripts": failed_scripts,
                },
                indent=2,
            )
        )
        return 2

    new_st = "PASSED_WITH_NOTES" if has_notes else "PASSED"
    state["stages"][stage_str]["status"] = new_st
    state["stages"][stage_str]["updated_at"] = _now_iso()

    # Advance current_stage to next active stage
    next_stage = stage_num
    for stg in manifest["active_stages"]:
        if stg > stage_num:
            next_stage = stg
            if state["stages"][str(stg)]["status"] == "PENDING":
                state["stages"][str(stg)]["status"] = "IN_PROGRESS"
            break
    state["current_stage"] = next_stage
    state["updated_at"] = _now_iso()
    _save_json(tdir / "state.json", state)
    print(json.dumps({"ok": True, "gate_blocked": False, "stage_status": new_st, "next_stage": next_stage}, indent=2))
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    tdir = _task_dir(args.workdir, args.task_id)
    manifest = _load_json(tdir / "manifest.json")
    state = _load_json(tdir / "state.json")

    blockers = [i for i in state["pending_issues"] if i.get("severity") == "BLOCKER"]
    majors = [i for i in state["pending_issues"] if i.get("severity") == "MAJOR"]
    summary = {
        "task_id": manifest["task_id"],
        "task_type": manifest["task_type"],
        "profile": manifest["profile"],
        "engine": manifest["engine"],
        "current_stage": state["current_stage"],
        "current_stage_name": state["stages"][str(state["current_stage"])]["name"],
        "stages": {k: {"name": v["name"], "status": v["status"], "required": v["required_scripts"]} for k, v in state["stages"].items()},
        "skills_used": [x["skill"] for x in state["skills_used"]],
        "executed_scripts_latest": {
            k: {"status": v["status"], "stage": v["stage"], "sha256": v.get("script_sha256", "")[:12]}
            for k, v in state["latest_results"].items()
        },
        "visual_evidence_count": len(state["visual_evidence"]),
        "open_blockers": blockers,
        "open_majors": majors,
        "export_maturity": state["export_maturity"],
        "latest_qa_verdict": state.get("latest_qa_verdict"),
        "decisions_count": len(state["decisions"]),
    }

    if args.format == "json":
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        lines = [
            f"# Pipeline Recovery Brief — `{manifest['task_id']}`",
            f"- **Type:** `{manifest['task_type']}` | **Profile:** `{manifest['profile']}` | **Engine:** `{manifest['engine']}`",
            f"- **Current Stage:** `{state['current_stage']}` ({summary['current_stage_name']})",
            f"- **Export Maturity:** `{state['export_maturity']}` | **Latest QA:** `{(state.get('latest_qa_verdict') or {}).get('verdict', 'NONE')}`",
            f"- **Open Blockers:** `{len(blockers)}` | **Open Majors:** `{len(majors)}` | **Visuals:** `{len(state['visual_evidence'])}`",
            "",
            "## Stages",
        ]
        for k in sorted(state["stages"].keys(), key=int):
            st = state["stages"][k]
            lines.append(f"- Stage {k} ({st['name']}): **{st['status']}** | Required: `{st['required_scripts']}`")
        if blockers:
            lines.append("\n## Open Blockers")
            for b in blockers[:10]:
                lines.append(f"- [{b['source_script']}] `{b['id']}`: {b['message']}")
        print("\n".join(lines))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Persistent pipeline state manager.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--workdir", required=True)
    p_init.add_argument("--task-id", required=True)
    p_init.add_argument("--task-type", required=True)
    p_init.add_argument("--profile", required=True)
    p_init.add_argument("--engine", default="blend_only")
    p_init.add_argument("--goal", default="")
    p_init.add_argument("--source-assets", default="")
    p_init.add_argument("--working-asset", default="")
    p_init.add_argument("--tier", default="production", choices=["lite", "standard", "production"])
    p_init.add_argument("--force", action="store_true")

    p_tel = sub.add_parser("record-telemetry")
    p_tel.add_argument("--workdir", required=True)
    p_tel.add_argument("--task-id", required=True)
    p_tel.add_argument("--step", default="route")
    p_tel.add_argument("--tier", default="")
    p_tel.add_argument("--specialists", nargs="*", default=[])
    p_tel.add_argument("--context-bytes", type=int, default=0)
    p_tel.add_argument("--tool-calls", type=int, default=0)
    p_tel.add_argument("--failures", type=int, default=0)
    p_tel.add_argument("--attempts", type=int, default=1)
    p_tel.add_argument("--duration-ms", type=float, default=0.0)

    p_sk = sub.add_parser("record-skill")
    p_sk.add_argument("--workdir", required=True)
    p_sk.add_argument("--task-id", required=True)
    p_sk.add_argument("--skill", required=True)
    p_sk.add_argument("--reason", default="")

    p_run = sub.add_parser("record-run")
    p_run.add_argument("--workdir", required=True)
    p_run.add_argument("--task-id", required=True)
    p_run.add_argument("--stage", type=int, required=True)
    p_run.add_argument("--result-json", required=True)
    p_run.add_argument("--script-sha256", default="")
    p_run.add_argument("--working-asset", default="")

    p_vis = sub.add_parser("record-visual")
    p_vis.add_argument("--workdir", required=True)
    p_vis.add_argument("--task-id", required=True)
    p_vis.add_argument("--angle", required=True)
    p_vis.add_argument("--shading", required=True)
    p_vis.add_argument("--image", required=True)
    p_vis.add_argument("--frame", type=int, default=None)
    p_vis.add_argument("--notes", default="")
    p_vis.add_argument("--inspected", action="store_true")

    p_dec = sub.add_parser("record-decision")
    p_dec.add_argument("--workdir", required=True)
    p_dec.add_argument("--task-id", required=True)
    p_dec.add_argument("--stage", type=int, required=True)
    p_dec.add_argument("--decision", required=True)
    p_dec.add_argument("--rationale", required=True)

    p_exp = sub.add_parser("record-export-status")
    p_exp.add_argument("--workdir", required=True)
    p_exp.add_argument("--task-id", required=True)
    p_exp.add_argument("--maturity", required=True, choices=["PREPARED_FOR_EXPORT", "EXPORTED", "IMPORTED_IN_ENGINE", "VALIDATED_IN_ENGINE"])
    p_exp.add_argument("--artifact-path", default="")
    p_exp.add_argument("--evidence-file", default="")
    p_exp.add_argument("--notes", default="")

    p_adv = sub.add_parser("advance-gate")
    p_adv.add_argument("--workdir", required=True)
    p_adv.add_argument("--task-id", required=True)
    p_adv.add_argument("--stage", type=int, required=True)

    p_res = sub.add_parser("resume")
    p_res.add_argument("--workdir", required=True)
    p_res.add_argument("--task-id", required=True)
    p_res.add_argument("--format", default="markdown", choices=["markdown", "json"])

    p_st = sub.add_parser("status")
    p_st.add_argument("--workdir", required=True)
    p_st.add_argument("--task-id", required=True)
    p_st.add_argument("--format", default="json", choices=["markdown", "json"])

    args = parser.parse_args()
    dispatch = {
        "init": cmd_init,
        "record-telemetry": cmd_record_telemetry,
        "record-skill": cmd_record_skill,
        "record-run": cmd_record_run,
        "record-visual": cmd_record_visual,
        "record-decision": cmd_record_decision,
        "record-export-status": cmd_record_export_status,
        "advance-gate": cmd_advance_gate,
        "resume": cmd_resume,
        "status": cmd_resume,
    }
    try:
        if args.cmd in ("init", "resume", "status"):
            return dispatch[args.cmd](args)
        tdir = _task_dir(args.workdir, args.task_id)
        with _task_lock(tdir):
            return dispatch[args.cmd](args)
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
