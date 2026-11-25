# Impact-Driven & Incremental Testing Policy

To balance verification rigor with execution time and cost, **blender-skills** enforces an incremental, scope-driven maintenance test policy without ever relaxing quality standards inside 3D asset production pipelines.

> Source runner reference: [`skills/references/pipeline/tests/README.md`](../../skills/references/pipeline/tests/README.md)

---

## Verification Scope Matrix

| Change Type | Required Validation | Command / Target | Deferred / Reused |
|---|---|---|---|
| **Documentation** (`*.md`) | Syntax & relative references affected | `python -B skills/references/pipeline/tests/run_all_tests.py --static-only` | Defer Blender suites |
| **Single Skill Metadata** (`SKILL.md`) | Static YAML frontmatter + guide check | `python -B install/generate_skills_guide.py --check` & `--static-only` | Defer Blender suites |
| **Production Profile** (`profiles.json`) | Static schema + affected profile test only | e.g. `python -B skills/references/pipeline/tests/test_roblox_integration.py --only static,rbx2` | Reuse unrelated profiles |
| **Individual Script** (`scripts/*.py`) | Safe-Mode AST + affected test & direct dependents | `prepare_mcp_script.py --action check-safe-mode` + `--only ...` | Reuse unaffected suites |
| **Engine Integration** (`*-export`) | Engine-specific integration suite | e.g. `test_roblox_integration.py` or `--only suite_e` | Reuse unrelated engine suites |
| **Shared Helper Library** (`blender_common_helpers.py`) | Safe-Mode AST + affected dependent suites | `--static-only` + affected `--only` targets | Reuse unrelated suites |
| **Installer / Maintenance** (`install/*.ps1`) | PowerShell AST + isolated installer tests | `powershell -NoProfile -ExecutionPolicy Bypass -File install/test_installer.ps1` | Defer headless Blender suites |
| **High-Impact Architecture Change** | Comprehensive regression suite | `python -B skills/references/pipeline/tests/run_all_tests.py --mode full` | — |
| **Stable Release Publication** | Full headless Blender test suite | `python -B skills/references/pipeline/tests/run_all_tests.py --mode full` | — |

---

## Runner Modes & Reuse Rules

- **`--static-only`**: Pure-Python verification of YAML frontmatter, JSON schemas, `py_compile`/AST, Safe-Mode AST (`prepare_mcp_script.py --action check-safe-mode`), relative markdown links, portability (zero hardcoded local paths), and zero `__pycache__` clutter.
- **`--mode targeted`**: Fast default verification (`static` + Stage 8/9 portable persistence checks `suite_f` and `rbx7` without launching headless Blender).
- **`--mode full`**: Full synthetic Blender validation (`Suites A–F`, `emit_mcp`, and `RBX-1..7`) reserved for major architectural refactors and stable releases.
- **`--only <targets>` / `--core-only` / `--roblox-only`**: Focused iteration on specific validators.

### Result Reuse & Failure Discipline
1. Previous test passes may be cited **only** when code, profiles, inputs, dependencies, and runtime environment for those untouched components remain identical.
2. Never cite historical results to certify a modified component.
3. On any failure: isolate root cause, fix only the broken component, and re-run only the affected test + direct dependents — do not restart the entire suite blindly.
4. **Asset quality criteria never relax:** Stage 1–9 production validators (`audit_*`, `check_mesh_clearance.py`, `run_qa_gate.py`) remain strictly enforced for real 3D asset workflows.
