---
name: qa-review
description: Production QA gate for Blender assets using executable validation consolidation, contradiction detection, viewport screenshots, naming audits, and standardized PASS/PARTIAL/FAIL verdicts via MCP.
license: MIT
metadata:
  author: https://github.com/arjun988
  version: "2.1.0"
  domain: blender
  role: specialist
  triggers: QA, quality assurance, review, validation, checklist, screenshot review, ship check, art review
  related-skills: asset-optimization, export-pipeline, blender-director, accessory-fitting, rigging, animation, roblox-export, lookdev
---

# QA Review

Independent, evidence-backed quality assurance gate. Zero self-certification. Zero silent passes over unexecuted checks.

## Core Doctrine

1. **Executable Gate Required (Adaptive QA)**: Stage 8 QA MUST run `scripts/run_qa_gate.py --workdir <dir> --task-id <id> --qa-level auto` (`lite`, `standard`, or `production` inferred from `state.json`), reading raw JSON outputs from `.blender_pipeline/<task_id>/results/` and verifying screenshot files on disk — never trust prose summaries from earlier turns or post-compaction memory. Repeat checks only when assets or scripts changed.
2. **Standardized Verdicts Only**: Every QA verdict MUST be one of `PASS`, `PASS WITH NOTES`, `PARTIAL`, or `FAIL` matching `references/qa-verdict-template.md`.
3. **GLB Motion Proof**: For any exported `.glb` with animations, run `verify_glb.py <file.glb> --require-skin --require-anims ...` to prove keyframes have real motion (not muted/frozen NLA strips).
4. **Unexecuted Checks Cannot Pass**: Any required active-stage script missing from `results/`, any missing required visual angle on disk, or unexecuted engine validation (when targeting an engine) forbids `PASS` / `PASS WITH NOTES` and downgrades the asset to `PARTIAL` or `FAIL`.
4. **Five Independent Quality Dimensions**: Evaluate `structural`, `geometric`, `anatomical`, `visual`, and `functional` separately so structural cleanliness never hides anatomical or visual failure.

## Automated Contradiction Checks (`run_qa_gate.py`)

`run_qa_gate.py` automatically blocks approval (`FAIL`) whenever metrics contradict claims:
- `CONTRADICTION_FALSE_CONTACT_PROXY`: `overlap == 0` / low `min_mm` paired with floating `median_mm` or `contact_coverage_pct` below threshold.
- `CONTRADICTION_SKINNING_VS_DEFORMATION`: `unweighted == 0` & `<= 4` influences paired with `BLOCKER` edge stretching (`>= 3.5x`) or rigid-zone strain.
- `CONTRADICTION_KEYFRAME_VS_INTERMEDIATE`: clean keyframes paired with mid-motion collisions or floor sinking on intermediate frames.
- `CONTRADICTION_UNVERIFIED_ENGINE_CLAIM`: `IMPORTED_IN_ENGINE` / `VALIDATED_IN_ENGINE` claimed without verifiable evidence files on disk or while `audit_export_readiness` failed.
- `CONTRADICTION_OPEN_MESH_SIGNED_TRUST`: signed inside/outside checks trusted on open-shell meshes without BVH overlap/raycast verification.
- `CONTRADICTION_ROBLOX_PLATFORM_LIMIT_BYPASS`: Root-bone weights, Marketplace triangle caps (`10,742` R15 / `4,000` accessory), or required Layered Clothing cage pairs bypassed while claiming clean Roblox readiness. Without real Studio import/playtest evidence on disk, Roblox tasks cap at `PARTIAL` (`exit 1`).

## Visual Inspection Rules (`look`)

- Capture multiple angles (`front`, `back`, `left`, `right`, `three_quarter`, `xray`, plus `grip_closeup` for weapons/tools) and verify **every** captured PNG via `read_file`.
- Close-up macro cameras must not clip nearby sleeves/limbs; inspect solid, materialbeauty, and bone X-ray modes.
- Record each verified PNG with `blender-director/scripts/pipeline_state.py record-visual` so `run_qa_gate.py` checks disk presence and file size.

## Constraints

### MUST DO
- Run `python <skills>/qa-review/scripts/run_qa_gate.py --workdir <dir> --task-id <id>` at Stage 8
- Emit canonical `qa_report.json` and `qa_report.md` and include the exact verdict in the final delivery report
- Differentiate `structural`, `geometric`, `anatomical`, `visual`, and `functional` findings
- Flag every unexecuted check or open limitation explicitly

### MUST NOT DO
- Emit `PASS` or `PASS WITH NOTES` when any `BLOCKER` or mandatory `UNVERIFIED` item exists
- Rely solely on keyframe screenshots or `min_mm` / `unweighted == 0` proxies
- Trust post-compaction summaries instead of re-reading persisted `results/` and PNGs

## Reference Guide

| Topic | Reference | Load When |
|---|---|---|
| Executable QA Gate | `scripts/run_qa_gate.py` | Stage 8 QA gate execution |
| Verdict Template | `references/qa-verdict-template.md` | Formatting final QA output |
| Screenshot Angles | `references/screenshot-angles.md` | Planning captures |
| Validation & Budgets | `../references/validation-checklist.md`, `../references/polycount-budgets.md` | Reviewing limits |
