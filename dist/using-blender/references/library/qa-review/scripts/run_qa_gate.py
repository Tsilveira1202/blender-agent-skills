#!/usr/bin/env python3
"""Independent executable QA Gate for Blender production pipelines.

Reads ONLY persisted artifacts inside <workdir>/.blender_pipeline/<task_id>/
(manifest.json, state.json, results/*.json, and evidence files on disk) rather than
trusting prior prose conclusions. Enforces required check coverage, contradiction
detection, 5-dimension scoring, Export Maturity Model, and standardized verdicts:
PASS | PASS WITH NOTES | PARTIAL | FAIL.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parents[2]
PROFILES_PATH = SKILLS_ROOT / "references" / "pipeline" / "profiles.json"

DIMENSIONS = ("structural", "geometric", "anatomical", "visual", "functional")
SAFE_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _save_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp_path.write_text(text, encoding="utf-8")
    os.replace(tmp_path, path)


@contextlib.contextmanager
def _task_lock(tdir: Path):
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


def _make_issue(
    fid: str,
    severity: str,
    dimension: str,
    source: str,
    message: str,
    certainty: str = "PROVEN",
    origin_hint: str = "qa_gate",
    evidence: dict | None = None,
) -> dict:
    dim = dimension if dimension in DIMENSIONS else "functional"
    return {
        "id": fid,
        "severity": severity,
        "dimension": dim,
        "source": source,
        "certainty": certainty,
        "origin_hint": origin_hint,
        "message": message,
        "evidence": evidence or {},
    }


def _angle_matches(recorded_angles: list[str], required_angle: str) -> bool:
    req = required_angle.lower()
    aliases = {
        "three_quarter": ("three_quarter", "3_4", "3/4", "hero"),
        "grip_closeup": ("grip_closeup", "grip", "hand_grip", "closeup"),
        "hero_camera": ("hero_camera", "camera", "hero"),
    }
    valid_tokens = aliases.get(req, (req,))
    for rec in recorded_angles:
        rl = rec.lower()
        for tok in valid_tokens:
            if tok in rl:
                return True
    return False


def _resolve_recorded_path(raw: str, tdir: Path, workdir_p: Path, restrict_to_tdir: bool = False) -> Path:
    if not raw:
        return Path("")
    cand_p = Path(raw)
    if restrict_to_tdir:
        if cand_p.is_absolute():
            return Path("")
        resolved = (tdir / cand_p).resolve()
        return resolved if resolved.is_relative_to(tdir.resolve()) else Path("")
    if cand_p.is_absolute():
        return cand_p
    for base in (tdir, workdir_p):
        cand = (base / cand_p).resolve()
        if cand.is_relative_to(base.resolve()) and cand.exists():
            return cand
    cand = (tdir / cand_p).resolve()
    return cand if cand.is_relative_to(tdir.resolve()) else Path("")


def evaluate_qa_gate(workdir: str, task_id: str, phase: str = "final", qa_level: str = "auto") -> tuple[dict, str, int]:
    if not task_id or ".." in task_id or not SAFE_TASK_ID_RE.match(task_id):
        raise ValueError(f"Unsafe or invalid task_id '{task_id}'")
    workdir_p = Path(workdir).resolve()
    pipeline_root = (workdir_p / ".blender_pipeline").resolve()
    tdir = (pipeline_root / task_id).resolve()
    if not tdir.is_relative_to(pipeline_root) or tdir == pipeline_root:
        raise ValueError(f"Task directory escapes pipeline root: {tdir}")
    manifest_p = tdir / "manifest.json"
    state_p = tdir / "state.json"

    if not manifest_p.is_file() or not state_p.is_file():
        raise FileNotFoundError(f"Missing manifest.json or state.json in {tdir}")

    with _task_lock(tdir):
        return _evaluate_qa_gate_locked(workdir_p, tdir, task_id, phase, manifest_p, state_p, qa_level=qa_level)


def _evaluate_qa_gate_locked(
    workdir_p: Path, tdir: Path, task_id: str, phase: str, manifest_p: Path, state_p: Path, qa_level: str = "auto"
) -> tuple[dict, str, int]:
    manifest = _load_json(manifest_p)
    state = _load_json(state_p)
    effective_qa_level = state.get("routing_tier", "production") if qa_level == "auto" else qa_level
    if effective_qa_level not in ("lite", "standard", "production"):
        effective_qa_level = "production"
    profiles = _load_json(PROFILES_PATH)
    profile_cfg = profiles.get("asset_profiles", {}).get(manifest.get("profile", ""), {})

    issues: list[dict] = []
    unverified: list[dict] = []
    contradictions: list[dict] = []
    limitations: list[str] = []

    # 1. Verify source assets snapshot integrity if snapshots exist
    for snap in manifest.get("source_assets_snapshot", []):
        if snap.get("exists") and not snap.get("is_dir"):
            sp = _resolve_recorded_path(snap.get("path", ""), tdir, workdir_p)
            if not sp.is_file():
                issues.append(
                    _make_issue(
                        "QA_SOURCE_ASSET_MISSING",
                        "BLOCKER",
                        "structural",
                        "qa_gate",
                        f"Source asset missing after task start: {sp}",
                    )
                )
            elif "sha256" in snap and not str(snap["sha256"]).startswith("size:"):
                cur_hash = hashlib.sha256(sp.read_bytes()).hexdigest()
                if cur_hash != snap["sha256"]:
                    issues.append(
                        _make_issue(
                            "QA_SOURCE_ASSET_MODIFIED",
                            "BLOCKER",
                            "structural",
                            "qa_gate",
                            f"Protected source asset was modified during pipeline execution: {sp}",
                        )
                    )

    # 1B. Verify tracked working assets were not modified after the latest audit
    for raw_wa, snap in state.get("working_asset_snapshots", {}).items():
        if snap.get("exists") and not snap.get("is_dir"):
            wp = _resolve_recorded_path(raw_wa, tdir, workdir_p)
            if not wp.is_file():
                issues.append(
                    _make_issue(
                        "QA_WORKING_ASSET_MISSING",
                        "BLOCKER",
                        "structural",
                        "qa_gate",
                        f"Tracked working asset missing after audit: {wp}",
                    )
                )
            elif "sha256" in snap and not str(snap["sha256"]).startswith("size:"):
                if _sha256_file(wp) != snap["sha256"]:
                    issues.append(
                        _make_issue(
                            "QA_WORKING_ASSET_MODIFIED_AFTER_AUDIT",
                            "BLOCKER",
                            "structural",
                            "qa_gate",
                            f"Working asset was modified after prior audit; re-run stage checks: {wp}",
                        )
                    )

    # 2. Verify required script executions across active stages (excluding stage 8 run_qa_gate itself)
    latest_results = state.get("latest_results", {})
    loaded_script_reports: dict[str, dict] = {}
    req_by_stage = manifest.get("required_scripts_by_stage", {})

    def _load_and_verify_script_report(sid: str, meta: dict) -> dict | None:
        rpath = _resolve_recorded_path(meta.get("result_file", ""), tdir, workdir_p, restrict_to_tdir=True)
        if not rpath.is_file():
            issues.append(
                _make_issue(
                    f"QA_CORRUPT_OR_MISSING_RESULT_{sid}",
                    "BLOCKER",
                    "structural",
                    "qa_gate",
                    f"Recorded result file missing or outside task dir for '{sid}': {meta.get('result_file', '')}",
                )
            )
            return None
        expected_sha = meta.get("result_sha256", "")
        if expected_sha and _sha256_file(rpath) != expected_sha:
            issues.append(
                _make_issue(
                    f"QA_RESULT_INTEGRITY_MISMATCH_{sid}",
                    "BLOCKER",
                    "structural",
                    "qa_gate",
                    f"Result JSON SHA-256 mismatch on disk for '{sid}' (tampered or corrupted).",
                )
            )
            return None
        rdata = _load_json(rpath)
        if rdata.get("script") != sid or rdata.get("status") != meta.get("status") or rdata.get("summary_counts") != meta.get("summary_counts"):
            issues.append(
                _make_issue(
                    f"QA_RESULT_METADATA_MISMATCH_{sid}",
                    "BLOCKER",
                    "structural",
                    "qa_gate",
                    f"State metadata for '{sid}' does not match persisted result JSON.",
                )
            )
            return None
        return rdata

    for s_num in manifest.get("active_stages", []):
        if phase == "pre_export" and int(s_num) == 9:
            continue
        s_str = str(s_num)
        for req_sid in req_by_stage.get(s_str, []):
            if req_sid == "run_qa_gate":
                continue
            meta = latest_results.get(req_sid)
            if not meta or int(meta.get("stage", -1)) != int(s_num):
                unverified.append(
                    {
                        "id": f"QA_MISSING_REQUIRED_SCRIPT_{req_sid}",
                        "mandatory": True,
                        "stage": s_num,
                        "reason": f"Required script '{req_sid}' for active stage {s_num} was never executed/recorded.",
                    }
                )
                continue
            rdata = _load_and_verify_script_report(req_sid, meta)
            if rdata is None:
                continue
            loaded_script_reports[req_sid] = rdata

            if not meta.get("script_sha256"):
                issues.append(
                    _make_issue(
                        f"QA_MISSING_PROVENANCE_SHA_{req_sid}",
                        "MINOR",
                        "structural",
                        "qa_gate",
                        f"Script '{req_sid}' lacks prepare_mcp_script SHA-256 provenance.",
                    )
                )

            # Ingest all script findings & unverified items & limitations
            for fnd in rdata.get("findings", []):
                issues.append(
                    _make_issue(
                        fnd.get("id", f"{req_sid}_FINDING"),
                        fnd.get("severity", "MAJOR"),
                        fnd.get("category", "functional"),
                        req_sid,
                        fnd.get("message", ""),
                        certainty=fnd.get("certainty", "PROVEN"),
                        origin_hint=fnd.get("origin_hint", req_sid),
                        evidence=fnd.get("evidence", {}),
                    )
                )
            for uv in rdata.get("unverified", []):
                uv_copy = dict(uv)
                uv_copy["source_script"] = req_sid
                unverified.append(uv_copy)
            for lim in rdata.get("limitations", []):
                limitations.append(f"[{req_sid}] {lim}")

    # Also ingest any optional scripts executed even if not strictly required
    for sid, meta in latest_results.items():
        if sid not in loaded_script_reports:
            rdata = _load_and_verify_script_report(sid, meta)
            if rdata is not None:
                loaded_script_reports[sid] = rdata
                for fnd in rdata.get("findings", []):
                    issues.append(
                        _make_issue(
                            fnd.get("id", f"{sid}_FINDING"),
                            fnd.get("severity", "MAJOR"),
                            fnd.get("category", "functional"),
                            sid,
                            fnd.get("message", ""),
                            certainty=fnd.get("certainty", "PROVEN"),
                            origin_hint=fnd.get("origin_hint", sid),
                            evidence=fnd.get("evidence", {}),
                        )
                    )

    # Check stage timestamp ordering (detect out-of-order stale downstream audits)
    stage_times: list[tuple[int, str, str]] = [
        (int(meta.get("stage", 0)), sid, str(meta.get("recorded_at", "")))
        for sid, meta in latest_results.items()
        if meta.get("recorded_at")
    ]
    for stg_a, sid_a, ts_a in stage_times:
        for stg_b, sid_b, ts_b in stage_times:
            if stg_a < stg_b and ts_a > ts_b:
                issues.append(
                    _make_issue(
                        f"QA_STALE_STAGE_AUDIT_{sid_b}",
                        "BLOCKER",
                        "structural",
                        "qa_gate",
                        f"Downstream script '{sid_b}' (stage {stg_b}) predates upstream '{sid_a}' (stage {stg_a}). Re-run downstream audit.",
                    )
                )

    # 3. Verify visual evidence files on disk, integrity, freshness, and angle coverage
    asset_timestamps = [
        str(meta.get("recorded_at", ""))
        for meta in latest_results.values()
        if int(meta.get("stage", 0)) <= 7 and meta.get("recorded_at")
    ]
    latest_asset_script_at = max(asset_timestamps) if asset_timestamps else ""

    vis_records = state.get("visual_evidence", [])
    valid_angles: list[str] = []
    valid_visual_count = 0
    inspected_visual_count = 0
    for vrec in vis_records:
        img_rel = vrec.get("image_path", "")
        img_p = _resolve_recorded_path(img_rel, tdir, workdir_p, restrict_to_tdir=True)
        if not img_rel or not img_p.is_file() or img_p.stat().st_size == 0:
            issues.append(
                _make_issue(
                    f"QA_VISUAL_FILE_INVALID_{vrec.get('angle', 'unknown')}",
                    "BLOCKER",
                    "visual",
                    "qa_gate",
                    f"Recorded visual evidence file is missing, empty, or outside task dir: {img_rel}",
                )
            )
            continue
        rec_size = vrec.get("size_bytes")
        rec_sha = vrec.get("sha256")
        if (rec_size is not None and img_p.stat().st_size != int(rec_size)) or (rec_sha and _sha256_file(img_p) != rec_sha):
            issues.append(
                _make_issue(
                    f"QA_VISUAL_FILE_CORRUPT_{vrec.get('angle', 'unknown')}",
                    "BLOCKER",
                    "visual",
                    "qa_gate",
                    f"Visual evidence file integrity mismatch on disk: {img_rel}",
                )
            )
            continue
        rec_at = str(vrec.get("recorded_at", ""))
        if latest_asset_script_at and rec_at and rec_at < latest_asset_script_at:
            unverified.append(
                {
                    "id": f"QA_VISUAL_EVIDENCE_STALE_{str(vrec.get('angle', 'unknown')).upper()}",
                    "mandatory": True,
                    "reason": f"Visual evidence for '{vrec.get('angle')}' ({rec_at}) predates latest asset script ({latest_asset_script_at}).",
                }
            )
            continue
        valid_visual_count += 1
        is_inspected = bool(vrec.get("inspected", False) or (vrec.get("notes") and str(vrec.get("notes")).strip()))
        if not is_inspected:
            unverified.append(
                {
                    "id": f"QA_VISUAL_NOT_INSPECTED_{str(vrec.get('angle', 'unknown')).upper()}",
                    "mandatory": True,
                    "reason": f"Visual evidence for '{vrec.get('angle')}' exists on disk and is intact, but has no recorded visual inspection/evaluation (--inspected or --notes).",
                }
            )
            continue
        inspected_visual_count += 1
        valid_angles.append(vrec.get("angle", ""))

    req_angles = manifest.get("required_visual_angles", [])
    if effective_qa_level == "lite":
        req_angles = req_angles[:1]
    elif effective_qa_level == "standard":
        core = [a for a in req_angles if a in ("front", "three_quarter")]
        req_angles = core if core else req_angles[:2]
    for ra in req_angles:
        if not _angle_matches(valid_angles, ra):
            unverified.append(
                {
                    "id": f"QA_MISSING_VISUAL_ANGLE_{ra.upper()}",
                    "mandatory": True,
                    "reason": f"Required visual inspection angle '{ra}' was not captured/verified on disk.",
                }
            )

    # 4. Verify Export Maturity Model & Engine Compatibility Truth
    exp_maturity = state.get("export_maturity", "NONE")
    exp_records = state.get("export_records", [])
    eng_req = bool(manifest.get("engine_validation_required", False))
    exp_rep = loaded_script_reports.get("audit_export_readiness")
    exp_failed = exp_rep is not None and exp_rep.get("status") == "FAIL"

    if exp_maturity in ("EXPORTED", "IMPORTED_IN_ENGINE", "VALIDATED_IN_ENGINE"):
        if not exp_records:
            contradictions.append(
                _make_issue(
                    "CONTRADICTION_UNVERIFIED_ENGINE_CLAIM",
                    "BLOCKER",
                    "functional",
                    "qa_gate",
                    f"Export maturity '{exp_maturity}' claimed without any export record.",
                )
            )
        else:
            last_rec = exp_records[-1]
            if exp_failed:
                contradictions.append(
                    _make_issue(
                        "CONTRADICTION_EXPORT_CLAIM_WHILE_READINESS_FAILED",
                        "BLOCKER",
                        "functional",
                        "qa_gate",
                        f"Export maturity '{exp_maturity}' claimed while audit_export_readiness status is FAIL.",
                    )
                )
            ap_raw = last_rec.get("artifact_path", "")
            ap = _resolve_recorded_path(ap_raw, tdir, workdir_p)
            if exp_maturity == "EXPORTED" or ap_raw:
                if not ap_raw or not ap.is_file() or ap.stat().st_size == 0:
                    contradictions.append(
                        _make_issue(
                            "CONTRADICTION_MISSING_EXPORT_ARTIFACT",
                            "BLOCKER",
                            "functional",
                            "qa_gate",
                            f"Exported artifact missing on disk: {ap}",
                        )
                    )
                elif last_rec.get("artifact_sha256") and _sha256_file(ap) != last_rec["artifact_sha256"]:
                    contradictions.append(
                        _make_issue(
                            "CONTRADICTION_EXPORT_ARTIFACT_TAMPERED",
                            "BLOCKER",
                            "functional",
                            "qa_gate",
                            f"Exported artifact SHA-256 mismatch on disk: {ap}",
                        )
                    )
            if exp_maturity in ("IMPORTED_IN_ENGINE", "VALIDATED_IN_ENGINE"):
                evf = _resolve_recorded_path(last_rec.get("evidence_file", ""), tdir, workdir_p, restrict_to_tdir=True)
                if not evf.is_file() or evf.stat().st_size == 0:
                    contradictions.append(
                        _make_issue(
                            "CONTRADICTION_UNVERIFIED_ENGINE_CLAIM",
                            "BLOCKER",
                            "functional",
                            "qa_gate",
                            f"Claimed '{exp_maturity}' without valid engine evidence file on disk.",
                        )
                    )
                elif last_rec.get("evidence_sha256") and _sha256_file(evf) != last_rec["evidence_sha256"]:
                    contradictions.append(
                        _make_issue(
                            "CONTRADICTION_EXPORT_EVIDENCE_TAMPERED",
                            "BLOCKER",
                            "functional",
                            "qa_gate",
                            f"Engine evidence file SHA-256 mismatch on disk: {evf}",
                        )
                    )

    if phase != "pre_export" and eng_req and exp_maturity != "VALIDATED_IN_ENGINE":
        unverified.append(
            {
                "id": "QA_ENGINE_VALIDATION_NOT_EXECUTED",
                "mandatory": effective_qa_level != "lite",
                "reason": f"Target engine '{manifest.get('engine')}' requires real engine import/validation, but current export maturity is '{exp_maturity}'.",
            }
        )

    # 5. Automated Contradiction Detector across scripts
    # 5A. False contact proxy: 0 overlap / small min_mm paired with floating median/coverage or anchor gap
    clr_rep = loaded_script_reports.get("check_mesh_clearance")
    if clr_rep is not None:
        acc_cfg = profile_cfg.get("accessory", {})
        min_cov_thr = float(acc_cfg.get("min_contact_coverage_pct", 35.0))
        max_med_thr = float(acc_cfg.get("max_contact_median_mm", 10.0))
        for fdat in clr_rep.get("metrics", {}).get("frames", []):
            fr = fdat.get("frame")
            if not fdat.get("signed_distance_reliable", True) and fdat.get("global_overlap_pairs") is None:
                contradictions.append(
                    _make_issue(
                        f"CONTRADICTION_OPEN_MESH_SIGNED_TRUST_F{fr}",
                        "BLOCKER",
                        "geometric",
                        "qa_gate",
                        f"Frame {fr}: open mesh boundary detected without valid BVH overlap fallback.",
                    )
                )
            for reg in fdat.get("regions", []):
                if reg.get("expected_contact") and reg.get("bvh_overlap_pairs", 0) <= 4:
                    cov = float(reg.get("contact_coverage_pct", 0.0))
                    med = float(reg.get("unsigned_median_mm", 999.0))
                    if cov < min_cov_thr or med > max_med_thr:
                        contradictions.append(
                            _make_issue(
                                f"CONTRADICTION_FALSE_CONTACT_PROXY_{reg.get('name')}_F{fr}",
                                "BLOCKER",
                                "anatomical",
                                "qa_gate",
                                f"Frame {fr} region '{reg.get('name')}': low overlap/min_mm masked poor contact (coverage={cov:.1f}% < {min_cov_thr}%, median={med:.2f}mm > {max_med_thr}mm).",
                                evidence=reg,
                            )
                        )

    # 5B. Clean weight counts vs severe mesh deformation / rigid-zone strain
    rig_rep = loaded_script_reports.get("audit_rig_and_weights")
    def_rep = loaded_script_reports.get("audit_deformation")
    if rig_rep is not None and def_rep is not None:
        rm = rig_rep.get("metrics", {})
        dm = def_rep.get("metrics", {})
        clean_weight_counts = rm.get("unweighted_vertices", 1) == 0 and rm.get("vertices_over_max_influences", 1) == 0
        def_cfg = profile_cfg.get("deformation", {})
        st_blk = float(def_cfg.get("edge_stretch_blocker", 3.5))
        if clean_weight_counts and (dm.get("worst_edge_stretch", 1.0) >= st_blk or dm.get("blocker_frames", 0) > 0):
            contradictions.append(
                _make_issue(
                    "CONTRADICTION_SKINNING_VS_DEFORMATION",
                    "BLOCKER",
                    "anatomical",
                    "qa_gate",
                    f"Weights look valid on paper (0 unweighted, 0 >4 influences), yet evaluated mesh tears up to {dm.get('worst_edge_stretch')}x across {dm.get('blocker_frames')} frame(s).",
                    evidence={"worst_edge_stretch": dm.get("worst_edge_stretch"), "blocker_frames": dm.get("blocker_frames")},
                )
            )

    # 5C. Keyframes clean vs intermediate frame failure
    anim_rep = loaded_script_reports.get("audit_animation_temporal")
    if anim_rep is not None:
        am = anim_rep.get("metrics", {})
        if am.get("keyframe_collisions_count", 0) == 0 and (am.get("intermediate_collisions_count", 0) > 0 or am.get("sunk_frames_count", 0) > 0):
            contradictions.append(
                _make_issue(
                    "CONTRADICTION_KEYFRAME_VS_INTERMEDIATE",
                    "BLOCKER",
                    "functional",
                    "qa_gate",
                    f"Keyframes reported 0 collisions, but intermediate timeline has {am.get('intermediate_collisions_count')} colliding frames and {am.get('sunk_frames_count')} sunk-foot frames.",
                    evidence={
                        "intermediate_collisions": am.get("intermediate_collisions_count"),
                        "sunk_frames": am.get("sunk_frames_count"),
                        "worst_sink": am.get("worst_sink"),
                    },
                )
            )

    # 5D. Roblox platform hard limits vs bypassed/incomplete claims
    plat_cfg = profile_cfg.get("platform_hard_limits", {})
    exp_rep = loaded_script_reports.get("audit_export_readiness")
    opt_rep = loaded_script_reports.get("audit_asset_optimization")
    if plat_cfg.get("engine") == "roblox" or str(manifest.get("engine", "")).startswith("roblox"):
        if rig_rep is not None and rig_rep.get("metrics", {}).get("root_bone_weighted_verts", 0) > 0:
            if exp_rep is not None and exp_rep.get("status") != "FAIL":
                contradictions.append(
                    _make_issue(
                        "CONTRADICTION_ROBLOX_PLATFORM_LIMIT_BYPASS",
                        "BLOCKER",
                        "structural",
                        "qa_gate",
                        "Rig report shows weighted vertices on Root bone, which contradicts export readiness pass on Roblox.",
                        evidence={"root_bone_weighted_verts": rig_rep.get("metrics", {}).get("root_bone_weighted_verts")},
                    )
                )
        mkt_cap = plat_cfg.get("marketplace_total_max_tris")
        if plat_cfg.get("marketplace_mode") and mkt_cap and opt_rep is not None:
            tot_t = opt_rep.get("metrics", {}).get("total_triangles", 0)
            if tot_t > int(mkt_cap) and opt_rep.get("status") != "FAIL":
                contradictions.append(
                    _make_issue(
                        "CONTRADICTION_ROBLOX_PLATFORM_LIMIT_BYPASS",
                        "BLOCKER",
                        "geometric",
                        "qa_gate",
                        f"Optimization report recorded {tot_t} tris exceeding Roblox Marketplace limit ({mkt_cap}) without failing.",
                        evidence={"total_triangles": tot_t, "marketplace_total_max_tris": mkt_cap},
                    )
                )
        if plat_cfg.get("require_cage_pair") and exp_rep is not None:
            cc_cnt = exp_rep.get("metrics", {}).get("roblox", {}).get("complete_cage_pairs", 0)
            if cc_cnt == 0 and exp_rep.get("status") != "FAIL":
                contradictions.append(
                    _make_issue(
                        "CONTRADICTION_ROBLOX_PLATFORM_LIMIT_BYPASS",
                        "BLOCKER",
                        "structural",
                        "qa_gate",
                        "Roblox Layered Clothing profile requires complete _InnerCage + _OuterCage pair, yet export check did not fail with 0 pairs.",
                    )
                )

    all_issues = issues + contradictions

    # 6. Group into 5 quality dimensions & compute summary counts
    counts = {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0, "NOTE": 0}
    dim_breakdown: dict[str, dict] = {
        d: {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0, "NOTE": 0, "status": "PASS"} for d in DIMENSIONS
    }
    for iss in all_issues:
        sev = iss["severity"]
        dim = iss["dimension"]
        if sev in counts:
            counts[sev] += 1
        if dim in dim_breakdown and sev in dim_breakdown[dim]:
            dim_breakdown[dim][sev] += 1

    for d in DIMENSIONS:
        db = dim_breakdown[d]
        if db["BLOCKER"] > 0:
            db["status"] = "FAIL"
        elif db["MAJOR"] > 0 or db["MINOR"] > 0 or db["NOTE"] > 0:
            db["status"] = "PASS WITH NOTES"

    # Also check mandatory unverified flags
    mandatory_unverified = [uv for uv in unverified if uv.get("mandatory", True)]

    # 7. Deterministic strict verdict (PASS | PASS WITH NOTES | PARTIAL | FAIL)
    has_script_fail = any(r.get("status") == "FAIL" for r in loaded_script_reports.values())
    if counts["BLOCKER"] > 0 or has_script_fail:
        verdict = "FAIL"
        exit_code = 2
    elif len(mandatory_unverified) > 0:
        verdict = "PARTIAL"
        exit_code = 1
    elif counts["MAJOR"] > 0 or counts["MINOR"] > 0 or counts["NOTE"] > 0 or len(unverified) > 0:
        verdict = "PASS WITH NOTES"
        exit_code = 0
    else:
        verdict = "PASS"
        exit_code = 0

    qa_report = {
        "schema_version": "1.0.0",
        "generated_at": _now_iso(),
        "task_id": task_id,
        "qa_phase": phase,
        "task_type": manifest.get("task_type"),
        "profile": manifest.get("profile"),
        "engine": manifest.get("engine"),
        "export_maturity": exp_maturity,
        "verdict": verdict,
        "summary_counts": counts,
        "mandatory_unverified_count": len(mandatory_unverified),
        "visual_evidence_verified": valid_visual_count,
        "visual_evidence_inspected": inspected_visual_count,
        "dimensions": dim_breakdown,
        "contradictions": contradictions,
        "issues": all_issues,
        "unverified": unverified,
        "limitations": sorted(set(limitations)),
        "scripts_audited": sorted(loaded_script_reports.keys()),
    }

    # Build Markdown report
    md_lines = [
        f"# QA Verdict: `{task_id}`",
        "",
        f"- **Result:** **`{verdict}`** (`{phase}`)",
        f"- **Task Type / Profile / Engine:** `{manifest.get('task_type')}` / `{manifest.get('profile')}` / `{manifest.get('engine')}`",
        f"- **Export Maturity:** `{exp_maturity}`",
        f"- **Counts:** BLOCKER=`{counts['BLOCKER']}`, MAJOR=`{counts['MAJOR']}`, MINOR=`{counts['MINOR']}`, NOTE=`{counts['NOTE']}` | Mandatory Unverified=`{len(mandatory_unverified)}`",
        f"- **Scripts Consolidated:** `{', '.join(qa_report['scripts_audited']) or 'NONE'}`",
        f"- **Visual Evidence Verified on Disk:** `{valid_visual_count}` file(s) | **Inspected:** `{inspected_visual_count}` (`{', '.join(valid_angles) or 'NONE'}`)",
        "",
        "## Quality Dimensions",
        "| Dimension | Status | Blocker | Major | Minor | Note |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for d in DIMENSIONS:
        db = dim_breakdown[d]
        md_lines.append(f"| {d} | {db['status']} | {db['BLOCKER']} | {db['MAJOR']} | {db['MINOR']} | {db['NOTE']} |")

    if contradictions:
        md_lines.append("\n## Contradictions Detected")
        for c in contradictions:
            md_lines.append(f"- **[{c['severity']}] `{c['id']}` ({c['dimension']}):** {c['message']}")

    if all_issues:
        md_lines.append("\n## Findings")
        for iss in all_issues:
            md_lines.append(f"- **[{iss['severity']}] `{iss['id']}` ({iss['dimension']} / {iss['source']}):** {iss['message']}")

    if unverified:
        md_lines.append("\n## Unverified Checks")
        for uv in unverified:
            tag = "MANDATORY" if uv.get("mandatory", True) else "OPTIONAL"
            md_lines.append(f"- **[{tag}] `{uv.get('id')}`:** {uv.get('reason')}")

    if qa_report["limitations"]:
        md_lines.append("\n## Limitations")
        for lim in qa_report["limitations"]:
            md_lines.append(f"- {lim}")

    md_text = "\n".join(md_lines) + "\n"

    # Persist reports & update state.json atomically
    _save_text_atomic(tdir / "qa_report.json", json.dumps(qa_report, indent=2, ensure_ascii=False))
    _save_text_atomic(tdir / "qa_report.md", md_text)

    state["latest_qa_verdict"] = {
        "verdict": verdict,
        "qa_phase": phase,
        "summary_counts": counts,
        "mandatory_unverified_count": len(mandatory_unverified),
        "generated_at": qa_report["generated_at"],
    }
    state["updated_at"] = _now_iso()
    _save_text_atomic(state_p, json.dumps(state, indent=2, ensure_ascii=False))

    return qa_report, md_text, exit_code


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent executable QA Gate.")
    parser.add_argument("--workdir", required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--phase", default="final", choices=["pre_export", "final"])
    parser.add_argument("--qa-level", default="auto", choices=["auto", "lite", "standard", "production"])
    parser.add_argument("--format", default="json", choices=["json", "markdown"])
    args = parser.parse_args()

    try:
        qa_report, md_text, exit_code = evaluate_qa_gate(args.workdir, args.task_id, phase=args.phase, qa_level=args.qa_level)
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2
    if args.format == "markdown":
        print(md_text)
    else:
        print(json.dumps(qa_report, indent=2, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
