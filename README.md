# Blender Agent Skills

Blender Agent Skills packages 96 Blender specialists for agent-assisted 3D production. It keeps the original nine-stage pipeline, executable validators, asset and engine profiles, and persistent QA evidence.

**0.3.0-alpha is ready for controlled field testing.** Start with `python -B install/portable.py install` for universal global Router setup (auto-detects compatible agents; Router is default, Full is available via `--mode full` and cannot coexist conflictingly with Router). [Prior 0.1.0-alpha release scope](docs/release/0.1.0-alpha.md).

- **Router** registers one skill, `using-blender`. It opens the relevant indexes, specialists and resources as the task progresses.
- **Full** registers all 96 specialists individually and preserves the original directory hierarchy.

Start with the [quickstart](QUICKSTART.md) or the [installation and maintenance guide](docs/install.md). See [compatibility](COMPATIBILITY.md) for observed behavior by client and [validation](docs/validation.md) for Blender and benchmark evidence.

Install from the generated [Router bundle](dist/using-blender) or [Full bundle](dist/full). Development uses [Python and PyYAML](requirements-build.txt). The installer uses Python 3.11 or later. Running the Blender validators requires an authorized Blender MCP session or a compatible Blender executable.

[Architecture and development](docs/architecture.md) · [Technical report](docs/technical-report.md) · [Changelog](CHANGELOG.md) · [Português brasileiro](README.pt-BR.md)

MIT. The [license](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md) cover the inherited work.
