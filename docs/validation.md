# Validation and evidence

Run with Python 3.11+ and the [build dependency](../requirements-build.txt). Windows verification used Python 3.14.7, PowerShell 7, Blender 5.3.0, Codex CLI 0.171.0-alpha.13.2, Skills CLI 1.9.1 and Node.js 24.18.0. See the [compatibility matrix](../COMPATIBILITY.md) for other platforms.

## Automated checks

```text
python -B tools/build_distribution.py --check
python -B -m unittest discover -s tests -v
python -B install/generate_skills_guide.py --check
python -B dist/full/references/pipeline/tests/run_all_tests.py --static-only
python -B dist/full/references/pipeline/tests/run_all_tests.py --mode full --blender-exe PATH_TO_BLENDER
python -B dist/using-blender/references/library/references/pipeline/tests/test_skills_core_regression.py --only suite_a,suite_b,suite_d,suite_e,suite_f,emit_mcp --blender-exe PATH_TO_BLENDER
```

For Windows sandbox environments, point `TEMP` and `TMP` to a writable scratch directory when executing the inherited fixtures. The legacy PowerShell installer suite additionally requires permission to create junctions in its isolated temporary tree.

| Check | Outcome |
| --- | --- |
| Universal tests and Agent Skills entrypoint | All 14 tests passed, covering deterministic regeneration, read-only comparison, baseline hash reconciliation and the portable installer. The Skill Creator validator accepted the entrypoint. |
| Native installer | Tested isolated Router ↔ Full, standalone install, version update, ownership checks, path conflicts, selective uninstall, retained backup and rollback, fault-injected recovery, dry run and concurrent lock. |
| Legacy installer | All ten scenarios and the isolated package smoke proved successful with permission to create junctions. |
| Full static (core and Roblox) | Both suites passed. |
| Router Blender CLI | Core A, B, D, E, F and emit-MCP passed. These cover source audit, rig and deformation, temporal animation, optimization and export readiness, persistent state and QA, and payload preparation. |
| Inherited full run | Roblox integration passed. Core A and B passed before suite C failed. Running D, E, F and emit-MCP separately passed. |
| Suite C accessory regression on the original commit | Reproduced at the same assertion. The Blender 5.3.0 run returned `PARTIAL` and exit 1 from `check_mesh_clearance` where the fixture expects `PASS` and exit 0. Source script bytes match. |
| Skills CLI copied bundle | A single `using-blender` skill was selected and copied. Integrity verification matched all 325 files enumerated in its manifest. |
| Codex app server discovery | Router project had one project skill, `using-blender`. Full project had 96. Project discovery reported zero errors. The host also exposed 113 skills outside each test project's scope. |
| Codex automatic selection | Initial Windows shell startup failed with the `elevated` and `unelevated` backends. Windows MXC in read-only mode restored access. In three independent Router sessions the first command read `using-blender` without an explicit invocation. The paired comparison used `gpt-6.2-sol`, low reasoning effort, and no enabled external skills in either project. |
| Manual forward test in Codex | An independent agent used the Router entrypoint for the finger-weight scenario, consulted Blender Director and Rigging, and produced a plan with both inherited validators and phase evidence. With no asset fixture supplied, this checked manual routing and documented procedures. |
| Live Blender MCP | `audit_source_model` returned `PASS` for one mesh and 12 triangles in a separate Blender 5.3.0 instance. The runner applied its AST rules and the MCP bridge had `BLENDER_MCP_SAFE_MODE=1`. The disposable `.blend` hash was unchanged. An earlier attempt against a live session was stopped by automatic review before executing any payload in that session. |
| Antigravity | CLI 1.5.15 `/skills` showed `using-blender` alongside original global Blender specialists. The personal discovery manifest pointed at a directory containing all 96 original specialists. Validation ended before testing isolated activation, collecting comparable initial-context figures, or running an Antigravity-driven validator. |

## Routing benchmark

The [benchmark](../benchmarks/README.md) defines 46 scenarios and expected selections. Measured raw discovery metadata fell from 16,289 UTF-8 bytes in Full to 373 in Router, a 97.7% decrease. A rough four-characters-per-token conversion gives about 4,072 and 93 respectively. These quantities exclude each client's path strings, wrapping, truncation and execution context. The user-provided Antigravity observation of 7,219 Blender tokens across the 96 original skills came from another client and environment.

The explicit-invocation [observation](audit/routing-observations.jsonl) selected both required specialists. The later automatic Codex round covered three paired planning cases. A specialist counts below when the trace shows the relevant document read. The cases provided no `.blend` and checked plans and validation requirements.

| Case | Required documents Router / Full | Accumulated input tokens Router / Full | Shell calls Router / Full |
| --- | --- | --- | --- |
| Finger deformation | 2/2 · 1/2 | 78,995 · 93,109 | 6 · 5 |
| Backpack fitting | 2/2 · 2/2 | 126,342 · 72,280 | 5 · 6 |
| Character, animation and Unity | 8/8 · 7/8 | 102,460 · 81,426 | 3 · 10 |
| **Total** | **12/12 · 10/12** | **307,797 · 246,815** | **14 · 21** |

Router required 24.7% more accumulated input tokens in this sample. Totals include cached input and subsequent tool rounds. The CLI did not expose a separate initial-context metric for these turns. The 97.7% metadata-size reduction is a package measurement. The [audit summary](audit/verification.json) records both scopes. Raw local traces stay outside publication because they contain host paths and session identifiers.

## Manual acceptance

Install both modes in separate projects and compare discovery. In Router, invoke a modeling, rigging, export, resume and unrelated prompt. Capture tool traces and confirm selected documents, preserved gates and concrete results. Inspect validator JSON and visuals rather than inferring execution from a written answer. For each target engine, import a synthetic export and record Blender-side and engine-side maturity. Switch modes, verify the managed manifest, then uninstall and roll back the disposable installation.

## Local follow-up after publication

- The accessory fixture returned `PARTIAL` because it supplied only frame 1 with `require_multi_pose` enabled. Its contact region already passed with 50% coverage, no overlap, and no penetration. The repaired fixture animates the hand and follows it with the test accessory. In Blender 5.3.0, frames 1 and 10 now pass. A separate one-frame assertion still requires `FIT_STATIC_SINGLE_POSE_ONLY` and `PARTIAL`. The clearance validator and thresholds were preserved.
- The payload preparer emits UTF-8 on stdout. The regression test forces a CP1252 stdout environment and checks that a payload containing a non-ASCII character still decodes as UTF-8 and compiles in both bundles.
- Router category indexes now use 63,270 bytes, down from 100,969 (37.3%). The accessories index went from 2,986 to 2,006 bytes. Required dependency links and the complete catalog were preserved. These figures measure file size.

The 14 universal tests passed, along with the Full core and Roblox suites in Blender 5.3.0 headless. The packaged Router also passed suite C and the MCP payload smoke test.

In the paired Codex comparison after shrinking the indexes, Router dropped from 307,797 to 287,068 input tokens and from 12/12 to 11/12 required documents. It missed Character Artist in the Unity handoff. A direct character-delivery route and a pre-response coverage check restored 12/12 in the next run, including a confirmed Character Artist read in that scenario. Router input rose to 345,730 tokens (+20.4% from the preceding run). Full, whose package stayed identical for this repetition, read 11/12 documents and used 300,288 input tokens. These are cumulative CLI input counts including cache, with one run per case and no separate initial-context measure.

The coverage follow-up passed all 15 universal tests, including a regression check for required character-delivery links. The Full static suites and packaged Router suite C and MCP payload smoke also passed.

- Pipeline and QA hardening (`skills/blender-director/scripts/pipeline_state.py` and `skills/qa-review/scripts/run_qa_gate.py`):
  - Stage gates enforce prior active stage completion, exact stage matching for required scripts, result SHA-256 verification, and block `PARTIAL` outcomes.
  - Re-recording an upstream stage invalidates downstream `latest_results`, resets downstream stage statuses, and clears `latest_qa_verdict`.
  - Result JSONs, visual captures, and export artifacts/evidence record and verify SHA-256 checksums.
  - `run_qa_gate.py` separates `--phase pre_export` (Stages 1–8) from `--phase final` (including Stage 9 and `VALIDATED_IN_ENGINE`).
  - Export maturity blocks regression and blocks `EXPORTED` / engine claims when `audit_export_readiness` is `FAIL`.
  - Visual evidence replaces matching `(angle, shading, frame)` entries and flags stale captures predating newer Stage 1–7 script runs.
  - Task persistence validates `task_id` and `script_id`, enforces path containment inside `.blender_pipeline`, and uses atomic JSON writes.
  - Targeted verification: `python -B tools/build_distribution.py --check`, `test_skills_core_regression.py --only suite_f` on both `dist/full` and `dist/using-blender`, `dist/full/references/pipeline/tests/run_all_tests.py --static-only`, and `tests.test_universal.DistributionTests` all passed. Prior `InstallationTests` (16/16 in `test_universal.py`) passed before the pipeline-only edits and were not re-run.
- Universal single-command global installation (`install/portable.py`):
  - Running `python -B install/portable.py install` without `--agent` or `--target` auto-detects installed compatible agents, defaults to Router mode (`using-blender`, preserving 96 specialties), prefers shared `~/.agents/skills` where supported, avoids duplicate registrations across aliases, preserves third-party skills, and supports single-command `status`, `update`, and `uninstall`.
  - Isolated verification: `tests.test_universal.InstallationTests.test_universal_global_install_detects_agents_and_avoids_duplicates` passed in a temporary `HOME`/`USERPROFILE` without touching the real global installation.
