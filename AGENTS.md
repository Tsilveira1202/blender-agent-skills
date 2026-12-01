# Blender Agent Skills

Start with [implementation status](docs/status.md) and the [baseline audit](docs/audit/upstream.json). This project uses Agent Skills and Progressive Disclosure. Keep existing specialists under `skills/` as the canonical technical content. Keep the Router entrypoint and operational instructions under `router/`. Generate both distributions using `python -B tools/build_distribution.py`.

Preserve script bytes, profiles, attribution and existing gate requirements. Apply link adaptations at build time. Classify new specialists through their names or `metadata.routing-category`. Document dependencies separately from optional recommendations. Keep the Router free of client-specific tools and discoverable nested skills.

Treat the original checkout, global skills, Unity plugin and MCP configuration as read-only. Inspect the destination and its remotes before Git operations. The only configured remote is the new project. Public transfer, release, push and global migration require explicit authorization. Avoid committing snapshots or test output containing local paths or secrets. Validate paths, reject unmanaged conflicts and verify receipts before replacing installed content.

Run the universal tests and the inherited static suites on each change. Run Blender headless integration when available. Treat real client activation as a separate test from structural discovery. Rerun the generator with `--check` and update the status with evidence, remaining limitations and reproducible commands before handing off.
