# Technical report · 0.1.0-alpha

## Scope and isolation

The local implementation packages all 96 inventoried specialists in a progressive one-entrypoint Router and in a Full compatibility tree. The local Git history descends from `d8584b2ae2be95ed3003279a0f4d732f9c141380` and preserves the original annotated tag under the local `upstream/` tag namespace. The only network remote on the implementation checkout is the new, public destination. The source requires existing authentication. No code, tags or releases were pushed.

Final read-only comparison matched the original checkout's ref names and IDs, HEAD, index and config checksums, Git status, and hashes of all tracked working files. The sampled original global skill folders also matched their initial hashes. Work used disposable local project installations. Existing agent and MCP configurations were left in place.

## Preservation and changes

| Item | Evidence |
| --- | --- |
| Baseline files | 324 files, three reachable commits scanned for common credential patterns, 299 library files. [SHA-256 inventory](audit/upstream.json). |
| Specialists | All 96 available in both bundles. Full changes the stale optional dependency `surreal-mood` to `dream-surreal-mood`. Router also rewrites two documents' explicit paths to renamed specialist pages. |
| Python and pipeline | All 17 library Python files are byte-identical in both bundles, including the 13 specialist scripts, shared helpers and three legacy test files. The 18th audited Python file is the original catalog generator, retained in the repository. Profiles and shared pipeline references match the baseline. |
| Technical decisions | Python 3.11+ standard library at installer runtime, pinned PyYAML in generation, 17 generated category indexes, canonical library hierarchy nested intact in Router, SHA-256 receipts and recoverable directory moves. |
| Resources | Pipeline Director, nine gates, Pipeline State, QA Gate, Safe Mode, controlled scripts, asset and engine profiles, Blender/Unity/Godot/Unreal/Roblox workflows, license and attributions retained. |

New implementation files are under `router/`, `tools/`, `tests/`, `benchmarks/`, `docs/audit/` and the paired architecture, installation, validation and report guides. New top-level files include `AGENTS.md`, `.gitattributes` and `requirements-build.txt`. New installer files are `install/portable.py` and `install/targets.json`. New CI is `.github/workflows/ci-universal.yml`. Root READMEs, quickstart, compatibility, changelog, version, ignore rules, the legacy generated catalog and one specialist's dependency metadata were updated. The [Router manifest](../dist/using-blender/bundle-manifest.json) and [Full manifest](../dist/full/bundle-manifest.json) enumerate every packaged file.

## Verification and release risk

The [evidence](validation.md) records the commands, compatibility and per-suite outcomes. Codex project discovery returned 1 Router and 96 Full entries. Skills CLI copied the Router with integrity verification. Raw discovery metadata fell by 97.7%. In three paired Codex planning cases, Router activated automatically in all three and consulted 12/12 required documents. Full consulted 10/12. Router accumulated 24.7% more input tokens despite fewer shell calls in this sample. One bundled source audit passed via Blender MCP with Safe Mode in a disposable instance. The Antigravity CLI listed the Router alongside global legacy skills. Its isolated activation and initial-context comparison, other clients' activation, and engine-side delivery remain unverified.

The original accessory-fitting suite C returned `PARTIAL` under Windows Blender 5.3.0 on both the baseline and migration. The original thresholds and validators are preserved. Another inherited portability issue surfaced when stdout used the Windows system code page for MCP payloads. Use UTF-8 mode or `--out` when consuming a payload programmatically. See the [known outcomes](validation.md), [manual procedure](../benchmarks/README.md) and [update and recovery guide](install.md).

Independent review identified Windows line-ending distortion in the baseline inventory, missed discovery conflicts in parent/nested paths, a Python cache side effect, and weak path and layout checks. The implementation now audits canonical blob bytes, checks applicable parent discovery roots and nested entries, keeps the standalone installer from writing caches, and validates local links and Full layout. The tested installer protects managed paths from competing installer instances and respects user edits. Keep backups and use a trusted bundle source.

## Roadmap

- **0.2.0-alpha** — Diagnose the baseline Blender 5.3 accessory fixture, strengthen security and QA, and broaden live MCP and engine-side import verification.
- **0.3.0-alpha** — Expand paired client evaluations and optional integrations after field results.
- **1.0.0** — Require platform and client acceptance evidence and verified delivery procedures.
