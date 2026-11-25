# Contributing to blender-skills

Contributions are welcome! To preserve production reliability across Blender, AI coding agents, and game engines, follow these conventions and our impact-driven testing policy.

---

## Repository Principles

1. **Single Source of Truth:** Do not duplicate shared reference docs (`skills/references/*.md`), profiles (`skills/references/pipeline/profiles.json`), or Python helpers (`skills/references/pipeline/blender_common_helpers.py`).
2. **Dynamic Discovery:** Never hardcode fixed counts of Skills, scripts, junctions, or profiles in tests, generators, or install tooling. Always discover `skills/*/SKILL.md` and `profiles.json` entries dynamically.
3. **Zero Machine/Project Leaks:** Never introduce hardcoded user home paths (`%USERPROFILE%` / `$HOME` raw expansions), user IDs, credentials, `__pycache__` directories, or `.blend`/commercial asset binaries into the repository.
4. **Preserve Licensing & Attribution:** Preserve MIT notices and keep [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md) accurate.
5. **Do Not Relax Asset Quality Gates:** Testing optimizations only reduce redundant maintenance test runs — asset geometry, rigging, deformation, animation, optimization, QA, and engine export thresholds remain strict.

---

## Official Impact-Driven Testing Policy

Run tests proportionally to what you changed (full policy details: [`docs/en/testing-policy.md`](./docs/en/testing-policy.md) | [`docs/pt-BR/politica-de-testes.md`](./docs/pt-BR/politica-de-testes.md)):

| Change Type | Required Verification | Command |
|---|---|---|
| **Documentation** (`*.md`) | Syntax & relative links check | `python -B skills/references/pipeline/tests/run_all_tests.py --static-only` |
| **Skill Metadata** (`SKILL.md`) | YAML frontmatter & static links + regenerate catalog | `python -B install/generate_skills_guide.py` + `--static-only` |
| **Production Profile** (`profiles.json`) | Affected profile/test target only | `python -B skills/references/pipeline/tests/test_roblox_integration.py --only static,rbx2` (or affected suite) |
| **Individual Script** (`scripts/*.py`) | Safe-Mode AST + affected suite & direct dependents | `prepare_mcp_script.py --action check-safe-mode` + `--only ...` |
| **Engine Integration** (`*-export`) | Engine-specific integration suite | e.g., `test_roblox_integration.py` or `test_skills_core_regression.py --only suite_e` |
| **Shared Library** (`blender_common_helpers.py`) | Safe-Mode AST + affected dependents | `--static-only` + affected `--only` suites |
| **Installer / Tooling** (`install/*.ps1`) | PowerShell AST parse + isolated installer suite | `pwsh -NoProfile -ExecutionPolicy Bypass -File install/test_installer.ps1` |
| **High-Impact Architecture Change** | Comprehensive regression | `python -B skills/references/pipeline/tests/run_all_tests.py --mode full` |
| **Stable Release Publication** | Full regression suite (Blender headless) | `python -B skills/references/pipeline/tests/run_all_tests.py --mode full` |

### Supported Runner Modes (`run_all_tests.py`)
- `--static-only`: Pure Python static checks (YAML frontmatter, JSON schemas, `py_compile`/AST, Safe Mode AST, links, portability, no `__pycache__`).
- `--mode targeted`: Default fast gate (`static` + Stage 8/9 portable persistence/QA checks without launching headless Blender).
- `--mode full`: Complete headless Blender synthetic test suite (`Suites A–F`, `emit_mcp`, `RBX-1..7`).
- `--core-only` / `--roblox-only` / `--only`: Execute specific targets when iterating on focused validators.

Always run Python with `-B` (`PYTHONDONTWRITEBYTECODE=1`) inside the repository so zero `__pycache__` artifacts are written.

---

## Adding or Updating Skills & Validators

1. Follow the technical instructions in [`docs/en/technical-guide.md`](./docs/en/technical-guide.md) and [`skills/references/validation-checklist.md`](./skills/references/validation-checklist.md).
2. Ensure every new `skills/<name>/SKILL.md` includes valid YAML frontmatter (`name`, `description`, `license: MIT`, `metadata.author`, `metadata.version`, `metadata.domain`, `metadata.role`, `metadata.triggers`, `metadata.related-skills`).
3. Register any new executable validator in `skills/blender-director/scripts/prepare_mcp_script.py` (`SCRIPT_REGISTRY`) and confirm `--action check-safe-mode` passes with exit code `0`.
4. Regenerate the dynamic Skill catalog before committing:
   ```bash
   python -B install/generate_skills_guide.py
   ```
5. Check out our [Bilingual Documentation Guide](./README.md) and submit clean, focused pull requests.
