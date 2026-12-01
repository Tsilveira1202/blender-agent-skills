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
| Codex automatic selection | A real Router prompt reached the model in two attempts. The client exposed the entrypoint, but Windows policy rejected the child shell needed to read local documents. The traces did not verify specialist loading. |
| Manual forward test in Codex | An independent agent used the Router entrypoint for the finger-weight scenario, consulted Blender Director and Rigging, and produced a plan with both inherited validators and phase evidence. With no asset fixture supplied, this checked manual routing and documented procedures. |
| Live Blender MCP | Add-on 2.0, protocol 16 and Blender 5.3.0 responded to version and scene inspection. Automatic approval review rejected execution of the bundled source audit in the live scene because the bundle includes helpers capable of creating collections and duplicating objects. The source audit passed in isolated headless tests. |

## Routing benchmark

The [benchmark](../benchmarks/README.md) defines 46 scenarios and expected selections. Measured raw discovery metadata fell from 16,289 UTF-8 bytes in Full to 373 in Router, a 97.7% decrease. A rough four-characters-per-token conversion gives about 4,072 and 93 respectively. These quantities exclude each client's path strings, wrapping, truncation and execution context. The user-provided Antigravity observation of 7,219 Blender tokens across the 96 original skills came from another client and environment.

The [observations](audit/routing-observations.jsonl) contain the one manually invoked Router scenario. It selected 2 of 2 required specialists and no unnecessary specialist document. There is no paired Full model result. The blocked Codex CLI attempts and structural measurements stay outside live quality and latency scoring. Run `python -B benchmarks/evaluate.py --observations docs/audit/routing-observations.jsonl` to reproduce the measured fields.

## Manual acceptance

Install both modes in separate projects and compare discovery. In Router, invoke a modeling, rigging, export, resume and unrelated prompt. Capture tool traces and confirm selected documents, preserved gates and concrete results. Inspect validator JSON and visuals rather than inferring execution from a written answer. For each target engine, import a synthetic export and record Blender-side and engine-side maturity. Switch modes, verify the managed manifest, then uninstall and roll back the disposable installation.
