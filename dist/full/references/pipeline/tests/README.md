# Blender Skills Test Suite & Targeted Verification Policy

Portable, zero-dependency verification suite for the global Blender Skills ecosystem. Uses headless Blender CLI discovery automatically (`--blender-exe`, `BLENDER_EXE`, `PATH`, or OS defaults) and dynamic skill/profile discovery with **zero hardcoded paths or fixed asset counts**.

> **Note:** Keeping this folder under `references/pipeline/tests/` keeps it outside active Skill discovery (`exclude: ["references"]` in `skills.json`) while preserving reproducible tests for version control and GitHub releases. Always run Python with `PYTHONDONTWRITEBYTECODE=1` / `python -B` so zero `__pycache__` artifacts enter the Skills tree.

---

## Targeted Testing & Cost/Time Optimization Policy

Asset quality and validation strictness inside Blender/engine pipelines **never relax**. Only the maintenance test strategy for the Skills themselves is scoped proportionally to what changed:

| Change Scope | Required Verification | Deferred / Reused |
|---|---|---|
| **Documentation / Markdown only** (`*.md`) | Static checks (`--static-only`: YAML frontmatter, relative links, portability, zero leaks) | Skip Blender execution (`Suites A–F`, `RBX-1..7`) |
| **Profiles only** (`profiles.json`) | Static schema check + only the affected profile/test targets (`--only rbx2` or `--only suite_e`) | Reuse prior results for unrelated profiles |
| **Specific Validator(s) / QA Gate** (`scripts/*.py`) | `prepare_mcp_script.py --action check-safe-mode` + targeted `--only <affected_suites>` & direct dependents | Reuse untouched suites (`Suites A–D` if untouched, etc.) |
| **High-impact Architecture / Pre-Release** | Full regression (`--mode full`) across every suite (`Suites A–F`, `emit_mcp`, `RBX-1..7`) | — |

---

## Quick Commands

### 1. Safe-Mode AST Verification (Fast, Pure Python)
```bash
PYTHONDONTWRITEBYTECODE=1 python -B blender-director/scripts/prepare_mcp_script.py --action check-safe-mode
```

### 2. Static, Schema, Portability & Link Audit (Fast, Pure Python)
```bash
PYTHONDONTWRITEBYTECODE=1 python -B references/pipeline/tests/run_all_tests.py --static-only
```

### 3. Targeted Smoke (Static + Portable Persistence/QA Gate, Zero Blender Startup)
```bash
PYTHONDONTWRITEBYTECODE=1 python -B references/pipeline/tests/run_all_tests.py --mode targeted
```

### 4. Targeted Validator Runs (Examples)
```bash
# Test only Roblox precision validators RBX-1, RBX-2, RBX-5 and QA Gate RBX-7
PYTHONDONTWRITEBYTECODE=1 python -B references/pipeline/tests/test_roblox_integration.py --only rbx1,rbx2,rbx5,rbx7

# Test only QA Gate persistence Suite F
PYTHONDONTWRITEBYTECODE=1 python -B references/pipeline/tests/test_skills_core_regression.py --only suite_f
```

### 5. Full Release Regression (Before Major Refactor or GitHub Tagging)
```bash
PYTHONDONTWRITEBYTECODE=1 python -B references/pipeline/tests/run_all_tests.py --mode full
```
